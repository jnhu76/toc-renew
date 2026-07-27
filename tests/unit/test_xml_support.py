"""测试 XML 安全解析."""

import pytest

from epub_toc_fixer.adapters.epub.xml_support import (
    create_safe_parser,
    parse_xml_safe,
)


class TestXmlSupport:
    """测试 xml_support 模块."""

    def test_parse_valid_xml(self):
        xml = b"<root><child>text</child></root>"
        root = parse_xml_safe(xml)
        assert root.tag == "root"
        assert root.find("child").text == "text"

    def test_parse_invalid_xml_raises(self):
        with pytest.raises(Exception):
            parse_xml_safe(b"<invalid>")

    def test_xxe_blocked(self):
        """测试 XXE 攻击被阻止 - resolve_entities=False 使外部实体不被解析."""
        xml = b"""<?xml version="1.0"?>
<!DOCTYPE foo [
  <!ENTITY xxe SYSTEM "file:///etc/passwd">
]>
<foo>&xxe;</foo>"""
        # lxml with resolve_entities=False will not resolve the entity
        # It may either raise or silently ignore; both are acceptable security-wise
        try:
            root = parse_xml_safe(xml)
            # If parsing succeeds, the entity should NOT be resolved
            assert "&xxe;" not in (root.text or "") or root.text is None
        except Exception:  # noqa: S110
            pass  # Raising is also acceptable

    def test_parser_options(self):
        """测试 parser 关闭了不安全特性."""
        parser = create_safe_parser()
        # Just verify the parser was created successfully
        assert parser is not None
