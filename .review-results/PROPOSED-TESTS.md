# Proposed Failing Tests

These tests should be written to fail against the current implementation.
Each test documents the expected behavior that the implementation does NOT yet satisfy.

---

## T1 — Rich-text heading extraction (F1)

```python
def test_rich_text_heading_full_text():
    """get_element_text must return full text including child elements."""
    xhtml = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1><span>第一章</span> 开始</h1>
    <h2><em>重要</em>说明</h2>
    <h3>标题 <span>内部</span> 文本</h3>
</body>
</html>"""
    item = ManifestItem(id="ch1", href="ch1.xhtml", media-type="application/xhtml+xml")
    candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, item)
    texts = {c.text for c in candidates}
    assert "第一章 开始" in texts, f"Expected '第一章 开始', got {texts}"
    assert "重要说明" in texts, f"Expected '重要说明', got {texts}"
    assert "标题 内部 文本" in texts, f"Expected '标题 内部 文本', got {texts}"
```

**Current result:** FAILS — `get_element_text` returns "开始", "说明", "文本".

---

## T2 — ADD_MISSING anchor policy modifies XHTML (F2)

```python
def test_add_missing_anchor_modifies_xhtml():
    """ADD_MISSING policy must add id attributes to headings lacking them."""
    # Create EPUB with <h1>Chapter 1</h1> (no id)
    epub = make_epub_with_heading_no_id()
    output = run_fix(epub, anchor_policy=AnchorPolicy.ADD_MISSING)

    # Parse output XHTML
    with zipfile.ZipFile(output) as zf:
        xhtml = zf.read("OEBPS/ch1.xhtml")

    # The h1 must now have an id
    root = parse_xml_safe(xhtml)
    h1 = root.find(".//{http://www.w3.org/1999/xhtml}h1")
    assert h1.get("id") is not None, "h1 should have an id after ADD_MISSING"

    # The nav href should point to that id
    nav = zf.read("OEBPS/nav.xhtml")
    assert h1.get("id").encode() in nav
```

**Current result:** FAILS — XHTML is not modified, h1 has no id.

---

## T3 — Unmodified entries preserve compression (F3)

```python
def test_unmodified_entries_preserve_compression():
    """Entries that are not modified must retain their original compression."""
    # Create EPUB with a STORED image
    epub = make_epub_with_stored_image()
    output = run_fix(epub)

    with zipfile.ZipFile(epub) as zf_in:
        with zipfile.ZipFile(output) as zf_out:
            for name in zf_in.namelist():
                if name in ("OEBPS/nav.xhtml",):
                    continue
                in_info = zf_in.getinfo(name)
                out_info = zf_out.getinfo(name)
                assert in_info.compress_type == out_info.compress_type, \
                    f"{name}: compression changed from {in_info.compress_type} to {out_info.compress_type}"
                assert in_info.file_size == out_info.file_size
                assert in_info.CRC == out_info.CRC
```

**Current result:** FAILS — all entries are recompressed as DEFLATED.

---

## T4 — DOM order across nested containers (F4)

```python
def test_candidates_follow_dom_order():
    """document_order must reflect depth-first DOM position."""
    xhtml = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h2>A</h2>
    <div>
        <h1>B</h1>
        <section><h3>C</h3></section>
    </div>
    <h2>D</h2>
</body>
</html>"""
    item = ManifestItem(id="ch1", href="ch1.xhtml", media-type="application/xhtml+xml")
    candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, item)
    ordered = sorted(candidates, key=lambda c: c.document_order)
    texts = [c.text for c in ordered]
    assert texts == ["A", "B", "C", "D"], f"Expected DOM order A,B,C,D, got {texts}"
```

**Current result:** FAILS — `_get_element_order` returns sibling index, not DOM order.

---

## T5 — Same-text headings get unique anchors (F6)

```python
def test_same_text_headings_get_unique_anchors():
    """Two headings with the same text in the same file must get different IDs."""
    xhtml = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1>Notes</h1>
    <p>First notes</p>
    <h2>Notes</h2>
    <p>Second notes</p>
</body>
</html>"""
    item = ManifestItem(id="ch1", href="ch1.xhtml", media-type="application/xhtml+xml")
    candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, item)
    notes_candidates = [c for c in candidates if c.normalized_text == "Notes"]
    assert len(notes_candidates) == 2

    ids = [_generate_anchor_id(c) for c in notes_candidates]
    assert ids[0] != ids[1], f"Both headings got same ID: {ids[0]}"
```

**Current result:** FAILS — both get `tocfix-{hash}` with same hash.

---

