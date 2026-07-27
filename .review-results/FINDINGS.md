# Code Review Findings

Each finding follows the format:
- Severity: BLOCKER / HIGH / MEDIUM / LOW
- Category: correctness / test-gap / security / EPUB-spec / API-contract

---

## F1 — `get_element_text` drops rich-text content (child element text)

- **Severity:** BLOCKER
- **Category:** correctness
- **Location:** `src/epub_toc_fixer/utils/xml_utils.py:14-22`
- **Existing test:** None that covers rich-text headings.
- **Why existing test misses it:** Tests in `test_extraction.py` only use `<h1 id="ch1">Chapter 1</h1>` (plain text). No test uses `<h1><span>第一章</span> 开始</h1>`.
- **Minimal reproduction:**
  ```python
  from lxml import etree
  from epub_toc_fixer.utils.xml_utils import get_element_text
  elem = etree.fromstring('<h1><span>第一章</span> 开始</h1>')
  assert get_element_text(elem) == "第一章 开始"  # FAILS — returns "开始"
  ```
- **Expected behavior:** Returns `"第一章 开始"` (full text including child elements).
- **Actual behavior:** Returns `"开始"` — only collects `elem.text` (None) and child tails ("开始"), skips text inside `<span>`.
- **Proposed failing test:** Construct `<h1><span>第一章</span> 开始</h1>`, extract candidates, assert `candidate.text == "第一章 开始"`.
- **Recommended fix direction:** Use `"".join(elem.itertext()).strip()` instead of the current manual parts collection. This is what `_add_id_to_element` already does correctly (line 100 of anchors.py), so the extraction and anchor code are inconsistent.

---

## F2 — `anchor_policy` is silently ignored in `fix()` workflow

- **Severity:** BLOCKER
- **Category:** correctness / API-contract
- **Location:** `src/epub_toc_fixer/repair/service.py:339-357` (`_generate_modified_entries`)
- **Existing test:** `test_service_extra.py::TestServiceEdgeCases::test_fix_add_anchor_policy` — only asserts `report.success is True`.
- **Why existing test misses it:** The test passes because `fix()` succeeds in writing nav.xhtml regardless of anchor policy. It never checks whether XHTML files were actually modified to add `id` attributes.
- **Minimal reproduction:**
  ```python
  # Create EPUB with <h1>Chapter 1</h1> (no id)
  # Call fix() with anchor_policy=ADD_MISSING
  # Read output XHTML — the <h1> still has no id attribute
  ```
- **Expected behavior:** When `anchor_policy == ADD_MISSING`, XHTML files with headings lacking `id` should be modified to add deterministic IDs, and nav/NCX hrefs should point to those new fragments.
- **Actual behavior:** `_generate_modified_entries` only writes nav/ncx files. The `anchor_policy` parameter is accepted but never used. `resolve_anchor()` is defined in `anchors.py` but **never called from production code**.
- **Proposed failing test:** Fix an EPUB with headless headings using ADD_MISSING, then parse the output XHTML and assert the headings now have `id` attributes matching the nav href fragments.
- **Recommended fix direction:** In `_generate_modified_entries`, for each candidate that needs an anchor, call `resolve_anchor()`, and if modified bytes are returned, add them to the `modified` dict keyed by the XHTML zip path.

---

## F3 — Unmodified ZIP entries do not preserve compression method and metadata

- **Severity:** HIGH
- **Category:** EPUB-spec / correctness
- **Location:** `src/epub_toc_fixer/adapters/epub/ebooklib_backend.py:152-174`
- **Existing test:** `test_mock_scenarios.py::TestRoundtrip::test_chapter_content_preserved` — compares raw bytes of ch1.xhtml.
- **Why existing test misses it:** The test passes because the test fixture's ch1.xhtml is small and the recompressed DEFLATED bytes happen to match when the input was also DEFLATED. But if the input used ZIP_STORED (common for images, fonts, already-compressed content), the output bytes will differ.
- **Minimal reproduction:**
  ```python
  # Create EPUB where an image is ZIP_STORED
  # Run fix()
  # Compare output ZipInfo — compress_type will be DEFLATED instead of STORED
  ```
