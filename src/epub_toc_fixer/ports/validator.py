"""验证器端口接口."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models.reports import ValidationResult
    from ..models.toc import TocProposal


class TocValidator(ABC):
    """目录验证器接口."""

    @abstractmethod
    def validate_toc(
        self,
        toc: TocProposal,
        manifest_hrefs: set[str],
        spine_hrefs: list[str],
        available_target_ids: set[str],
    ) -> ValidationResult:
        """验证目录树.

        Args:
            toc: 待验证的目录.
            manifest_hrefs: manifest 中所有 href 集合.
            spine_hrefs: spine 中的 href 顺序.
            available_target_ids: 可用 target_id 集合.

        Returns:
            验证结果.
        """
        ...

    @abstractmethod
    def validate_archive(self, archive_path: str) -> ValidationResult:
        """验证 ZIP 归档结构.

        Args:
            archive_path: EPUB 文件路径.

        Returns:
            验证结果.
        """
        ...


class EpubCheckValidator(ABC):
    """EPUBCheck 验证器接口."""

    @abstractmethod
    def validate(self, archive_path: str) -> tuple[bool, str, str]:
        """运行 EPUBCheck.

        Args:
            archive_path: EPUB 文件路径.

        Returns:
            (是否通过, 标准输出, 标准错误).
        """
        ...

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """EPUBCheck 是否可用."""
        ...
