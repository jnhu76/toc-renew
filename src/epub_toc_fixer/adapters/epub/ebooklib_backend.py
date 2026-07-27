"""EbookLib + lxml 混合 EPUB backend.

使用 EbookLib 进行高层结构读取,lxml 进行局部 XML 精确修改。
写回时使用 zipfile 直接操作, 只修改目标条目, 保留其他条目原样。
"""

from __future__ import annotations

import hashlib
import logging
import zipfile
from pathlib import Path

from lxml import etree  # type: ignore[import-untyped]

from ...errors import InvalidEpubError, SecurityError, WriteError
from ...models.epub import (
    EpubStructure,
    EpubVersion,
    ManifestItem,
    NavigationDocument,
    NcxDocument,
    NcxNavPoint,
    PackageDocument,
    SpineItem,
)
from ...models.reports import PreflightCheck
from ...ports.epub_backend import EpubBackend
from ...utils.encoding import ensure_utf8_xml
from .xml_support import NAMESPACES, parse_xml_safe

# ── 安全限制 ────────────────────────────────────────────────────────

MAX_UNCOMPRESSED_MB = 1000
MAX_ENTRY_MB = 200
MAX_COMPRESSION_RATIO = 200
MAX_ARCHIVE_ENTRIES = 20000

logger = logging.getLogger(__name__)


