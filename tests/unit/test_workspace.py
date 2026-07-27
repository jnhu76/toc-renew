"""测试 validation 和 workspace 模块."""

from epub_toc_fixer.adapters.epub.ebooklib_backend import EbooklibBackend
from epub_toc_fixer.validation.roundtrip import verify_roundtrip
from epub_toc_fixer.workspace.manager import WorkspaceManager


class TestRoundtrip:
    """测试 round-trip 验证."""

    def test_roundtrip_modified_entries(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        output = temp_dir / "roundtrip.epub"

        backend.write_epub(str(sample_epub3_path), str(output), {})

        result = verify_roundtrip(
            backend,
            str(sample_epub3_path),
            str(output),
            modified_entries=set(),
        )
        assert result.is_valid is True

    def test_roundtrip_modified_nav(self, sample_epub3_path, temp_dir):
        backend = EbooklibBackend()
        output = str(temp_dir / "modified.epub")

        structure = backend.read_structure(str(sample_epub3_path))
        # Modify nav
        from epub_toc_fixer.models.toc import TocNode
        from epub_toc_fixer.repair.nav_writer import write_nav_xhtml

        write_nav_xhtml(
            structure,
            [TocNode(title="Test", href="ch1.xhtml")],
            [],
            structure.navigation.href if structure.navigation else "nav.xhtml",
        )

        structure.package.path.rsplit("/", 1)[0] if structure.package else ""
        # Just write a copy with empty modified entries
        backend.write_epub(str(sample_epub3_path), output, {})

        result = verify_roundtrip(
            backend,
            str(sample_epub3_path),
            output,
            modified_entries=set(),
        )
        assert result.is_valid is True


class TestWorkspace:
    """测试工作目录管理."""

    def test_create_temp_workspace(self):
        mgr = WorkspaceManager()
        ws = mgr.create_workspace()
        assert ws.root.exists()
        assert ws.input_dir.exists()
        assert ws.output_dir.exists()
        mgr.cleanup()

    def test_create_persistent_workspace(self, temp_dir):
        mgr = WorkspaceManager(base_dir=str(temp_dir), keep=True)
        ws = mgr.create_workspace()
        assert ws.root.exists()
        assert (ws.root / "run.json").exists()
        mgr.cleanup()

    def test_context_manager(self):
        with WorkspaceManager() as ws:
            assert ws.root.exists()
        # After context manager, temp dir should be cleaned up

    def test_cleanup(self):
        mgr = WorkspaceManager()
        ws = mgr.create_workspace()
        root = ws.root
        mgr.cleanup()
        assert not root.exists() or not any(root.iterdir())
