"""工作目录管理."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from uuid import uuid4

import platformdirs

from ..models.jobs import RunInfo, WorkspacePaths

logger = logging.getLogger(__name__)

# 平台数据目录
APP_NAME = "epub-toc-fixer"
APP_AUTHOR = "epub-toc-fixer"


class WorkspaceManager:
    """工作目录管理器."""

    def __init__(self, base_dir: str | None = None, keep: bool = False) -> None:
        self._base_dir = base_dir
        self._keep = keep
        self._temp_dir: tempfile.TemporaryDirectory[str] | None = None
        self._workspace: WorkspacePaths | None = None

    def create_workspace(self) -> WorkspacePaths:
        """创建工作目录."""
        if self._base_dir:
            root = Path(self._base_dir) / str(uuid4())
        elif self._keep:
            root = Path(platformdirs.user_data_dir(APP_NAME, APP_AUTHOR)) / "runs" / str(uuid4())
        else:
            self._temp_dir = tempfile.TemporaryDirectory(prefix="epub-toc-", suffix="-run")
            root = Path(self._temp_dir.name)

        paths = WorkspacePaths(root=root)
        paths.create_directories()
        self._workspace = paths

        # 写入 run.json
        run_info = RunInfo(input_path="", output_path=None)
        (paths.root / "run.json").write_text(
            run_info.model_dump_json(indent=2),
            encoding="utf-8",
        )

        logger.info("创建工作目录: %s", root)
        return paths

    def cleanup(self) -> None:
        """清理工作目录."""
        if self._temp_dir is not None:
            self._temp_dir.cleanup()
            self._temp_dir = None
            self._workspace = None
        elif not self._keep and self._workspace is not None:
            import shutil

            shutil.rmtree(self._workspace.root, ignore_errors=True)
            self._workspace = None

    @property
    def current(self) -> WorkspacePaths | None:
        return self._workspace

    def __enter__(self) -> WorkspacePaths:
        return self.create_workspace()

    def __exit__(self, *args: object) -> None:
        self.cleanup()
