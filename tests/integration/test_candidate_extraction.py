"""Tests for unified candidate extraction (F1, F4, F8).

Covers:
- F1: Rich-text heading text extraction (child elements, tail text, <br/>)
- F4: DOM order across nested containers
- F8: Single candidate per DOM element (no duplicates from multiple rules)
"""

from __future__ import annotations

from epub_toc_fixer.extraction.headings import extract_heading_candidates
from epub_toc_fixer.models.epub import ManifestItem


def _make_item(href: str = "ch1.xhtml") -> ManifestItem:
    return ManifestItem(id="ch1", href=href, media_type="application/xhtml+xml")


def _xhtml(body: str) -> bytes:
    """Wrap body in XHTML shell and encode to UTF-8 bytes."""
    return f"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body>{body}</body>
</html>""".encode("utf-8")


# ── F1: Rich-text heading text ──────────────────────────────────────────


class TestRichTextHeadingText:
    """F1: get_element_text must return full text including child elements."""

    def test_span_inside_h1(self):
        """<h1><span>第一章</span> 开始</h1> → '第一章 开始'"""
        xhtml = _xhtml('<h1><span>第一章</span> 开始</h1>')
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        assert len(candidates) >= 1
        assert candidates[0].text == "第一章 开始", f"Got: {candidates[0].text!r}"

    def test_em_inside_h2(self):
        """<h2><em>重要</em>说明</h2> → '重要说明'"""
        xhtml = _xhtml('<h2><em>重要</em>说明</h2>')
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        assert len(candidates) >= 1
        assert candidates[0].text == "重要说明", f"Got: {candidates[0].text!r}"

    def test_nested_span_with_tail(self):
        """<h3>标题 <span>内部</span> 文本</h3> → '标题 内部 文本'"""
        xhtml = _xhtml('<h3>标题 <span>内部</span> 文本</h3>')
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        assert len(candidates) >= 1
        assert candidates[0].text == "标题 内部 文本", f"Got: {candidates[0].text!r}"

    def test_deeply_nested_spans(self):
        """<h1><span><span>Deep</span></span></h1> → 'Deep'"""
        xhtml = _xhtml('<h1><span><span>Deep</span></span></h1>')
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        assert len(candidates) >= 1
        assert candidates[0].text == "Deep", f"Got: {candidates[0].text!r}"

    def test_br_treated_as_space(self):
        """<h1>Line1<br/>Line2</h1> → 'Line1 Line2'"""
        xhtml = _xhtml('<h1>Line1<br/>Line2</h1>')
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        assert len(candidates) >= 1
        # <br/> should be treated as whitespace
        assert "Line1" in candidates[0].text and "Line2" in candidates[0].text, \
            f"Got: {candidates[0].text!r}"

    def test_html_entity(self):
        """<h1>Chapter&#160;One</h1> → 'Chapter One' (entity decoded to space)"""
        xhtml = _xhtml('<h1>Chapter&#160;One</h1>')
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        assert len(candidates) >= 1
        # nbsp (U+00A0) should be decoded and treated as whitespace
        assert "Chapter" in candidates[0].text and "One" in candidates[0].text, \
            f"Got: {candidates[0].text!r}"

    def test_duplicate_text_different_levels(self):
        """Same text at h1 and h2 should produce two candidates."""
        xhtml = _xhtml("""
    <h1>Notes</h1>
    <p>First notes</p>
    <h2>Notes</h2>
    <p>Second notes</p>""")
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        notes = [c for c in candidates if c.normalized_text == "Notes"]
        assert len(notes) == 2, f"Expected 2 'Notes' candidates, got {len(notes)}"
        levels = {c.heading_level for c in notes}
        assert levels == {1, 2}, f"Expected levels {{1, 2}}, got {levels}"


# ── F4: DOM order ───────────────────────────────────────────────────────


class TestDomOrder:
    """F4: Candidates must follow depth-first DOM order across nested containers."""

    def test_nested_div_section(self):
        """Headings in nested div/section must follow DOM order."""
        xhtml = _xhtml("""
    <h2>A</h2>
    <div>
        <h1>B</h1>
        <section><h3>C</h3></section>
    </div>
    <h2>D</h2>""")
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        # Sort by document_order (as the mechanical sort does)
        ordered = sorted(candidates, key=lambda c: c.document_order)
        texts = [c.text for c in ordered]
        assert texts == ["A", "B", "C", "D"], f"Expected DOM order A,B,C,D, got {texts}"

    def test_multiple_same_sibling_index(self):
        """Elements at same sibling index in different parents must have distinct order."""
        xhtml = _xhtml("""
    <div><h1>First</h1></div>
    <div><h1>Second</h1></div>
    <div><h1>Third</h1></div>""")
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        ordered = sorted(candidates, key=lambda c: c.document_order)
        texts = [c.text for c in ordered]
        assert texts == ["First", "Second", "Third"], \
            f"Expected First,Second,Third, got {texts}"

    def test_mixed_heading_levels(self):
        """Mixed h1/h2/h3 must follow DOM order regardless of level."""
        xhtml = _xhtml("""
    <h3>Small</h3>
    <h1>Large</h1>
    <h2>Medium</h2>""")
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        ordered = sorted(candidates, key=lambda c: c.document_order)
        texts = [c.text for c in ordered]
        assert texts == ["Small", "Large", "Medium"], \
            f"Expected Small,Large,Medium (DOM order), got {texts}"


# ── F8: Single candidate per DOM element ────────────────────────────────


class TestSingleCandidatePerElement:
    """F8: An element matching multiple rules should produce only one candidate."""

    def test_h1_with_class_and_epub_type(self):
        """<h1 class="chapter-title" epub:type="chapter"> should produce ONE candidate."""
        xhtml = _xhtml('<h1 class="chapter-title" epub:type="chapter">Chapter 1</h1>')
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        ch1_candidates = [c for c in candidates if "Chapter 1" in c.text]
        assert len(ch1_candidates) == 1, \
            f"Expected 1 candidate for h1, got {len(ch1_candidates)}: {[c.source for c in ch1_candidates]}"

    def test_div_with_class_and_epub_type(self):
        """<div class="chapter" epub:type="chapter"> should produce ONE candidate."""
        xhtml = _xhtml('<div class="chapter" epub:type="chapter">Chapter 1</div>')
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        ch1_candidates = [c for c in candidates if "Chapter 1" in c.text]
        assert len(ch1_candidates) == 1, \
            f"Expected 1 candidate for div, got {len(ch1_candidates)}: {[c.source for c in ch1_candidates]}"

    def test_h2_with_class_only(self):
        """<h2 class="section-title"> should produce ONE candidate (not two)."""
        xhtml = _xhtml('<h2 class="section-title">Section 1</h2>')
        candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, _make_item())
        sec_candidates = [c for c in candidates if "Section 1" in c.text]
        assert len(sec_candidates) == 1, \
            f"Expected 1 candidate, got {len(sec_candidates)}: {[c.source for c in sec_candidates]}"
