"""标题文本规范化."""

from __future__ import annotations

import re
import unicodedata


def normalize_title(text: str) -> str:
    """规范化标题文本.

    - Unicode 空白归一
    - 连续空白合并
    - 去除首尾空白
    - 保留实际展示标题
    - 不随意删除标点
    - 不随意改写中文数字

    Args:
        text: 原始标题文本.

    Returns:
        规范化后的文本.
    """
    if not text:
        return ""

    # Unicode 归一 (NFC)
    text = unicodedata.normalize("NFC", text)

    # 全角空格转普通空格
    text = text.replace("\u3000", " ")

    # 各种空白字符转普通空格
    text = re.sub(r"\s+", " ", text)

    # 去除首尾空白
    return text.strip()


def normalize_for_comparison(text: str) -> str:
    """规范化用于比较的标题文本.

    比 normalize_title 更激进, 用于模糊匹配。

    Args:
        text: 原始标题文本.

    Returns:
        用于比较的规范化文本.
    """
    text = normalize_title(text)
    # 转小写
    text = text.lower()
    # 移除所有空白
    return re.sub(r"\s+", "", text)


def is_number_only(text: str) -> bool:
    """检查文本是否仅为数字."""
    normalized = normalize_title(text)
    if not normalized:
        return False
    # 移除标点
    cleaned = re.sub(r"[^\w]", "", normalized)
    return cleaned.isdigit()
