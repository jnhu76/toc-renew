"""EPUB 结构相关模型."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class EpubVersion(StrEnum):
    """EPUB 版本."""

    EPUB2 = "2.0"
    EPUB3 = "3.0"
    UNKNOWN = "unknown"


class ManifestItem(BaseModel):
    """OPF manifest 中的条目."""

    id: str
    href: str
    media_type: str
    properties: list[str] = Field(default_factory=list)
    fallback: str | None = None


class SpineItem(BaseModel):
    """OPF spine 中的条目."""

    idref: str
    id: str | None = None
    linear: str = "yes"
    properties: list[str] = Field(default_factory=list)


class PackageDocument(BaseModel):
    """OPF package 文档."""

    path: str
    version: EpubVersion = EpubVersion.UNKNOWN
    unique_identifier: str | None = None
    language: str = "und"
    title: str = ""
    creator: str = ""
    manifest_items: list[ManifestItem] = Field(default_factory=list)
    spine_items: list[SpineItem] = Field(default_factory=list)
    guide_references: list[dict[str, str]] = Field(default_factory=list)

    @property
    def manifest_by_id(self) -> dict[str, ManifestItem]:
        """通过 id 索引 manifest."""
        if not hasattr(self, "_manifest_by_id_cache"):
            self._manifest_by_id_cache = {item.id: item for item in self.manifest_items}
        return self._manifest_by_id_cache

    @property
    def manifest_by_href(self) -> dict[str, ManifestItem]:
        """通过 href 索引 manifest."""
        if not hasattr(self, "_manifest_by_href_cache"):
            self._manifest_by_href_cache = {item.href: item for item in self.manifest_items}
        return self._manifest_by_href_cache


class NavigationDocument(BaseModel):
    """EPUB 3 navigation document 信息."""

    href: str
    item_id: str | None = None
    has_toc: bool = False
    has_landmarks: bool = False
    has_page_list: bool = False
    raw_bytes: bytes = b""


class NcxDocument(BaseModel):
    """EPUB 2 toc.ncx 信息."""

    href: str
    item_id: str | None = None
    nav_points: list[NcxNavPoint] = Field(default_factory=list)
    raw_bytes: bytes = b""


class NcxNavPoint(BaseModel):
    """NCX navPoint."""

    id: str
    play_order: int
    label: str
    content_src: str
    children: list[NcxNavPoint] = Field(default_factory=list)


class PreflightCheck(BaseModel):
    """ZIP 预检结果."""

    is_safe: bool = True
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    entry_count: int = 0
    total_uncompressed_size: int = 0
    has_mimetype: bool = False
    has_container_xml: bool = False
    is_zip: bool = False

    def add_error(self, message: str) -> None:
        self.errors.append(message)
        self.is_safe = False

    def add_warning(self, message: str) -> None:
        self.warnings.append(message)


class ValidationResult(BaseModel):
    """验证结果."""

    is_valid: bool = True
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @property
    def has_issues(self) -> bool:
        return bool(self.errors or self.warnings)

    def add_error(self, message: str) -> None:
        self.errors.append(message)
        self.is_valid = False

    def add_warning(self, message: str) -> None:
        self.warnings.append(message)


class EpubStructure(BaseModel):
    """完整的 EPUB 结构表示."""

    version: EpubVersion = EpubVersion.UNKNOWN
    package: PackageDocument | None = None
    navigation: NavigationDocument | None = None
    ncx: NcxDocument | None = None
    archive_entries: list[str] = Field(default_factory=list)
    container_xml: str = ""
    is_encrypted: bool = False
    has_obfuscation: bool = False
    preflight: PreflightCheck | None = None

    @property
    def is_epub2(self) -> bool:
        return self.version == EpubVersion.EPUB2

    @property
    def is_epub3(self) -> bool:
        return self.version == EpubVersion.EPUB3

    @property
    def has_toc_ncx(self) -> bool:
        return self.ncx is not None

    @property
    def has_nav(self) -> bool:
        return self.navigation is not None and self.navigation.has_toc

    @property
    def spine_hrefs(self) -> list[str]:
        """获取 spine 中引用的所有 href."""
        if self.package is None:
            return []
        manifest = self.package.manifest_by_id
        result: list[str] = []
        for spine_item in self.package.spine_items:
            item = manifest.get(spine_item.idref)
            if item is not None:
                result.append(item.href)
        return result

    @property
    def opf_dir(self) -> str:
        """OPF 文件所在目录 (相对于 ZIP 根目录).

        例如: OPF 路径为 'OEBPS/content.opf' 时返回 'OEBPS'。
        OPF 在根目录时返回空字符串。
        """
        if self.package is None:
            return ""
        path = self.package.path
        return path.rsplit("/", 1)[0] if "/" in path else ""

    def resolve_href(self, href: str) -> str:
        """将相对于 OPF 的 href 解析为 ZIP 路径.

        Args:
            href: 相对于 OPF 文件的路径。不应以 '/' 开头
                (EPUB 内部引用均为相对路径)。

        Returns:
            相对于 ZIP 根目录的完整路径。
        """
        opf_dir = self.opf_dir
        if opf_dir:
            return f"{opf_dir}/{href}"
        return href
