"""
app/services/crawler — Board adapter crawling subsystem.

Modules:
  robots_handler    — Fetch, parse, and cache robots.txt per domain
  base_adapter      — Abstract base class for all board adapters
  deduplication     — SHA-256 content deduplication
  metadata_extractor — Extract document metadata from filename/content/URL
  aqa_adapter       — AQA-specific board adapter
  ocr_adapter       — OCR-specific board adapter
  anomaly_detector  — Detect structural anomalies between crawl cycles
  scheduler         — Crawl scheduling (weekly full, daily incremental)
  url_patterns      — Compiled URL regex constants per board
"""
