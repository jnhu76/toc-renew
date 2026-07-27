# Remaining Risks

## Open Findings

### F7 — ZIP metadata (partial)
- **Status:** `compress_type` preserved, but `date_time`, `external_attr`, `extra`, entry comment not preserved
- **Risk:** Low — some EPUB readers may expect original timestamps
- **Mitigation:** Could be added by copying ZipInfo attributes in `write_epub`

### F15 — ZIP comment not preserved
- **Status:** Not addressed
- **Risk:** Very low — ZIP comments are rarely used in EPUBs
- **Mitigation:** Add `zf_out.comment = zf_in.comment` in `write_epub`

## Known Limitations

1. **AI reconciler validation:** The fake reconciler never returns invalid hrefs. A real AI could return malicious hrefs. The deterministic validation layer (`validate_final_toc`) would catch them post-write, but the AI's output would be rejected before being written. Consider adding pre-write validation of AI output.

2. **Non-flat EPUB with `../` in manifest hrefs:** The backend's `read_structure` doesn't normalize paths like `OEBPS/package/../nav/nav.xhtml`. This means deeply nested EPUBs with `../` in manifest hrefs may not work correctly. The test for F14 uses a flat structure to avoid this.

3. **Ruby/注音 text extraction:** The `itertext()` approach handles ruby text but doesn't distinguish between base text and ruby annotations. For `<ruby>漢<rt>かん</rt>字</rt>`, the result is `"漢字"` (base text only, since `<rt>` text is in a child element). This may or may not be desired.

4. **EPUB2 with `../` in NCX content src:** Similar to #2, NCX files with relative paths using `../` may not resolve correctly.

5. **Mutation testing not performed:** The review recommended mutation testing on core modules. This was not done. Some edge cases may still be untested.

## Coverage Gaps

Modules with < 70% coverage:
- `validation/toc.py`: 57.3% (strict mode and `validate_final_toc` partially covered)
- `models/reports.py`: 56.9% (serialization edge cases)
- `validation/roundtrip.py`: 64.0% (not directly used in fix workflow)
- `adapters/validation/epubcheck.py`: 31.9% (external tool, requires Java)
- `server.py`: 0.0% (excluded from coverage target)
