# Changelog

All notable changes to EPUB-TOC-FIXER will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Missing nav/NCX repair: create nav.xhtml/toc.ncx when absent, with OPF manifest/spine updates
- Unified heading candidate extraction: single depth-first DOM traversal
- Rich-text heading text extraction using `itertext()` for full inline text coverage
- Stable element locators (`tag:ordinal`) for precise heading identification
- AnchorPolicy.ADD_MISSING: deterministic, unique ID generation with conflict checking
- Strict TOC validation mode (`validate_toc(strict=True)`) for final output verification
- `validate_final_toc()` for post-write structural validation
- href relativization relative to nav/NCX file location (POSIX path logic)
- Post-write validation: re-reads output, re-extracts TOC, rejects corrupted files
- ZIP entry compression preservation for unmodified entries
- 40 new integration tests covering all core repair scenarios

### Fixed

- F16: EPUB3 without NavigationDocument now creates nav.xhtml with OPF manifest item
- F16: EPUB2 without NcxDocument now creates toc.ncx with OPF manifest item and spine toc attribute
- F1: `get_element_text()` now returns full text including child elements (e.g. `<span>` inside `<h1>`)
- F2: `anchor_policy` parameter now wired into fix workflow (was silently ignored)
- F3: Unmodified ZIP entries preserve original `compress_type`
- F4: `document_order` now uses global DOM ordinal (was local sibling index)
- F5: Anchor element identification uses stable locator (was fragile text matching)
- F6: Anchor ID generation uses locator + document_order, checks existing IDs for uniqueness
- F8: Single DOM traversal prevents duplicate candidates from same element
- F10: `validate_toc(strict=True)` rejects broken links as errors
- F11: Post-write validation re-reads output and rejects corrupted nav/NCX
- F12: Config endpoint test now checks API key masking (was hardcoded provider allowlist)
- F13: Symlink detection uses `stat.S_ISLNK()` (was single magic number check)
- F14: nav/NCX hrefs computed relative to nav/NCX location, not OPF or ZIP root

### Security

- Symlink detection improved to catch all Unix symlink modes via `stat.S_ISLNK()`
- `javascript:` and `data:` URLs always rejected in TOC validation

### Documentation

- Added `docs/OPERATING-WORKFLOW.md` with full operating and iteration workflow
- Added `.review-results/` directory with review findings and fix results
- Updated README with current project status

### Known Limitations

- ZIP entry `date_time`, `external_attr`, `extra`, and entry comment are not preserved
- ZIP comment is not preserved
- Non-flat EPUBs with `../` in manifest hrefs may not resolve correctly
- Ruby/注音 text extraction includes base text only (annotations in `<rt>` are included via `itext()`)
- AI reconciler output is validated post-write but not pre-write
- EPUBCheck requires Java and is optional

## [0.1.0-alpha.1] - 2026-07-27

### Added

- Initial project setup
- EPUB 2/3 inspection, planning, and repair
- CLI with `inspect`, `plan`, `fix`, `validate`, `diff`, `tui`, `serve` subcommands
- Deterministic mechanical TOC generation
- AI-powered TOC optimization (OpenAI, Ollama, OpenAI-compatible)
- ZIP preflight security checks
- XML external entity protection
- Read-only source EPUB (output writes to new file)
