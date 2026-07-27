"""工作目录和运行相关模型."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class RunStatus(StrEnum):
    """运行状态."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class RunInfo(BaseModel):
    """运行信息."""

    run_id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    status: RunStatus = RunStatus.PENDING
    input_path: str = ""
    output_path: str | None = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkspacePaths(BaseModel):
    """工作目录路径."""

    root: Path

    @property
    def input_dir(self) -> Path:
        return self.root / "input"

    @property
    def extracted_dir(self) -> Path:
        return self.root / "extracted"

    @property
    def plans_dir(self) -> Path:
        return self.root / "plans"

    @property
    def ai_dir(self) -> Path:
        return self.root / "ai"

    @property
    def final_dir(self) -> Path:
        return self.root / "final"

    @property
    def validation_dir(self) -> Path:
        return self.root / "validation"

    @property
    def output_dir(self) -> Path:
        return self.root / "output"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    def create_directories(self) -> None:
        """创建所有工作目录."""
        for attr in [
            "input_dir",
            "extracted_dir",
            "plans_dir",
            "ai_dir",
            "final_dir",
            "validation_dir",
            "output_dir",
            "logs_dir",
        ]:
            getattr(self, attr).mkdir(parents=True, exist_ok=True)
