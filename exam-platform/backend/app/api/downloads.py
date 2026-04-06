"""
app/api/downloads.py — PDF download API endpoints.

Phase 6 endpoints:
  GET  /api/downloads/resource/{id}  — download a single resource PDF
  POST /api/downloads/pack           — create a ZIP pack of multiple resources

Downloads serve files from the local disk storage at DATA_ROOT.
Files are streamed via FileResponse (no memory loading for large PDFs).

Security:
- Path traversal is prevented by resolving paths against DATA_ROOT.
- Phase 14: private corpus downloads will require ElevatedTeacher role.
"""

from __future__ import annotations

import logging
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.resource import Resource

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/downloads", tags=["downloads"])


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class DownloadPackRequest(BaseModel):
    """Request body for creating a ZIP download pack."""
    resource_ids: list[int]


class CompleteSetRequest(BaseModel):
    """Request body for a Complete Set download (paper + mark scheme + examiner report)."""
    resource_group_id: int


# ---------------------------------------------------------------------------
# GET /api/downloads/resource/{resource_id}
# ---------------------------------------------------------------------------


@router.get(
    "/resource/{resource_id}",
    summary="Download a single resource PDF",
)
def download_resource(
    resource_id: int,
    db: Session = Depends(get_db),
):
    """Serve a resource PDF file directly from local disk.

    The file is streamed via FileResponse for efficiency.

    Raises:
        404: If the resource does not exist.
        404: If the file is not available on local disk.
    """
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(
            status_code=404,
            detail=f"Resource {resource_id} not found.",
        )

    if not resource.local_path:
        raise HTTPException(
            status_code=404,
            detail=f"Resource {resource_id} has no local file path recorded.",
        )

    settings = get_settings()
    data_root = Path(settings.DATA_ROOT)
    file_path = Path(resource.local_path)

    # Security: prevent path traversal — all paths must resolve within data_root
    try:
        data_root_resolved = data_root.resolve()
        if file_path.is_absolute():
            resolved = file_path.resolve()
        else:
            resolved = (data_root / file_path).resolve()

        if not str(resolved).startswith(str(data_root_resolved) + "/") and resolved != data_root_resolved:
            logger.warning(
                "Path traversal blocked for resource %s: %s is outside %s",
                resource_id, resolved, data_root_resolved,
            )
            raise HTTPException(status_code=403, detail="Access denied.")
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Path resolution error for resource %s: %s", resource_id, exc)
        raise HTTPException(status_code=500, detail="File path error.") from exc

    if not resolved.exists():
        logger.warning(
            "Resource %s local_path=%r does not exist on disk.",
            resource_id,
            str(resolved),
        )
        raise HTTPException(
            status_code=404,
            detail=f"Resource {resource_id} PDF file not found on disk.",
        )

    filename = resource.original_filename or f"resource_{resource_id}.pdf"
    return FileResponse(
        path=str(resolved),
        media_type="application/pdf",
        filename=filename,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# POST /api/downloads/pack
# ---------------------------------------------------------------------------


@router.post(
    "/pack",
    summary="Create a ZIP pack of multiple resource PDFs",
)
def download_pack(
    body: DownloadPackRequest,
    db: Session = Depends(get_db),
):
    """Create and stream a ZIP archive containing multiple resource PDFs.

    ZIP structure:
        [Board]/[Subject]/[Year]/[Component]-[Type].pdf
        manifest.txt (listing all included files)

    Resources with missing local files are logged and skipped (not an error).

    Raises:
        400: If no resource_ids are provided.
        404: If none of the requested resources have local files.
    """
    if not body.resource_ids:
        raise HTTPException(status_code=400, detail="No resource IDs provided.")

    settings = get_settings()
    data_root = Path(settings.DATA_ROOT)

    resources = (
        db.query(Resource)
        .filter(Resource.id.in_(body.resource_ids))
        .all()
    )

    if not resources:
        raise HTTPException(status_code=404, detail="No matching resources found.")

    # Build ZIP in memory
    zip_buffer = BytesIO()
    included_files = []
    skipped = []

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for resource in resources:
            if not resource.local_path:
                skipped.append(f"resource_{resource.id}: no local path")
                continue

            file_path = Path(resource.local_path)
            if not file_path.is_absolute():
                file_path = data_root / file_path

            if not file_path.exists():
                skipped.append(f"resource_{resource.id}: file not on disk")
                continue

            # Build hierarchy path in ZIP
            board = (resource.exam_board or "Unknown").upper()
            subject = resource.subject or "Unknown"
            year = str(resource.year) if resource.year else "Unknown"
            component = resource.component or "Main"
            doc_type = resource.document_type or "Document"
            zip_path = f"{board}/{subject}/{year}/{component}-{doc_type}.pdf"

            zf.write(str(file_path), zip_path)
            included_files.append(zip_path)

        # Add manifest
        manifest_lines = ["# Exam Platform — Download Pack", ""]
        if included_files:
            manifest_lines.append("Included files:")
            manifest_lines.extend(f"  {f}" for f in included_files)
        if skipped:
            manifest_lines.append("\nSkipped (file not available):")
            manifest_lines.extend(f"  {s}" for s in skipped)
        zf.writestr("manifest.txt", "\n".join(manifest_lines))

    if not included_files:
        raise HTTPException(
            status_code=404,
            detail="None of the requested resources have local PDF files available.",
        )

    zip_buffer.seek(0)
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="exam_pack.zip"'},
    )


