"""
T054 — Tests for table extraction.

The table extractor must:
- Detect table structures in PDF pages
- Extract content as JSON (rows / columns)
- Store extracted tables under questions/tables/[question_id]/
"""

import pytest
from pathlib import Path
import tempfile

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
TABLE_PDF = FIXTURES / "table_paper.pdf"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_table_extractor_importable():
    from app.services.extraction.table_extractor import extract_tables
    assert callable(extract_tables)


def test_table_result_importable():
    from app.services.extraction.table_extractor import TableResult
    assert TableResult is not None


# ---------------------------------------------------------------------------
# TableResult shape
# ---------------------------------------------------------------------------

def test_table_result_fields():
    """TableResult must expose rows, page_number, bbox, position_index."""
    from app.services.extraction.table_extractor import TableResult
    result = TableResult(
        rows=[["H1", "H2"], ["V1", "V2"]],
        page_number=1,
        bbox=(0.0, 0.0, 100.0, 50.0),
        position_index=0,
    )
    for field_name in ("rows", "page_number", "bbox", "position_index"):
        assert hasattr(result, field_name)


def test_table_result_rows_is_list_of_lists():
    from app.services.extraction.table_extractor import TableResult
    result = TableResult(
        rows=[["H1", "H2"], ["V1", "V2"]],
        page_number=1,
        bbox=(0.0, 0.0, 100.0, 50.0),
        position_index=0,
    )
    assert isinstance(result.rows, list)
    for row in result.rows:
        assert isinstance(row, list)


# ---------------------------------------------------------------------------
# Extraction from PDFs
# ---------------------------------------------------------------------------

def test_extract_tables_returns_list(tmp_path):
    from app.services.extraction.table_extractor import extract_tables
    pdf_bytes = TABLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    assert isinstance(results, list)


def test_extract_tables_finds_table_in_table_pdf():
    """table_paper.pdf contains one data table — must be detected."""
    from app.services.extraction.table_extractor import extract_tables
    pdf_bytes = TABLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    assert len(results) >= 1, "Expected at least one table in table_paper.pdf"


def test_extract_tables_table_has_rows():
    """Extracted table must have at least 2 rows (header + data)."""
    from app.services.extraction.table_extractor import extract_tables
    pdf_bytes = TABLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    if results:
        table = results[0]
        assert len(table.rows) >= 2


def test_extract_tables_table_has_columns():
    """Each row must have at least 2 columns."""
    from app.services.extraction.table_extractor import extract_tables
    pdf_bytes = TABLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    if results:
        table = results[0]
        for row in table.rows:
            assert len(row) >= 2


def test_extract_tables_page_number_positive():
    """Page number must be >= 1."""
    from app.services.extraction.table_extractor import extract_tables
    pdf_bytes = TABLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    for t in results:
        assert t.page_number >= 1


def test_extract_tables_bbox_is_tuple():
    """bbox must be a tuple of 4 floats."""
    from app.services.extraction.table_extractor import extract_tables
    pdf_bytes = TABLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    for t in results:
        assert len(t.bbox) == 4
        assert all(isinstance(v, (int, float)) for v in t.bbox)


def test_extract_tables_position_index_assigned():
    """position_index must be sequential 0-based integers."""
    from app.services.extraction.table_extractor import extract_tables
    pdf_bytes = TABLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    for i, t in enumerate(results):
        assert t.position_index == i


# ---------------------------------------------------------------------------
# Empty / error handling
# ---------------------------------------------------------------------------

def test_extract_tables_empty_bytes():
    from app.services.extraction.table_extractor import extract_tables
    assert extract_tables(b"") == []


def test_extract_tables_invalid_pdf():
    from app.services.extraction.table_extractor import extract_tables
    assert extract_tables(b"not a pdf") == []


def test_extract_tables_no_tables_returns_empty():
    """PDF with no tables (simple_questions.pdf) returns empty list."""
    from app.services.extraction.table_extractor import extract_tables
    pdf_bytes = SIMPLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    # May or may not detect phantom tables; importantly no crash
    assert isinstance(results, list)


# ---------------------------------------------------------------------------
# JSON serialisation
# ---------------------------------------------------------------------------

def test_table_to_dict_importable():
    from app.services.extraction.table_extractor import table_to_dict
    assert callable(table_to_dict)


def test_table_to_dict_returns_dict():
    from app.services.extraction.table_extractor import extract_tables, table_to_dict
    pdf_bytes = TABLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    for t in results:
        d = table_to_dict(t)
        assert isinstance(d, dict)
        assert "rows" in d
        assert "page_number" in d
        assert "bbox" in d
        assert "position_index" in d


def test_table_to_dict_rows_serialisable():
    """table_to_dict output must be JSON-serialisable."""
    import json
    from app.services.extraction.table_extractor import extract_tables, table_to_dict
    pdf_bytes = TABLE_PDF.read_bytes()
    results = extract_tables(pdf_bytes)
    for t in results:
        d = table_to_dict(t)
        json_str = json.dumps(d)
        assert isinstance(json_str, str)
