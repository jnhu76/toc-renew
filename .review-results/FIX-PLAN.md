# Fix Plan

**Date:** 2026-07-27
**Baseline:** c8d658a, 295 tests pass, 75.77% coverage

## Findings Summary

| ID | Severity | Description | Group |
|----|----------|-------------|-------|
| F16 | BLOCKER | Missing nav/NCX cannot be repaired | 1 |
| F1  | BLOCKER | `get_element_text` drops rich-text content | 2 |
| F2  | BLOCKER | `anchor_policy` silently ignored | 3 |
| F3  | HIGH | ZIP entries don't preserve compression/metadata | 6 |
| F4  | HIGH | `_get_element_order` returns sibling index, not DOM order | 2 |
| F5  | HIGH | `_add_id_to_element` matches by text, not element identity | 3 |
| F6  | MEDIUM | `_generate_anchor_id` can collide | 3 |
| F7  | MEDIUM | ZIP entry metadata not preserved | 6 |
| F8  | MEDIUM | Duplicate candidates from same DOM element | 2 |
| F10 | MEDIUM | `validate_toc` warns instead of errors on broken links | 4 |
| F11 | MEDIUM | No post-write structural validation | 5 |
| F14 | MEDIUM | href not relativized to nav location | 4 |
| F12 | LOW | Test hardcoded provider allowlist | cleanup |
| F13 | LOW | Symlink detection incomplete | cleanup |
| F15 | LOW | ZIP comment not preserved | 6 |
| F9  | UNCONFIRMED | NCX navPoint ID conflicts (likely false positive) | — |

## Fix Groups

### Group 1: Missing nav/NCX repair (F16)
- Write 6 failing tests for each missing-nav scenario
- Implement: create nav.xhtml/toc.ncx when missing, update OPF manifest/spine
- Commit: `test: cover missing EPUB navigation repair` + `fix: create missing nav and NCX with OPF updates`

### Group 2: Unified candidate extraction (F1, F4, F8)
- Write failing tests for rich-text, DOM order, deduplication
- Refactor: single depth-first traversal, stable locator, full text extraction
- Commit: `test: cover heading text order and deduplication` + `fix: extract heading candidates in one DOM traversal`

### Group 3: AnchorPolicy wiring (F2, F5, F6)
- Write end-to-end failing tests for PRESERVE and ADD_MISSING
- Implement: wire `resolve_anchor` into fix workflow, use stable locators, check existing IDs
- Commit: `test: cover add-missing anchor workflow` + `fix: wire anchor policy into EPUB repair`

### Group 4: href and strict validation (F10, F14)
- Write failing tests for non-flat EPUB href resolution
- Implement: `validate_toc(strict=...)`, href relativization to nav location
- Commit: `test: cover href resolution and strict validation` + `fix: relativize hrefs and add strict TOC validation`

### Group 5: Post-write validation (F11)
- Write failing test with corrupting backend
- Implement: reopen output, validate structure, reject on corruption
- Commit: `test: require post-write structural validation` + `fix: reopen and validate repaired EPUB`

### Group 6: ZIP fidelity (F3, F7, F15)
- Write failing tests for compression/metadata preservation
- Implement: preserve ZipInfo attributes for unmodified entries
- Commit: `test: verify ZIP entry metadata preservation` + `fix: preserve ZIP entry metadata for unmodified entries`

### Group 7: Idempotency
- Write failing tests for second-fix stability
- Implement: ensure normalized nav/NCX is stable, no duplicate anchors
- Commit: `test: verify fix idempotency` + `fix: ensure stable idempotent repair`

### Low-priority cleanup
- Fix test allowlist bug (F12)
- Fix ruff 8 errors, format 3 files
- Fix mypy 17 errors
- Improve symlink detection (F13)
- Separate commit: `chore: lint, type, and test cleanup`

## Execution Order Rationale

1. Group 1 first because missing-nav repair is a BLOCKER — the tool cannot handle the most common real-world case (EPUBs with broken/missing navigation)
2. Group 2 second because correct candidate extraction is foundational for everything else
3. Group 3 third because anchor wiring depends on stable locators from Group 2
4. Group 4 fourth because correct href resolution is needed for valid output
5. Group 5 fifth because post-write validation catches all output defects
6. Group 6 sixth because ZIP fidelity is about preservation, not correctness
7. Group 7 last because idempotency requires all other fixes to be stable