## T6 — Single candidate per DOM element (F8)

```python
def test_single_candidate_per_element():
    """An element matching multiple rules should produce only one candidate."""
    xhtml = b"""<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body>
    <h1 class="chapter-title" epub:type="chapter">Chapter 1</h1>
</body>
</html>"""
    item = ManifestItem(id="ch1", href="ch1.xhtml", media-type="application/xhtml+xml")
    candidates = extract_heading_candidates(xhtml, "ch1.xhtml", 0, item)
    ch1_candidates = [c for c in candidates if "Chapter 1" in c.text]
    assert len(ch1_candidates) == 1, f"Expected 1 candidate, got {len(ch1_candidates)}: {[c.source for c in ch1_candidates]}"
```

**Current result:** FAILS — produces 3 candidates (heading, class-semantics, epub:type).

---

## T7 — Post-write link validation (F11)

```python
def test_post_write_validates_links():
    """After writing, fix() must verify that nav hrefs resolve to real files."""
    # This test requires a way to inject a broken TOC or verify the existing
    # post-write validation catches broken links.
    # At minimum, verify that fix() calls validate_toc on the output.
    epub = make_valid_epub()
    output = run_fix(epub)

    # Manually verify output nav has valid links
    with zipfile.ZipFile(output) as zf:
        nav = zf.read("OEBPS/nav.xhtml")
        # Parse nav, extract all hrefs, verify each points to existing file
        root = parse_xml_safe(nav)
        for a in root.iter("{http://www.w3.org/1999/xhtml}a"):
            href = a.get("href", "")
            if "#" in href:
                path, frag = href.split("#", 1)
            else:
                path = href
            if path and path in zf.namelist():
                continue
            elif path:
                pytest.fail(f"nav href points to non-existent file: {href}")
```

**Current result:** Partially FAILS — post-write only runs preflight, not link validation.

---

## T8 — Round-trip stability (second fix produces same result)

```python
def test_second_fix_is_stable():
    """Running fix() on the output of fix() should produce identical TOC."""
    epub = make_valid_epub()
    output1 = run_fix(epub)
    output2 = run_fix(output1)

    with zipfile.ZipFile(output1) as zf1:
        with zipfile.ZipFile(output2) as zf2:
            nav1 = zf1.read("OEBPS/nav.xhtml")
            nav2 = zf2.read("OEBPS/nav.xhtml")
            assert nav1 == nav2, "Second fix produced different nav"
```

**Current result:** May FAIL depending on anchor policy and ID generation stability.

---

## T9 — href relativized to nav location (F14)

```python
def test_href_relative_to_nav_location():
    """nav hrefs must be relative to the nav file's directory, not OPF."""
    # Create EPUB where nav is in OEBPS/nav/nav.xhtml
    # and content is in OEBPS/Text/ch1.xhtml
    epub = make_epub_nav_in_subdir()
    output = run_fix(epub)

    with zipfile.ZipFile(output) as zf:
        nav = zf.read("OEBPS/nav/nav.xhtml")
        # href should be ../Text/ch1.xhtml, not Text/ch1.xhtml
        assert b"../Text/ch1.xhtml" in nav or b"Text/ch1.xhtml" not in nav
```

**Current result:** FAILS — hrefs are relative to OPF, not nav.

---

## T10 — validate_toc errors on broken links (F10)

```python
def test_validate_toc_errors_on_broken_href():
    """validate_toc must return is_valid=False for hrefs pointing to non-existent files."""
    toc = TocProposal(nodes=[TocNode(title="Bad", href="nonexistent.xhtml")])
    result = validate_toc(toc, {"ch1.xhtml"}, ["ch1.xhtml"], {"ch1.xhtml"})
    assert result.is_valid is False, "Broken href should cause validation error"
    assert any("nonexistent" in e for e in result.errors)
```

**Current result:** FAILS — returns `is_valid=True` with only a warning.

---

## Priority Order for Writing Tests

1. **T1** (F1) — Rich-text heading: affects every EPUB with styled headings
2. **T2** (F2) — Anchor policy: core feature is completely non-functional
3. **T3** (F3) — Compression preservation: violates project principle
4. **T4** (F4) — DOM order: affects TOC correctness for nested documents
5. **T6** (F8) — Duplicate candidates: produces wrong TOC structure
6. **T5** (F6) — Anchor uniqueness: produces invalid HTML
7. **T10** (F10) — Link validation: allows broken links in output
8. **T7** (F11) — Post-write validation: no verification of output correctness
9. **T8** — Round-trip stability: idempotency guarantee
10. **T9** (F14) — href relativization: broken for non-flat EPUBs
