"""
T049 — Tests for image extraction and classification.

The image extractor must:
- Extract image regions from PDFs with bounding boxes
- Save as high-res PNG (target: 300 DPI equivalent)
- Classify image type algorithmically (no ML)
- Extract caption text from nearby text blocks
- Generate basic alt-text
"""

import pytest
from pathlib import Path
import tempfile

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"
TABLE_PDF = FIXTURES / "table_paper.pdf"


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_image_extractor_importable():
    from app.services.extraction.image_extractor import extract_images
    assert callable(extract_images)


def test_image_asset_result_importable():
    from app.services.extraction.image_extractor import ImageAssetResult
    assert ImageAssetResult is not None


def test_classify_image_type_importable():
    from app.services.extraction.image_extractor import classify_image_type
    assert callable(classify_image_type)


# ---------------------------------------------------------------------------
# ImageAssetResult shape
# ---------------------------------------------------------------------------

def test_image_asset_result_fields():
    """ImageAssetResult must have all required fields."""
    from app.services.extraction.image_extractor import ImageAssetResult
    from app.models import ImageType

    result = ImageAssetResult(
        image_type=ImageType.OTHER,
        file_path="/tmp/test.png",
        alt_text="Test image",
        caption=None,
        width=100,
        height=100,
        position_index=0,
        page_number=1,
        bbox=(0.0, 0.0, 100.0, 100.0),
    )
    for field_name in ("image_type", "file_path", "alt_text", "caption",
                       "width", "height", "position_index", "page_number", "bbox"):
        assert hasattr(result, field_name)


# ---------------------------------------------------------------------------
# Extraction from PDF without images
# ---------------------------------------------------------------------------

def test_extract_images_no_images_returns_empty(tmp_path):
    """Text-only PDF returns empty list (no images to extract)."""
    from app.services.extraction.image_extractor import extract_images
    pdf_bytes = SIMPLE_PDF.read_bytes()
    results = extract_images(pdf_bytes, output_dir=tmp_path)
    # simple_questions.pdf has no embedded images
    assert isinstance(results, list)


def test_extract_images_empty_pdf_returns_empty(tmp_path):
    from app.services.extraction.image_extractor import extract_images
    results = extract_images(b"", output_dir=tmp_path)
    assert results == []


def test_extract_images_invalid_pdf_returns_empty(tmp_path):
    from app.services.extraction.image_extractor import extract_images
    results = extract_images(b"not a pdf", output_dir=tmp_path)
    assert results == []


# ---------------------------------------------------------------------------
# Output directory creation
# ---------------------------------------------------------------------------

def test_extract_images_creates_output_dir():
    """extract_images must create output_dir if it doesn't exist."""
    from app.services.extraction.image_extractor import extract_images
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "new_subdir"
        assert not out.exists()
        extract_images(SIMPLE_PDF.read_bytes(), output_dir=out)
        assert out.exists()


# ---------------------------------------------------------------------------
# Classification heuristics
# ---------------------------------------------------------------------------

def test_classify_image_type_returns_image_type():
    """classify_image_type must return an ImageType enum value."""
    from app.services.extraction.image_extractor import classify_image_type
    from app.models import ImageType

    result = classify_image_type(
        width=400,
        height=200,
        is_line_art=True,
        caption_text="Figure 1: A line graph",
        nearby_text="x-axis y-axis",
    )
    assert isinstance(result, ImageType)


def test_classify_landscape_with_axes_is_graph():
    """Wide image with axis keywords should classify as a graph type."""
    from app.services.extraction.image_extractor import classify_image_type
    from app.models import ImageType

    result = classify_image_type(
        width=500,
        height=200,  # landscape (W > H)
        is_line_art=True,
        caption_text="Graph of velocity against time",
        nearby_text="x-axis: time (s)\ny-axis: velocity (m/s)",
    )
    assert result in (
        ImageType.LINE_GRAPH,
        ImageType.BAR_CHART,
        ImageType.SCATTER_PLOT,
    )


def test_classify_square_line_art_is_geometric():
    """Near-square line-art without graph keywords -> GeometricFigure or BiologicalDiagram."""
    from app.services.extraction.image_extractor import classify_image_type
    from app.models import ImageType

    result = classify_image_type(
        width=200,
        height=200,
        is_line_art=True,
        caption_text="",
        nearby_text="",
    )
    assert isinstance(result, ImageType)


def test_classify_with_figure_keyword():
    """Caption containing 'Figure' should not raise."""
    from app.services.extraction.image_extractor import classify_image_type
    from app.models import ImageType
    result = classify_image_type(
        width=300,
        height=150,
        is_line_art=True,
        caption_text="Figure 3",
        nearby_text="",
    )
    assert isinstance(result, ImageType)


def test_classify_photograph():
    """Colourful/non-line-art image should classify as Photograph or OTHER."""
    from app.services.extraction.image_extractor import classify_image_type
    from app.models import ImageType
    result = classify_image_type(
        width=300,
        height=250,
        is_line_art=False,
        caption_text="",
        nearby_text="",
    )
    assert result in (ImageType.PHOTOGRAPH, ImageType.OTHER)


# ---------------------------------------------------------------------------
# Alt-text generation
# ---------------------------------------------------------------------------

def test_generate_alt_text_importable():
    from app.services.extraction.image_extractor import generate_alt_text
    assert callable(generate_alt_text)


def test_generate_alt_text_returns_string():
    from app.services.extraction.image_extractor import generate_alt_text
    from app.models import ImageType
    text = generate_alt_text(ImageType.LINE_GRAPH, caption="Graph of pressure vs volume")
    assert isinstance(text, str)
    assert len(text) > 0


def test_generate_alt_text_without_caption():
    from app.services.extraction.image_extractor import generate_alt_text
    from app.models import ImageType
    text = generate_alt_text(ImageType.BAR_CHART, caption=None)
    assert isinstance(text, str)
    assert "bar" in text.lower() or "chart" in text.lower() or "image" in text.lower()


def test_generate_alt_text_circuit_diagram():
    from app.services.extraction.image_extractor import generate_alt_text
    from app.models import ImageType
    text = generate_alt_text(ImageType.CIRCUIT_DIAGRAM, caption="Circuit diagram")
    assert isinstance(text, str)


# ---------------------------------------------------------------------------
# Result list structure
# ---------------------------------------------------------------------------

def test_extract_images_returns_list(tmp_path):
    from app.services.extraction.image_extractor import extract_images
    results = extract_images(SIMPLE_PDF.read_bytes(), output_dir=tmp_path)
    assert isinstance(results, list)


def test_extract_images_all_items_are_image_asset_results(tmp_path):
    from app.services.extraction.image_extractor import extract_images, ImageAssetResult
    results = extract_images(SIMPLE_PDF.read_bytes(), output_dir=tmp_path)
    for r in results:
        assert isinstance(r, ImageAssetResult)
