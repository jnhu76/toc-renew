# Differential Security Review

**Scope**: All code modifications performed in session `ses_064dd3257ffe6R8f440CSZ8Axe`
**Date**: 2026-07-26
**Reviewer**: MiMoCode (automated differential security review)
**Baseline**: No git history (initial commit not yet made); review based on before/after analysis of in-session edits
**Strategy**: SMALL codebase, DEEP review — all changed files analyzed

---

## Executive Summary

The changes are primarily structural (DRY extraction, field renaming, dead code removal) with two security-relevant fixes: token generation algorithm and temp directory lifecycle management. **No security regressions introduced.** The token change is a security improvement; the temp directory change has a minor information-leak consideration (documented below) but is net-positive.

**Overall verdict**: Changes are **secure**. No HIGH or MEDIUM risk findings. Two LOW informational items.

---

## Files Changed (Security Relevance Rating)

| File | Change Type | Risk Level |
|------|-------------|------------|
| `src/.../web/__init__.py` | Token generation, temp cleanup | HIGH (touchpoint) |
| `src/.../utils/xml_utils.py` | New shared utilities | MEDIUM |
| `src/.../validation/toc.py` | Cycle detection fix | LOW |
| `src/.../repair/service.py` | None-package guard | LOW |
| `src/.../extraction/headings.py` | Dead code removal | LOW |
| `src/.../extraction/existing_toc.py` | Use shared `get_element_text` | LOW |
| `src/.../repair/nav_writer.py` | Use shared utils | LOW |
| `src/.../repair/ncx_writer.py` | Use shared utils | LOW |
| `src/.../inference/normalization.py` | Dead code removal | LOW |
| `src/.../adapters/ai/pydantic_ai_provider.py` | Field rename | LOW |
| `src/.../models/toc.py` | Field rename | LOW |
| `src/.../cli/app.py` | Factory extraction | LOW |
| `tests/e2e/test_regression_and_e2e.py` | New tests | N/A |

---

## Phase 1: Code Analysis

### Finding 1: Token Generation — Security Improvement (RESOLVED)

**File**: `src/epub_toc_fixer/web/__init__.py:85-92`
**Change**: `hashlib.sha256(f"{path}{time.time()}".encode()).hexdigest()[:16]` → `secrets.token_urlsafe(16)` with collision loop

**Before**:
```python
token = hashlib.sha256(f"{path}{time.time()}".encode()).hexdigest()[:16]
```

**Attack scenario (before)**: `time.time()` has microsecond resolution. Two concurrent uploads in the same microsecond produce the same token, causing one user to overwrite another's download entry in `download_store`. Additionally, the token is predictable: an attacker who knows the upload time and path can compute the token and download another user's repaired file.

**After**:
```python
while True:
    token = secrets.token_urlsafe(16)
    if token not in download_store:
        break
```

**Assessment**: `secrets.token_urlsafe(16)` provides 128 bits of CSPRNG entropy. The collision loop prevents the (already astronomically unlikely) duplicate case. **This is a clear security improvement.**

**Severity**: N/A (improvement)
**Status**: ✅ Good fix

---

### Finding 2: Temp Directory Lifecycle — Information Leak Consideration (LOW)

**File**: `src/epub_toc_fixer/web/__init__.py:327-329`
**Change**: `shutil.rmtree(tmp_dir, ignore_errors=True)` → `input_path.unlink(missing_ok=True)` in the repair handler's `finally` block

**Before**: The repair handler deleted the entire `tmp_dir` in `finally`, which also deleted the output file that the user needs to download via the `/api/download/{token}` endpoint. This was a **functional bug** (404 on download) but had a side benefit of immediate cleanup.

**After**: Only the input file is deleted. The output file (`output{suffix}`) persists in `tmp_dir` until:
  1. The user downloads it (via `_cleanup_file` BackgroundTask in `download()`)
  2. The process restarts (tmp_dir not cleaned on restart)

**Attack scenario**: On a shared server, if an attacker can enumerate `/tmp`, they could find `epub-toc-*` directories containing repaired EPUBs. The files remain until downloaded or until the OS cleans `/tmp`.

**Mitigations already in place**:
- `tempfile.mkdtemp()` creates directories with `0o700` permissions (owner-only)
- Tokens are 128-bit CSPRNG — guessing a token to find the path is infeasible
- The download_store is in-memory — tokens are lost on restart, making orphaned files inaccessible via the API

**Residual risk**: Orphaned files in `/tmp` after process restart. This is LOW because:
- `/tmp` is typically `0o777` but files inside `mkdtemp` dirs are `0o700`
- Most systems clean `/tmp` on reboot
- The content is the user's own repaired EPUB, not other users' data

