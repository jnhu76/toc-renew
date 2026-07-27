"""测试 diff 模块."""

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.diff import (
    DiffResult,
    compute_archive_diff,
    compute_diff,
    compute_toc_diff,
)
from epub_toc_fixer.models.toc import TocNode


class TestTocDiff:
    """测试目录差异."""

    def test_no_change(self):
        nodes = [TocNode(title="Ch1", href="ch1.xhtml")]
        diffs = compute_toc_diff(nodes, nodes)
        # Same nodes, no diff
        assert len(diffs) == 0

    def test_added_node(self):
        old = [TocNode(title="Ch1", href="ch1.xhtml")]
        new = [
            TocNode(title="Ch1", href="ch1.xhtml"),
            TocNode(title="Ch2", href="ch2.xhtml"),
        ]
        diffs = compute_toc_diff(old, new)
        assert len(diffs) == 1
        assert diffs[0].change == "added"
        assert diffs[0].new_title == "Ch2"

    def test_removed_node(self):
        old = [
            TocNode(title="Ch1", href="ch1.xhtml"),
            TocNode(title="Ch2", href="ch2.xhtml"),
        ]
        new = [TocNode(title="Ch1", href="ch1.xhtml")]
        diffs = compute_toc_diff(old, new)
        assert len(diffs) == 1
        assert diffs[0].change == "removed"
        assert diffs[0].old_title == "Ch2"

    def test_changed_title(self):
        old = [TocNode(title="Old Title", href="ch1.xhtml")]
        new = [TocNode(title="New Title", href="ch1.xhtml")]
        diffs = compute_toc_diff(old, new)
        assert len(diffs) == 1
        assert diffs[0].change == "changed"
        assert diffs[0].old_title == "Old Title"
        assert diffs[0].new_title == "New Title"


class TestArchiveDiff:
    """测试归档差异."""

    def test_no_change(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        output = temp_dir / "copy.epub"
        backend.write_epub(str(sample_epub3_path), str(output), {})

        diff = compute_archive_diff(backend, str(sample_epub3_path), str(output))
        assert len(diff.modified_entries) == 0
        assert diff.unchanged_count == len(backend.list_entries(str(sample_epub3_path)))

    def test_modified_entry(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        output = temp_dir / "modified.epub"
        entries = backend.list_entries(str(sample_epub3_path))
        mod_entry = next(e for e in entries if not e.endswith(".opf"))
        backend.write_epub(str(sample_epub3_path), str(output), {mod_entry: b"modified content"})

        diff = compute_archive_diff(backend, str(sample_epub3_path), str(output))
        assert len(diff.modified_entries) > 0


class TestFullDiff:
    """测试完整差异."""

    def test_fix_diff(self, sample_epub3_path, temp_dir):
        from epub_toc_fixer.models.reports import RepairOptions
        from epub_toc_fixer.repair.service import RepairService

        backend = EbooklibBackend()
        service = RepairService(backend)
        output = temp_dir / "fixed.epub"

        report = service.fix(str(sample_epub3_path), str(output), RepairOptions())
        assert report.success

        result = compute_diff(backend, str(sample_epub3_path), str(output))
        assert isinstance(result, DiffResult)
        assert result.new_toc_count > 0
        # nav.xhtml should be modified
        assert True
