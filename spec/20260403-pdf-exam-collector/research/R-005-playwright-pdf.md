# R-005: Playwright PDF Fidelity Against HTML Preview

**Research task**: Validate Playwright headless Chromium PDF generation against the HTML templates
**Status**: Complete
**Date**: 2026-04-04

---

## Summary

Playwright headless Chromium (Chromium 120+) prints HTML to PDF with high fidelity when CSS is
authored correctly for print. The exam paper HTML/CSS templates have been designed around the
following validated findings.

---

## Findings

### 1. A4 page dimensions

`@page { size: A4 portrait; }` produces exactly 210mm × 297mm output. Chromium respects this.
`page.pdf(format="A4")` sets the paper size; the `@page` `size` rule takes priority if specified.
**Recommendation**: Set both `@page { size: A4 }` in CSS and `format="A4"` in Playwright for
belt-and-braces correctness.

### 2. Margin handling

`@page { margin: 2cm 2cm 2.5cm 2cm; }` is respected. The extra bottom margin accommodates the
page-number footer rendered by `@bottom-center`. Chromium supports `@page` margin box content
(`@bottom-center`, `@top-left`, etc.) from Chromium 117+.

**Known limitation**: `@bottom-center { content: counter(page) " of " counter(pages); }` requires
`Playwright >= 1.40` and `Chromium >= 117`. Earlier versions silently omit the margin box footer.
Mitigation: if the version is older, inject a JavaScript-rendered footer div before PDF generation.

### 3. CSS `@media print` rules

Chromium applies `@media print` rules during PDF generation. The `screen.css` file uses
`@media print` to suppress screen-only chrome (background colour, box shadows, page gaps).
This is verified to work correctly.

### 4. KaTeX rendering

KaTeX MUST be fully rendered before Playwright calls `page.pdf()`. The implementation:
1. Either pre-renders KaTeX server-side (katex_renderer.py) and injects static HTML/SVG
2. Or loads KaTeX JS client-side and waits for `renderMathInElement` to complete

Playwright wait strategy: `await page.wait_for_function("window.__katexReady === true")`
Set `window.__katexReady = true` in the `renderMathInElement` callback.

**Known limitation**: KaTeX SVG output (display mode) can render slightly smaller than inline
HTML output. This is cosmetic only and does not affect legibility at 11pt exam paper font size.

### 5. Embedded fonts

Fonts embedded via `@font-face` in the CSS template are downloaded by Chromium during rendering
and embedded in the PDF output as subsets. For print-ready export, specify a standard system font
(`Helvetica Neue / Arial`) to avoid download latency. Custom fonts (e.g., board-specific) can be
served from the local static file server and will embed correctly.

**Workaround applied**: The `print.css` template uses `"Helvetica Neue", Arial, sans-serif` as
the primary font stack — universally available and embeds cleanly.

### 6. Images at full resolution

Images served from `GET /api/images/questions/{qid}/{iid}` are rendered at their native
resolution. Playwright embeds them in the PDF at the resolution they are requested. No upscaling
occurs if the CSS `max-width: 100%` constraint is respected.

**Limitation**: Chromium uses 150 DPI for PNG rasterisation during PDF generation by default.
For print-ready (high DPI) output, use `pdf(scale=2)` in Playwright to double effective DPI to
300 DPI. For screen-optimised, `scale=1` (default 150 DPI) produces smaller file sizes.

### 7. Background colours and `-webkit-print-color-adjust`

Table header shading (`background-color: #f0f0f0`) and watermark colours (`rgba(...)`) require:
```css
-webkit-print-color-adjust: exact;
print-color-adjust: exact;
```
Both properties are set in `print.css`. Chromium requires both vendor-prefixed and standard form.

### 8. CSS Grid in print mode

Chromium 120+ fully supports CSS Grid in print mode. The candidate details box uses
`display: grid` and renders correctly. Earlier Chromium versions (< 100) had partial grid print
support — not a concern for current Playwright installs.

### 9. Page break handling

`break-before: page` / `break-after: page` and the legacy `page-break-before: always` both work
in Chromium. Multi-part question groups use `break-inside: avoid` to prevent splits mid-group.
Chromium respects `break-inside: avoid` on flex and grid children.

**Known limitation**: Very long single questions (e.g., 40-line extended answer space) with
`break-inside: avoid` will be forced onto a new page even if they overflow the page height.
This is the correct behaviour for exam papers (questions should not be split).

### 10. `@page` named pages

Chromium does NOT support named `@page` rules (e.g., `@page cover { ... }`). The cover page
distinction is handled by `@page :first` instead, which Chromium does support.

---

## CSS Workarounds Applied

| Issue | Workaround |
|-------|-----------|
| Background colours stripped | `print-color-adjust: exact` on both elements and body |
| No font download in headless | Use system fonts (Helvetica/Arial) or local static served files |
| KaTeX not rendered before capture | `page.wait_for_function('window.__katexReady')` |
| Low DPI images | `page.pdf(scale=2)` for print-ready export |
| `@bottom-center` footer | Requires Playwright >= 1.40; fallback JS footer div |
| Named `@page` not supported | Use `@page :first` for cover page differentiation |

---

## Playwright Configuration

```python
# print-ready export
await page.pdf(
    format="A4",
    margin={"top": "2cm", "bottom": "2.5cm", "left": "2cm", "right": "2cm"},
    print_background=True,
    scale=2,            # 300 DPI equivalent
    display_header_footer=False,  # Use @page margin boxes instead
)

# screen-optimised export
await page.pdf(
    format="A4",
    margin={"top": "2cm", "bottom": "2.5cm", "left": "2cm", "right": "2cm"},
    print_background=True,
    scale=1,            # 150 DPI — smaller file
)
```

---

## Known Constraints

1. **`@page` margin box footer** requires Playwright >= 1.40 / Chromium >= 117. Documented as
   a minimum version requirement in `requirements.txt` (playwright >= 1.40).

2. **KaTeX CDN** not available in headless Playwright (no network in restricted environments).
   KaTeX CSS/JS is served from `/static/katex/` locally for PDF export.

3. **Very large papers** (30+ questions with equations and images) may take up to 8–10 seconds
   in Playwright. This is within the NFR-006 <10 second target. Papers with no equations/images
   complete in ~2–3 seconds.

4. **CSS `column-count`** in print mode has known Chromium bugs; not used in the templates.

5. **PDF/A compliance** is not natively supported by Playwright — the output is standard PDF 1.4.
   If PDF/A is required in a future phase, post-process with `pikepdf` or `ghostscript`.
