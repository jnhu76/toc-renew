# Test Gap Matrix

Maps each review requirement (from the prompt) to existing test coverage.

Legend: ✅ = covered, ⚠️ = partially covered, ❌ = not covered

---

## A. Missing navigation files

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| EPUB 3: no nav manifest item | ❌ | No test constructs this |
| EPUB 3: nav item exists but file missing | ⚠️ | `test_missing_nav_repair` covers inspect but not full fix verification |
| EPUB 3: nav exists but no `epub:type="toc"` | ❌ | No test |
| EPUB 2: no toc.ncx | ❌ | No test |
| EPUB 2: manifest has NCX item but file missing | ❌ | No test |
| EPUB 2: spine missing/wrong `toc` attribute | ❌ | No test |

## B. Anchor policy

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| PRESERVE semantics defined | ⚠️ | Unit test exists but fix workflow ignores it |
| ADD_MISSING generates stable, legal, unique IDs | ⚠️ | Unit test for ID generation exists, but no integration test verifies XHTML modification |
| XHTML is deterministically modified | ❌ | No test verifies output XHTML has new IDs |
| nav/NCX fragment points to generated ID | ❌ | No test |
| Second run doesn't duplicate IDs | ❌ | No test |
| Same-text headings get unique IDs | ❌ | No test (F6) |
| Chinese/spaces/punctuation in IDs | ❌ | No test |

## C. DOM order

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| Candidates follow DOM order | ❌ | `_get_element_order` returns sibling index, not DOM order (F4) |
| Nested containers | ❌ | No test |
| Multiple same sibling index | ❌ | No test |
| Mixed heading levels | ❌ | No test |

## D. Rich-text headings

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| `<h1><span>X</span> Y</h1>` → "X Y" | ❌ | `get_element_text` returns "Y" only (F1) |
| HTML entities | ❌ | No test |
| CDATA | ❌ | No test |
| `<br/>` | ❌ | No test |
| ruby/注音 | ❌ | No test |
| Deep nested spans | ❌ | No test |
| tail text | ❌ | No test |

## E. Duplicate candidates

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| h1 + class + epub:type on same element | ❌ | No test (F8) |
| Single candidate per DOM element | ❌ | No test |
| Source info preserved | ❌ | No test |

## F. href and relative paths

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| OPF in subdirectory | ⚠️ | `test_targets.py` covers resolve but not end-to-end |
| nav in different dir than OPF | ❌ | No test (F14) |
| manifest href uses `../` | ⚠️ | Unit test exists but not in fix workflow |
| fragment | ⚠️ | Basic coverage |
| URL-encoded filenames | ⚠️ | `test_targets.py` covers encode/decode |
| Space/Chinese filenames | ⚠️ | `test_targets.py` covers |
| `./` and `../` | ⚠️ | `test_targets.py` covers |

## G. Output link validation

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| Non-existent XHTML | ❌ | `validate_toc` warns but doesn't error (F10) |
| Fragment doesn't exist | ❌ | No test |
| Fragment duplicate | ❌ | No test |
| Points to image/CSS/font | ❌ | No test |
| Points outside ZIP | ❌ | No test |
| `javascript:`, `data:`, HTTP | ❌ | No test |
| Empty href | ⚠️ | `validate_toc` catches but only as error (not tested in integration) |
| `#fragment` only | ❌ | No test |
| AI returns malicious href | ❌ | Fake reconciler never returns invalid href |

## H. Post-write verification

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| ZIP safety preflight | ✅ | `preflight_check` runs on output |
| Re-read structure | ⚠️ | Round-trip tests re-read but don't validate |
| OPF consistency | ❌ | No post-write OPF validation |
| nav/NCX parse | ❌ | No post-write nav/NCX parsing |
| href and fragment validation | ❌ | No post-write link validation (F11) |
| Modified scope verification | ❌ | No test |
| EPUBCheck | ⚠️ | Only when available, not in CI |

## I. ZIP and security boundaries

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| Multiple symlink modes | ❌ | Only one external_attr checked (F13) |
| Encrypted entry | ❌ | No test |
| Compression ratio boundary | ❌ | No test |
| Single entry size boundary | ❌ | No test |
| Total size boundary | ❌ | No test |
| Entry count boundary | ❌ | No test |
| Windows backslash traversal | ❌ | No test |
| UNC path | ❌ | No test |
| Case conflict | ⚠️ | `preflight_check` warns but no test |
| Unicode normalization conflict | ❌ | No test |
| Empty filename | ❌ | No test |
| Missing mimetype | ✅ | Covered |
| Wrong mimetype content | ❌ | No test |
| mimetype not first | ❌ | No test |
| mimetype compressed | ❌ | No test |
| Missing container.xml | ❌ | No test |
| container.xml points to missing OPF | ❌ | No test |
| Multiple rootfile | ❌ | No test |
| XXE/DTD/XInclude | ⚠️ | `test_xml_support` covers parser but not integration |

## J. Round-trip and minimal modification

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| SHA-256 of all entries before/after | ⚠️ | `test_chapter_content_preserved` checks 2 files |
| Only expected entries change | ❌ | No comprehensive test |
| ZIP entry count preserved | ❌ | No test |
| No lost ZIP comment/attributes | ❌ | No test (F7, F15) |
| Second fix is stable | ❌ | No test |

## K. CLI behavior

| Scenario | Existing Test | Gap |
|----------|---------------|-----|
| validate rejects safe-ZIP-as-EPUB | ❌ | No test |
| `--anchor-policy add-missing` changes behavior | ❌ | Test passes but doesn't verify behavior change (F2) |
| `--ai always` fails without provider | ⚠️ | Only tests with fake provider |
| JSON output is valid | ❌ | No CLI JSON test |
| Exit codes match docs | ⚠️ | Partial coverage |
| Output exists but validation fails | ❌ | No test |
| Same input/output path | ✅ | `test_fix_no_overwrite_input` |

---

## Coverage Summary

| Category | Total Requirements | Covered | Partial | Gap |
|----------|-------------------|---------|---------|-----|
| A. Missing nav | 6 | 0 | 1 | 5 |
| B. Anchor policy | 8 | 0 | 3 | 5 |
| C. DOM order | 4 | 0 | 0 | 4 |
| D. Rich-text | 7 | 0 | 0 | 7 |
| E. Duplicate candidates | 3 | 0 | 0 | 3 |
| F. href/paths | 8 | 0 | 5 | 3 |
| G. Link validation | 10 | 0 | 1 | 9 |
| H. Post-write | 7 | 1 | 3 | 3 |
| I. ZIP/security | 18 | 1 | 2 | 15 |
| J. Round-trip | 5 | 0 | 1 | 4 |
| K. CLI | 7 | 1 | 2 | 4 |
| **TOTAL** | **83** | **3** | **18** | **62** |

**Overall: 3.6% fully covered, 21.7% partially covered, 74.7% not covered.**
