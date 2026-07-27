"""增强版 EPUB 结构验证器测试.

测试 validate_epub_full 新增的验证规则:
- metadata 必填字段 (dc:title, dc:language, dc:identifier, unique-identifier)
- manifest 完整性 (重复 ID/href, nav properties, fallback)
- spine 验证 (内容类型, 重复 idref)
- 内容文档验证 (XHTML 结构)
- nav/NCX 增强验证
- media-type 与扩展名一致性
"""

from __future__ import annotations

import zipfile
from pathlib import Path

from epub_toc_fixer.validation.epub_structure import validate_epub_full


def _make_epub(temp_dir: Path, opf_content: str, extra_files: dict[str, str] | None = None) -> str:
    """创建测试 EPUB 文件."""
    epub_path = temp_dir / "test.epub"
    with zipfile.ZipFile(epub_path, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr(
            "META-INF/container.xml",
            '<?xml version="1.0"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',
        )
        zf.writestr("OEBPS/content.opf", opf_content)
        if extra_files:
            for name, content in extra_files.items():
                zf.writestr(name, content)
    return str(epub_path)


def _opf3(metadata: str, manifest: str, spine: str) -> str:
    """生成 EPUB3 OPF 模板."""
    return f"""<?xml version="1.0"?>
<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">{metadata}</metadata>
    <manifest>{manifest}</manifest>
    <spine>{spine}</spine>
</package>"""


def _valid_xhtml(title: str = "Test") -> str:
    return f"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<head><title>{title}</title></head>
<body><h1>{title}</h1><p>Content</p></body>
</html>"""


def _valid_nav() -> str:
    return """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Nav</title></head>
<body>
<nav epub:type="toc"><h1>目录</h1>
<ol><li><a href="ch1.xhtml">第一章</a></li></ol>
</nav>
</body>
</html>"""


VALID_METADATA = '<dc:identifier id="uid">test-001</dc:identifier><dc:title>Test</dc:title><dc:language>zh</dc:language><dc:creator>Author</dc:creator>'
VALID_MANIFEST = '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/><item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>'
VALID_SPINE = '<itemref idref="ch1"/>'
VALID_FILES = {"OEBPS/nav.xhtml": _valid_nav(), "OEBPS/ch1.xhtml": _valid_xhtml()}


class TestMetadataValidation:
    """metadata 必填字段验证."""

    def test_valid_metadata_no_errors(self, temp_dir: Path) -> None:
        """完整 metadata 不产生 metadata 相关错误."""
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        metadata_errors = [e for e in result.errors if "dc:" in e or "metadata" in e]
        assert metadata_errors == []

    def test_missing_identifier(self, temp_dir: Path) -> None:
        """缺少 dc:identifier 应报错."""
        meta = "<dc:title>Test</dc:title><dc:language>zh</dc:language>"
        path = _make_epub(temp_dir, _opf3(meta, VALID_MANIFEST, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        assert any("dc:identifier" in e for e in result.errors)

    def test_missing_title(self, temp_dir: Path) -> None:
        """缺少 dc:title 应报错."""
        meta = '<dc:identifier id="uid">x</dc:identifier><dc:language>zh</dc:language>'
        path = _make_epub(temp_dir, _opf3(meta, VALID_MANIFEST, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        assert any("dc:title" in e for e in result.errors)

    def test_missing_language(self, temp_dir: Path) -> None:
        """缺少 dc:language 应报错."""
        meta = '<dc:identifier id="uid">x</dc:identifier><dc:title>T</dc:title>'
        path = _make_epub(temp_dir, _opf3(meta, VALID_MANIFEST, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        assert any("dc:language" in e for e in result.errors)

    def test_unique_identifier_bad_reference(self, temp_dir: Path) -> None:
        """unique-identifier 引用不存在的 id 应报错."""
        meta = '<dc:identifier id="wrong-id">x</dc:identifier><dc:title>T</dc:title><dc:language>zh</dc:language>'
        # package unique-identifier="uid" 但 dc:identifier id="wrong-id"
        path = _make_epub(temp_dir, _opf3(meta, VALID_MANIFEST, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        assert any("unique-identifier" in e for e in result.errors)

    def test_missing_creator_warning(self, temp_dir: Path) -> None:
        """缺少 dc:creator 应警告."""
        meta = '<dc:identifier id="uid">x</dc:identifier><dc:title>T</dc:title><dc:language>zh</dc:language>'
        path = _make_epub(temp_dir, _opf3(meta, VALID_MANIFEST, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        assert any("dc:creator" in w for w in result.warnings)


class TestManifestValidation:
    """manifest 完整性验证."""

    def test_duplicate_manifest_id(self, temp_dir: Path) -> None:
        """重复 manifest id 应报错."""
        manifest = (
            '<item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="ch1" href="ch2.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
        )
        files = {**VALID_FILES, "OEBPS/ch2.xhtml": _valid_xhtml("Ch2")}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, manifest, VALID_SPINE), files)
        result = validate_epub_full(path)
        assert any("重复 id" in e for e in result.errors)

    def test_duplicate_href_warning(self, temp_dir: Path) -> None:
        """重复 href 应警告."""
        manifest = (
            '<item id="a" href="ch1.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="b" href="ch1.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
        )
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, manifest, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        assert any("重复 href" in w for w in result.warnings)

    def test_epub3_missing_nav_property(self, temp_dir: Path) -> None:
        """EPUB3 缺少 properties='nav' 应警告."""
        manifest = '<item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>'
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, manifest, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        assert any("nav" in w for w in result.warnings)

    def test_fallback_invalid_reference(self, temp_dir: Path) -> None:
        """fallback 引用不存在的 item 应报错."""
        manifest = (
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
            '<item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml" fallback="nonexist"/>'
        )
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, manifest, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        assert any("fallback" in e and "nonexist" in e for e in result.errors)

    def test_fallback_cycle(self, temp_dir: Path) -> None:
        """fallback 循环引用应报错."""
        manifest = (
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
            '<item id="a" href="ch1.xhtml" media-type="application/xhtml+xml" fallback="b"/>'
            '<item id="b" href="ch2.xhtml" media-type="application/xhtml+xml" fallback="a"/>'
        )
        files = {**VALID_FILES, "OEBPS/ch2.xhtml": _valid_xhtml("Ch2")}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, manifest, VALID_SPINE), files)
        result = validate_epub_full(path)
        assert any("循环" in e for e in result.errors)

    def test_media_type_extension_mismatch(self, temp_dir: Path) -> None:
        """media-type 与扩展名不匹配应警告."""
        manifest = (
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
            '<item id="img" href="image.png" media-type="image/jpeg"/>'
            '<item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>'
        )
        files = {**VALID_FILES, "OEBPS/image.png": "fake-png-data"}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, manifest, VALID_SPINE), files)
        result = validate_epub_full(path)
        assert any("不匹配" in w for w in result.warnings)


class TestSpineValidation:
    """spine 验证."""

    def test_duplicate_idref(self, temp_dir: Path) -> None:
        """重复 spine idref 应警告."""
        spine = '<itemref idref="ch1"/><itemref idref="ch1"/>'
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, spine), VALID_FILES)
        result = validate_epub_full(path)
        assert any("重复 idref" in w for w in result.warnings)

    def test_spine_non_content_type(self, temp_dir: Path) -> None:
        """spine 引用非内容文档类型应警告."""
        manifest = (
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
            '<item id="img" href="image.png" media-type="image/png"/>'
        )
        spine = '<itemref idref="img"/>'
        files = {**VALID_FILES, "OEBPS/image.png": "fake"}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, manifest, spine), files)
        result = validate_epub_full(path)
        assert any("不是内容文档类型" in w for w in result.warnings)

    def test_spine_invalid_idref(self, temp_dir: Path) -> None:
        """spine 引用不存在的 manifest item 应报错."""
        spine = '<itemref idref="nonexist"/>'
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, spine), VALID_FILES)
        result = validate_epub_full(path)
        assert any("nonexist" in e for e in result.errors)

    def test_empty_spine(self, temp_dir: Path) -> None:
        """空 spine 应报错."""
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, ""), VALID_FILES)
        result = validate_epub_full(path)
        assert any("spine 为空" in e for e in result.errors)


class TestContentDocumentValidation:
    """内容文档验证."""

    def test_xhtml_missing_title(self, temp_dir: Path) -> None:
        """XHTML 缺少 title 应警告."""
        bad_xhtml = """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<head></head>
<body><p>No title</p></body>
</html>"""
        files = {"OEBPS/nav.xhtml": _valid_nav(), "OEBPS/ch1.xhtml": bad_xhtml}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE), files)
        result = validate_epub_full(path)
        assert any("title" in w for w in result.warnings)

    def test_xhtml_missing_body(self, temp_dir: Path) -> None:
        """XHTML 缺少 body 应警告."""
        bad_xhtml = """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<head><title>Test</title></head>
</html>"""
        files = {"OEBPS/nav.xhtml": _valid_nav(), "OEBPS/ch1.xhtml": bad_xhtml}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE), files)
        result = validate_epub_full(path)
        assert any("body" in w for w in result.warnings)

    def test_xhtml_malformed(self, temp_dir: Path) -> None:
        """XHTML 格式错误应报错."""
        bad_xhtml = "<html><body><p>unclosed"
        files = {"OEBPS/nav.xhtml": _valid_nav(), "OEBPS/ch1.xhtml": bad_xhtml}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE), files)
        result = validate_epub_full(path)
        assert any("XML 语法错误" in e for e in result.errors)

    def test_valid_xhtml_no_content_errors(self, temp_dir: Path) -> None:
        """有效 XHTML 不产生内容文档错误."""
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        content_errors = [e for e in result.errors if "内容文档" in e]
        assert content_errors == []


class TestNavValidation:
    """nav.xhtml 增强验证."""

    def test_nav_missing_heading(self, temp_dir: Path) -> None:
        """nav toc 缺少标题应警告."""
        nav = """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Nav</title></head>
<body>
<nav epub:type="toc">
<ol><li><a href="ch1.xhtml">Ch1</a></li></ol>
</nav>
</body>
</html>"""
        files = {"OEBPS/nav.xhtml": nav, "OEBPS/ch1.xhtml": _valid_xhtml()}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE), files)
        result = validate_epub_full(path)
        assert any("标题" in w for w in result.warnings)

    def test_nav_broken_link(self, temp_dir: Path) -> None:
        """nav toc 链接指向不存在的文件应警告."""
        nav = """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Nav</title></head>
<body>
<nav epub:type="toc"><h1>TOC</h1>
<ol><li><a href="missing.xhtml">Missing</a></li></ol>
</nav>
</body>
</html>"""
        files = {"OEBPS/nav.xhtml": nav, "OEBPS/ch1.xhtml": _valid_xhtml()}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE), files)
        result = validate_epub_full(path)
        assert any("不存在" in w and "missing" in w for w in result.warnings)

    def test_nav_empty_ol(self, temp_dir: Path) -> None:
        """nav toc 空列表应警告."""
        nav = """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Nav</title></head>
<body>
<nav epub:type="toc"><h1>TOC</h1><ol></ol></nav>
</body>
</html>"""
        files = {"OEBPS/nav.xhtml": nav, "OEBPS/ch1.xhtml": _valid_xhtml()}
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE), files)
        result = validate_epub_full(path)
        assert any("为空" in w for w in result.warnings)


class TestNcxValidation:
    """NCX 增强验证."""

    def _make_epub2(self, temp_dir: Path, ncx: str) -> str:
        opf = """<?xml version="1.0"?>
<package version="2.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="uid">test-ncx</dc:identifier>
        <dc:title>NCX Test</dc:title>
        <dc:language>en</dc:language>
        <dc:creator>Author</dc:creator>
    </metadata>
    <manifest>
        <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine toc="ncx"><itemref idref="ch1"/></spine>
</package>"""
        files = {"OEBPS/toc.ncx": ncx, "OEBPS/ch1.xhtml": _valid_xhtml()}
        return _make_epub(temp_dir, opf, files)

    def test_ncx_missing_uid(self, temp_dir: Path) -> None:
        """NCX 缺少 dtb:uid 应警告."""
        ncx = """<?xml version="1.0"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
    <head></head>
    <docTitle><text>Test</text></docTitle>
    <navMap>
        <navPoint id="np1" playOrder="1">
            <navLabel><text>Ch1</text></navLabel>
            <content src="ch1.xhtml"/>
        </navPoint>
    </navMap>
</ncx>"""
        path = self._make_epub2(temp_dir, ncx)
        result = validate_epub_full(path)
        assert any("dtb:uid" in w for w in result.warnings)

    def test_ncx_empty_navlabel(self, temp_dir: Path) -> None:
        """NCX navLabel 为空应警告."""
        ncx = """<?xml version="1.0"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
    <head><meta name="dtb:uid" content="test-ncx"/></head>
    <docTitle><text>Test</text></docTitle>
    <navMap>
        <navPoint id="np1" playOrder="1">
            <navLabel><text></text></navLabel>
            <content src="ch1.xhtml"/>
        </navPoint>
    </navMap>
</ncx>"""
        path = self._make_epub2(temp_dir, ncx)
        result = validate_epub_full(path)
        assert any("navLabel" in w for w in result.warnings)

    def test_ncx_broken_content_src(self, temp_dir: Path) -> None:
        """NCX content src 指向不存在的文件应警告."""
        ncx = """<?xml version="1.0"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
    <head><meta name="dtb:uid" content="test-ncx"/></head>
    <docTitle><text>Test</text></docTitle>
    <navMap>
        <navPoint id="np1" playOrder="1">
            <navLabel><text>Ch1</text></navLabel>
            <content src="missing.xhtml"/>
        </navPoint>
    </navMap>
</ncx>"""
        path = self._make_epub2(temp_dir, ncx)
        result = validate_epub_full(path)
        assert any("不存在" in w and "missing" in w for w in result.warnings)

    def test_valid_ncx_no_ncx_warnings(self, temp_dir: Path) -> None:
        """有效 NCX 不产生 NCX 相关警告."""
        ncx = """<?xml version="1.0"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
    <head><meta name="dtb:uid" content="test-ncx"/></head>
    <docTitle><text>Test</text></docTitle>
    <navMap>
        <navPoint id="np1" playOrder="1">
            <navLabel><text>Chapter 1</text></navLabel>
            <content src="ch1.xhtml"/>
        </navPoint>
    </navMap>
</ncx>"""
        path = self._make_epub2(temp_dir, ncx)
        result = validate_epub_full(path)
        ncx_warnings = [w for w in result.warnings if "NCX" in w or "navPoint" in w]
        assert ncx_warnings == []


class TestMimetypeEnhanced:
    """mimetype 增强验证."""

    def test_mimetype_with_bom(self, temp_dir: Path) -> None:
        """mimetype 包含 BOM/空白应警告."""
        epub_path = temp_dir / "bom.epub"
        with zipfile.ZipFile(epub_path, "w") as zf:
            zf.writestr("mimetype", "  application/epub+zip  ", compress_type=zipfile.ZIP_STORED)
            zf.writestr(
                "META-INF/container.xml",
                '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',
            )
            zf.writestr("OEBPS/content.opf", _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE))
            zf.writestr("OEBPS/nav.xhtml", _valid_nav())
            zf.writestr("OEBPS/ch1.xhtml", _valid_xhtml())
        result = validate_epub_full(str(epub_path))
        assert any("空白" in w or "BOM" in w for w in result.warnings)


class TestFullValidEpub:
    """完整有效 EPUB 不应产生错误."""

    def test_valid_epub3_no_errors(self, temp_dir: Path) -> None:
        """完全有效的 EPUB3 零错误."""
        path = _make_epub(temp_dir, _opf3(VALID_METADATA, VALID_MANIFEST, VALID_SPINE), VALID_FILES)
        result = validate_epub_full(path)
        assert result.errors == []
        assert result.is_valid

    def test_valid_epub3_fixture(self, sample_epub3_path: Path) -> None:
        """conftest 中的 EPUB3 fixture 零错误."""
        result = validate_epub_full(str(sample_epub3_path))
        assert result.errors == []

    def test_valid_epub2_fixture(self, sample_epub2_path: Path) -> None:
        """conftest 中的 EPUB2 fixture 零错误."""
        result = validate_epub_full(str(sample_epub2_path))
        assert result.errors == []