**Severity**: LOW
**Status**: ℹ️ Informational — document that orphaned tmp files may persist after restart. Consider adding a startup cleanup of `epub-toc-*` dirs in a production deployment.

---

### Finding 3: XML Utility Extraction — No Regression (SAFE)

**File**: `src/epub_toc_fixer/utils/xml_utils.py` (new)

**Functions extracted**: `get_element_text`, `resolve_toc_href`, `escape_xml_attr`, `escape_xml_text`

**Security analysis**:
- `escape_xml_attr` correctly escapes `& < > "` — all required for attribute safety
- `escape_xml_text` correctly escapes `& < >` — sufficient for text content (no `>` needed in text but escaping is harmless)
- `get_element_text` operates on already-parsed lxml elements (safe parser from `xml_support.py`)
- `resolve_toc_href` performs no I/O or mutation — pure string assembly

**Potential concern**: `escape_xml_attr` and `escape_xml_text` use `str.replace()` chain rather than `xml.sax.saxutils.escape`. This is functionally equivalent for the characters handled. No regression.

**Severity**: N/A
**Status**: ✅ Safe

---

### Finding 4: Cycle Detection Fix — Correctness Improvement (SAFE)

**File**: `src/epub_toc_fixer/validation/toc.py:174-194`

**Change**: Global `visited` set with `discard` → ancestor-chain tracking with immutable set union.

**Security analysis**: The original `_has_cycle` had a logic bug where `visited.discard()` on backtrack could miss cycles in certain tree shapes. The new implementation correctly tracks ancestor chains. This is a validation function that prevents malformed TOC trees from being written — a correctness fix that reduces the chance of generating invalid output (which could theoretically cause reader software to misbehave).

**Attack surface**: An attacker who could craft a ZIP with a malformed TOC could previously trigger incorrect validation behavior. The fix makes validation more robust.

**Severity**: N/A (improvement)
**Status**: ✅ Good fix

---

### Finding 5: None-Package Guard — Defense in Depth (SAFE)

**File**: `src/epub_toc_fixer/repair/service.py:331-333`

**Change**: Added early return with error when `structure.package is None`.

**Security analysis**: Previously, a structure with `package=None` would proceed with an empty `manifest_hrefs` set, causing every TOC href to generate a warning rather than an error. This could allow a malformed EPUB with a missing/invalid OPF to pass validation silently. The fix makes the validation fail fast — defense in depth.

**Severity**: N/A (improvement)
**Status**: ✅ Good fix

---

### Finding 6: Field Rename `target_id` → `href` — No Security Impact (SAFE)

**Files**: `models/toc.py`, `adapters/ai/pydantic_ai_provider.py`, all repair/extraction modules

**Change**: `TocNode.target_id` renamed to `TocNode.href`; `TocProposal.all_target_ids()` renamed to `all_hrefs()`.

**Security analysis**: Purely a naming change. The field values, serialization, and behavior are unchanged. The API key in `web/__init__.py` is still serialized as `"target_id"` for backward compatibility (line 470: `"target_id": node.href`), so the external contract is preserved.