- **Expected behavior:** Unmodified entries should retain their original `compress_type`, `date_time`, `external_attr`, `internal_attr`, `extra`, entry comment, decompressed content, and CRC.
- **Actual behavior:** All non-mimetype entries are recompressed as `ZIP_DEFLATED` regardless of original compression. `writestr()` creates new `ZipInfo` with default timestamps and no extra fields. Note: the **decompressed content bytes are NOT changed** — only the compression method and ZIP metadata differ.
- **Proposed failing test:** Create an EPUB with a STORED image or font, run fix, assert the image's `compress_type`, `date_time`, `external_attr`, `extra`, and CRC are identical in input and output.
- **Recommended fix direction:** Preserve original `ZipInfo` attributes per-entry by reading `ZipInfo` from the source and applying them when writing. Do NOT require preserving `header_offset` or the original compressed byte stream.

---

## F4 — `_get_element_order` returns local sibling index, not global DOM order

- **Severity:** HIGH
- **Category:** correctness
- **Location:** `src/epub_toc_fixer/extraction/headings.py:207-213`
- **Existing test:** None that verifies DOM ordering across nested containers.
- **Why existing test misses it:** Tests use flat heading structures. No test has headings nested in different `<div>` or `<section>` containers.
- **Minimal reproduction:**
  ```html
  <h2>A</h2>          <!-- order=0 in body -->
  <div>
      <h1>B</h1>      <!-- order=0 in div -->
  </div>
  <h2>C</h2>          <!-- order=2 in body -->
  ```
  Candidates: A(0), B(0), C(2). Sort by document_order gives A, B, C — which happens to be correct here. But:
  ```html
  <div><h1>A</h1></div>   <!-- order=0 -->
  <h2>B</h2>              <!-- order=1 -->
  <div><h1>C</h1></div>   <!-- order=2 -->
  ```
  A and C both have order=0 within their parent divs. The sort is unstable for same-order items from different parents.
- **Expected behavior:** `document_order` should reflect the element's position in a depth-first traversal of the entire document.
- **Actual behavior:** Returns `list(parent).index(elem)` — the element's position among its siblings. Headings at the same nesting level but in different parents get the same order value.
- **Proposed failing test:** Construct XHTML with headings in nested containers, extract candidates, assert the sort order matches depth-first DOM order.
- **Recommended fix direction:** Use a global counter during `root.iter()` traversal, or compute document position via `root.getpath(elem)` and compare path tuples.

---

## F5 — `_add_id_to_element` matches by text content, not by candidate identity

- **Severity:** HIGH
- **Category:** correctness
- **Location:** `src/epub_toc_fixer/repair/anchors.py:75-115`
- **Existing test:** `test_anchors.py::TestAnchorAddMissing::test_add_missing_with_xhtml` — uses a single heading.
- **Why existing test misses it:** Only one heading exists in the test XHTML. No test has duplicate text in multiple headings.
- **Minimal reproduction:**
  ```html
  <h1>Chapter 1</h1>
  <h2>Chapter 1</h2>  <!-- same text, different level -->
  ```
  Both candidates have `normalized_text="Chapter 1"`. `_add_id_to_element` will always modify the first `<h1>` it finds, even if the candidate was for the `<h2>`.
- **Expected behavior:** The function should target the specific element that produced the candidate, not the first element with matching text.
- **Actual behavior:** Text-based matching is ambiguous when multiple headings share the same text (common in real EPUBs: "Chapter 1" as both h1 and h2, or repeated "Notes" headings).
- **Proposed failing test:** Create XHTML with two headings having the same text but different levels, verify both get distinct IDs.
- **Recommended fix direction:** Pass the lxml element reference directly from the extractor (store it in the candidate, or use a positional identifier like XPath).

---

## F6 — `_generate_anchor_id` can collide for same-text headings in same file

