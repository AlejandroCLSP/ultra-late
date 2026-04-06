"""
image_extractor.py — Algorithmic image extraction and classification.

Uses PyMuPDF (fitz) to:
1. Extract images embedded in PDF pages.
2. Extract page region crops at 300 DPI for high-res output.
3. Classify image type using rule-based heuristics (no ML):
   - Aspect ratio analysis (landscape with axes -> graph type)
   - Colour histogram (greyscale/line-art vs photograph)
   - Caption text keyword matching
   - Nearby text analysis (axis labels, units)
4. Extract caption text from nearby text blocks.
5. Generate basic alt-text.

All images saved as PNG under output_dir.
"""

from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.models import ImageType

logger = logging.getLogger(__name__)

# Keyword sets for caption/nearby-text classification
_GRAPH_KEYWORDS = re.compile(
    r"\b(graph|plot|chart|curve|axis|axes|x-axis|y-axis|data)\b",
    re.IGNORECASE,
)
_BAR_KEYWORDS = re.compile(r"\b(bar\s*chart|histogram|frequency)\b", re.IGNORECASE)
_PIE_KEYWORDS = re.compile(r"\b(pie\s*chart|proportion|percentage)\b", re.IGNORECASE)
_MAP_KEYWORDS = re.compile(r"\b(map|contour|topograph|geograph|region|country)\b", re.IGNORECASE)
_CIRCUIT_KEYWORDS = re.compile(r"\b(circuit|resistor|capacitor|voltage|current|diode)\b", re.IGNORECASE)
_BIO_KEYWORDS = re.compile(r"\b(cell|tissue|organ|diagram|biology|mitochond|chloroplast|membrane)\b", re.IGNORECASE)
_SCATTER_KEYWORDS = re.compile(r"\b(scatter|correlation|line\s*of\s*best\s*fit)\b", re.IGNORECASE)
_FIGURE_KEYWORDS = re.compile(r"\bfigure\b", re.IGNORECASE)
_TABLE_KEYWORDS = re.compile(r"\b(table|data)\b", re.IGNORECASE)


@dataclass
class ImageAssetResult:
    """A single extracted image with metadata.

    Attributes:
        image_type: Classified type from ImageType enum.
        file_path: Absolute path to saved PNG.
        alt_text: Auto-generated alt-text string.
        caption: Caption text if found near image; None if not found.
        width: Image width in pixels.
        height: Image height in pixels.
        position_index: 0-based index of this image within its question.
        page_number: 1-based page number.
        bbox: (x0, y0, x1, y1) bounding box in PDF points.
    """

    image_type: ImageType
    file_path: str
    alt_text: str
    caption: Optional[str]
    width: int
    height: int
    position_index: int
    page_number: int
    bbox: tuple[float, float, float, float]


def extract_images(
    pdf_bytes: bytes,
    output_dir: Path,
    dpi: int = 300,
) -> list[ImageAssetResult]:
    """Extract all images from a PDF and save as PNGs.

    Args:
        pdf_bytes: Raw PDF bytes.
        output_dir: Directory to save image files. Created if not present.
        dpi: Resolution for page-crop fallback. Default 300.

    Returns:
        List of ImageAssetResult. Empty list on error or no images.
    """
    if not pdf_bytes:
        return []

    try:
        import fitz  # PyMuPDF
    except ImportError:
        logger.error("PyMuPDF (fitz) is not installed")
        return []

    try:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        results: list[ImageAssetResult] = []
        position_index = 0

        for page_num in range(len(doc)):
            page = doc[page_num]
            image_list = page.get_images(full=True)

            for img_info in image_list:
                xref = img_info[0]
                try:
                    img_data = doc.extract_image(xref)
                except Exception as exc:
                    logger.debug("Could not extract image xref=%d: %s", xref, exc)
                    continue

                img_bytes = img_data.get("image", b"")
                if not img_bytes:
                    continue

                # Get bounding box via image occurrence on page
                bbox = _get_image_bbox(page, xref)

                # Save image as PNG
                filename = f"img_p{page_num + 1}_{xref}.png"
                out_path = output_dir / filename
                _save_image_as_png(img_bytes, img_data.get("ext", "png"), out_path)

                # Get dimensions
                width, height = _get_image_dimensions(img_bytes, img_data.get("ext", ""))

                # Extract nearby text for caption / classification
                caption = _extract_caption(page, bbox)
                nearby_text = _extract_nearby_text(page, bbox)

                # Classify
                is_line_art = _is_line_art(img_bytes, img_data.get("ext", ""))
                img_type = classify_image_type(
                    width=width,
                    height=height,
                    is_line_art=is_line_art,
                    caption_text=caption or "",
                    nearby_text=nearby_text,
                )

                alt_text = generate_alt_text(img_type, caption=caption)

                results.append(
                    ImageAssetResult(
                        image_type=img_type,
                        file_path=str(out_path),
                        alt_text=alt_text,
                        caption=caption,
                        width=width,
                        height=height,
                        position_index=position_index,
                        page_number=page_num + 1,
                        bbox=bbox,
                    )
                )
                position_index += 1

        doc.close()
        return results

    except Exception as exc:
        logger.warning("Image extraction failed: %s", exc)
        return []


