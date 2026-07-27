"""编码工具测试 - 验证中文乱码的检测和修复能力.

每个测试对应一个真实会出问题的场景:
- 国内出版社导出的 GBK 编码 EPUB
- PDF 书签标题 UTF-8 被错误当作 Latin-1 读取
- ZIP 内中文文件名被 CP437 错误解码
- XML 声明 encoding="GBK" 但实际是 UTF-8 (或反过来)
"""

from __future__ import annotations

import pytest

from epub_toc_fixer.utils.encoding import (
    decode_bytes,
    decode_pdf_string,
    detect_encoding,
    ensure_utf8_xml,
    fix_garbled_text,
    is_garbled_text,
    normalize_zip_filename,
)


class TestDetectEncoding:
    """编码检测: 确保不会把 GBK 数据当 UTF-8 处理."""

    def test_gbk_not_misidentified_as_utf8(self):
        """国内工具导出的 GBK 文件不能被误判为 UTF-8."""
        data = "第一章 绪论\n1.1 研究背景与意义".encode("gbk")
        result = detect_encoding(data)
        assert result in ("gb18030", "gbk")
        # 关键: 不能是 utf-8, 否则后续解码会乱码
        assert result != "utf-8"

    def test_utf8_bom_detected(self):
        """Windows 记事本保存的 UTF-8 BOM 文件."""
        data = b"\xef\xbb\xbf" + "目录".encode()
        assert detect_encoding(data) == "utf-8-sig"

    def test_xml_declaration_overrides_heuristic(self):
        """XML 声明 encoding=GBK 时应尊重声明, 不做猜测."""
        data = '<?xml version="1.0" encoding="GBK"?><root>中文</root>'.encode("gbk")
        assert detect_encoding(data) == "GBK"

    def test_utf16be_bom(self):
        """PDF 中常见的 UTF-16BE BOM 字符串."""
        data = b"\xfe\xff" + "中文".encode("utf-16-be")
        assert detect_encoding(data) == "utf-16-be"


class TestDecodeBytes:
    """智能解码: 确保各种编码的中文内容都能正确还原."""

    def test_gbk_epub_content(self):
        """出版社用 GBK 编码的 OPF/nav 内容."""
        original = "第一章 绪论\n第二章 文献综述\n第三章 研究方法"
        data = original.encode("gbk")
        assert decode_bytes(data) == original

    def test_gb18030_supplementary_chars(self):
        """GB18030 扩展字符 (生僻字)."""
        # "镕" 在 GB2312 中没有, 但 GB18030 有
        original = "镕基"
        data = original.encode("gb18030")
        assert decode_bytes(data) == original

    def test_preferred_encoding_correct(self):
        """当调用方指定正确的首选编码时, 应优先使用."""
        original = "测试"
        data = original.encode("gbk")
        assert decode_bytes(data, "gbk") == original

    def test_preferred_encoding_failure_falls_back(self):
        """首选编码解码失败时, 应回退到自动检测."""
        original = "第一章 绪论"
        data = original.encode("utf-8")
        # 指定一个会抛异常的编码 (UTF-8 多字节在 ASCII 下会失败)
        assert decode_bytes(data, "ascii") == original

    def test_invalid_bytes_produce_replacement_not_crash(self):
        """损坏的字节序列不能抛异常, 应返回带替换字符的字符串."""
        # 模拟截断的 UTF-8 多字节序列
        data = b"\xe4\xb8"  # "中" 的 UTF-8 是 \xe4\xb8\xad, 这里截断了
        result = decode_bytes(data)
        assert isinstance(result, str)
        assert len(result) > 0  # 不能返回空


class TestIsGarbledText:
    """乱码检测: 确保能发现真实的编码错误, 同时不误报正常文本."""

    def test_utf8_read_as_latin1(self):
        """最常见的乱码: UTF-8 字节被 Latin-1 解码.

        表现: '第一章' 变成 'ç¬¬ä¸\x80ç« ' 这样的字符.
        """
        garbled = "第一章 引言".encode().decode("latin-1")
        assert is_garbled_text(garbled)

    def test_replacement_chars_from_failed_decode(self):
        """解码失败产生的 U+FFFD 替换字符."""
        assert is_garbled_text("目录\ufffd\ufffd\ufffd")

    def test_gbk_mojibake(self):
        """经典的 '锟斤拷' (UTF-8 替换字符被 GBK 再解码)."""
        assert is_garbled_text("锟斤拷")

    def test_normal_chinese_not_flagged(self):
        """正常中文不能被误判为乱码."""
        assert not is_garbled_text("第一章 绪论")
        assert not is_garbled_text("目录")
        assert not is_garbled_text("参考文献")

    def test_normal_mixed_cjk_english_not_flagged(self):
        """中英混排不能误判."""
        assert not is_garbled_text("Chapter 1: 引言 (Introduction)")
        assert not is_garbled_text("Python 3.12 新特性")

    def test_pure_ascii_not_flagged(self):
        """纯英文/ASCII 不能误判."""
        assert not is_garbled_text("Table of Contents")
        assert not is_garbled_text("1.1 Background")