- **Severity:** MEDIUM
- **Category:** correctness
- **Location:** `src/epub_toc_fixer/repair/anchors.py:67-72`
- **Existing test:** `test_service_ai.py::TestAnchorGeneration::test_generate_unique` — only tests different documents.
- **Why existing test misses it:** The test uses different `document_href` values. No test has two headings with the same text in the same file.
- **Minimal reproduction:**
  ```python
  c1 = AvailableTarget(document_href="ch1.xhtml", normalized_text="Notes")
  c2 = AvailableTarget(document_href="ch1.xhtml", normalized_text="Notes")
  assert _generate_anchor_id(c1) != _generate_anchor_id(c2)  # FAILS — same ID
  ```
- **Expected behavior:** Each heading gets a unique ID, even if they share text within the same file.
- **Actual behavior:** The hash is based only on `document_href` + first 30 chars of `normalized_text`. Two identical headings in the same file produce the same ID, which would create duplicate `id` attributes (invalid HTML).
- **Proposed failing test:** Create a file with two headings of identical text, verify generated IDs differ.
- **Recommended fix direction:** Include the element's document position or a counter in the hash input.

---

## F7 — `write_epub` doesn't preserve stable ZIP entry metadata

- **Severity:** MEDIUM
- **Category:** EPUB-spec
- **Location:** `src/epub_toc_fixer/adapters/epub/ebooklib_backend.py:148-185`
- **Existing test:** None that checks ZIP metadata preservation.
- **Why existing test misses it:** Tests compare file content bytes, not ZIP entry attributes.
- **Minimal reproduction:** Create an EPUB, check `ZipInfo` for any entry with extra fields or non-default timestamps, run fix, compare output `ZipInfo`.
- **Expected behavior:** Unmodified entries should retain `compress_type`, `date_time`, `external_attr`, `internal_attr`, `extra`, entry comment, decompressed content, and CRC. NOT required: `header_offset` or original compressed byte stream.
- **Actual behavior:** `writestr()` creates new `ZipInfo` objects with default timestamps and no extra fields.
- **Proposed failing test:** Create EPUB with an entry that has extra fields and a non-default date_time, run fix, assert those attributes are preserved.
- **Recommended fix direction:** Copy stable `ZipInfo` attributes (compress_type, date_time, external_attr, internal_attr, extra, comment) from source entries when writing. Do NOT preserve `header_offset` (it naturally changes) or require identical compressed bytes.

---

## F8 — `extract_heading_candidates` produces duplicate candidates for same element

- **Severity:** MEDIUM
- **Category:** correctness
- **Location:** `src/epub_toc_fixer/extraction/headings.py:110-203`
- **Existing test:** None that checks for duplicate candidates from the same DOM element.
- **Why existing test misses it:** Tests use elements that match only one extraction rule (h1-h6 OR class-semantics OR epub:type). No test has an element matching multiple rules.
- **Minimal reproduction:**
  ```html
  <h1 class="chapter-title" epub:type="chapter">Chapter 1</h1>
  ```
  This single element generates THREE candidates: one from the h1 loop, one from the class-semantics loop, and one from the epub:type loop.
- **Expected behavior:** Each DOM element should produce at most one candidate (or duplicates should be merged with source tracking).
- **Actual behavior:** The three extraction loops are independent. An element matching all three rules produces three separate candidates with different `source` values but the same effective target.
- **Proposed failing test:** Create XHTML with `<h1 class="chapter-title" epub:type="chapter">`, extract candidates, assert only one candidate exists for that element.
- **Recommended fix direction:** Track which elements have been processed (e.g., by id() of the lxml element) and skip them in subsequent loops.

---

## F9 — NCX writer generates potentially conflicting navPoint IDs

- **Severity:** UNCONFIRMED / LIKELY FALSE POSITIVE
- **Category:** EPUB-spec / correctness
- **Location:** `src/epub_toc_fixer/repair/ncx_writer.py:83-84`
- **Status:** Downgraded — `_modify_existing_ncx` removes ALL children from `navMap` before inserting new navPoints (line 140-141 of ncx_writer.py). Since existing navPoints are destroyed, ID conflicts cannot occur in the current implementation.
- **Evidence:** `_modify_existing_ncx` calls `nav_map.remove(child)` for every existing child before calling `_populate_ncx_nav_map`. The generated `np-1`, `np-2` IDs are written into an empty navMap.
- **Recommendation:** No production code change needed. If a future implementation preserves existing navPoints, this finding should be re-examined with a concrete failing test.

