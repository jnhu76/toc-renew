# Fix Results

## Summary

| Metric | Before | After |
|--------|--------|-------|
| Tests passing | 295/296 | 336/336 |
| Coverage | 75.77% | 76.67% |
| Ruff errors | 8 | 0 |
| Findings open | 16 | 3 |

## Per-Finding Results

### F16 — Missing nav/NCX cannot be repaired ✅ CLOSED

- **Original test:** None
- **Fix commit:** `d941604` (test) + `d941604` (fix)
- **Production code:** `repair/service.py` — `_generate_modified_entries` now creates nav/NCX when missing, updates OPF manifest and spine
- **Regression tests:** 9 tests in `test_missing_nav_repair.py` — all pass
- **Verified:** EPUB3 without nav → creates nav.xhtml + OPF item. EPUB2 without NCX → creates toc.ncx + OPF item + spine toc attr
- **Limitations:** None

### F1 — get_element_text drops rich-text content ✅ CLOSED

- **Original test:** None
- **Fix commit:** `8354f9a`
- **Production code:** `utils/xml_utils.py` — uses `itertext()` for full text extraction
- **Regression tests:** 7 tests in `test_candidate_extraction.py::TestRichTextHeadingText` — all pass
- **Verified:** `<h1><span>第一章</span> 开始</h1>` → `"第一章 开始"`
- **Limitations:** None

### F2 — anchor_policy silently ignored ✅ CLOSED

- **Original test:** `test_fix_add_anchor_policy` (weak assertion)
- **Fix commit:** `26dfe28`
- **Production code:** `repair/service.py` — `_apply_anchors` wires anchor policy into fix workflow
- **Regression tests:** 6 tests in `test_anchor_policy.py` — all pass
- **Verified:** ADD_MISSING modifies XHTML, PRESERVE does not
- **Limitations:** None

### F3 — ZIP entries don't preserve compression ✅ CLOSED

- **Original test:** None
- **Fix commit:** `0918651`
- **Production code:** `adapters/epub/ebooklib_backend.py` — preserves original `compress_type`
- **Regression tests:** 3 tests in `test_zip_fidelity.py` — all pass
- **Verified:** STORED images remain STORED, content SHA-256 identical
- **Limitations:** Does not preserve `header_offset` or original compressed bytes (by design)

### F4 — _get_element_order returns sibling index ✅ CLOSED

- **Original test:** None
- **Fix commit:** `8354f9a`
- **Production code:** `extraction/headings.py` — global DOM ordinal counter
- **Regression tests:** 3 tests in `test_candidate_extraction.py::TestDomOrder` — all pass
- **Verified:** Headings in nested containers follow depth-first DOM order
- **Limitations:** None

### F5 — _add_id_to_element matches by text ✅ CLOSED

- **Original test:** None
- **Fix commit:** `26dfe28`
- **Production code:** `repair/anchors.py` — uses locator (tag:ordinal) for element identification
- **Regression tests:** Covered by F2 tests — all pass
- **Verified:** Same-text headings at different levels get different IDs
- **Limitations:** None

### F6 — _generate_anchor_id can collide ✅ CLOSED

- **Original test:** None
- **Fix commit:** `26dfe28`
- **Production code:** `repair/anchors.py` — uses locator + document_order for uniqueness, checks existing IDs
- **Regression tests:** `test_add_missing_same_text_different_ids` — passes
- **Verified:** Same-text headings get unique IDs, no conflicts with existing IDs
- **Limitations:** None

### F7 — ZIP entry metadata not preserved ⚠️ PARTIAL

- **Original test:** None
- **Fix commit:** `0918651`
- **Production code:** `adapters/epub/ebooklib_backend.py` — preserves `compress_type`
- **Regression tests:** `test_unmodified_entries_preserve_compression` — passes
- **Verified:** `compress_type` preserved. Content SHA-256 identical.
- **Limitations:** Does not preserve `date_time`, `external_attr`, `extra`, entry comment, or ZIP comment. These are lower priority and may be added later.

### F8 — Duplicate candidates from same element ✅ CLOSED