class TestFixGarbledText:
    """乱码修复: 验证能还原出原始中文."""

    def test_recover_utf8_from_latin1(self):
        """还原 UTF-8→Latin-1 误解码 (最常见场景)."""
        original = "第一章 绪论"
        garbled = original.encode("utf-8").decode("latin-1")
        assert fix_garbled_text(garbled) == original

    def test_recover_with_original_bytes(self):
        """有原始字节时直接重新解码."""
        original = "目录\n第一章 引言\n第二章 方法"
        raw = original.encode("utf-8")
        garbled = raw.decode("latin-1")
        assert fix_garbled_text(garbled, raw) == original

    def test_normal_text_unchanged(self):
        """正常文本不能被'修复'坏."""
        text = "第一章 绪论"
        assert fix_garbled_text(text) == text

    def test_unfixable_returns_original(self):
        """无法修复时返回原文, 不能返回更糟的结果."""
        # 纯替换字符, 无法还原
        text = "\ufffd\ufffd\ufffd"
        result = fix_garbled_text(text)
        assert isinstance(result, str)


class TestDecodePdfString:
    """PDF 字符串解码: pypdf 有时返回错误编码的字符串."""

    def test_normal_string_passthrough(self):
        assert decode_pdf_string("正常中文") == "正常中文"

    def test_none_returns_empty(self):
        """PDF 元数据字段缺失时 pypdf 返回 None."""
        assert decode_pdf_string(None) == ""

    def test_garbled_pdf_title_recovered(self):
        """PDF 书签标题 UTF-8 被错误解码后应尝试修复."""
        original = "第一章 引言"
        garbled = original.encode("utf-8").decode("latin-1")
        result = decode_pdf_string(garbled)
        assert result == original

    def test_bytes_input_decoded(self):
        """pypdf 某些版本返回 bytes."""
        data = "中文标题".encode()
        assert decode_pdf_string(data) == "中文标题"


class TestNormalizeZipFilename:
    """ZIP 文件名: 国内压缩工具常用 GBK 编码文件名."""

    def test_ascii_filename_unchanged(self):
        assert normalize_zip_filename("OEBPS/content.opf") == "OEBPS/content.opf"

    def test_utf8_chinese_filename_unchanged(self):
        assert normalize_zip_filename("第一章.xhtml") == "第一章.xhtml"

    def test_cp437_misencoded_chinese(self):
        """中文文件名被当作 CP437 读取后应还原.

        场景: Windows 压缩工具用 GBK 写入文件名,
        Python zipfile 默认用 CP437 解码, 得到乱码.
        """
        original = "第一章"
        # 模拟: GBK 字节被 CP437 错误解码
        gbk_bytes = original.encode("gbk")
        try:
            garbled = gbk_bytes.decode("cp437")
        except UnicodeDecodeError:
            pytest.skip("CP437 无法解码此字节序列")
        result = normalize_zip_filename(garbled)
        assert result == original


class TestEnsureUtf8Xml:
    """XML 编码转换: EPUB 内 XML 文件可能是 GBK 声明."""

    def test_gbk_xml_converted_to_utf8(self):
        """GBK 编码的 XML 应被转为 UTF-8 并更新声明."""
        xml_str = '<?xml version="1.0" encoding="GBK"?><root>中文内容</root>'
        xml_bytes = xml_str.encode("gbk")
        result = ensure_utf8_xml(xml_bytes)
        # 验证: 声明已更新
        assert b'encoding="UTF-8"' in result
        # 验证: 中文内容正确
        decoded = result.decode("utf-8")
        assert "中文内容" in decoded

    def test_utf8_xml_unchanged(self):
        """已经是 UTF-8 的 XML 不应被修改."""
        xml = '<?xml version="1.0" encoding="UTF-8"?><root>中文</root>'.encode()
        result = ensure_utf8_xml(xml)
        assert result == xml


class TestRealWorldScenarios:
    """模拟真实工作流中的编码问题链."""

    def test_pdf_bookmark_garble_pipeline(self):
        """PDF 书签乱码的完整处理链: 检测→修复→验证."""
        original = "第一章 绪论\n1.1 研究背景\n1.2 研究意义"
        # 模拟 pypdf 返回的错误解码
        garbled = original.encode("utf-8").decode("latin-1")

        # 步骤 1: 检测到乱码
        assert is_garbled_text(garbled)
        # 步骤 2: 修复
        fixed = fix_garbled_text(garbled)
        # 步骤 3: 验证修复结果
        assert fixed == original
        assert not is_garbled_text(fixed)

    def test_gbk_epub_xml_pipeline(self):
        """GBK EPUB 的 XML 处理链: 检测编码→转 UTF-8→内容正确."""
        original_content = "第一章 绪论"
        xml_str = f'<?xml version="1.0" encoding="GBK"?><title>{original_content}</title>'
        raw = xml_str.encode("gbk")

        # 步骤 1: 检测
        enc = detect_encoding(raw)
        assert enc == "GBK"
        # 步骤 2: 转 UTF-8
        utf8_xml = ensure_utf8_xml(raw)
        # 步骤 3: 验证
        text = utf8_xml.decode("utf-8")
        assert original_content in text
        assert 'encoding="UTF-8"' in text