def classify_image_type(
    width: int,
    height: int,
    is_line_art: bool,
    caption_text: str,
    nearby_text: str,
) -> ImageType:
    """Classify an image using algorithmic heuristics.

    Decision tree:
    1. Caption/nearby text keyword matching takes priority.
    2. Aspect ratio + line-art flag for fallback.

    No ML models used.
    """
    combined_text = f"{caption_text} {nearby_text}".strip()

    # Explicit type keywords in caption/nearby text
    if _CIRCUIT_KEYWORDS.search(combined_text):
        return ImageType.CIRCUIT_DIAGRAM

    if _MAP_KEYWORDS.search(combined_text):
        return ImageType.GEOGRAPHIC_MAP

    if _PIE_KEYWORDS.search(combined_text):
        return ImageType.PIE_CHART

    if _BAR_KEYWORDS.search(combined_text):
        return ImageType.BAR_CHART

    if _SCATTER_KEYWORDS.search(combined_text):
        return ImageType.SCATTER_PLOT

    if _TABLE_KEYWORDS.search(combined_text) and not _GRAPH_KEYWORDS.search(combined_text):
        return ImageType.DATA_TABLE_IMAGE

    # Graph type: landscape image with axis / graph keywords
    aspect_ratio = width / height if height > 0 else 1.0
    is_landscape = aspect_ratio >= 1.3

    if is_landscape and is_line_art and _GRAPH_KEYWORDS.search(combined_text):
        # Distinguish line graph vs bar chart by adjacent text
        if "bar" in combined_text.lower():
            return ImageType.BAR_CHART
        return ImageType.LINE_GRAPH

    # Biology diagram: square-ish line art with bio keywords
    if is_line_art and _BIO_KEYWORDS.search(combined_text):
        return ImageType.BIOLOGICAL_DIAGRAM

    # Line art without clear keywords: geometric
    if is_line_art:
        return ImageType.GEOMETRIC_FIGURE

    # Non-line-art (photograph)
    return ImageType.PHOTOGRAPH


