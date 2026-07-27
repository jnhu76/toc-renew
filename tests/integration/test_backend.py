"""集成测试: EPUB backend."""

import pytest

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend


class TestEbooklibBackend:
    """测试 EbooklibBackend."""

    def test_read_epub3_structure(self, sample_epub3_path):
        backend = EbooklibBackend()
        structure = backend.read_structure(str(sample_epub3_path))

        assert structure.version.value == "3.0"
        assert structure.package is not None
        assert structure.package.title == "测试书籍"
        assert structure.has_nav is True
        assert structure.has_toc_ncx is False
        assert len(structure.package.spine_items) == 2

    def test_read_epub2_structure(self, sample_epub2_path):
        backend = EbooklibBackend()
        structure = backend.read_structure(str(sample_epub2_path))

        assert structure.version.value == "2.0"
        assert structure.package is not None
        assert structure.has_toc_ncx is True
        assert structure.has_nav is False

    def test_preflight_check(self, sample_epub3_path):
        backend = EbooklibBackend()
        preflight = backend.preflight_check(str(sample_epub3_path))

        assert preflight.is_safe is True
        assert preflight.is_zip is True
        assert preflight.has_mimetype is True
        assert preflight.has_container_xml is True
        assert preflight.entry_count > 0

    def test_list_entries(self, sample_epub3_path):
        backend = EbooklibBackend()
        entries = backend.list_entries(str(sample_epub3_path))

        assert "mimetype" in entries
        assert "META-INF/container.xml" in entries

    def test_read_entry_bytes(self, sample_epub3_path):
        backend = EbooklibBackend()
        data = backend.read_entry_bytes(str(sample_epub3_path), "mimetype")
        assert data == b"application/epub+zip"

    def test_compute_entry_hash(self, sample_epub3_path):
        backend = EbooklibBackend()
        hash1 = backend.compute_entry_hash(str(sample_epub3_path), "mimetype")
        hash2 = backend.compute_entry_hash(str(sample_epub3_path), "mimetype")
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex

    def test_write_epub(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        output_path = temp_dir / "output.epub"

        # 修改 mimptype (测试写回)
        modified = {"mimetype": b"application/epub+zip"}
        result = backend.write_epub(str(sample_epub3_path), str(output_path), modified)

        assert output_path.exists()
        assert result == str(output_path)

        # 验证可以重新打开
        structure = backend.read_structure(result)
        assert structure.package is not None

    def test_write_epub_preserves_entries(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        output_path = temp_dir / "output.epub"

        backend.write_epub(str(sample_epub3_path), str(output_path), {})

        # 检查所有原始条目都存在
        orig_entries = set(backend.list_entries(str(sample_epub3_path)))
        new_entries = set(backend.list_entries(str(output_path)))
        assert orig_entries == new_entries

    def test_write_epub_no_overwrite_input(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()

        with pytest.raises(Exception):
            backend.write_epub(str(sample_epub3_path), str(sample_epub3_path), {})
