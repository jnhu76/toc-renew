"""Href 解析工具."""

from __future__ import annotations

import posixpath


def resolve(base: str, relative: str) -> str:
    """解析相对 href 为绝对路径.

    处理 fragment 分割、相对路径解析、../ 和 ./ 规范化。
    越界的 .. 会被 clamp 到根目录（不允许逃逸出 EPUB 容器）。
    """
    path_part, fragment = _split_fragment(relative)

    if relative.startswith(("http://", "https://", "/")):
        return relative

    if not path_part:
        return f"{base}#{fragment}" if fragment else base

    base_dir = posixpath.dirname(base)
    joined = posixpath.join(base_dir, path_part)
    resolved = _normalize(joined)

    if fragment:
        return f"{resolved}#{fragment}"
    return resolved


def _split_fragment(href: str) -> tuple[str, str]:
    """Split href into (path, fragment)."""
    if "#" in href:
        path_part, fragment = href.split("#", 1)
        return path_part, fragment
    return href, ""


def _normalize(path: str) -> str:
    """规范化路径 (处理 ../ 和 ./)，越界 .. 被 clamp."""
    parts: list[str] = []
    for part in path.split("/"):
        if part == "..":
            if parts:
                parts.pop()
        elif part != "." and part:
            parts.append(part)
    return "/".join(parts)


def normalize(path: str) -> str:
    """规范化路径 (处理 ../ 和 ./)，越界 .. 被 clamp."""
    return _normalize(path)
