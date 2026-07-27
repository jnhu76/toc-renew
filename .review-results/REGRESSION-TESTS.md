# Regression Tests Added

## Test Files Created

| File | Tests | Group |
|------|-------|-------|
| `tests/integration/test_missing_nav_repair.py` | 9 | F16 |
| `tests/integration/test_candidate_extraction.py` | 13 | F1, F4, F8 |
| `tests/integration/test_anchor_policy.py` | 6 | F2, F5, F6 |
| `tests/integration/test_href_and_validation.py` | 5 | F10, F14 |
| `tests/integration/test_post_write_validation.py` | 2 | F11 |
| `tests/integration/test_zip_fidelity.py` | 3 | F3, F7 |
| `tests/integration/test_idempotency.py` | 2 | Idempotency |
| **Total new** | **40** | |

## Test Files Modified

| File | Change |
|------|--------|
| `tests/unit/test_anchors.py` | Updated for new locator-based API |
| `tests/integration/test_service_ai.py` | Updated `_generate_anchor_id` calls |
| `tests/e2e/test_security_and_e2e.py` | Fixed provider allowlist bug |

## Coverage

- **Before:** 295 tests, 75.77% coverage
- **After:** 336 tests, 76.67% coverage
- **New tests:** 40
- **Fixed tests:** 1 (was failing, now passes)
- **Updated tests:** 3 (API changes)
