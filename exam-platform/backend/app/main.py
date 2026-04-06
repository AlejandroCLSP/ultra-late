"""
exam-platform — FastAPI application entry point.

Startup order:
  1. Load configuration
  2. Initialise local disk storage
  3. Mount API routers
  4. Register CORS middleware
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.services.storage_init import initialise_storage

# Eagerly import all ORM models so Base.metadata is fully populated before
# create_all() is called in tests.  Order follows FK dependency tree.
import app.models.resource          # noqa: F401, E402
import app.models.crawl_log         # noqa: F401, E402
import app.models.specification     # noqa: F401, E402
import app.models.question          # noqa: F401, E402
import app.models.question_group    # noqa: F401, E402
import app.models.examiner_insight  # noqa: F401, E402
import app.models.reference_document  # noqa: F401, E402
import app.models.paper_build       # noqa: F401, E402
import app.models.export_record     # noqa: F401, E402
import app.models.collection        # noqa: F401, E402
import app.models.user              # noqa: F401, E402
import app.models.system_config     # noqa: F401, E402
import app.models.crawl_progress    # noqa: F401, E402


# ---------------------------------------------------------------------------
# Lifespan: startup / shutdown
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    """Run startup tasks before yielding, then teardown after."""
    settings = get_settings()

    # Ensure local disk directories exist
    try:
        initialise_storage(settings.DATA_ROOT)
    except OSError as exc:
        import logging
        logging.getLogger(__name__).warning(
            "Could not initialise storage at %s: %s (continuing without storage init)",
            settings.DATA_ROOT,
            exc,
        )

    yield

    # Shutdown: nothing to clean up at Phase 0


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

def create_app() -> FastAPI:
    settings = get_settings()

    application = FastAPI(
        title="Exam Platform API",
        description=(
            "UK Exam Paper Collection and Builder Platform — local API"
        ),
        version="0.1.0",
        lifespan=lifespan,
        # Only expose docs in non-production environments
        docs_url="/api/docs" if settings.ENVIRONMENT != "production" else None,
        redoc_url="/api/redoc" if settings.ENVIRONMENT != "production" else None,
        openapi_url="/api/openapi.json" if settings.ENVIRONMENT != "production" else None,
    )

    # -----------------------------------------------------------------------
    # CORS
    # -----------------------------------------------------------------------
    # CORS: restrict methods to those actually used by the API.
    # allow_methods=["*"] in production would permit TRACE/OPTIONS abuse.
    _allowed_methods = (
        ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
        if settings.ENVIRONMENT != "production"
        else ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=_allowed_methods,
        allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
    )

    # -----------------------------------------------------------------------
    # Routers (added per phase — placeholders registered here)
    # -----------------------------------------------------------------------
    from app.api.health import router as health_router  # noqa: PLC0415
    from app.api.admin import router as admin_router  # noqa: PLC0415
    from app.api.admin import _paper_builder_admin_router as logo_router  # noqa: PLC0415
    from app.api.questions import router as questions_router  # noqa: PLC0415
    from app.api.questions import students_router  # noqa: PLC0415
    from app.api.auth import router as auth_router  # noqa: PLC0415
    from app.api.catalogue import router as catalogue_router  # noqa: PLC0415
    from app.api.collections import router as collections_router  # noqa: PLC0415
    from app.api.collections import collections_router as col_crud_router  # noqa: PLC0415
    from app.api.downloads import router as downloads_router  # noqa: PLC0415
    from app.api.paper_builder import router as paper_builder_router  # noqa: PLC0415
    from app.api.export import router as export_router  # noqa: PLC0415
    from app.api.system import router as system_router  # noqa: PLC0415

    application.include_router(health_router, prefix="/api")
    application.include_router(admin_router, prefix="/api")
    application.include_router(logo_router, prefix="/api")
    application.include_router(questions_router, prefix="/api")
    application.include_router(students_router, prefix="/api")
    application.include_router(auth_router, prefix="/api")
    application.include_router(catalogue_router, prefix="/api")
    application.include_router(collections_router, prefix="/api")
    application.include_router(col_crud_router, prefix="/api")
    application.include_router(downloads_router, prefix="/api")
    application.include_router(paper_builder_router, prefix="/api")
    application.include_router(export_router, prefix="/api")
    application.include_router(system_router, prefix="/api")

    return application


app = create_app()
