"""测试 service EPUBCheck 集成."""

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.models.reports import AiMode, AnchorPolicy, RepairOptions
from epub_toc_fixer.repair.service import RepairService


class TestServiceEpubcheck:
    """测试 EPUBCheck 集成."""

    def test_fix_with_epubcheck_unavailable(self, sample_epub3_path, temp_dir):
        """EPUBCheck 不可用时 fix 成功."""
        backend = EbooklibBackend()
        service = RepairService(backend)
        output = temp_dir / "no_epubcheck.epub"
        options = RepairOptions(run_epubcheck=True)
        report = service.fix(str(sample_epub3_path), str(output), options)
        assert report.success is True

    def test_fix_epubcheck_flag_off(self, sample_epub3_path, temp_dir):
        """关闭 EPUBCheck 时跳过."""
        backend = EbooklibBackend()
        service = RepairService(backend)
        output = temp_dir / "flag_off.epub"
        options = RepairOptions(run_epubcheck=False)
        report = service.fix(str(sample_epub3_path), str(output), options)
        assert report.success is True


class TestServiceEdgeCases:
    """测试边界情况."""

    def test_plan_with_no_candidates(self, tmp_path):
        """测试无候选的情况 - 创建最小 EPUB."""
        import zipfile

        epub = tmp_path / "empty.epub"
        with zipfile.ZipFile(epub, "w") as zf:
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
        <dc:identifier id="uid">empty-001</dc:identifier>
        <dc:title>Empty Book</dc:title>
        <dc:language>en</dc:language>
    </metadata>
    <manifest>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine>
        <itemref idref="ch1"/>
    </spine>
</package>""",
            )
            zf.writestr(
                "OEBPS/ch1.xhtml",
                """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body><p>No headings here.</p></body>
</html>""",
            )

        backend = EbooklibBackend()
        service = RepairService(backend)
        report = service.plan(str(epub), RepairOptions())
        # Should succeed but with low confidence due to no candidates
        assert report.exit_code == 0 or report.exit_code == 5  # 0=success, 5=toc_generation_failed

    def test_fix_add_anchor_policy(self, sample_epub3_path, temp_dir):
        """测试 add-missing anchor 策略."""
        backend = EbooklibBackend()
        service = RepairService(backend)
        output = temp_dir / "anchored.epub"
        options = RepairOptions(
            ai_mode=AiMode.OFF,
            anchor_policy=AnchorPolicy.ADD_MISSING,
        )
        report = service.fix(str(sample_epub3_path), str(output), options)
        assert report.success is True