# ---------------------------------------------------------------------------
# POST /api/downloads/complete-set  — Phase 12: Complete Set for ResourceGroup
# ---------------------------------------------------------------------------


@router.post(
    "/complete-set",
    summary="Download complete set for a ResourceGroup (paper + mark scheme + examiner report)",
)
def download_complete_set(
    body: CompleteSetRequest,
    db: Session = Depends(get_db),
):
    """Create and stream a ZIP archive containing all resources in a ResourceGroup.

    Typically: past paper PDF, mark scheme PDF, and examiner report PDF.
    Skips resources with missing local files.

    Raises:
        404: If the ResourceGroup does not exist.
        404: If no files are available.
    """
    from app.models.resource import ResourceGroup

    group = db.get(ResourceGroup, body.resource_group_id)
    if group is None:
        raise HTTPException(
            status_code=404,
            detail=f"ResourceGroup {body.resource_group_id} not found.",
        )

    settings = get_settings()
    data_root = Path(settings.DATA_ROOT)

    # Use the pack endpoint logic: collect all resources from this group
    resource_ids = [r.id for r in group.resources]
    if not resource_ids:
        raise HTTPException(
            status_code=404,
            detail="ResourceGroup has no associated resources.",
        )

    resources = (
        db.query(Resource)
        .filter(Resource.id.in_(resource_ids))
        .all()
    )

    zip_buffer = BytesIO()
    included_files: list[str] = []
    skipped: list[str] = []

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for resource in resources:
            if not resource.local_path:
                skipped.append(f"resource_{resource.id}: no local path")
                continue

            file_path = Path(resource.local_path)
            if not file_path.is_absolute():
                file_path = data_root / file_path

            if not file_path.exists():
                skipped.append(f"resource_{resource.id}: file not on disk")
                continue

            doc_type = resource.document_type or "Document"
            board = (resource.exam_board or "Unknown").upper()
            year = str(resource.year) if resource.year else "Unknown"
            component = resource.component or "Main"
            zip_path = f"{board}/{year}/{component}-{doc_type}.pdf"
            zf.write(str(file_path), zip_path)
            included_files.append(zip_path)

        # Manifest
        manifest = ["# Exam Platform — Complete Set Download", ""]
        if included_files:
            manifest.append("Included files:")
            manifest.extend(f"  {f}" for f in included_files)
        if skipped:
            manifest.append("\nSkipped (file not available):")
            manifest.extend(f"  {s}" for s in skipped)
        zf.writestr("manifest.txt", "\n".join(manifest))

    if not included_files:
        raise HTTPException(
            status_code=404,
            detail="No PDF files available for this ResourceGroup.",
        )

    zip_buffer.seek(0)
    group_label = f"{group.board}_{group.year}_{group.component or 'main'}"
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="complete_set_{group_label}.zip"'
        },
    )
