"""测试 anchor 策略的更多场景."""

from epub_toc_fixer.models.candidates import AvailableTarget
from epub_toc_fixer.repair.anchors import _add_id_to_element, resolve_anchor


class TestAnchorAddMissing:
    """测试 add-missing anchor 策略."""

    def test_add_missing_with_xhtml(self):
        """测试为没有 id 的标题添加 anchor."""
        xhtml = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1>Chapter 1</h1>
    <p>Content.</p>
</body>
</html>"""
        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            normalized_text="Chapter 1",
            has_existing_anchor=False,
            locator="h1:0",
            document_order=0,
        )
        fragment, modified = resolve_anchor(candidate, xhtml, "add-missing")
        assert fragment is not None
        assert modified is not None
        assert fragment.encode() in modified

    def test_add_missing_existing_id_unchanged(self):
        """已有 id 时不修改."""
        xhtml = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1 id="existing">Chapter 1</h1>
</body>
</html>"""
        candidate = AvailableTarget(
            target_id="ch1.xhtml#existing",
            document_href="ch1.xhtml",
            fragment="existing",
            normalized_text="Chapter 1",
            has_existing_anchor=True,
        )
        fragment, modified = resolve_anchor(candidate, xhtml, "add-missing")
        assert fragment == "existing"
        assert modified is None

    def test_add_id_to_element_not_found(self):
        """测试元素未找到时返回原始内容."""
        xhtml = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <p>No heading here.</p>
</body>
</html>"""
        candidate = AvailableTarget(
            target_id="ch1.xhtml",
            document_href="ch1.xhtml",
            normalized_text="Nonexistent Heading",
            has_existing_anchor=False,
            locator="h1:99",  # non-existent locator
        )
        result = _add_id_to_element(xhtml, candidate, "tocfix-test")
        # Should return original when element not found
        assert result == xhtml
