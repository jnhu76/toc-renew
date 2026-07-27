"""extraction/targets.py 单元测试.

测试路径解析、target_id 生成、百分号编码等核心功能。
"""

from __future__ import annotations

from epub_toc_fixer.extraction.targets import (
    decode_href,
    make_target_id,
    percent_encode_href,
    resolve_target_href,
)


class TestResolveTargetHref:
    """resolve_target_href 测试."""

    def test_simple_href_with_opf_dir(self) -> None:
        """OPF 在子目录时，href 应加上 OPF 目录前缀."""
        result = resolve_target_href("chapter1.xhtml", None, "OEBPS/content.opf")
        assert result == "OEBPS/chapter1.xhtml"

    def test_simple_href_at_root(self) -> None:
        """OPF 在根目录时，href 不变."""
        result = resolve_target_href("chapter1.xhtml", None, "content.opf")
        assert result == "chapter1.xhtml"

    def test_href_with_fragment(self) -> None:
        """带 fragment 的 href 应正确解析."""
        result = resolve_target_href("chapter1.xhtml#section1", None, "OEBPS/content.opf")
        assert result == "OEBPS/chapter1.xhtml#section1"

    def test_href_with_separate_fragment(self) -> None:
        """fragment 作为单独参数传入."""
        result = resolve_target_href("chapter1.xhtml", "section1", "OEBPS/content.opf")
        assert result == "OEBPS/chapter1.xhtml#section1"

    def test_fragment_in_href_overrides_param(self) -> None:
        """href 中的 fragment 优先于参数."""
        result = resolve_target_href("chapter1.xhtml#inline", "param", "OEBPS/content.opf")
        assert result == "OEBPS/chapter1.xhtml#inline"

    def test_absolute_href_not_modified(self) -> None:
        """绝对路径应保持不变."""
        result = resolve_target_href("/absolute/path.xhtml", None, "OEBPS/content.opf")
        assert result == "/absolute/path.xhtml"

    def test_parent_directory_resolution(self) -> None:
        """.. 应正确解析父目录."""
        result = resolve_target_href("../styles/style.css", None, "OEBPS/content.opf")
        assert result == "styles/style.css"

    def test_current_directory_resolution(self) -> None:
        """. 应被移除."""
        result = resolve_target_href("./chapter1.xhtml", None, "OEBPS/content.opf")
        assert result == "OEBPS/chapter1.xhtml"

    def test_nested_path_resolution(self) -> None:
        """嵌套路径应正确解析."""
        result = resolve_target_href("text/chapter1.xhtml", None, "OEBPS/content.opf")
        assert result == "OEBPS/text/chapter1.xhtml"

    def test_multiple_parent_dirs(self) -> None:
        """多个 .. 应逐级向上."""
        result = resolve_target_href("../../root.xhtml", None, "OEBPS/sub/content.opf")
        assert result == "root.xhtml"

    def test_parent_dir_at_root_stays(self) -> None:
        """在根目录时 .. 不应导致负路径."""
        result = resolve_target_href("../root.xhtml", None, "content.opf")
        assert result == "root.xhtml"

    def test_empty_fragment(self) -> None:
        """空 fragment 不应添加 #."""
        result = resolve_target_href("chapter1.xhtml", "", "OEBPS/content.opf")
        assert result == "OEBPS/chapter1.xhtml"


class TestMakeTargetId:
    """make_target_id 测试."""

    def test_with_fragment(self) -> None:
        """有 fragment 时生成 href#fragment 格式."""
        result = make_target_id("chapter1.xhtml", "section1")
        assert result == "chapter1.xhtml#section1"

    def test_without_fragment(self) -> None:
        """无 fragment 时只返回 href."""
        result = make_target_id("chapter1.xhtml", None)
        assert result == "chapter1.xhtml"

    def test_empty_fragment(self) -> None:
        """空 fragment 视为无 fragment."""
        result = make_target_id("chapter1.xhtml", "")
        assert result == "chapter1.xhtml"


class TestPercentEncodeHref:
    """percent_encode_href 测试."""

    def test_ascii_unchanged(self) -> None:
        """ASCII 路径不应改变."""
        result = percent_encode_href("chapter1.xhtml")
        assert result == "chapter1.xhtml"

    def test_chinese_encoded(self) -> None:
        """中文路径应被百分号编码."""
        result = percent_encode_href("第一章.xhtml")
        assert "%" in result
        assert "第一章" not in result

    def test_fragment_preserved(self) -> None:
        """fragment 部分不应被编码."""
        result = percent_encode_href("chapter.xhtml#section-1")
        assert result == "chapter.xhtml#section-1"

    def test_chinese_with_fragment(self) -> None:
        """中文路径带 fragment."""
        result = percent_encode_href("第一章.xhtml#第一节")
        # 路径部分被编码，fragment 保留
        assert "%" in result
        assert "#第一节" in result

    def test_safe_chars_not_encoded(self) -> None:
        """安全字符不应被编码."""
        safe = "/:@!$&()*+,;=-._~"
        result = percent_encode_href(f"path{safe}file.xhtml")
        assert result == f"path{safe}file.xhtml"

    def test_space_encoded(self) -> None:
        """空格应被编码为 %20."""
        result = percent_encode_href("my chapter.xhtml")
        assert result == "my%20chapter.xhtml"


class TestDecodeHref:
    """decode_href 测试."""

    def test_encoded_chinese(self) -> None:
        """编码的中文应被解码."""
        encoded = percent_encode_href("第一章.xhtml")
        result = decode_href(encoded)
        assert result == "第一章.xhtml"

    def test_plain_href_unchanged(self) -> None:
        """未编码的 href 不变."""
        result = decode_href("chapter1.xhtml")
        assert result == "chapter1.xhtml"

    def test_roundtrip(self) -> None:
        """编码后解码应得到原始值."""
        original = "中文路径/第一章.xhtml"
        encoded = percent_encode_href(original)
        decoded = decode_href(encoded)
        assert decoded == original

    def test_space_roundtrip(self) -> None:
        """空格编码后解码应还原."""
        original = "my chapter.xhtml"
        encoded = percent_encode_href(original)
        decoded = decode_href(encoded)
        assert decoded == original
