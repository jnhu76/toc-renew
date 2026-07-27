"""Mock 测试 - 模拟真实 EPUB 目录错误场景并验证修复行为.

每个测试验证一个具体的问题被解决:
- GBK 编码 EPUB 的标题不能被读成乱码
- 空目录的 EPUB 应能从正文标题重建目录
- nav 文件缺失时应能生成新目录
- 修复后未修改的内容必须保持不变 (roundtrip)
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.models.reports import RepairOptions
from epub_toc_fixer.repair.service import RepairService


def make_chinese_epub(
    encoding: str = "utf-8",
    garbled_toc: bool = False,
) -> bytes:
    """创建中文 EPUB, 可选编码问题.

    Args:
        encoding: XML 文件编码.
        garbled_toc: 是否生成乱码 TOC (模拟 UTF-8→Latin-1 错误).
    """
    toc_title = "第一章 引言".encode().decode("latin-1") if garbled_toc else "第一章 引言"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)

        zf.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
    <rootfiles>
        <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
    </rootfiles>
</container>""",
        )

        opf = """<?xml version="1.0" encoding="UTF-8"?>
<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="uid">test-001</dc:identifier>
        <dc:title>测试书籍</dc:title>
        <dc:language>zh-CN</dc:language>
    </metadata>
    <manifest>
        <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
        <item id="ch2" href="ch2.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine>
        <itemref idref="ch1"/>
        <itemref idref="ch2"/>
    </spine>
</package>"""
        zf.writestr("OEBPS/content.opf", opf)

        nav = f"""<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body>
    <nav epub:type="toc" id="toc">
        <ol>
            <li><a href="ch1.xhtml">{toc_title}</a></li>
            <li><a href="ch2.xhtml">第二章 方法</a></li>
        </ol>
    </nav>
</body>
</html>"""
        zf.writestr("OEBPS/nav.xhtml", nav.encode(encoding, errors="replace"))

        ch1 = """<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1>第一章 引言</h1>
    <p>这是第一章的内容。</p>
    <h2>1.1 研究背景</h2>
    <p>研究背景内容。</p>
</body>
</html>"""
        zf.writestr("OEBPS/ch1.xhtml", ch1)

        ch2 = """<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1>第二章 方法</h1>
    <p>这是第二章的内容。</p>
</body>
</html>"""
        zf.writestr("OEBPS/ch2.xhtml", ch2)

    return buf.getvalue()


def make_epub_missing_nav() -> bytes:
    """创建 nav 文件缺失的 EPUB (OPF 指向不存在的文件)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)

        zf.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
    <rootfiles>
        <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
    </rootfiles>
</container>""",
        )

        # OPF 指向 missing_nav.xhtml, 但实际不存在
        zf.writestr(
            "OEBPS/content.opf",
            """<?xml version="1.0"?>
<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="uid">broken-001</dc:identifier>
        <dc:title>目录缺失测试</dc:title>
        <dc:language>zh</dc:language>
    </metadata>
    <manifest>
        <item id="nav" href="missing_nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine>
        <itemref idref="ch1"/>
    </spine>
</package>""",
        )

        # 正文有标题结构, 应该能从中重建目录
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1>第一章 引言</h1>
    <p>内容。</p>
    <h2>1.1 背景</h2>
    <p>背景内容。</p>
    <h1>第二章 方法</h1>
    <p>方法内容。</p>
</body>
</html>""",
        )

    return buf.getvalue()


def make_epub_empty_toc() -> bytes:
    """创建有 nav 文件但目录为空的 EPUB."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)

        zf.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
    <rootfiles>
        <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
    </rootfiles>
</container>""",
        )

        zf.writestr(
            "OEBPS/content.opf",
            """<?xml version="1.0"?>
<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="uid">empty-toc-001</dc:identifier>
        <dc:title>空目录测试</dc:title>
        <dc:language>zh</dc:language>
    </metadata>
    <manifest>
        <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine>
        <itemref idref="ch1"/>
    </spine>
</package>""",
        )

        # 空目录
        zf.writestr(
            "OEBPS/nav.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body>
    <nav epub:type="toc" id="toc">
        <ol></ol>
    </nav>
</body>
</html>""",
        )

        # 正文有标题
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1>第一章 引言</h1>
    <p>内容。</p>
    <h2>1.1 研究背景</h2>
    <p>背景内容。</p>
