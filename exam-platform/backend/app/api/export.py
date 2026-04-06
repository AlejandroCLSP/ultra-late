"""
app/api/export.py — Export API endpoints.

Phase 8 endpoints:
  GET  /api/builder/papers/{id}/preview
       — Returns the rendered HTML for the full exam paper (preview + PDF source)

  GET  /api/builder/papers/{id}/preview/page/{page_num}
       — Paginated HTML access (currently returns full HTML; pagination
         is handled client-side by the PreviewPanel component)

  POST /api/builder/papers/{id}/export
       — Generates export files in the requested formats.
         Body: {"formats": ["pdf_print", "pdf_screen", "pdf_mark_scheme",
                            "pdf_interleaved", "docx", "json"]}
         Returns download URLs for each generated file.

  GET  /api/images/questions/{question_id}/{image_id}
       — Serves a stored question image at full resolution.

  GET  /api/images/equations/{question_id}/{equation_id}
       — Serves a fallback equation image (PNG rendered from LaTeX).

Role enforcement: Teacher+ required for all builder/export endpoints.
Image endpoints: authenticated users only.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import UserRole
from app.models.user import User
import app.models.examiner_insight  # noqa: F401
import app.models.question_group  # noqa: F401
import app.models.reference_document  # noqa: F401
from app.services.auth.rbac import require_role
from app.services.export.preview_renderer import (
    PreviewRenderOptions,
    render_mark_scheme_html,
    render_paper_html,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["export"])

_TEACHER_ROLES = [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR]
_AUTH_ROLES = [UserRole.STUDENT, UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR]

settings = get_settings()


# ---------------------------------------------------------------------------
# Helper: load a PaperBuild with all relationships (sections -> questions -> question)
# ---------------------------------------------------------------------------

def _load_paper_build(paper_id: int, db: Session, current_user: User) -> Any:
    """Load PaperBuild with eager-loaded sections and questions.

    Raises 404 if not found, 403 if not owned by current user (unless admin).
    """
    from sqlalchemy.orm import selectinload
    from sqlalchemy import select
    from app.models.paper_build import PaperBuild, PaperSection, PaperQuestion
    from app.models.question import Question

    stmt = (
        select(PaperBuild)
        .where(PaperBuild.id == paper_id)
        .options(
            selectinload(PaperBuild.sections).selectinload(PaperSection.questions).selectinload(PaperQuestion.question)
        )
    )
    paper = db.scalar(stmt)
    if paper is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paper not found")

    if (
        current_user.role != UserRole.ADMINISTRATOR.value
        and paper.created_by != current_user.id
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your paper")

    return paper


# ---------------------------------------------------------------------------
# Preview endpoints
# ---------------------------------------------------------------------------

@router.get("/builder/papers/{paper_id}/preview", response_class=HTMLResponse)
def get_paper_preview(
    paper_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_TEACHER_ROLES)),
) -> HTMLResponse:
    """Return rendered HTML for the paper preview.

    The HTML IS the source of truth — identical to what Playwright prints to PDF.
    Loads with screen.css (A4 page card shadows) for browser display.
    KaTeX equations are rendered client-side from CDN JS in screen mode.
    """
    paper = _load_paper_build(paper_id, db, current_user)
    base_url = str(request.base_url).rstrip("/")
    options = PreviewRenderOptions(
        screen_mode=True,
        include_ms=False,
        katex_cdn=True,
        base_url=base_url,
    )
    html = render_paper_html(paper, options)
    return HTMLResponse(content=html)


@router.get("/builder/papers/{paper_id}/preview/page/{page_num}", response_class=HTMLResponse)
def get_paper_preview_page(
    paper_id: int,
    page_num: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_TEACHER_ROLES)),
) -> HTMLResponse:
    """Paginated preview — returns the full HTML for the client to handle pagination.

    The PreviewPanel React component scrolls to the requested page within the
    iframe. Server-side pagination is not implemented (unnecessary given client
    handles virtual scroll within the single HTML document).
    """
    paper = _load_paper_build(paper_id, db, current_user)
    base_url = str(request.base_url).rstrip("/")
    options = PreviewRenderOptions(
        screen_mode=True,
        include_ms=False,
        katex_cdn=True,
        base_url=base_url,
    )
    html = render_paper_html(paper, options)
    # Inject scroll-to-page script
    scroll_script = (
        f'<script>document.addEventListener("DOMContentLoaded",function(){{'
        f'var pages=document.querySelectorAll(".page,.cover-page");'
        f'if(pages[{page_num - 1}])pages[{page_num - 1}].scrollIntoView();}});</script>'
    )
    html = html.replace("</body>", f"{scroll_script}</body>")
    return HTMLResponse(content=html)


@router.get("/builder/papers/{paper_id}/preview/mark-scheme", response_class=HTMLResponse)
def get_mark_scheme_preview(
    paper_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_TEACHER_ROLES)),
) -> HTMLResponse:
    """Return rendered HTML for the standalone mark scheme preview."""
    paper = _load_paper_build(paper_id, db, current_user)
    base_url = str(request.base_url).rstrip("/")
    options = PreviewRenderOptions(
        screen_mode=True,
        katex_cdn=True,
        base_url=base_url,
    )
    html = render_mark_scheme_html(paper, options)
    return HTMLResponse(content=html)


# ---------------------------------------------------------------------------
# Export request/response schemas
# ---------------------------------------------------------------------------

VALID_FORMATS = frozenset([
    "pdf_print",        # Print-ready PDF (300 DPI, bleed marks via CSS)
    "pdf_screen",       # Screen-optimised PDF (150 DPI, compressed)
    "pdf_mark_scheme",  # Separate mark scheme PDF
    "pdf_interleaved",  # Interleaved question + mark scheme PDF
    "docx",             # DOCX via HTML-to-DOCX
    "json",             # JSON build file
    # Phase 11 — Accessibility + Differentiation
    "pdf_large_print",  # Large print PDF (18pt, 1.5 line spacing, 2.5cm margins)
    "tiered",           # Tiered export ZIP (Foundation + Higher, 4 PDFs)
])


class ExportRequest(BaseModel):
    formats: list[str]
    # Phase 12: optional student context for per-student usage tracking
    student_profile_id: Optional[int] = None


class ExportFileResult(BaseModel):
    format: str
    filename: str
    download_url: str
    file_size_bytes: Optional[int] = None


class ExportResponse(BaseModel):
    paper_id: int
    export_id: int
    files: list[ExportFileResult]
    generated_at: str


# ---------------------------------------------------------------------------
# Export endpoint
# ---------------------------------------------------------------------------

@router.post("/builder/papers/{paper_id}/export", response_model=ExportResponse)
async def export_paper(
    paper_id: int,
    body: ExportRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_TEACHER_ROLES)),
) -> ExportResponse:
    """Generate export files for a paper in the requested formats.

    Generates all requested formats synchronously (async-wrapped). For very
    large papers, consider using a Celery task in a future phase.

    Saves files to /exam-platform-data/exports/{user_id}/{paper_id}/
    Creates an ExportRecord in the database.
    """
    # Validate requested formats
    invalid = [f for f in body.formats if f not in VALID_FORMATS]
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown export format(s): {invalid}. Valid: {sorted(VALID_FORMATS)}",
        )

    paper = _load_paper_build(paper_id, db, current_user)
    base_url = str(request.base_url).rstrip("/")

    # Build output directory
    export_dir = (
        Path(settings.DATA_ROOT)
        / "exports"
        / str(current_user.id)
        / str(paper_id)
    )
    export_dir.mkdir(parents=True, exist_ok=True)

    generated_files: list[ExportFileResult] = []
    file_paths: dict[str, str] = {}

    # Import renderers lazily (avoid startup import of Playwright if not installed)
    from app.services.export.pdf_renderer import (
        render_interleaved_pdf,
        render_mark_scheme_pdf,
        render_pdf,
        render_screen_pdf,
    )
    from app.services.export.docx_exporter import render_docx
    from app.services.export.json_exporter import export_json

    safe_title = "".join(c if c.isalnum() or c in " _-" else "_" for c in paper.title)[:50]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    prefix = f"{safe_title}_{timestamp}"

    for fmt in body.formats:
        try:
            if fmt == "pdf_print":
                data = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: render_pdf(paper, base_url=base_url, print_ready=True)
                )
                filename = f"{prefix}_print.pdf"
                path = export_dir / filename
                path.write_bytes(data)
                file_paths[fmt] = str(path)
                generated_files.append(ExportFileResult(
                    format=fmt, filename=filename,
                    download_url=f"{base_url}/api/exports/{current_user.id}/{paper_id}/{filename}",
                    file_size_bytes=len(data),
                ))

            elif fmt == "pdf_screen":
                data = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: render_screen_pdf(paper, base_url=base_url)
                )
                filename = f"{prefix}_screen.pdf"
                path = export_dir / filename
                path.write_bytes(data)
                file_paths[fmt] = str(path)
                generated_files.append(ExportFileResult(
                    format=fmt, filename=filename,
                    download_url=f"{base_url}/api/exports/{current_user.id}/{paper_id}/{filename}",
                    file_size_bytes=len(data),
                ))

            elif fmt == "pdf_mark_scheme":
                data = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: render_mark_scheme_pdf(paper, base_url=base_url)
                )
                filename = f"{prefix}_mark_scheme.pdf"
                path = export_dir / filename
                path.write_bytes(data)
                file_paths[fmt] = str(path)
                generated_files.append(ExportFileResult(
                    format=fmt, filename=filename,
                    download_url=f"{base_url}/api/exports/{current_user.id}/{paper_id}/{filename}",
                    file_size_bytes=len(data),
                ))

            elif fmt == "pdf_interleaved":
                data = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: render_interleaved_pdf(paper, base_url=base_url)
                )
                filename = f"{prefix}_interleaved.pdf"
                path = export_dir / filename
                path.write_bytes(data)
                file_paths[fmt] = str(path)
                generated_files.append(ExportFileResult(
                    format=fmt, filename=filename,
                    download_url=f"{base_url}/api/exports/{current_user.id}/{paper_id}/{filename}",
                    file_size_bytes=len(data),
                ))

            elif fmt == "docx":
                data = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: render_docx(paper, base_url=base_url)
                )
                filename = f"{prefix}.docx"
                path = export_dir / filename
                path.write_bytes(data)
                file_paths[fmt] = str(path)
                generated_files.append(ExportFileResult(
                    format=fmt, filename=filename,
                    download_url=f"{base_url}/api/exports/{current_user.id}/{paper_id}/{filename}",
                    file_size_bytes=len(data),
                ))

            elif fmt == "json":
                data_str = export_json(paper)
                filename = f"{prefix}.json"
                path = export_dir / filename
                path.write_text(data_str, encoding="utf-8")
                file_paths[fmt] = str(path)
                generated_files.append(ExportFileResult(
                    format=fmt, filename=filename,
                    download_url=f"{base_url}/api/exports/{current_user.id}/{paper_id}/{filename}",
                    file_size_bytes=len(data_str.encode()),
                ))

            elif fmt == "pdf_large_print":
                # Phase 11: Large print PDF (18pt font, 1.5 line spacing, 2.5cm margins)
                from app.services.export.large_print import render_large_print_pdf
                data = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: render_large_print_pdf(paper, base_url=base_url)
                )
                filename = f"{prefix}_large_print.pdf"
                path = export_dir / filename
                path.write_bytes(data)
                file_paths[fmt] = str(path)
                generated_files.append(ExportFileResult(
                    format=fmt, filename=filename,
                    download_url=f"{base_url}/api/exports/{current_user.id}/{paper_id}/{filename}",
                    file_size_bytes=len(data),
                ))

            elif fmt == "tiered":
                # Phase 11: Tiered export — generates 4 PDFs, packed as ZIP
                if not getattr(paper, "tiered_mode", False):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=(
                            "Cannot generate tiered export: paper is not in tiered mode. "
                            "Enable Tiered Paper Mode in the paper settings first."
                        ),
                    )
                from app.services.export.tiered_export import generate_tiered_exports
                from app.services.export.zip_packer import pack_bytes_as_zip
                tiered_result = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: generate_tiered_exports(paper, base_url=base_url)
                )
                # Save all four PDFs
                tier_files = {
                    f"{prefix}_foundation_paper.pdf": tiered_result.foundation_paper_pdf,
                    f"{prefix}_foundation_mark_scheme.pdf": tiered_result.foundation_ms_pdf,
                    f"{prefix}_higher_paper.pdf": tiered_result.higher_paper_pdf,
                    f"{prefix}_higher_mark_scheme.pdf": tiered_result.higher_ms_pdf,
                }
                for tier_filename, tier_data in tier_files.items():
                    tier_path = export_dir / tier_filename
                    tier_path.write_bytes(tier_data)

                # Pack into a ZIP
                zip_data = pack_bytes_as_zip(tier_files)
                zip_filename = f"{prefix}_tiered.zip"
                zip_path = export_dir / zip_filename
                zip_path.write_bytes(zip_data)
                file_paths[fmt] = str(zip_path)
                generated_files.append(ExportFileResult(
                    format=fmt, filename=zip_filename,
                    download_url=f"{base_url}/api/exports/{current_user.id}/{paper_id}/{zip_filename}",
                    file_size_bytes=len(zip_data),
                ))

        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Export failed for format %s: %s", fmt, exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Export failed for format '{fmt}': {exc}",
            )

    # Create ExportRecord
    from app.models.export_record import ExportRecord
    record = ExportRecord(
        paper_build_id=paper_id,
        user_id=current_user.id,
        formats_generated=body.formats,
        file_paths=file_paths,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    # Phase 12 — record usage for all questions in the paper
    try:
        from app.services.paper_builder.usage_tracker import record_usage
        record_usage(
            db=db,
            paper_id=paper_id,
            user_id=current_user.id,
            student_profile_id=body.student_profile_id,
        )
    except Exception as exc:
        logger.warning("Failed to record usage tracking on export: %s", exc)

    return ExportResponse(
        paper_id=paper_id,
        export_id=record.id,
        files=generated_files,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


# ---------------------------------------------------------------------------
# Image serving endpoints
# ---------------------------------------------------------------------------

@router.get("/api/images/questions/{question_id}/{image_id}")
def serve_question_image(
    question_id: int,
    image_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_AUTH_ROLES)),
) -> FileResponse:
    """Serve a stored question image at full resolution.

    Images are stored under DATA_ROOT/images/questions/{question_id}/{image_id}.*
    Searches for common image extensions.
    """
    image_base = Path(settings.DATA_ROOT) / "images" / "questions" / str(question_id)
    for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"]:
        candidate = image_base / f"{image_id}{ext}"
        if candidate.exists():
            return FileResponse(str(candidate))

    # Check subdirectory naming {image_id}/original.*
    subdir = image_base / str(image_id)
    if subdir.is_dir():
        for f in subdir.iterdir():
            if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}:
                return FileResponse(str(f))

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")


@router.get("/api/images/equations/{question_id}/{equation_id}")
def serve_equation_image(
    question_id: int,
    equation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_AUTH_ROLES)),
) -> FileResponse:
    """Serve a fallback equation image (PNG rendered from LaTeX).

    Used when KaTeX server-side rendering is not available for a specific equation.
    """
    eq_base = Path(settings.DATA_ROOT) / "equations" / str(question_id)
    for ext in [".png", ".svg"]:
        candidate = eq_base / f"{equation_id}{ext}"
        if candidate.exists():
            return FileResponse(str(candidate))

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail="Equation image not found"
    )


# ---------------------------------------------------------------------------
# Export file download endpoint
# ---------------------------------------------------------------------------

@router.get("/api/exports/{user_id}/{paper_id}/{filename}")
def download_export_file(
    user_id: int,
    paper_id: int,
    filename: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_AUTH_ROLES)),
) -> FileResponse:
    """Serve an exported file for download.

    Only the owning user (or admin) can download their exports.
    """
    if (
        current_user.role != UserRole.ADMINISTRATOR.value
        and current_user.id != user_id
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    # Prevent path traversal
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid filename")

    file_path = (
        Path(settings.DATA_ROOT) / "exports" / str(user_id) / str(paper_id) / filename
    )
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")

    return FileResponse(
        str(file_path),
        filename=filename,
        media_type="application/octet-stream",
    )


# ---------------------------------------------------------------------------
# ZIP download endpoint — pack all files from one export operation
# ---------------------------------------------------------------------------

@router.get(
    "/api/exports/{user_id}/{paper_id}/{export_record_id}/zip",
    response_class=None,
)
def download_export_zip(
    user_id: int,
    paper_id: int,
    export_record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_AUTH_ROLES)),
):
    """Download all export files from one export operation as a ZIP archive."""
    from fastapi.responses import Response
    from app.services.export.zip_packer import pack_exports

    if (
        current_user.role != UserRole.ADMINISTRATOR.value
        and current_user.id != user_id
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    try:
        zip_bytes = pack_exports(paper_id, export_record_id, db)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    filename = f"paper_{paper_id}_export_{export_record_id}.zip"
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
