"""章节模式识别."""

from __future__ import annotations

import re

# ── 中文章节模式 ─────────────────────────────────────────────────────

CHINESE_VOLUME_PATTERN = re.compile(r"^第([零一二三四五六七八九十百千万两]+)卷")
CHINESE_PART_PATTERN = re.compile(r"^第([零一二三四五六七八九十百千万两]+)部")
CHINESE_CHAPTER_PATTERN = re.compile(r"^第([零一二三四五六七八九十百千万两\d]+)章")
CHINESE_SECTION_PATTERN = re.compile(r"^第([零一二三四五六七八九十百千万两\d]+)节")
CHINESE_EPISODE_PATTERN = re.compile(r"^第([零一二三四五六七八九十百千万两\d]+)回")

# 英文章节模式
ENGLISH_VOLUME_PATTERN = re.compile(r"^Volume\s+(\d+|[IVXLC]+)", re.IGNORECASE)
ENGLISH_BOOK_PATTERN = re.compile(r"^Book\s+(\d+|[IVXLC]+)", re.IGNORECASE)
ENGLISH_PART_PATTERN = re.compile(r"^Part\s+(\d+|[IVXLC]+)", re.IGNORECASE)
ENGLISH_CHAPTER_PATTERN = re.compile(r"^Chapter\s+(\d+|[IVXLC]+)", re.IGNORECASE)
ENGLISH_SECTION_PATTERN = re.compile(r"^Section\s+(\d+)", re.IGNORECASE)

# 前言/后记等模式
PREFACE_PATTERNS = [
    re.compile(r"^(序|序言|前言|引言|楔子|出版说明|译者序)"),
    re.compile(r"^(Preface|Foreword|Introduction|Prologue)", re.IGNORECASE),
]

AFTERWORD_PATTERNS = [
    re.compile(r"^(后记|尾声|附录)"),
    re.compile(r"^(Afterword|Epilogue|Appendix|Postscript)", re.IGNORECASE),
]

# 数字提取
CHINESE_DIGIT_MAP = {
    "零": 0,
    "〇": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
    "百": 100,
    "千": 1000,
    "万": 10000,
    "亿": 100000000,
}


def detect_chapter_level(text: str) -> tuple[int, str] | None:
    """检测文本的章节层级.

    Args:
        text: 标题文本.

    Returns:
        (层级, 类型) 或 None.
        层级: 0=卷, 1=部/篇, 2=章, 3=节/回, -1=前言/后记.
    """
    text = text.strip()

    if CHINESE_VOLUME_PATTERN.match(text) or ENGLISH_VOLUME_PATTERN.match(text):
        return (0, "volume")
    if (
        CHINESE_PART_PATTERN.match(text)
        or ENGLISH_BOOK_PATTERN.match(text)
        or ENGLISH_PART_PATTERN.match(text)
    ):
        return (1, "part")
    if CHINESE_CHAPTER_PATTERN.match(text) or ENGLISH_CHAPTER_PATTERN.match(text):
        return (2, "chapter")
    if (
        CHINESE_SECTION_PATTERN.match(text)
        or CHINESE_EPISODE_PATTERN.match(text)
        or ENGLISH_SECTION_PATTERN.match(text)
    ):
        return (3, "section")

    # 前言/后记
    for pattern in PREFACE_PATTERNS:
        if pattern.match(text):
            return (-1, "frontmatter")
    for pattern in AFTERWORD_PATTERNS:
        if pattern.match(text):
            return (-1, "backmatter")

    return None


def extract_chapter_number(text: str) -> int | None:
    """提取章节编号数字.

    Args:
        text: 标题文本.

    Returns:
        章节编号, 如果未找到则返回 None.
    """
    text = text.strip()

    # 中文数字
    chinese_match = re.search(r"第([零一二三四五六七八九十百千万两]+)", text)
    if chinese_match:
        return _chinese_to_int(chinese_match.group(1))

    # 阿拉伯数字
    arabic_match = re.search(r"第(\d+)", text)
    if arabic_match:
        return int(arabic_match.group(1))

    # 英文数字
    english_match = re.search(r"(?:Chapter|Section|Part|Volume|Book)\s+(\d+)", text, re.IGNORECASE)
    if english_match:
        return int(english_match.group(1))

    return None


def _chinese_to_int(text: str) -> int:
    """中文数字转整数 (增强版).

    支持:
    - 零到九、〇
    - 十、百、千、万、亿
    - 组合: 十二、一百二十三、三千五百、一万二千三百四十五、两百万
    - 两 = 2, 廿 = 20, 卅 = 30
    """
    if not text:
        return 0

    if text.isdigit():
        return int(text)

    total = 0
    section = 0
    current = 0

    for char in text:
        if char in CHINESE_DIGIT_MAP:
            value = CHINESE_DIGIT_MAP[char]
            if value >= 10000:
                # 万/亿: 段标记
                section = (section + current) * value
                total += section
                section = 0
                current = 0
            elif value >= 10:
                # 十百千
                if current == 0:
                    current = 1
                section += current * value
                current = 0
            elif value == 0:
                pass
            else:
                current = value
        elif char == "廿":
            current = 20
        elif char == "卅":
            current = 30

    return total + section + current


def is_numbered_title(text: str) -> bool:
    """检查是否是编号标题."""
    text = text.strip()
    return bool(re.search(r"第[零一二三四五六七八九十百千万两\d]+", text)) or bool(
        re.search(r"(?:Chapter|Section|Part|Volume|Book)\s+\d+", text, re.IGNORECASE)
    )


def is_chapter_title(text: str) -> bool:
    """检查是否是章节标题."""
    text = text.strip()
    return bool(
        CHINESE_CHAPTER_PATTERN.match(text)
        or ENGLISH_CHAPTER_PATTERN.match(text)
        or CHINESE_SECTION_PATTERN.match(text)
        or CHINESE_EPISODE_PATTERN.match(text)
    )
