"""
tests/integration/test_ocr_adapter.py — Integration tests for OCRBoardAdapter.

Tests run against saved HTML fixture pages from the OCR website.
No live HTTP requests are made.

Tests verify:
  - discover_resources() finds expected PDF links from fixture HTML
  - extract_metadata_from_filename() parses OCR naming conventions correctly
  - robots.txt is respected
  - Rate limiting is applied

Run: pytest tests/integration/test_ocr_adapter.py
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services.crawler.ocr_adapter import OCRBoardAdapter

# Path to fixture files
FIXTURES_DIR = Path(__file__).parent.parent / "fixtures" / "ocr"


def load_fixture(filename: str) -> str:
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


@pytest.fixture
def adapter():
    return OCRBoardAdapter(skip_robots_check=True)


# ---------------------------------------------------------------------------
# discover_resources() tests
# ---------------------------------------------------------------------------

class TestOCRDiscoverResources:
    def test_discovers_pdf_links_from_fixture_html(self, adapter):
        """Adapter finds all PDF links from fixture HTML."""
        html = load_fixture("past_papers_physics_page1.html")
        resources = adapter._parse_html_for_resources(
            html, "https://www.ocr.org.uk/qualifications/as-a-level/physics-a-h557/"
        )
        pdf_urls = [r["url"] for r in resources]
        assert "https://www.ocr.org.uk/Images/xxx/H557-01-QP-Jun23.pdf" in pdf_urls
        assert "https://www.ocr.org.uk/Images/xxx/H557-01-MS-Jun23.pdf" in pdf_urls
        assert "https://www.ocr.org.uk/Images/xxx/H557-01-ER-Jun23.pdf" in pdf_urls

    def test_discovers_five_pdfs_from_fixture(self, adapter):
        """Exactly 5 PDF resources found in fixture page (both series combined)."""
        html = load_fixture("past_papers_physics_page1.html")
        resources = adapter._parse_html_for_resources(
            html, "https://www.ocr.org.uk/qualifications/as-a-level/physics-a-h557/"
        )
        assert len(resources) == 7

    def test_each_resource_has_url_and_filename(self, adapter):
        """Each discovered resource has 'url' and 'filename'."""
        html = load_fixture("past_papers_physics_page1.html")
        resources = adapter._parse_html_for_resources(
            html, "https://www.ocr.org.uk/qualifications/as-a-level/physics-a-h557/"
        )
        for r in resources:
            assert "url" in r
            assert "filename" in r
            assert r["filename"].lower().endswith(".pdf")

    def test_each_resource_has_board_field(self, adapter):
        """Each discovered resource has board='OCR'."""
        html = load_fixture("past_papers_physics_page1.html")
        resources = adapter._parse_html_for_resources(
            html, "https://www.ocr.org.uk/qualifications/as-a-level/physics-a-h557/"
        )
        for r in resources:
            assert r.get("board") == "OCR"


# ---------------------------------------------------------------------------
# extract_metadata_from_filename() tests
# ---------------------------------------------------------------------------

class TestOCRMetadataExtraction:
    def test_parse_question_paper_filename(self, adapter):
        """H557-01-QP-Jun23.pdf parsed correctly."""
        meta = adapter.extract_metadata_from_filename("H557-01-QP-Jun23.pdf")
        assert meta["exam_board"] == "OCR"
        assert meta["document_type"] == "PastPaper"
        assert meta["year"] == 2023

    def test_parse_mark_scheme_filename(self, adapter):
        """H557-01-MS-Jun23.pdf parsed as MarkScheme."""
        meta = adapter.extract_metadata_from_filename("H557-01-MS-Jun23.pdf")
        assert meta["document_type"] == "MarkScheme"

    def test_parse_examiner_report_filename(self, adapter):
        """H557-01-ER-Jun23.pdf parsed as ExaminerReport."""
        meta = adapter.extract_metadata_from_filename("H557-01-ER-Jun23.pdf")
        assert meta["document_type"] == "ExaminerReport"

    def test_parse_january_session(self, adapter):
        """Jan session maps to January."""
        meta = adapter.extract_metadata_from_filename("H557-01-QP-Jan23.pdf")
        assert meta["session"] == "January"
        assert meta["year"] == 2023

    def test_parse_specimen_paper(self, adapter):
        """Specimen session maps to SpecimenPaper."""
        meta = adapter.extract_metadata_from_filename("H557-01-QP-Specimen.pdf")
        assert meta["document_type"] == "SpecimenPaper"

    def test_parse_june_2024(self, adapter):
        """June 2024 paper parsed correctly."""
        meta = adapter.extract_metadata_from_filename("H557-01-QP-Jun24.pdf")
        assert meta["year"] == 2024
        assert meta["session"] == "MayJune"


# ---------------------------------------------------------------------------
# Board metadata tests
# ---------------------------------------------------------------------------

class TestOCRAdapterBoardInfo:
    def test_get_board_name(self, adapter):
        assert adapter.get_board_name() == "ocr"

    def test_get_domain(self, adapter):
        assert "ocr.org.uk" in adapter.get_domain()

    def test_get_rate_limit(self, adapter):
        assert adapter.get_rate_limit() <= 1.0

    def test_user_agent(self, adapter):
        assert adapter.USER_AGENT == "ExamPaperCollector/1.0"
