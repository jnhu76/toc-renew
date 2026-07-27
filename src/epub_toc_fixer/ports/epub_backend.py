"""EPUB backend 端口接口."""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..models.epub import EpubStructure


class EpubBackend(ABC):
    """EPUB 读写 backend 接口."""

    @abstractmethod
    def read_structure(self, archive_path: str) -> EpubStructure:
        """读取 EPUB 完整结构.

        Args:
            archive_path: EPUB 文件路径.

        Returns:
            EPUB 结构表示.

        Raises:
            InvalidEpubError: EPUB 结构无效.
            SecurityError: 安全检查拒绝.
        """
        ...

    @abstractmethod
    def read_entry_bytes(self, archive_path: str, entry_name: str) -> bytes:
        """读取 archive 中某个条目的原始字节.

        Args:
            archive_path: EPUB 文件路径.
            entry_name: 条目名称.

        Returns:
            条目原始字节.

        Raises:
            KeyError: 条目不存在.
        """
        ...

    @abstractmethod
    def list_entries(self, archive_path: str) -> list[str]:
        """列出 archive 中所有条目名称.

        Args:
            archive_path: EPUB 文件路径.

        Returns:
            条目名称列表.
        """
        ...

    @abstractmethod
    def write_epub(
        self,
        source_path: str,
        output_path: str,
        modified_entries: dict[str, bytes],
        new_entries: dict[str, bytes] | None = None,
    ) -> str:
        """写回修复后的 EPUB.

        只修改指定的条目，其他条目原样保留。

        Args:
            source_path: 原始 EPUB 路径.
            output_path: 输出 EPUB 路径.
            modified_entries: 需要修改的条目 {名称: 新字节}.
            new_entries: 需要新增的条目 {名称: 字节}.

        Returns:
            输出文件路径.

        Raises:
            WriteError: 写入失败.
        """
        ...

    @abstractmethod
    def compute_entry_hash(self, archive_path: str, entry_name: str) -> str:
        """计算条目 SHA-256 哈希.

        Args:
            archive_path: EPUB 文件路径.
            entry_name: 条目名称.

        Returns:
            十六进制哈希字符串.
        """
        ...

    @abstractmethod
    def preflight_check(self, archive_path: str) -> PreflightCheck:
        """执行 ZIP 安全预检.

        Args:
            archive_path: EPUB 文件路径.

        Returns:
            预检结果.

        Raises:
            SecurityError: 安全检查拒绝.
        """
        ...


# 延迟导入避免循环
from ..models.reports import PreflightCheck  # noqa: E402
