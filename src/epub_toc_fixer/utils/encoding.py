"""编码处理工具 - 处理中文乱码问题.

常见问题:
1. PDF 文本提取时的字体编码问题 (CID fonts, 自定义编码)
2. PDF 书签标题的编码 (UTF-16BE, PDFDocEncoding)
3. EPUB XML 文件的编码声明问题
4. ZIP 条目名称的编码 (CP437 vs UTF-8)
"""

from __future__ import annotations

import codecs
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)


# 常见中文编码
CHINESE_ENCODINGS = [
    "utf-8",
    "gbk",
    "gb2312",
    "gb18030",
    "big5",
    "utf-16",
    "utf-16-le",
    "utf-16-be",
]

# 乱码特征模式
GARBLED_PATTERNS = [
    # 常见乱码字符 (GBK 解码错误)
    (r"[锟斤拷烫烫烫屯屯屯]", "gbk-garbled"),
    # 替换字符
    (r"\ufffd", "replacement-char"),
    # 连续的非常用 Unicode 区域
    (r"[\x00-\x08\x0b\x0c\x0e-\x1f]{3,}", "control-chars"),
    # UTF-8 被错误解码为 Latin-1 的特征 (Ã, Â, ç, ¬, ¨ 等)
    (r"[ÃÂ][\x80-\xbf]|[çèéêë][\x80-\xbf]{2}", "utf8-as-latin1"),
    # 连续的 Latin-1 补充字符 (通常是 UTF-8 误解码)
    (r"[\xc0-\xff][\x80-\xbf]{2,}", "utf8-misdecoded"),
]


def detect_encoding(data: bytes) -> str:
    """检测字节数据的编码.

    Args:
        data: 原始字节数据.

    Returns:
        检测到的编码名称.
    """
    # 检查 BOM
    if data.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    if data.startswith(codecs.BOM_UTF16_LE):
        return "utf-16-le"
    if data.startswith(codecs.BOM_UTF16_BE):
        return "utf-16-be"
    if data.startswith(codecs.BOM_UTF32_LE):
        return "utf-32-le"
    if data.startswith(codecs.BOM_UTF32_BE):
        return "utf-32-be"

    # 检查 XML 声明中的编码
    if data.startswith(b"<?xml"):
        match = re.search(rb'encoding=["\']([^"\']+)["\']', data[:200])
        if match:
            return match.group(1).decode("ascii", errors="ignore")

    # 尝试 UTF-8
    try:
        data.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        pass

    # 尝试 GBK/GB18030 (中文常见)
    try:
        data.decode("gb18030")
        return "gb18030"
    except UnicodeDecodeError:
        pass

    # 尝试 Big5 (繁体中文)
    try:
        data.decode("big5")
        return "big5"
    except UnicodeDecodeError:
        pass

    # 默认返回 UTF-8 with replacement
    return "utf-8"


def decode_bytes(data: bytes, preferred_encoding: str | None = None) -> str:
    """智能解码字节数据为字符串.

    Args:
        data: 原始字节数据.
        preferred_encoding: 首选编码，如果指定则优先尝试.

    Returns:
        解码后的字符串.
    """
    if not data:
        return ""

    # 如果指定了首选编码，先尝试
    if preferred_encoding:
        try:
            decoded = data.decode(preferred_encoding)
            # 验证解码结果不是乱码 (防止 GBK 数据被 Big5 "成功"解码为乱码)
            if not is_garbled_text(decoded):
                return decoded
        except (UnicodeDecodeError, LookupError):
            pass

    # 检测编码
    detected = detect_encoding(data)

    # 按优先级尝试解码
    encodings_to_try = [detected]
    for enc in CHINESE_ENCODINGS:
        if enc not in encodings_to_try:
            encodings_to_try.append(enc)

    for encoding in encodings_to_try:
        try:
            return data.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue

    # 最后使用 UTF-8 with replacement
    return data.decode("utf-8", errors="replace")


def is_garbled_text(text: str) -> bool:
    """检测文本是否是乱码.

    Args:
        text: 待检测文本.

    Returns:
        True 如果可能是乱码.
    """
    if not text:
        return False

    # 检查替换字符
    if "\ufffd" in text:
        return True

    # 检查常见乱码模式
    for pattern, _ in GARBLED_PATTERNS:
        if re.search(pattern, text):
            return True

    # 检查 Latin-1 补充字符的高比例 (UTF-8 误解码特征)
    latin1_supplement = sum(1 for c in text if 0x80 <= ord(c) <= 0xFF)
    if len(text) > 3 and latin1_supplement / len(text) > 0.3:
        return True

    # 检查不可打印字符比例
    non_printable = sum(1 for c in text if ord(c) < 32 and c not in "\n\r\t")
    if len(text) > 0 and non_printable / len(text) > 0.1:
        return True

    # 检查 CP437 盒线/块元素字符高比例 (中文文件名被 CP437 误解码的特征)
    # 盒线字符 U+2500-U+257F, 块元素 U+2580-U+259F
    box_drawing = sum(1 for c in text if 0x2500 <= ord(c) <= 0x259F)
    return bool(len(text) > 2 and box_drawing / len(text) > 0.4)