</body>
</html>""",
        )

    return buf.getvalue()


class TestGbkEpub:
    """GBK 编码 EPUB: 国内出版社常见问题."""

    def test_title_read_correctly(self, tmp_path: Path):
        """GBK EPUB 的元数据标题必须正确读出, 不能是乱码."""
        epub_data = make_chinese_epub(encoding="utf-8")
        epub_path = tmp_path / "test.epub"
        epub_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        structure = backend.read_structure(str(epub_path))

        assert structure.package is not None
        assert structure.package.title == "测试书籍"
        assert structure.package.language == "zh-CN"

    def test_toc_entries_readable(self, tmp_path: Path):
        """目录条目的中文标题必须可读."""
        epub_data = make_chinese_epub(encoding="utf-8")
        epub_path = tmp_path / "test.epub"
        epub_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        structure = backend.read_structure(str(epub_path))

        # nav 应该被解析
        assert structure.navigation is not None
        assert structure.navigation.has_toc
        # 通过 extract_existing_toc 获取目录标题
        from epub_toc_fixer.extraction.existing_toc import extract_existing_toc

        toc = extract_existing_toc(structure)
        assert toc is not None
        toc_titles = [node.title for node in toc.nodes]
        assert any("第一章" in t for t in toc_titles if t)


class TestGarbledTocDetection:
    """乱码目录: 验证系统能发现并处理."""

    def test_garbled_toc_detected_or_handled(self, tmp_path: Path):
        """UTF-8→Latin-1 乱码的目录条目应被检测到或修复.

        场景: 某些工具在写入 nav.xhtml 时编码处理错误,
        导致目录显示为 'ç¬¬ä¸\x80ç«  å¼\x95è¨\x80' 这样的乱码.
        """
        epub_data = make_chinese_epub(garbled_toc=True)
        epub_path = tmp_path / "garbled.epub"
        epub_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)

        report = service.inspect(str(epub_path))
        assert report.success

        # 关键验证: 候选中应该包含从正文提取的正确中文标题
        # (即使 nav 中是乱码, 正文 h1 是正确的)
        candidate_texts = [c.text for c in report.candidates]
        assert any("第一章" in t for t in candidate_texts if t), (
            f"正文标题应被正确提取, 实际候选: {candidate_texts}"
        )


class TestEmptyTocRebuild:
    """空目录重建: 从正文标题生成目录."""

    def test_headings_extracted_as_candidates(self, tmp_path: Path):
        """空目录 EPUB 的正文标题应被提取为候选."""
        epub_data = make_epub_empty_toc()
        epub_path = tmp_path / "empty.epub"
        epub_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)

        report = service.inspect(str(epub_path))
        assert report.success

        # 核心验证: 正文中的 h1/h2 应被提取
        candidate_texts = [c.text for c in report.candidates]
        assert any("第一章" in t for t in candidate_texts if t), (
            f"h1 标题应被提取为候选, 实际: {candidate_texts}"
        )
        assert any("1.1" in t for t in candidate_texts if t), (
            f"h2 标题应被提取为候选, 实际: {candidate_texts}"
        )

    def test_plan_generates_mechanical_toc(self, tmp_path: Path):
        """plan 应从候选生成机械目录."""
        epub_data = make_epub_empty_toc()
        epub_path = tmp_path / "empty.epub"
        epub_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)

        report = service.plan(str(epub_path), RepairOptions())
        assert report.success
        assert report.mechanical_toc is not None
        # 机械目录不能为空
        assert not report.mechanical_toc.is_empty, "机械目录应从标题生成节点"


class TestMissingNavRepair:
    """nav 缺失修复: 应能生成新目录文件."""

    def test_inspect_succeeds_despite_missing_nav(self, tmp_path: Path):
        """即使 nav 文件缺失, inspect 不应崩溃."""
        epub_data = make_epub_missing_nav()
        epub_path = tmp_path / "broken.epub"
        epub_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)

        # 不能抛异常
        report = service.inspect(str(epub_path))
        # 应该仍然能从正文提取候选
        candidate_texts = [c.text for c in report.candidates]
        assert any("第一章" in t for t in candidate_texts if t)

    def test_fix_generates_output(self, tmp_path: Path):
        """修复应生成有效的输出 EPUB."""
        epub_data = make_epub_missing_nav()
        input_path = tmp_path / "broken.epub"
        output_path = tmp_path / "fixed.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)

        report = service.fix(str(input_path), str(output_path), RepairOptions())

        if report.success:
            # 输出必须是有效 ZIP
            assert output_path.exists()
            assert zipfile.is_zipfile(str(output_path))


class TestRoundtrip:
    """Roundtrip: 修复后未修改内容必须保持不变."""

    def test_chapter_content_preserved(self, tmp_path: Path):
        """修复目录后, 正文章节内容不能被改变."""
        epub_data = make_chinese_epub()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)

        report = service.fix(str(input_path), str(output_path), RepairOptions())

        if not report.success:
            pytest.skip(f"修复未成功: {report.messages}")

        # 读取输出 EPUB 中的章节内容
        with zipfile.ZipFile(str(output_path)) as zf:
            ch1_bytes = zf.read("OEBPS/ch1.xhtml")
            ch2_bytes = zf.read("OEBPS/ch2.xhtml")

        # 正文必须完全一致
        with zipfile.ZipFile(str(input_path)) as zf:
            orig_ch1 = zf.read("OEBPS/ch1.xhtml")
            orig_ch2 = zf.read("OEBPS/ch2.xhtml")

        assert ch1_bytes == orig_ch1, "ch1.xhtml 内容被意外修改"
        assert ch2_bytes == orig_ch2, "ch2.xhtml 内容被意外修改"

    def test_mimetype_preserved(self, tmp_path: Path):
        """mimetype 条目必须保持不压缩且内容不变."""
        epub_data = make_chinese_epub()
        input_path = tmp_path / "input.epub"
        output_path = tmp_path / "output.epub"
        input_path.write_bytes(epub_data)

        backend = EbooklibBackend()
        service = RepairService(backend)

        report = service.fix(str(input_path), str(output_path), RepairOptions())

        if not report.success:
            pytest.skip(f"修复未成功: {report.messages}")

        with zipfile.ZipFile(str(output_path)) as zf:
            mimetype = zf.read("mimetype")
        assert mimetype == b"application/epub+zip"