---

## F10 — `validate_toc` treats missing href targets as warnings, not errors

- **Severity:** MEDIUM
- **Category:** correctness / API-contract
- **Location:** `src/epub_toc_fixer/validation/toc.py:51-55`
- **Existing test:** `test_validation.py::TestValidateToc::test_unknown_target_warns` — asserts `is_valid is True`.
- **Why existing test misses it:** The test explicitly validates that unknown targets only produce warnings. But the review requirement states: "无法解析的内部目标应导致失败".
- **Expected behavior:** If a TOC node's href points to a non-existent file or fragment, the validation should fail (error), not just warn.
- **Actual behavior:** Unknown targets produce warnings, and `is_valid` remains `True`. The fix workflow will write a TOC with broken links.
- **Proposed failing test:** Create a TOC with a node pointing to a non-existent file, assert `validate_toc` returns `is_valid is False`.
- **Recommended fix direction:** Change `add_warning` to `add_error` for hrefs that don't exist in manifest/spine and aren't in available candidates.

---

## F11 — `fix()` post-write validation only checks preflight, not structure

- **Severity:** MEDIUM
- **Category:** test-gap / correctness
- **Location:** `src/epub_toc_fixer/repair/service.py:256-260`
- **Existing test:** None that verifies post-write structural validation.
- **Why existing test misses it:** No test checks whether the output EPUB's nav/NCX is actually parseable and contains valid links after writing.
- **Expected behavior:** After writing, the fix workflow should re-read the output, parse nav/NCX, verify hrefs resolve to real files with real fragments.
- **Actual behavior:** Only `preflight_check` (ZIP safety) is run on the output. No structural validation, no link validation, no fragment validation.
- **Proposed failing test:** Create an EPUB where the fix produces a nav with a broken href, verify the post-write validation catches it.
- **Recommended fix direction:** After writing, re-read the structure, run `validate_toc` and `validate_links` on the output, and fail if issues are found.

---

## F12 — `test_get_config_exposes_no_secrets` has hardcoded provider allowlist

- **Severity:** LOW
- **Category:** test-gap
- **Location:** `tests/e2e/test_security_and_e2e.py:710`
- **Existing test:** This IS the failing test.
- **Why existing test misses it:** The test hardcodes `("off", "openai", "ollama")` but the actual config returns `"openai-compatible"` which is a valid provider. The test is wrong, not the product.
- **Expected behavior:** The test should accept any valid provider name, or check that the key is masked rather than checking the provider name.
- **Actual behavior:** Test fails because the allowlist is incomplete.
- **Proposed failing test:** N/A — fix the existing test to check `ai_api_key_masked` doesn't contain the actual key value.
- **Recommended fix direction:** Replace the provider name check with a check that `ai_api_key_masked` is masked (contains `*` or is empty).

---

## F13 — Symlink detection only checks one external_attr value

- **Severity:** LOW
- **Category:** security
- **Location:** `src/epub_toc_fixer/adapters/epub/ebooklib_backend.py:256`
- **Existing test:** `test_zip_security.py` — no symlink test.
- **Why existing test misses it:** No test creates a ZIP with symlink entries.
- **Expected behavior:** All symlink indicators should be caught (Unix symlinks typically have `external_attr >> 16 == 0xA1FF` or `0x21FF`, Windows symlinks have different markers).
- **Actual behavior:** Only checks `== 0xA1FF`. Other symlink types (e.g., `0x21FF` for some tools, or `0xED` in the version-made-by field) are not caught.
- **Proposed failing test:** Create a ZIP with a symlink entry using a different external_attr value, verify preflight rejects it.
- **Recommended fix direction:** Check for symlink by examining the Unix mode in the high 16 bits: `(external_attr >> 16) & 0xF000 == 0xA000`.

---

## F14 — `resolve_toc_href` doesn't relativize href relative to nav/NCX location