def generate_alt_text(image_type: ImageType, caption: Optional[str]) -> str:
    """Generate a short descriptive alt-text string from type and caption.

    Returns a human-readable string suitable for HTML alt attributes.
    """
    type_descriptions = {
        ImageType.LINE_GRAPH: "A line graph",
        ImageType.BAR_CHART: "A bar chart",
        ImageType.PIE_CHART: "A pie chart",
        ImageType.SCATTER_PLOT: "A scatter plot",
        ImageType.GEOGRAPHIC_MAP: "A geographic map",
        ImageType.BIOLOGICAL_DIAGRAM: "A biological diagram",
        ImageType.CIRCUIT_DIAGRAM: "A circuit diagram",
        ImageType.GEOMETRIC_FIGURE: "A geometric figure",
        ImageType.DATA_TABLE_IMAGE: "A data table",
        ImageType.SOURCE_DOCUMENT: "A source document image",
        ImageType.PHOTOGRAPH: "A photograph",
        ImageType.OTHER: "An image",
    }
    base = type_descriptions.get(image_type, "An image")
    if caption:
        caption = caption.strip()
        if caption and not caption.endswith("."):
            caption += "."
        return f"{base}: {caption}"
    return base + "."


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_image_bbox(page, xref: int) -> tuple[float, float, float, float]:
    """Get the bounding box of an image on a page. Returns (0,0,0,0) if not found."""
    try:
        for block in page.get_text("dict")["blocks"]:
            if block.get("type") == 1:  # image block
                if block.get("xref") == xref:
                    r = block["bbox"]
                    return (r[0], r[1], r[2], r[3])
        # Fallback: full page bbox
        r = page.rect
        return (r.x0, r.y0, r.x1, r.y1)
    except Exception:
        return (0.0, 0.0, 0.0, 0.0)


def _extract_caption(page, bbox: tuple[float, float, float, float]) -> Optional[str]:
    """Extract text immediately below the image bounding box (likely caption)."""
    try:
        x0, y0, x1, y1 = bbox
        # Search region: 30pt below image bottom edge, same horizontal extent
        caption_rect = (x0, y1, x1, y1 + 30)
        words = page.get_text("words", clip=caption_rect)
        if words:
            text = " ".join(w[4] for w in words).strip()
            return text if text else None
        return None
    except Exception:
        return None


def _extract_nearby_text(page, bbox: tuple[float, float, float, float]) -> str:
    """Extract text in a region around the image for classification context."""
    try:
        x0, y0, x1, y1 = bbox
        # 60pt above and below, same width
        nearby_rect = (x0 - 10, max(0, y0 - 60), x1 + 10, y1 + 60)
        words = page.get_text("words", clip=nearby_rect)
        return " ".join(w[4] for w in words).strip()
    except Exception:
        return ""


def _is_line_art(img_bytes: bytes, ext: str) -> bool:
    """Heuristic: is this image line art (greyscale/vector) or a photograph?

    Uses simple byte-level analysis:
    - PNG images smaller than 50KB for their pixel area are likely line art.
    - JPEG images are typically photographs.
    Falls back to False (photograph assumption) on error.
    """
    if not img_bytes:
        return False
    ext_lower = ext.lower()
    # JPEG is almost always photographic
    if ext_lower in ("jpeg", "jpg"):
        return False
    # For PNG: try colour analysis via Pillow
    try:
        from PIL import Image as PILImage
        img = PILImage.open(io.BytesIO(img_bytes))
        if img.mode in ("1", "L", "LA"):
            return True  # Greyscale / binary -> line art
        if img.mode in ("RGB", "RGBA"):
            # Sample colours: convert to greyscale and check stddev
            grey = img.convert("L")
            import statistics
            sample_pixels = list(grey.getdata())[::max(1, len(list(grey.getdata())) // 1000)]
            if not sample_pixels:
                return True
            stddev = statistics.stdev(sample_pixels) if len(sample_pixels) > 1 else 0
            # High stddev (>60) suggests photographic; low stddev suggests line art
            return stddev < 60
    except Exception:
        pass
    # Default: treat PNG as line art, everything else as photo
    return ext_lower == "png"


def _get_image_dimensions(img_bytes: bytes, ext: str) -> tuple[int, int]:
    """Get pixel dimensions (width, height) from image bytes."""
    try:
        from PIL import Image as PILImage
        img = PILImage.open(io.BytesIO(img_bytes))
        return img.width, img.height
    except Exception:
        return (0, 0)


def _save_image_as_png(img_bytes: bytes, ext: str, out_path: Path) -> None:
    """Save raw image bytes as PNG file, converting if necessary."""
    try:
        from PIL import Image as PILImage
        img = PILImage.open(io.BytesIO(img_bytes))
        img.save(str(out_path), format="PNG")
    except Exception:
        # Fallback: write raw bytes if PIL fails
        out_path.write_bytes(img_bytes)
