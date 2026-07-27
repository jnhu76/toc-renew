"""安全测试: ZIP 安全检查."""

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend


class TestZipSecurity:
    """测试 ZIP 安全预检."""

    def test_normal_epub_passes(self, sample_epub3_path):
        backend = EbooklibBackend()
        preflight = backend.preflight_check(str(sample_epub3_path))
        assert preflight.is_safe is True

    def test_non_zip_fails(self, temp_dir):
        """非 ZIP 文件应该被拒绝."""
        fake_epub = temp_dir / "fake.epub"
        fake_epub.write_text("this is not a zip file")
        backend = EbooklibBackend()
        preflight = backend.preflight_check(str(fake_epub))
        assert preflight.is_safe is False
        assert "ZIP" in " ".join(preflight.errors)

    def test_path_traversal_detected(self, temp_dir):
        """检测路径穿越攻击."""
        import zipfile

        epub_path = temp_dir / "evil.epub"
        with zipfile.ZipFile(epub_path, "w") as zf:
            zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
            zf.writestr(
                "../etc/passwd",
                "root:x:0:0:root:/root:/bin/bash",
            )

        backend = EbooklibBackend()
        preflight = backend.preflight_check(str(epub_path))
        assert preflight.is_safe is False

    def test_absolute_path_detected(self, temp_dir):
        """检测绝对路径攻击."""
        import zipfile

        epub_path = temp_dir / "evil.epub"
        with zipfile.ZipFile(epub_path, "w") as zf:
            zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
            zf.writestr("/etc/passwd", "evil")

        backend = EbooklibBackend()
        preflight = backend.preflight_check(str(epub_path))
        assert preflight.is_safe is False

    def test_duplicate_entries_detected(self, temp_dir):
        """检测重复条目."""
        import warnings
        import zipfile

        epub_path = temp_dir / "evil.epub"
        with zipfile.ZipFile(epub_path, "w") as zf:
            zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
            zf.writestr("test.txt", "hello")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                zf.writestr("test.txt", "world")

        backend = EbooklibBackend()
        preflight = backend.preflight_check(str(epub_path))
        assert preflight.is_safe is False