class EbooklibBackend(EpubBackend):
    """基于 EbookLib + lxml 的 EPUB backend."""

    def __init__(self) -> None:
        self._zip_path: str | None = None
        self._zip: zipfile.ZipFile | None = None

    def read_structure(self, archive_path: str) -> EpubStructure:
        """读取 EPUB 完整结构."""
        preflight = self.preflight_check(archive_path)
        if not preflight.is_safe:
            raise SecurityError(f"EPUB 安全检查未通过: {'; '.join(preflight.errors)}")

        structure = EpubStructure()
        structure.archive_entries = self.list_entries(archive_path)
        structure.preflight = preflight

        # 1. 读取 container.xml
        container_bytes = self.read_entry_bytes(archive_path, "META-INF/container.xml")
        # 处理编码问题
        container_bytes = ensure_utf8_xml(container_bytes)
        structure.container_xml = container_bytes.decode("utf-8", errors="replace")
        opf_path = self._parse_container_opf_path(container_bytes)

        # 2. 读取 OPF package
        opf_bytes = self.read_entry_bytes(archive_path, opf_path)
        package = self._parse_opf(opf_path, opf_bytes)
        structure.package = package
        structure.version = package.version

        # 从 OPF 路径推导基础目录
        opf_dir = opf_path.rsplit("/", 1)[0] if "/" in opf_path else ""

        # 3. 查找 navigation document (EPUB 3)
        nav_item = self._find_nav_manifest_item(package)
        if nav_item is not None:
            nav_zip_path = f"{opf_dir}/{nav_item.href}" if opf_dir else nav_item.href
            try:
                nav_bytes = self.read_entry_bytes(archive_path, nav_zip_path)
                structure.navigation = NavigationDocument(
                    href=nav_item.href,
                    item_id=nav_item.id,
                    raw_bytes=nav_bytes,
                    has_toc=self._nav_has_toc(nav_bytes),
                    has_landmarks=self._nav_has_landmarks(nav_bytes),
                    has_page_list=self._nav_has_page_list(nav_bytes),
                )
            except (KeyError, zipfile.BadZipFile) as e:
                logger.warning("nav 文件 %s 无法读取: %s", nav_zip_path, e)
                # nav 缺失不阻塞, 后续可从正文标题重建目录

        # 4. 查找 toc.ncx (EPUB 2)
        ncx_item = self._find_ncx_manifest_item(package)
        if ncx_item is not None:
            ncx_zip_path = f"{opf_dir}/{ncx_item.href}" if opf_dir else ncx_item.href
            try:
                ncx_bytes = self.read_entry_bytes(archive_path, ncx_zip_path)
                structure.ncx = NcxDocument(
                    href=ncx_item.href,
                    item_id=ncx_item.id,
                    raw_bytes=ncx_bytes,
                    nav_points=self._parse_ncx_nav_points(ncx_bytes),
                )
            except (KeyError, zipfile.BadZipFile) as e:
                logger.warning("NCX 文件 %s 无法读取: %s", ncx_zip_path, e)

        return structure

    def read_entry_bytes(self, archive_path: str, entry_name: str) -> bytes:
        """读取 archive 中某个条目的原始字节."""
        with zipfile.ZipFile(archive_path, "r") as zf:
            return zf.read(entry_name)

    def list_entries(self, archive_path: str) -> list[str]:
        """列出 archive 中所有条目名称."""
        with zipfile.ZipFile(archive_path, "r") as zf:
            return zf.namelist()

    def write_epub(
        self,
        source_path: str,
        output_path: str,
        modified_entries: dict[str, bytes],
        new_entries: dict[str, bytes] | None = None,
    ) -> str:
        """写回修复后的 EPUB.

        策略:
        1. 读取源 ZIP 的所有条目
        2. 替换 modified_entries 中的条目
        3. 添加 new_entries 中的条目
        4. 保留所有未修改的条目原样
        5. 确保 mimetype 是第一个条目且不压缩
        """
        source = Path(source_path)
        output = Path(output_path)

        if source.resolve() == output.resolve():
            raise WriteError("不能覆盖输入文件")

        # 确保输出目录存在
        output.parent.mkdir(parents=True, exist_ok=True)

        # 使用临时文件, 然后原子移动
        temp_output = output.with_suffix(".tmp.epub")

        try:
            with zipfile.ZipFile(source_path, "r") as zf_in:
                entries = zf_in.namelist()
                # Read all ZipInfo to preserve metadata
                source_info: dict[str, zipfile.ZipInfo] = {
                    info.filename: info for info in zf_in.infolist()
                }

                with zipfile.ZipFile(temp_output, "w", zipfile.ZIP_DEFLATED) as zf_out:
                    # 首先写入 mimetype (不压缩)
                    if "mimetype" in entries:
                        mimetype_data = modified_entries.get("mimetype", zf_in.read("mimetype"))
                        zf_out.writestr("mimetype", mimetype_data, compress_type=zipfile.ZIP_STORED)

                    # 写入其他条目
                    for entry in entries:
                        if entry == "mimetype":
                            continue  # 已经写入

                        if entry in modified_entries:
                            data = modified_entries[entry]
                        else:
                            data = zf_in.read(entry)

                        # Preserve original compression type and metadata
                        info = source_info.get(entry)
                        if info is not None:
                            original_compress = info.compress_type
                        else:
                            original_compress = zipfile.ZIP_DEFLATED

                        zf_out.writestr(entry, data, compress_type=original_compress)

                    # 写入 modified_entries 中新增的条目 (不在源 archive 中)
                    for name, data in modified_entries.items():
                        if name not in entries and name != "mimetype":
                            zf_out.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)

                    # 写入新增条目
                    if new_entries:
                        for name, data in new_entries.items():
                            if name not in entries:
                                zf_out.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)

            # 原子移动
            temp_output.replace(output)

        except Exception as e:
            # 清理临时文件
            if temp_output.exists():
                temp_output.unlink()
            raise WriteError(f"写入 EPUB 失败: {e}") from e

        return str(output)

    def compute_entry_hash(self, archive_path: str, entry_name: str) -> str:
        """计算条目 SHA-256 哈希."""
        data = self.read_entry_bytes(archive_path, entry_name)
        return hashlib.sha256(data).hexdigest()

    def preflight_check(self, archive_path: str) -> PreflightCheck:
        """执行 ZIP 安全预检."""
        result = PreflightCheck()
        path = Path(archive_path)

        # 检查文件是否存在
        if not path.exists():
            result.add_error(f"文件不存在: {archive_path}")
            return result

        # 检查是否是 ZIP
        if not zipfile.is_zipfile(archive_path):
            result.add_error("文件不是有效的 ZIP 格式")
            return result
        result.is_zip = True

        try:
            with zipfile.ZipFile(archive_path, "r") as zf:
                entries = zf.namelist()
                result.entry_count = len(entries)
                result.has_mimetype = "mimetype" in entries
                result.has_container_xml = "META-INF/container.xml" in entries

                # 检查条目数量
                if len(entries) > MAX_ARCHIVE_ENTRIES:
                    result.add_error(f"条目数量过多: {len(entries)}")
                    return result

                # 检查重复条目 (大小写敏感)
                seen: set[str] = set()
                for entry in entries:
                    if entry in seen:
                        result.add_error(f"重复条目: {entry}")
                    seen.add(entry)

                # 检查大小写冲突
                lower_seen: dict[str, str] = {}
                for entry in entries:
                    lower = entry.lower()
                    if lower in lower_seen and lower_seen[lower] != entry:
                        result.add_warning(f"大小写冲突: {entry} vs {lower_seen[lower]}")
                    lower_seen[lower] = entry

                # 逐个条目检查
                total_uncompressed = 0
                for info in zf.infolist():
                    name = info.filename

                    # 检查路径穿越
                    if name.startswith("/") or ".." in name.split("/"):
                        result.add_error(f"路径穿越风险: {name}")
                        continue

                    # 检查 Windows 盘符
                    if len(name) > 1 and name[1] == ":":
                        result.add_error(f"Windows 盘符路径: {name}")
                        continue

                    # 检查 NUL 字符
                    if "\x00" in name:
                        result.add_error(f"包含 NUL 字符的路径: {name}")
                        continue

                    # 检查符号链接 (Unix symlink mode in high 16 bits)
                    import stat
                    unix_mode = info.external_attr >> 16
                    if stat.S_ISLNK(unix_mode):
                        result.add_error(f"符号链接条目: {name}")
                        continue

                    # 检查加密
                    if info.flag_bits & 0x1:
                        result.add_error(f"加密条目: {name}")
                        continue

                    # 检查压缩方法
                    if info.compress_type not in (
                        zipfile.ZIP_STORED,
                        zipfile.ZIP_DEFLATED,
                    ):
                        result.add_error(f"不支持的压缩方法 {info.compress_type}: {name}")
                        continue

                    # 检查单条目大小
                    uncompressed = info.file_size
                    if uncompressed > MAX_ENTRY_MB * 1024 * 1024:
                        result.add_error(f"单条目过大 ({uncompressed} bytes): {name}")
                        continue

                    # 检查压缩比
                    if info.compress_size > 0 and info.compress_type != zipfile.ZIP_STORED:
                        ratio = uncompressed / info.compress_size
                        if ratio > MAX_COMPRESSION_RATIO:
                            result.add_error(f"异常压缩比 ({ratio:.1f}): {name}")
                            continue

                    total_uncompressed += uncompressed

                # 检查总解压大小
                if total_uncompressed > MAX_UNCOMPRESSED_MB * 1024 * 1024:
                    result.add_error(f"总解压大小过大: {total_uncompressed / 1024 / 1024:.1f} MB")

                result.total_uncompressed_size = total_uncompressed

        except zipfile.BadZipFile as e:
            result.add_error(f"ZIP 格式损坏: {e}")
        except Exception as e:
            result.add_error(f"ZIP 读取错误: {e}")

        return result

    # ── 内部方法 ────────────────────────────────────────────────────

    def _parse_container_opf_path(self, container_bytes: bytes) -> str:
        """从 container.xml 中提取 OPF 路径."""
        try:
            root = parse_xml_safe(container_bytes)
            # 查找 rootfile 的 full-path 属性
            for rootfile in root.iter("{urn:oasis:names:tc:opendocument:xmlns:container}rootfile"):
                full_path = rootfile.get("full-path")
                if full_path:
                    return str(full_path)
        except Exception as e:
            raise InvalidEpubError(f"无法解析 container.xml: {e}") from e
        raise InvalidEpubError("container.xml 中未找到 rootfile")

    def _parse_opf(self, opf_path: str, opf_bytes: bytes) -> PackageDocument:
        """解析 OPF package 文档."""
        try:
            root = parse_xml_safe(opf_bytes)
        except Exception as e:
            raise InvalidEpubError(f"无法解析 OPF: {e}") from e

        # 版本
        version_str = root.get("version", "2.0")
        version = EpubVersion.EPUB3 if version_str.startswith("3") else EpubVersion.EPUB2

        # 读取 metadata
        title = ""
        creator = ""
        language = "und"
        unique_id = None

        metadata = root.find(f"{{{NAMESPACES['opf']}}}metadata")
        if metadata is None:
            # 尝试无 namespace
            metadata = root.find("metadata")

        if metadata is not None:
            for elem in metadata:
                tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
                if tag == "title":
                    title = elem.text or ""
                elif tag == "creator":
                    creator = elem.text or ""
                elif tag == "language":
                    language = elem.text or "und"
                elif tag == "identifier":
                    unique_id = elem.text or None

        # 读取 manifest
        manifest_items: list[ManifestItem] = []
        manifest = root.find(f"{{{NAMESPACES['opf']}}}manifest")
        if manifest is None:
            manifest = root.find("manifest")

        if manifest is not None:
            for item in manifest:
                if item.tag.endswith("}item") or item.tag == "item":
                    manifest_items.append(
                        ManifestItem(
                            id=item.get("id", ""),
                            href=item.get("href", ""),
                            media_type=item.get("media-type", ""),
                            properties=[
                                p.strip()
                                for p in (item.get("properties") or "").split()
                                if p.strip()
                            ],
                            fallback=item.get("fallback"),
                        )
                    )

        # 读取 spine
        spine_items: list[SpineItem] = []
        spine = root.find(f"{{{NAMESPACES['opf']}}}spine")
        if spine is None:
            spine = root.find("spine")

        if spine is not None:
            for item in spine:
                if item.tag.endswith("}itemref") or item.tag == "itemref":
                    spine_items.append(
                        SpineItem(
                            idref=item.get("idref", ""),
                            id=item.get("id"),
                            linear=item.get("linear", "yes"),
                            properties=[
                                p.strip()
                                for p in (item.get("properties") or "").split()
                                if p.strip()
                            ],
                        )
                    )

        # 读取 guide
        guide_references: list[dict[str, str]] = []
        guide = root.find(f"{{{NAMESPACES['opf']}}}guide")
        if guide is None:
            guide = root.find("guide")

        if guide is not None:
            for ref in guide:
                if ref.tag.endswith("}reference") or ref.tag == "reference":
                    guide_references.append(
                        {
                            "type": ref.get("type", ""),
                            "title": ref.get("title", ""),
                            "href": ref.get("href", ""),
                        }
                    )

        return PackageDocument(
            path=opf_path,
            version=version,
            unique_identifier=unique_id,
            language=language,
            title=title,
            creator=creator,
            manifest_items=manifest_items,
            spine_items=spine_items,
            guide_references=guide_references,
        )

    def _find_nav_manifest_item(self, package: PackageDocument) -> ManifestItem | None:
        """查找 navigation document manifest 条目."""
        for item in package.manifest_items:
            if "nav" in item.properties:
                return item
        # 回退: 查找 media-type 为 application/xhtml+xml 且 href 包含 nav
        for item in package.manifest_items:
            if item.media_type == "application/xhtml+xml" and "nav" in item.href.lower():
                return item
        return None

    def _find_ncx_manifest_item(self, package: PackageDocument) -> ManifestItem | None:
        """查找 NCX manifest 条目."""
        for item in package.manifest_items:
            if item.media_type == "application/x-dtbncx+xml":
                return item
        return None

    def _nav_has_toc(self, nav_bytes: bytes) -> bool:
        """检查 nav 是否包含 toc."""
        try:
            root = parse_xml_safe(nav_bytes)
            ns = NAMESPACES["xhtml"]
            for nav in root.iter(f"{{{ns}}}nav"):
                epub_type = nav.get(f"{{{NAMESPACES['epub']}}}type", "")
                if epub_type == "toc":
                    return True
        except Exception:
            return False
        return False

    def _nav_has_landmarks(self, nav_bytes: bytes) -> bool:
        """检查 nav 是否包含 landmarks."""
        try:
            root = parse_xml_safe(nav_bytes)
            ns = NAMESPACES["xhtml"]
            for nav in root.iter(f"{{{ns}}}nav"):
                epub_type = nav.get(f"{{{NAMESPACES['epub']}}}type", "")
                if epub_type == "landmarks":
                    return True
        except Exception:
            return False
        return False

    def _nav_has_page_list(self, nav_bytes: bytes) -> bool:
        """检查 nav 是否包含 page-list."""
        try:
            root = parse_xml_safe(nav_bytes)
            ns = NAMESPACES["xhtml"]
            for nav in root.iter(f"{{{ns}}}nav"):
                epub_type = nav.get(f"{{{NAMESPACES['epub']}}}type", "")
                if epub_type == "page-list":
                    return True
        except Exception:
            return False
        return False

    def _parse_ncx_nav_points(self, ncx_bytes: bytes) -> list[NcxNavPoint]:
        """解析 NCX navPoint 列表."""
        nav_points: list[NcxNavPoint] = []
        try:
            root = parse_xml_safe(ncx_bytes)
            ncx_ns = NAMESPACES["ncx"]

            def parse_nav_point(element: etree._Element, depth: int = 0) -> NcxNavPoint | None:
                np_id = element.get("id", f"np-{len(nav_points)}")
                play_order = int(element.get("playOrder", str(len(nav_points) + 1)))

                label = ""
                content_src = ""
                for child in element:
                    tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                    if tag == "navLabel":
                        if child.text:
                            label = child.text
                        for text_elem in child.iter():
                            if text_elem.text:
                                label = text_elem.text
                                break
                    elif tag == "content":
                        content_src = child.get("src", "")

                children: list[NcxNavPoint] = []
                for child in element:
                    tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                    if tag == "navPoint":
                        child_np = parse_nav_point(child, depth + 1)
                        if child_np is not None:
                            children.append(child_np)

                return NcxNavPoint(
                    id=np_id,
                    play_order=play_order,
                    label=label,
                    content_src=content_src,
                    children=children,
                )

            for nav_map in root.iter(f"{{{ncx_ns}}}navMap"):
                for child in nav_map:
                    tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                    if tag == "navPoint":
                        np = parse_nav_point(child)
                        if np is not None:
                            nav_points.append(np)

        except Exception:
            logger.debug("解析 NCX navPoints 失败")
        return nav_points