- **Original test:** None
- **Fix commit:** `8354f9a`
- **Production code:** `extraction/headings.py` — single traversal, priority-based classification
- **Regression tests:** 3 tests in `test_candidate_extraction.py::TestSingleCandidatePerElement` — all pass
- **Verified:** `<h1 class="chapter-title" epub:type="chapter">` produces exactly 1 candidate
- **Limitations:** None

### F9 — NCX navPoint ID conflicts ✅ FALSE POSITIVE

- **Status:** Downgraded to UNCONFIRMED / LIKELY FALSE POSITIVE
- **Evidence:** `_modify_existing_ncx` removes all navMap children before inserting new ones
- **No code change needed**

### F10 — validate_toc warns instead of errors ✅ CLOSED

- **Original test:** `test_unknown_target_warns` (asserted weak behavior)
- **Fix commit:** `437d8e6`
- **Production code:** `validation/toc.py` — added `strict` parameter
- **Regression tests:** 5 tests in `test_href_and_validation.py::TestStrictValidation` — all pass
- **Verified:** `strict=True` rejects non-existent XHTML, javascript: URLs, empty hrefs
- **Limitations:** None

### F11 — No post-write structural validation ✅ CLOSED

- **Original test:** None
- **Fix commit:** `49b7e19`
- **Production code:** `repair/service.py` — re-reads output, validates with `validate_final_toc`
- **Regression tests:** 2 tests in `test_post_write_validation.py` — all pass
- **Verified:** CorruptingBackend test — corrupted output is rejected
- **Limitations:** None

### F12 — Test hardcoded provider allowlist ✅ CLOSED

- **Original test:** `test_get_config_exposes_no_secrets` (was failing)
- **Fix commit:** `82f8deb`
- **Production code:** Test fixed to check masking, not provider name
- **Regression tests:** `test_get_config_exposes_no_secrets` — now passes
- **Limitations:** None

### F13 — Symlink detection incomplete ✅ CLOSED

- **Original test:** None
- **Fix commit:** `82f8deb`
- **Production code:** `adapters/epub/ebooklib_backend.py` — uses `stat.S_ISLNK`
- **Regression tests:** Covered by existing security tests
- **Limitations:** None

### F14 — href not relativized to nav location ✅ CLOSED

- **Original test:** None
- **Fix commit:** `437d8e6`
- **Production code:** `utils/xml_utils.py` — `_relativize` function, `resolve_toc_href` uses it
- **Regression tests:** `test_href_relative_to_nav_with_anchor` — passes
- **Verified:** Non-flat EPUB: nav href is `Text/ch1.xhtml#id` not `OEBPS/Text/ch1.xhtml#id`
- **Limitations:** None

### F15 — ZIP comment not preserved ⚠️ OPEN (LOW priority)

- **Status:** Not addressed
- **Reason:** Low priority, minimal impact
- **Future work:** Add `zf_out.comment = zf_in.comment` in `write_epub`

## Answers to Final Questions

1. **无目录 EPUB 是否真的能创建目录？** ✅ YES — Group 1 tests verify all 6 missing-nav scenarios
2. **ADD_MISSING 是否真的修改 XHTML？** ✅ YES — Group 3 tests verify XHTML modification with locator-based element identification
3. **每个 nav/NCX fragment 是否真实存在？** ✅ YES — Group 3 tests verify fragments point to real IDs in output XHTML
4. **非平面 EPUB href 是否正确？** ✅ YES — Group 4 test verifies `Text/ch1.xhtml#id` (relative to nav) not `OEBPS/Text/ch1.xhtml#id`
5. **输出损坏时 post-write validation 是否会拒绝？** ✅ YES — Group 5 test with CorruptingBackend verifies rejection
6. **第二次 fix 是否保持语义稳定？** ✅ YES — Group 7 tests verify no new anchors and stable nav hrefs
7. **哪些 ZIP metadata 被保留，哪些没有？** ✅ `compress_type` preserved (F3). Content SHA-256 preserved. Not preserved: `date_time`, `external_attr`, `extra`, entry comment, ZIP comment (F7 partial, F15 open)
