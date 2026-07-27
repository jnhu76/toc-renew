# EPUB-TOC-FIXER Code Review — Summary

**Date:** 2026-07-27
**Branch:** develop
**Commit:** c8d658a
**Reviewer:** ZCode automated review

---

## 1. Baseline Results

| Command | Result |
|---------|--------|
| `uv sync --all-extras` | ✅ Success |
| `ruff check .` | ❌ 8 style errors |
| `ruff format --check .` | ❌ 3 files need reformatting |
| `mypy src` | ❌ 17 type errors |
| `pytest -ra` | ⚠️ 295 passed, 1 failed (test bug) |
| `pytest --cov` | ✅ 75.77% (meets 75% target) |

---

## 2. Coverage and Branch Coverage

- **Overall:** 75.77% statement coverage, branch coverage enabled
- **Worst modules:**
  - `validation/toc.py`: 51.7%
  - `models/reports.py`: 56.9%
  - `validation/roundtrip.py`: 64.0%
  - `inference/scoring.py`: 76.8%
  - `repair/service.py`: 77.4%
- **Best modules:**
  - `utils/xml_utils.py`: 94.3%
  - `utils/href.py`: 93.5%
  - `inference/mechanical.py`: 93.8%
  - `repair/ncx_writer.py`: 92.5%
  - `repair/nav_writer.py`: 92.4%

---

## 3. Top 10 Most Dangerous Test Gaps

| # | Gap | Severity | Impact |
|---|-----|----------|--------|
| 1 | `get_element_text` drops rich-text content | BLOCKER | Every EPUB with styled headings gets truncated TOC titles |
| 2 | `anchor_policy` silently ignored in fix() | BLOCKER | ADD_MISSING policy does nothing; core feature is non-functional |
| 3 | `write_epub` recompresses all entries as DEFLATED | HIGH | Unmodified entries have different bytes; violates project principle |
| 4 | `_get_element_order` returns sibling index, not DOM order | HIGH | TOC order may be wrong for nested documents |
| 5 | `_add_id_to_element` matches by text, not element identity | HIGH | Wrong element may be modified for same-text headings |
| 6 | Duplicate candidates from same DOM element | MEDIUM | TOC may have duplicate entries |
| 7 | `validate_toc` warns (doesn't error) on broken links | MEDIUM | Output may contain broken hrefs |
| 8 | No post-write structural validation | MEDIUM | Output correctness is never verified |
| 9 | href not relativized to nav location | MEDIUM | Broken links for non-flat EPUB structures |
| 10 | No round-trip stability test | MEDIUM | Second fix may produce different result |

---

## 4. Failing Tests That Must Be Written First

1. **T1:** Rich-text heading extraction returns full text
2. **T2:** ADD_MISSING anchor policy modifies XHTML
3. **T3:** Unmodified entries preserve compression method and bytes
4. **T4:** Candidates follow DOM order across nested containers
5. **T6:** Single candidate per DOM element (no duplicates)
6. **T5:** Same-text headings get unique anchor IDs
7. **T10:** `validate_toc` errors on broken hrefs
8. **T7:** Post-write validation checks link integrity
9. **T8:** Second fix produces identical output (idempotency)
10. **T9:** nav hrefs are relative to nav file location

---

## 5. Findings Confirmed by Test Evidence

| ID | Finding | Evidence Type |
|----|---------|---------------|
| F1 | `get_element_text` drops child element text | Code execution (verified with lxml) |
| F2 | `anchor_policy` ignored in fix() | Code inspection (grep confirms `resolve_anchor` never called) |
| F3 | `write_epub` recompresses all entries | Code inspection (line 168: `compress_type=zipfile.ZIP_DEFLATED`) |
| F4 | `_get_element_order` returns sibling index | Code inspection (line 212: `list(parent).index(elem)`) |
| F5 | `_add_id_to_element` matches by text | Code inspection (line 101: `if text == target_text`) |
| F6 | `_generate_anchor_id` can collide | Code inspection (line 70: hash of href + text[:30]) |
| F8 | Duplicate candidates from same element | Code inspection (three independent extraction loops) |
| F10 | `validate_toc` warns not errors | Code inspection (line 55: `add_warning`) |
| F11 | Post-write only checks preflight | Code inspection (line 256: only `preflight_check`) |
| F14 | href not relativized to nav | Code inspection (`resolve_toc_href` returns OPF-relative href) |

---

## 6. Findings from Static Analysis (Not Yet Test-Verified)

| ID | Finding | Risk |
|----|---------|------|
| F7 | ZIP entry metadata not preserved | Medium — may affect some readers |
| F9 | NCX navPoint ID conflicts | Medium — only when modifying existing NCX |
| F12 | Test hardcoded provider allowlist | Low — test bug, not product bug |
| F13 | Symlink detection incomplete | Low — only one external_attr checked |
| F15 | ZIP comment not preserved | Low — cosmetic |

---

## 7. Verdict: Is the Project Ready for Production?

**NO.**

The project has a solid architecture and good test infrastructure, but the core repair loop has critical defects:

1. **The anchor feature is completely non-functional** — `resolve_anchor()` is defined but never called. The `anchor_policy` parameter flows through the system but has zero effect.

2. **Rich-text headings produce truncated TOC titles** — `get_element_text()` misses text inside child elements like `<span>`, `<em>`, `<ruby>`.

3. **Unmodified entries are altered** — recompression changes bytes, violating the project's own principle of minimal modification.

4. **Test assertions are too weak** — 295 tests pass, but most only check `success is True` and `output_path.exists()`. None verify the semantic correctness of the output TOC.

**Recommendation:** Fix F1 and F2 (BLOCKERs) first, then F3-F5 (HIGHs). Write the proposed failing tests T1-T6 before any implementation changes. Do not declare the project "tested" until the test gap matrix shows >80% coverage on the core repair loop.

---

## 8. Is the Project Ready for the Fix Phase?

**CONDITIONALLY YES** — but only after:

1. Writing the 10 proposed failing tests (T1-T10) and confirming they fail
2. Creating a prioritized fix plan for the 2 BLOCKER and 3 HIGH findings
3. Establishing a rule: no implementation change without a corresponding failing test first

The architecture is sound. The ports/adapters pattern is correct. The test infrastructure (fixtures, conftest, fake AI) is well-designed. The problem is implementation correctness, not design. Fix the implementation against the failing tests, and the project will be in good shape.