- **Severity:** MEDIUM
- **Category:** EPUB-spec / correctness
- **Location:** `src/epub_toc_fixer/utils/xml_utils.py:25-44`
- **Existing test:** `test_regression_and_e2e.py::TestSharedXmlUtilsRegression::test_resolve_toc_href_from_target_map` — only checks simple cases.
- **Why existing test misses it:** Tests use flat directory structures. No test has nav.xhtml in a different directory than the OPF or content documents.
- **Expected behavior:** hrefs in nav.xhtml should be relative to the nav.xhtml file's location, not the OPF location.
- **Actual behavior:** `resolve_toc_href` returns `candidate.document_href` which is relative to the OPF. If nav.xhtml is in `OEBPS/nav/nav.xhtml` and content is in `OEBPS/Text/ch1.xhtml`, the href should be `../Text/ch1.xhtml`, not `Text/ch1.xhtml`.
- **Proposed failing test:** Create EPUB with nav in subdirectory, verify output nav hrefs are relative to nav location.
- **Recommended fix direction:** Use `utils.href.relativize()` to compute the path from `base_href` (nav location) to the target.

---

## F15 — `write_epub` doesn't preserve ZIP comment

- **Severity:** LOW
- **Category:** EPUB-spec
- **Location:** `src/epub_toc_fixer/adapters/epub/ebooklib_backend.py:148-185`
- **Existing test:** None.
- **Why existing test misses it:** No test checks ZIP comment preservation.
- **Expected behavior:** The output ZIP should retain the original ZIP comment (if any).
- **Actual behavior:** `zipfile.ZipFile(temp_output, "w")` creates a new ZIP with no comment.
- **Proposed failing test:** Create EPUB with a ZIP comment, run fix, assert comment is preserved.
- **Recommended fix direction:** Read `zf_in.comment` and set `zf_out.comment` before writing.

---

## F16 — Missing nav/NCX cannot actually be repaired

- **Severity:** BLOCKER
- **Category:** correctness / EPUB-spec / API-contract
- **Location:** `RepairService._generate_modified_entries` (`src/epub_toc_fixer/repair/service.py:339-357`)
- **Existing test:** None that constructs an EPUB without nav/NCX and verifies repair.
- **Why existing test misses it:** All existing fixtures (`sample_epub3_path`, `sample_epub2_path`) include valid nav/NCX. The `make_epub_missing_nav` fixture in `test_mock_scenarios.py` has a nav item pointing to a non-existent file, but the test only checks that inspect doesn't crash — it doesn't verify that `fix()` creates a new nav.
- **Minimal reproduction:**
  ```python
  # Create EPUB3 with OPF that has NO nav property in manifest
  # Call fix()
  # Expected: new nav.xhtml is created, OPF manifest updated with nav item
  # Actual: no nav is created, fix may report success without repairing
  ```
- **Expected behavior:**
  - EPUB3 without NavigationDocument → create new nav.xhtml, add manifest item with `properties="nav"`
  - EPUB2 without NcxDocument → create new toc.ncx, add manifest item, set `spine toc="ncx-id"`
  - Output re-read shows `has_nav` or `has_toc_ncx` is True
  - nav/NCX hrefs point to real content files
- **Actual behavior:**
  - `_generate_modified_entries` only writes nav/ncx if `structure.navigation` or `structure.ncx` is not None
  - When navigation is None (missing nav), the method returns an empty `modified` dict
  - No new nav.xhtml is created, no OPF manifest update occurs
  - fix() may still report success because validation passes on the existing (broken) structure
- **Proposed failing test:** See Group 1 test plan — 6 scenarios covering all missing-nav cases.
- **Recommended fix direction:** In `_generate_modified_entries`, detect missing navigation and create new nav.xhtml/toc.ncx from the mechanical TOC. Update OPF manifest (add nav item) and spine (add toc attribute for EPUB2). Parse the new nav/NCX hrefs relative to the nav/NCX location.

---

## Summary by Severity

| Severity | Count | IDs |
|----------|-------|-----|
| BLOCKER  | 3     | F1, F2, F16 |
| HIGH     | 3     | F3, F4, F5 |
| MEDIUM   | 6     | F6, F7, F8, F10, F11, F14 |
| LOW      | 3     | F12, F13, F15 |
| UNCONFIRMED | 1   | F9 |
| **Total**| **16**| |
