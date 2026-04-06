"""
services/export — HTML-first export engine.

Modules:
  preview_renderer   — render PaperBuild -> HTML (Jinja2 templates)
  pdf_renderer       — render HTML -> PDF (Playwright headless Chromium)
  docx_exporter      — render HTML -> DOCX (pandoc / html-docx-js)
  json_exporter      — serialise PaperBuild to JSON
  katex_renderer     — server-side KaTeX LaTeX -> HTML/SVG
  watermark          — CSS watermark injection
  cover_page         — cover page HTML rendering
  zip_packer         — ZIP packing of multi-format exports
"""
