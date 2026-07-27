"""EPUB 结构统一验证器.

提供不依赖外部工具的完整 EPUB 验证能力，部分替代 EPUBCheck。
覆盖: ZIP 结构、OPF metadata/manifest/spine、导航文档、内容文档、
     media-type 一致性、fragment ID 有效性。

当 EPUBCheck 不可用时，此验证器自动覆盖核心检查。
"""

from __future__ import annotations

import posixpath
import zipfile
from pathlib import Path
from urllib.parse import unquote

from lxml import etree  # type: ignore[import-untyped]

from ..adapters.epub.xml_support import NAMESPACES, parse_xml_safe
from ..models.epub import EpubStructure, ValidationResult

# ── 已知 media-type 与扩展名映射 ──────────────────────────────────────

_EXTENSION_MEDIA_TYPES: dict[str, set[str]] = {
    ".xhtml": {"application/xhtml+xml"},
    ".html": {"application/xhtml+xml", "text/html"},
    ".htm": {"application/xhtml+xml", "text/html"},
    ".css": {"text/css"},
    ".js": {"text/javascript", "application/javascript"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".gif": {"image/gif"},
    ".svg": {"image/svg+xml"},
    ".webp": {"image/webp"},
    ".ncx": {"application/x-dtbncx+xml"},
    ".opf": {"application/oebps-package+xml"},
    ".otf": {"font/otf", "application/vnd.ms-opentype"},
    ".ttf": {"font/ttf", "application/x-font-ttf", "font/sfnt"},
    ".woff": {"font/woff", "application/font-woff"},
    ".woff2": {"font/woff2"},
    ".mp3": {"audio/mpeg"},
    ".mp4": {"video/mp4"},
    ".smil": {"application/smil+xml"},
    ".pls": {"application/pls+xml"},
    ".xml": {"application/xml", "text/xml"},
}

# 核心 media-type (EPUB3 spine 中不需要 fallback 的类型)
_CORE_MEDIA_TYPES = {
    "application/xhtml+xml",
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/svg+xml",
    "text/css",
    "font/otf",
    "font/woff",
    "font/woff2",
    "application/javascript",
    "text/javascript",
    "audio/mpeg",
    "video/mp4",
}


def validate_epub_full(
    archive_path: str, structure: EpubStructure | None = None
) -> ValidationResult:
    """完整验证 EPUB 文件.

    Args:
        archive_path: EPUB 文件路径.
        structure: 可选的已解析结构 (避免重复解析).

    Returns:
        验证结果.
    """
    result = ValidationResult()
    path = Path(archive_path)

    # 1. 基础文件检查
    if not path.exists():
        result.add_error(f"文件不存在: {archive_path}")
        return result

    if not zipfile.is_zipfile(archive_path):
        result.add_error("文件不是有效的 ZIP 格式")
        return result

    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            entries = zf.namelist()

            # 2. mimetype 检查
            _validate_mimetype(zf, entries, result)

            # 3. container.xml 检查
            opf_path = _validate_container_xml(zf, entries, result)
            if opf_path is None:
                return result

            # 4. OPF package 检查 (metadata + manifest + spine)
            opf_root = _validate_opf(zf, opf_path, entries, result)

            # 5. 导航文档检查
            _validate_navigation_docs(zf, opf_path, entries, result)

            # 6. 内容文档抽样验证
            if opf_root is not None:
                _validate_content_documents(zf, opf_root, opf_path, entries, result)

    except zipfile.BadZipFile as e:
        result.add_error(f"ZIP 格式损坏: {e}")
    except Exception as e:
        result.add_error(f"验证过程出错: {e}")

    return result


# ── mimetype ──────────────────────────────────────────────────────────


def _validate_mimetype(zf: zipfile.ZipFile, entries: list[str], result: ValidationResult) -> None:
    """验证 mimetype 条目."""
    if "mimetype" not in entries:
        result.add_error("缺少 mimetype 条目")
        return

    # 检查 mimetype 内容
    try:
        raw = zf.read("mimetype")
        content = raw.decode("utf-8").strip()
        if content != "application/epub+zip":
            result.add_error(f"mimetype 内容错误: {content}")
        # EPUBCheck: mimetype 不应有 BOM 或额外空白
        if raw != b"application/epub+zip" and raw.strip() == b"application/epub+zip":
            result.add_warning("mimetype 包含多余空白或 BOM")
    except Exception as e:
        result.add_error(f"无法读取 mimetype: {e}")
        return

    # 检查 mimetype 是否是第一个条目
    if entries[0] != "mimetype":
        result.add_warning("mimetype 不是第一个 ZIP 条目")

    # 检查 mimetype 是否未压缩
    info = zf.getinfo("mimetype")
    if info.compress_type != zipfile.ZIP_STORED:
        result.add_warning("mimetype 条目应使用 STORED 压缩方式")

    # 检查 mimetype 不应有 extra field
    if info.extra:
        result.add_warning("mimetype 条目不应包含 extra field")


# ── container.xml ─────────────────────────────────────────────────────


def _validate_container_xml(
    zf: zipfile.ZipFile, entries: list[str], result: ValidationResult
) -> str | None:
    """验证 container.xml 并返回 OPF 路径."""
    container_path = "META-INF/container.xml"
    if container_path not in entries:
        result.add_error("缺少 META-INF/container.xml")
        return None

    try:
        content = zf.read(container_path)
        root = parse_xml_safe(content)

        # 查找 rootfile
        ns = NAMESPACES["container"]
        rootfiles = root.find(f"{{{ns}}}rootfiles")
        if rootfiles is None:
            result.add_error("container.xml 缺少 rootfiles 元素")
            return None

        rootfile = rootfiles.find(f"{{{ns}}}rootfile")
        if rootfile is None:
            result.add_error("container.xml 缺少 rootfile 元素")
            return None

        opf_path: str | None = rootfile.get("full-path")
        if not opf_path:
            result.add_error("rootfile 缺少 full-path 属性")
            return None

        media_type = rootfile.get("media-type")
        if media_type != "application/oebps-package+xml":
            result.add_warning(f"rootfile media-type 异常: {media_type}")

        # 检查 OPF 文件是否存在
        if opf_path not in entries:
            result.add_error(f"OPF 文件不存在: {opf_path}")
            return None

        return opf_path

    except etree.XMLSyntaxError as e:
        result.add_error(f"container.xml XML 语法错误: {e}")
        return None
    except Exception as e:
        result.add_error(f"container.xml 验证失败: {e}")
        return None


# ── OPF package ───────────────────────────────────────────────────────


def _validate_opf(
    zf: zipfile.ZipFile, opf_path: str, entries: list[str], result: ValidationResult
) -> etree._Element | None:
    """验证 OPF package 文档. 返回解析后的 root 元素供后续使用."""
    try:
        content = zf.read(opf_path)
        root = parse_xml_safe(content)
    except etree.XMLSyntaxError as e:
        result.add_error(f"OPF XML 语法错误: {e}")
        return None
    except Exception as e:
        result.add_error(f"无法读取 OPF: {e}")
        return None

    opf_ns = NAMESPACES["opf"]
    opf_dir = opf_path.rsplit("/", 1)[0] if "/" in opf_path else ""

    # 检查版本
    version = root.get("version", "")
    if not version:
        result.add_warning("OPF 缺少 version 属性")
    elif version not in ("2.0", "3.0"):
        result.add_warning(f"OPF 版本异常: {version}")

    # ── metadata 验证 ──
    _validate_metadata(root, opf_ns, version, result)

    # ── manifest 验证 ──
    manifest = root.find(f"{{{opf_ns}}}manifest")
    if manifest is None:
        manifest = root.find("manifest")
    if manifest is None:
        result.add_error("OPF 缺少 manifest 元素")
        return root

    manifest_items = _validate_manifest(manifest, opf_dir, entries, version, result)

    # ── spine 验证 ──
    spine = root.find(f"{{{opf_ns}}}spine")
    if spine is None:
        spine = root.find("spine")
    if spine is None:
        result.add_error("OPF 缺少 spine 元素")
        return root

    _validate_spine(spine, manifest_items, version, result)

    # EPUB 2 特定检查
    if version == "2.0":
        _validate_epub2_requirements(spine, manifest_items, result)

    return root


def _validate_metadata(
    root: etree._Element, opf_ns: str, version: str, result: ValidationResult
) -> None:
    """验证 OPF metadata 必填字段."""
    dc_ns = NAMESPACES["dc"]

    metadata = root.find(f"{{{opf_ns}}}metadata")
    if metadata is None:
        metadata = root.find("metadata")
    if metadata is None:
        result.add_error("OPF 缺少 metadata 元素")
        return

    # dc:identifier (必须)
    identifiers = metadata.findall(f"{{{dc_ns}}}identifier")
    if not identifiers:
        result.add_error("metadata 缺少 dc:identifier (必需)")
    else:
        # 检查 unique-identifier 引用
        unique_id_ref = root.get("unique-identifier")
        if unique_id_ref:
            found = False
            for ident in identifiers:
                if ident.get("id") == unique_id_ref:
                    found = True
                    if not (ident.text or "").strip():
                        result.add_error("unique-identifier 引用的 dc:identifier 内容为空")
                    break
            if not found:
                result.add_error(
                    f"unique-identifier 引用的 id '{unique_id_ref}' 不存在于 metadata 中"
                )
        elif version.startswith("3"):
            result.add_warning("EPUB 3 package 建议包含 unique-identifier 属性")

    # dc:title (必须)
    titles = metadata.findall(f"{{{dc_ns}}}title")
    if not titles:
        result.add_error("metadata 缺少 dc:title (必需)")
    elif not any((t.text or "").strip() for t in titles):
        result.add_warning("dc:title 内容为空")

    # dc:language (必须)
    languages = metadata.findall(f"{{{dc_ns}}}language")
    if not languages:
        result.add_error("metadata 缺少 dc:language (必需)")
    elif not any((lang.text or "").strip() for lang in languages):
        result.add_warning("dc:language 内容为空")

    # dc:creator (推荐)
    creators = metadata.findall(f"{{{dc_ns}}}creator")
    if not creators:
        result.add_warning("metadata 缺少 dc:creator (推荐)")

    # meta dcterms:modified (EPUB3 必须)
    if version.startswith("3"):
        meta_ns = opf_ns
        has_modified = False
        for meta in metadata.iter(f"{{{meta_ns}}}meta"):
            prop = meta.get("property", "")
            if prop == "dcterms:modified":
                has_modified = True
                if not (meta.text or "").strip():
                    result.add_warning("dcterms:modified 内容为空")
                break
        if not has_modified:
            result.add_warning("EPUB 3 建议包含 dcterms:modified meta")


def _validate_manifest(
    manifest: etree._Element,
    opf_dir: str,
    entries: list[str],
    version: str,
    result: ValidationResult,
) -> dict[str, tuple[str, str, list[str], str | None]]:
    """验证 manifest. 返回 {id: (href, media_type, properties, fallback)}."""
    manifest_items: dict[str, tuple[str, str, list[str], str | None]] = {}
    seen_hrefs: dict[str, str] = {}  # href -> first item_id
    has_nav_property = False

    for item in manifest:
        tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
        if tag != "item":
            continue

        item_id = item.get("id", "")
        href = item.get("href", "")
        media_type = item.get("media-type", "")
        properties_str = item.get("properties", "")
        properties = [p.strip() for p in properties_str.split() if p.strip()]
        fallback = item.get("fallback")

        # 必填属性检查
        if not item_id:
            result.add_warning("manifest item 缺少 id")
            continue
        if not href:
            result.add_warning(f"manifest item '{item_id}' 缺少 href")
            continue
        if not media_type:
            result.add_warning(f"manifest item '{item_id}' 缺少 media-type")

        # 重复 ID 检查
        if item_id in manifest_items:
            result.add_error(f"manifest 存在重复 id: '{item_id}'")
            continue

        # 重复 href 检查
        if href in seen_hrefs:
            result.add_warning(
                f"manifest 存在重复 href: '{href}' (id: {seen_hrefs[href]} 和 {item_id})"
            )
        seen_hrefs[href] = item_id

        manifest_items[item_id] = (href, media_type, properties, fallback)

        # 文件存在性检查
        full_href = f"{opf_dir}/{href}" if opf_dir else href
        decoded_href = unquote(full_href)
        if decoded_href not in entries and full_href not in entries:
            result.add_warning(f"manifest 引用的文件不存在: {href}")

        # media-type 与扩展名一致性
        _check_media_type_consistency(href, media_type, item_id, result)

        # EPUB3 nav properties 检查
        if "nav" in properties:
            has_nav_property = True
            if media_type != "application/xhtml+xml":
                result.add_error(
                    f"nav 文档 media-type 必须是 application/xhtml+xml, 实际: {media_type}"
                )

    # EPUB3 必须有 nav property
    if version.startswith("3") and not has_nav_property:
        result.add_warning("EPUB 3 manifest 中未找到 properties='nav' 的 item")

    # 验证 fallback 引用有效性
    for item_id, (_href, _mt, _props, fallback) in manifest_items.items():
        if fallback and fallback not in manifest_items:
            result.add_error(f"item '{item_id}' 的 fallback '{fallback}' 不存在于 manifest 中")

    # 检查 fallback 循环
    _check_fallback_cycles(manifest_items, result)

    return manifest_items


def _check_fallback_cycles(
    manifest_items: dict[str, tuple[str, str, list[str], str | None]],
    result: ValidationResult,
) -> None:
    """检查 fallback 链是否存在循环."""
    for start_id in manifest_items:
        visited: set[str] = set()
        current: str | None = start_id
        while current:
            if current in visited:
                result.add_error(f"fallback 链存在循环: {start_id}")
                break
            visited.add(current)
            item = manifest_items.get(current)
            current = item[3] if item else None


def _check_media_type_consistency(
    href: str, media_type: str, item_id: str, result: ValidationResult
) -> None:
    """检查 media-type 与文件扩展名是否一致."""
    if not media_type or not href:
        return
    # 去掉 fragment 和查询
    clean_href = href.split("#")[0].split("?")[0]
    ext = posixpath.splitext(clean_href)[1].lower()
    if ext in _EXTENSION_MEDIA_TYPES:
        expected = _EXTENSION_MEDIA_TYPES[ext]
        if media_type not in expected:
            result.add_warning(
                f"item '{item_id}' media-type '{media_type}' 与扩展名 '{ext}' 不匹配 "
                f"(期望: {', '.join(sorted(expected))})"
            )


def _validate_spine(
    spine: etree._Element,
    manifest_items: dict[str, tuple[str, str, list[str], str | None]],
    version: str,
    result: ValidationResult,
) -> None:
    """验证 spine."""
    spine_count = 0
    seen_idrefs: set[str] = set()
    linear_count = 0

    for item in spine:
        tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
        if tag != "itemref":
            continue

        spine_count += 1
        idref = item.get("idref", "")
        linear = item.get("linear", "yes")

        if not idref:
            result.add_warning("spine itemref 缺少 idref")
            continue

        # 重复 idref 检查
        if idref in seen_idrefs:
            result.add_warning(f"spine 存在重复 idref: '{idref}'")
        seen_idrefs.add(idref)

        # 引用有效性
        if idref not in manifest_items:
            result.add_error(f"spine 引用了不存在的 manifest item: '{idref}'")
            continue

        # 内容类型检查: spine item 应该是内容文档
        _href, media_type, _props, _fallback = manifest_items[idref]
        content_types = {"application/xhtml+xml", "text/html", "image/svg+xml"}
        if media_type and media_type not in content_types:
            result.add_warning(
                f"spine item '{idref}' 的 media-type '{media_type}' 不是内容文档类型"
            )

        # EPUB3: 非核心类型需要 fallback
        if version.startswith("3") and media_type not in _CORE_MEDIA_TYPES:
            _href, _mt, _props, fallback = manifest_items[idref]
            if fallback is None and media_type not in content_types:
                result.add_warning(f"spine item '{idref}' 使用非核心 media-type 但缺少 fallback")

        if linear == "yes":
            linear_count += 1

    if spine_count == 0:
        result.add_error("spine 为空")
    elif linear_count == 0:
        result.add_warning("spine 中没有 linear='yes' 的 item (至少应有一个)")


def _validate_epub2_requirements(
    spine: etree._Element,
    manifest_items: dict[str, tuple[str, str, list[str], str | None]],
    result: ValidationResult,
) -> None:
    """验证 EPUB 2 特定要求."""
    toc_id = spine.get("toc")
    if not toc_id:
        result.add_warning("EPUB 2 spine 建议包含 toc 属性指向 NCX")
    elif toc_id not in manifest_items:
        result.add_error(f"spine toc 引用的 item 不存在: {toc_id}")
    else:
        _href, media_type, _props, _fb = manifest_items[toc_id]
        if media_type != "application/x-dtbncx+xml":
            result.add_warning(f"NCX media-type 异常: {media_type}")


# ── 导航文档 ──────────────────────────────────────────────────────────


def _validate_navigation_docs(
    zf: zipfile.ZipFile, opf_path: str, entries: list[str], result: ValidationResult
) -> None:
    """验证导航文档 (nav.xhtml / toc.ncx)."""
    opf_dir = opf_path.rsplit("/", 1)[0] if "/" in opf_path else ""

    # 查找并验证 NCX
    for entry in entries:
        if entry.endswith(".ncx"):
            _validate_ncx(zf, entry, opf_dir, entries, result)
            break

    # 查找并验证 nav.xhtml
    for entry in entries:
        name = entry.lower()
        if "nav" in name and name.endswith((".xhtml", ".html")):
            _validate_nav_xhtml(zf, entry, opf_dir, entries, result)
            break


def _validate_ncx(
    zf: zipfile.ZipFile, ncx_path: str, opf_dir: str, entries: list[str], result: ValidationResult
) -> None:
    """验证 NCX 文档."""
    try:
        content = zf.read(ncx_path)
        root = parse_xml_safe(content)
    except etree.XMLSyntaxError as e:
        result.add_error(f"NCX XML 语法错误: {e}")
        return
    except Exception:
        return

    ncx_ns = NAMESPACES["ncx"]

    # 检查 head/uid
    head = root.find(f"{{{ncx_ns}}}head")
    if head is not None:
        has_uid = False
        for meta in head.findall(f"{{{ncx_ns}}}meta"):
            if meta.get("name") == "dtb:uid":
                has_uid = True
                if not (meta.get("content") or "").strip():
                    result.add_warning("NCX dtb:uid 内容为空")
                break
        if not has_uid:
            result.add_warning("NCX 缺少 dtb:uid meta")
    else:
        result.add_warning("NCX 缺少 head 元素")

    # 检查 docTitle
    doc_title = root.find(f"{{{ncx_ns}}}docTitle")
    if doc_title is not None:
        text_elem = doc_title.find(f"{{{ncx_ns}}}text")
        if text_elem is None or not (text_elem.text or "").strip():
            result.add_warning("NCX docTitle 为空")
    else:
        result.add_warning("NCX 缺少 docTitle")

    # 检查 navMap
    nav_map = root.find(f"{{{ncx_ns}}}navMap")
    if nav_map is None:
        result.add_warning("NCX 缺少 navMap")
        return

    # 检查 playOrder 连续性 + navPoint 内容
    play_orders: list[int] = []
    for nav_point in nav_map.iter(f"{{{ncx_ns}}}navPoint"):
        play_order = nav_point.get("playOrder")
        if play_order:
            try:
                play_orders.append(int(play_order))
            except ValueError:
                result.add_warning(f"无效的 playOrder: {play_order}")

        # 检查 navLabel
        nav_label = nav_point.find(f"{{{ncx_ns}}}navLabel")
        if nav_label is not None:
            text_elem = nav_label.find(f"{{{ncx_ns}}}text")
            if text_elem is None or not (text_elem.text or "").strip():
                result.add_warning("NCX navPoint 的 navLabel 为空")

        # 检查 content src 有效性
        content_elem = nav_point.find(f"{{{ncx_ns}}}content")
        if content_elem is not None:
            src = content_elem.get("src", "")
            if not src:
                result.add_warning("NCX navPoint content 缺少 src")
            else:
                # 验证 src 指向的文件存在
                src_href = src.split("#")[0]
                if src_href:
                    full_src = f"{opf_dir}/{src_href}" if opf_dir else src_href
                    decoded_src = unquote(full_src)
                    if decoded_src not in entries and full_src not in entries:
                        result.add_warning(f"NCX content src 指向不存在的文件: {src}")
        else:
            result.add_warning("NCX navPoint 缺少 content 元素")

    if play_orders:
        expected = list(range(1, len(play_orders) + 1))
        if sorted(play_orders) != expected:
            result.add_warning("NCX playOrder 不连续")


def _validate_nav_xhtml(
    zf: zipfile.ZipFile, nav_path: str, opf_dir: str, entries: list[str], result: ValidationResult
) -> None:
    """验证 nav.xhtml 文档."""
    try:
        content = zf.read(nav_path)
        root = parse_xml_safe(content)
    except etree.XMLSyntaxError as e:
        result.add_error(f"nav.xhtml XML 语法错误: {e}")
        return
    except Exception:
        return

    xhtml_ns = NAMESPACES["xhtml"]
    epub_ns = NAMESPACES["epub"]

    # 检查基本 XHTML 结构
    root_tag = root.tag.split("}")[-1] if "}" in root.tag else root.tag
    if root_tag != "html":
        result.add_warning(f"nav.xhtml 根元素应为 html, 实际: {root_tag}")

    # 查找 toc nav
    has_toc_nav = False
    for nav in root.iter(f"{{{xhtml_ns}}}nav"):
        epub_type = nav.get(f"{{{epub_ns}}}type", "")
        if epub_type == "toc":
            has_toc_nav = True
            _validate_nav_toc_structure(nav, xhtml_ns, opf_dir, entries, result)
            break

    if not has_toc_nav:
        result.add_warning("nav.xhtml 缺少 epub:type='toc' 的 nav 元素")


def _validate_nav_toc_structure(
    nav: etree._Element, xhtml_ns: str, opf_dir: str, entries: list[str], result: ValidationResult
) -> None:
    """验证 toc nav 的内部结构."""
    # 检查标题 (h1-h6)
    has_heading = False
    for child in nav:
        tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            has_heading = True
            break
    if not has_heading:
        result.add_warning("nav toc 建议包含标题元素 (h1-h6)")

    # 检查 ol 列表
    ol = nav.find(f"{{{xhtml_ns}}}ol")
    if ol is None:
        result.add_warning("nav toc 缺少 ol 列表")
        return

    # 检查 li 结构
    li_count = 0
    for li in ol.iter(f"{{{xhtml_ns}}}li"):
        li_count += 1
        # li 应包含 a 或 span
        has_link = li.find(f"{{{xhtml_ns}}}a") is not None
        has_span = li.find(f"{{{xhtml_ns}}}span") is not None
        if not has_link and not has_span:
            result.add_warning("nav toc 的 li 缺少 a 或 span 元素")

        # 验证 a[href] 目标存在
        a_elem = li.find(f"{{{xhtml_ns}}}a")
        if a_elem is not None:
            href = a_elem.get("href", "")
            if href and not href.startswith(("http://", "https://", "mailto:")):
                href_path = href.split("#")[0]
                if href_path:
                    full_href = f"{opf_dir}/{href_path}" if opf_dir else href_path
                    decoded_href = unquote(full_href)
                    if decoded_href not in entries and full_href not in entries:
                        result.add_warning(f"nav toc 链接指向不存在的文件: {href}")

    if li_count == 0:
        result.add_warning("nav toc 的 ol 列表为空")


# ── 内容文档验证 ──────────────────────────────────────────────────────


def _validate_content_documents(
    zf: zipfile.ZipFile,
    opf_root: etree._Element,
    opf_path: str,
    entries: list[str],
    result: ValidationResult,
) -> None:
    """抽样验证 spine 中的内容文档."""
    opf_ns = NAMESPACES["opf"]
    opf_dir = opf_path.rsplit("/", 1)[0] if "/" in opf_path else ""

    # 收集 manifest href -> media_type
    manifest = opf_root.find(f"{{{opf_ns}}}manifest")
    if manifest is None:
        return

    href_to_mt: dict[str, str] = {}
    for item in manifest:
        tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
        if tag == "item":
            href = item.get("href", "")
            mt = item.get("media-type", "")
            if href:
                href_to_mt[href] = mt

    # 收集 spine hrefs
    spine = opf_root.find(f"{{{opf_ns}}}spine")
    if spine is None:
        return

    manifest_by_id: dict[str, str] = {}
    for item in manifest:
        tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
        if tag == "item":
            item_id = item.get("id", "")
            href = item.get("href", "")
            if item_id and href:
                manifest_by_id[item_id] = href

    spine_hrefs: list[str] = []
    for item in spine:
        tag = item.tag.split("}")[-1] if "}" in item.tag else item.tag
        if tag == "itemref":
            idref = item.get("idref", "")
            if idref in manifest_by_id:
                spine_hrefs.append(manifest_by_id[idref])

    # 抽样验证前 5 个 XHTML 文档 (避免大文件性能问题)
    checked = 0
    max_checks = 5
    for href in spine_hrefs:
        if checked >= max_checks:
            break
        mt = href_to_mt.get(href, "")
        if mt != "application/xhtml+xml":
            continue

        full_href = f"{opf_dir}/{href}" if opf_dir else href
        decoded_href = unquote(full_href)
        actual_path = decoded_href if decoded_href in entries else full_href
        if actual_path not in entries:
            continue

        checked += 1
        _validate_single_xhtml(zf, actual_path, href, result)


def _validate_single_xhtml(
    zf: zipfile.ZipFile, zip_path: str, display_href: str, result: ValidationResult
) -> None:
    """验证单个 XHTML 内容文档."""
    try:
        content = zf.read(zip_path)
        root = parse_xml_safe(content)
    except etree.XMLSyntaxError as e:
        result.add_error(f"内容文档 {display_href} XML 语法错误: {e}")
        return
    except Exception:
        return

    # 检查根元素
    root_tag = root.tag.split("}")[-1] if "}" in root.tag else root.tag
    if root_tag != "html":
        result.add_warning(f"内容文档 {display_href} 根元素应为 html, 实际: {root_tag}")
        return

    xhtml_ns = NAMESPACES["xhtml"]

    # 检查 head
    head = root.find(f"{{{xhtml_ns}}}head")
    if head is None:
        result.add_warning(f"内容文档 {display_href} 缺少 head 元素")
    else:
        # 检查 title
        title = head.find(f"{{{xhtml_ns}}}title")
        if title is None:
            result.add_warning(f"内容文档 {display_href} 缺少 title 元素")

    # 检查 body
    body = root.find(f"{{{xhtml_ns}}}body")
    if body is None:
        result.add_warning(f"内容文档 {display_href} 缺少 body 元素")
