"""全局异常定义."""


class EpubTocError(Exception):
    """所有 epub-toc-fixer 异常的基类."""

    def __init__(self, message: str, code: str = "error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class InvalidEpubError(EpubTocError):
    """EPUB 结构无效."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="invalid_epub")


class SecurityError(EpubTocError):
    """安全检查拒绝."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="security_rejected")


class TocGenerationError(EpubTocError):
    """目录无法安全生成."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="toc_generation_failed")


class WriteError(EpubTocError):
    """写入失败."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="write_failed")


class ValidationError(EpubTocError):
    """验证失败."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="validation_failed")


class AIError(EpubTocError):
    """AI 调用失败."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="ai_failed")
