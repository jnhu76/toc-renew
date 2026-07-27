"""EPUBCheck 验证器适配器.

支持三种验证方式:
1. Python epubcheck 包 (pip install epubcheck) - 仍需要 Java
2. 系统安装的 epubcheck 命令
3. Java + EPUBCheck jar

纯 Python 验证由内部验证器完成, EPUBCheck 仅作为可选的额外检查.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from ...ports.validator import EpubCheckValidator


class EpubCheckAdapter(EpubCheckValidator):
    """EPUBCheck 验证器适配器."""

    def __init__(self, epubcheck_path: str | None = None, jar_path: str | None = None) -> None:
        self._epubcheck_path = epubcheck_path or os.environ.get("EPUB_TOC_EPUBCHECK_PATH", "")
        self._jar_path = jar_path or os.environ.get("EPUB_TOC_EPUBCHECK_JAR", "")

    def validate(self, archive_path: str) -> tuple[bool, str, str]:
        """运行 EPUBCheck.

        Args:
            archive_path: EPUB 文件路径.

        Returns:
            (是否通过, 标准输出, 标准错误).
        """
        # Try Python epubcheck package first
        try:
            from epubcheck import EpubCheck  # type: ignore[import-not-found]

            result = EpubCheck(archive_path)
            messages = []
            for msg in result.messages:
                level = msg.level
                loc = msg.location
                text = msg.message
                messages.append(f"{level}: {loc} - {text}")
            output = "\n".join(messages)
            return result.valid, output, ""
        except ImportError:
            pass
        except Exception as e:
            return False, "", f"Python epubcheck 错误: {e}"

        # Fall back to command-line EPUBCheck
        cmd = self._build_command(archive_path)
        if cmd is None:
            return False, "", "EPUBCheck 不可用 (未安装 epubcheck Python 包或 Java)"

        try:
            result = subprocess.run(  # noqa: S603
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            stdout = self._sanitize_output(result.stdout)
            stderr = self._sanitize_output(result.stderr)
            passed = result.returncode == 0
            return passed, stdout, stderr
        except subprocess.TimeoutExpired:
            return False, "", "EPUBCheck 超时"
        except Exception as e:
            return False, "", f"EPUBCheck 执行错误: {e}"

    @property
    def is_available(self) -> bool:
        """EPUBCheck 是否可用."""
        try:
            import epubcheck  # noqa: F401

            return True
        except ImportError:
            pass
        return self._find_epubcheck_command() is not None

    def _find_epubcheck_command(self) -> list[str] | None:
        """查找 EPUBCheck 命令."""
        # 1. 用户配置路径
        if self._epubcheck_path:
            if Path(self._epubcheck_path).exists():
                return [self._epubcheck_path]
            if self._epubcheck_path.endswith(".jar"):
                java = shutil.which("java")
                if java:
                    return [java, "-jar", self._epubcheck_path]

        # 2. PATH 中的 epubcheck
        epubcheck_cmd = shutil.which("epubcheck")
        if epubcheck_cmd:
            return [epubcheck_cmd]

        # 3. 配置的 JAR 路径
        if self._jar_path and Path(self._jar_path).exists():
            java = shutil.which("java")
            if java:
                return [java, "-jar", self._jar_path]

        return None

    def _build_command(self, archive_path: str) -> list[str] | None:
        """构建 EPUBCheck 命令."""
        cmd = self._find_epubcheck_command()
        if cmd is None:
            return None
        return [*cmd, "--quiet", archive_path]

    def _sanitize_output(self, text: str) -> str:
        """清理输出, 移除本地路径."""
        home = str(Path.home())
        return text.replace(home, "~")
