"""共享枚举类型."""

from __future__ import annotations

from enum import StrEnum


class Severity(StrEnum):
    """歧义严重级别."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