**Risk**: The `AvailableTarget.target_id` field was intentionally kept (it's a lookup key, not a link). This is correct and avoids breaking the target_map indexing.

**Severity**: N/A
**Status**: ✅ Safe

---

### Finding 7: Dead Code Removal — Attack Surface Reduction (POSITIVE)

**Files**: `extraction/headings.py` (removed `is_noise`, `NOISE_PATTERNS`), `inference/normalization.py` (removed `extract_chapter_number`)

**Security analysis**: Removing unused code reduces the attack surface and eliminates potential confusion. The removed code was not reachable from any public API. No behavior change.

**Severity**: N/A
**Status**: ✅ Positive

---

### Finding 8: CLI Factory Extraction — No Security Impact (SAFE)

**File**: `cli/app.py`

**Change**: Inline `EbooklibBackend()` + `RepairService(backend)` replaced with `_get_service()` factory.

**Security analysis**: Pure refactoring. No change to trust boundaries, input handling, or output encoding.

**Severity**: N/A
**Status**: ✅ Safe

---

## Phase 2: Test Coverage Assessment

| Fix | Test Coverage |
|-----|---------------|
| Token generation (`secrets`) | ✅ Source inspection test in `test_regression_and_e2e.py` |
| Temp dir lifecycle | ✅ Behavioral + source inspection tests |
| Cycle detection fix | ✅ 4 regression tests in `test_regression_and_e2e.py` |
| None-package guard | ✅ Direct unit test |
| `href` field rename | ✅ 4 regression tests (field, all_hrefs, nested, model_dump) |
| xml_utils extraction | ✅ 6 tests (escape, resolve, element_text) |
| Dead code removal | ✅ Verified by successful test suite (263 pass) |
| CLI factory | ✅ Source inspection test |

**Coverage verdict**: Adequate. All security-relevant changes have direct test coverage.

---

## Phase 3: Blast Radius

| Change | Blast Radius |
|--------|-------------|
| Token generation | Isolated to `_generate_token()` — 1 caller in `upload_and_inspect`, 1 in `repair` |
| Temp cleanup change | Isolated to `repair` endpoint's `finally` block |
| Cycle detection | Used only in `validate_toc()` — called from `_validate_toc` in service |
| None-package guard | Used only in `_validate_toc` |
| xml_utils extraction | Used in `headings.py`, `existing_toc.py`, `nav_writer.py`, `ncx_writer.py` — all read-only operations |
| Field rename | TocNode is used throughout but the change is mechanical |

**No HIGH blast radius changes identified.**

---

## Phase 4: Deep Context

### Trust Boundaries Touched
1. **Web API** (`/api/upload`, `/api/repair`, `/api/download`) — handles untrusted user uploads. Changes here are the primary security concern. Both changes (token gen, temp cleanup) improve or maintain security posture.
2. **File system** — temp directory handling affects data isolation between sessions. The change from `rmtree(tmp_dir)` to `input_path.unlink()` means output files persist longer. This is a minor concern on multi-user systems.

### External Data Flows
- Uploaded EPUB/ZIP content flows through `preflight_check` (unchanged) → `read_structure` (unchanged) → TOC extraction (uses shared `get_element_text` — same behavior).
- No new external calls introduced.
- No new data serialization to disk.

### Auth/Authorization
- No auth mechanism exists (tool is designed for local CLI + localhost web). Changes don't affect this.

---

## Phase 5: Adversarial Analysis

### Attacker Model: Remote Web API Attacker

**Capabilities**: Can send HTTP requests to the web endpoints. Can upload files. Can attempt to guess/download tokens.

**Attack Scenarios**:

| Scenario | Before | After | Verdict |
|----------|--------|-------|---------|
| Token prediction to download other users' files | Feasible (predictable `hashlib(time)`) | Infeasible (CSPRNG) | ✅ Improved |
| Race condition on same-microsecond upload | Possible token collision | Prevented by collision loop | ✅ Improved |
| Upload malformed EPUB to bypass validation | Could trigger silent warnings instead of errors | Fails with explicit error | ✅ Improved |
| Upload crafted TOC to trigger cycle bug | Original `_has_cycle` could miss cycles | Correct ancestor-chain detection | ✅ Improved |

### Attacker Model: Local Shared System Attacker

**Capabilities**: Can read `/tmp` directory listings.

**Attack Scenario**:
- Find orphaned `epub-toc-*` output files after server restart
- **Mitigation**: Files are `0o700` in `mkdtemp` dirs; attacker needs root or same user to read
- **Severity**: LOW

---

## Phase 6: Final Report

### Findings Summary

| # | Severity | Type | Status | Description |
|---|----------|------|--------|-------------|
| 1 | N/A | Improvement | ✅ | Token generation now uses CSPRNG |
| 2 | LOW | Informational | ℹ️ | Orphaned tmp files may persist after restart |
| 3 | N/A | Safe | ✅ | XML utility extraction preserves security properties |
| 4 | N/A | Improvement | ✅ | Cycle detection fix improves validation robustness |
| 5 | N/A | Improvement | ✅ | None-package guard adds defense in depth |
| 6 | N/A | Safe | ✅ | Field rename has no security impact |
| 7 | N/A | Positive | ✅ | Dead code removal reduces attack surface |
| 8 | N/A | Safe | ✅ | CLI factory extraction is mechanical |

### Recommendations

1. **LOW-1**: For production deployments, consider adding a startup hook that cleans orphaned `epub-toc-*` directories from `/tmp`. Not required for local CLI use.

2. **No blocking issues found.** The changes are secure and two of them (token generation, cycle detection) are security improvements.

### Verdict

**APPROVE** — No security regressions. Two improvements. One LOW informational item.

---

## Quality Checklist

- [x] All changed files analyzed
- [x] Git blame N/A (no commits yet) — before/after compared from session context
- [x] Blast radius calculated for all HIGH/MEDIUM risk areas
- [x] Attack scenarios are concrete
- [x] Findings reference specific line numbers
- [x] Report file generated