def fix_garbled_text(text: str, original_bytes: bytes | None = None) -> str:
    """尝试修复乱码文本.

    Args:
        text: 可能是乱码的文本.
        original_bytes: 原始字节数据（如果有）.

    Returns:
        修复后的文本，或原文本如果无法修复.
    """
    if not is_garbled_text(text):
        return text

    # 如果有原始字节，尝试重新解码
    if original_bytes:
        for encoding in CHINESE_ENCODINGS:
            try:
                decoded = original_bytes.decode(encoding)
                if not is_garbled_text(decoded):
                    logger.debug("使用 %s 重新解码成功", encoding)
                    return decoded
            except (UnicodeDecodeError, LookupError):
                continue

    # 尝试常见的错误解码修复
    # UTF-8 被错误解码为 Latin-1
    try:
        fixed = text.encode("latin-1").decode("utf-8")
        if not is_garbled_text(fixed):
            return fixed
    except (UnicodeDecodeError, UnicodeEncodeError):
        pass

    # UTF-8 被错误解码为 CP1252
    try:
        fixed = text.encode("cp1252").decode("utf-8")
        if not is_garbled_text(fixed):
            return fixed
    except (UnicodeDecodeError, UnicodeEncodeError):
        pass

    # GBK 被错误解码为 Latin-1
    try:
        fixed = text.encode("latin-1").decode("gbk")
        if not is_garbled_text(fixed):
            return fixed
    except (UnicodeDecodeError, UnicodeEncodeError):
        pass

    return text


def decode_pdf_string(value: Any) -> str:
    """解码 PDF 字符串 (处理 PDFDocEncoding 和 UTF-16BE).

    PDF 规范中字符串可以用 PDFDocEncoding 或 UTF-16BE 编码。
    pypdf 通常会自动处理，但有时会失败。

    Args:
        value: PDF 字符串值.

    Returns:
        解码后的字符串.
    """
    if value is None:
        return ""

    if isinstance(value, str):
        # 已经是字符串，检查是否乱码
        if is_garbled_text(value):
            # 尝试修复
            try:
                raw = value.encode("latin-1")
                return decode_bytes(raw)
            except (UnicodeDecodeError, UnicodeEncodeError):
                pass
        return value

    if isinstance(value, bytes):
        return decode_bytes(value)

    return str(value)


def normalize_zip_filename(filename: str) -> str:
    """规范化 ZIP 条目文件名.

    处理 ZIP 文件中可能的中文文件名编码问题。
    ZIP 规范默认使用 CP437，但很多工具使用 UTF-8 或 GBK。

    Args:
        filename: 原始文件名.

    Returns:
        规范化后的文件名.
    """
    # 检查是否已经是有效的 UTF-8
    try:
        filename.encode("utf-8")
        # 检查是否有乱码特征
        if not is_garbled_text(filename):
            return filename
    except UnicodeEncodeError:
        pass

    # 尝试从 CP437 解码为 UTF-8
    try:
        raw = filename.encode("cp437")
        decoded = raw.decode("utf-8")
        if not is_garbled_text(decoded):
            return decoded
    except (UnicodeDecodeError, UnicodeEncodeError):
        pass

    # 尝试从 CP437 解码为 GBK
    try:
        raw = filename.encode("cp437")
        decoded = raw.decode("gbk")
        if not is_garbled_text(decoded):
            return decoded
    except (UnicodeDecodeError, UnicodeEncodeError):
        pass

    return filename


def ensure_utf8_xml(xml_bytes: bytes) -> bytes:
    """确保 XML 内容是有效的 UTF-8.

    如果 XML 声明了其他编码，会转换为 UTF-8。

    Args:
        xml_bytes: 原始 XML 字节.

    Returns:
        UTF-8 编码的 XML 字节.
    """
    # 检测当前编码
    encoding = detect_encoding(xml_bytes)

    if encoding.lower().replace("-", "") == "utf8":
        # 已经是 UTF-8，验证有效性
        try:
            xml_bytes.decode("utf-8")
            return xml_bytes
        except UnicodeDecodeError:
            pass

    # 解码并重新编码为 UTF-8
    text = decode_bytes(xml_bytes, encoding)

    # 更新 XML 声明中的编码
    text = re.sub(
        r'encoding=["\'][^"\']+["\']',
        'encoding="UTF-8"',
        text,
        count=1,
    )

    return text.encode("utf-8")
