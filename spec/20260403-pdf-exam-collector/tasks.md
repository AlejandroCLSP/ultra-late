# Implementation Tasks: UK Exam Paper Collection and Exam Paper Builder Platform

**Source Plan**: `spec/20260403-pdf-exam-collector/plan.md`
**Source Spec**: `spec/20260403-pdf-exam-collector/spec.md`
**Generated**: 2026-04-03
**Status**: Completed — All 14 phases complete. Phase 0–13 Complete (2026-04-03/04), Phase 14 Complete (2026-04-04)
**Updated**: 2026-04-04 (Phase 13 T304–T317 all completed — 63 new backend tests (23 unit + 40 integration); 38 new frontend unit tests (SpecHeatmap, CompactHeatmap, CoverageReport); 1 new E2E test spec (heatmap.spec.ts with 8 scenarios); heatmap_service.py (get_bank_coverage_heatmap, get_paper_coverage_heatmap, get_coverage_stats); schemas/heatmap.py (HeatmapCell, HeatmapRow, HeatmapResponse, CoverageStats, CellState); heatmap API endpoints (/api/builder/papers/{id}/coverage-heatmap, /api/builder/papers/{id}/coverage-stats, /api/admin/coverage-heatmap); SpecHeatmap.tsx (full grid, 4 cell states, tooltip, legend, summary bar); CompactHeatmap.tsx (builder right panel, expandable, live updates); HeatmapPage.tsx (standalone full-page view with board/subject/level selectors); SpecCoverage.tsx extended (integrates CompactHeatmap, live API stats, gap indicator); CoverageReport.tsx (admin bank-wide report with section bars, gap table, CSS charts); coverage_report.py (export_coverage_report + export_bank_coverage_report HTML generators); types/heatmap.ts + services/heatmap.ts; main.py extended (eager model imports for test DB setup); 1587 backend tests passing (+ 3 skipped pre-existing); 408 frontend tests passing)

---

## Table of Contents

1. [Task Summary](#task-summary)
2. [Phase 0 — Project Bootstrap](#phase-0--project-bootstrap)
3. [Phase 1 — Crawler + Ingestion Pipeline + Local Storage](#phase-1--crawler--ingestion-pipeline--local-storage)
4. [Phase 2 — Question Extraction](#phase-2--question-extraction)
5. [Phase 3 — Metadata Tagging](#phase-3--metadata-tagging)
6. [Phase 4 — Specification Mapping](#phase-4--specification-mapping)
7. [Phase 5 — Mark Scheme Pairing + Examiner Reports](#phase-5--mark-scheme-pairing--examiner-reports)
8. [Phase 6 — Question Browser + Search + Filtering](#phase-6--question-browser--search--filtering)
9. [Phase 7 — Paper Builder Core](#phase-7--paper-builder-core)
10. [Phase 8 — Preview + PDF Export Engine](#phase-8--preview--pdf-export-engine)
11. [Phase 9 — Cover Page, Watermarking, Branding](#phase-9--cover-page-watermarking-branding)
12. [Phase 10 — QA Mode, Version History, Batch Generation](#phase-10--qa-mode-version-history-batch-generation)
13. [Phase 11 — Differentiation, Large Print, Accessibility](#phase-11--differentiation-large-print-accessibility)
14. [Phase 12 — Collections, Favourites, Usage Tracking](#phase-12--collections-favourites-usage-tracking)
15. [Phase 13 — Spec Coverage Heatmap, Analytics](#phase-13--spec-coverage-heatmap-analytics)
16. [Phase 14 — Admin Interface](#phase-14--admin-interface)
17. [Dependency Graph](#dependency-graph)
18. [Parallel Execution Guide](#parallel-execution-guide)
19. [Validation Checklist](#validation-checklist)
20. [Clarifications](#clarifications)

---

## Task Summary

| Phase | Task Range | Count | Key Focus |
|-------|-----------|-------|-----------|
| Phase 0 | T001–T012 | 12 | Project bootstrap, tooling, config |
| Phase 1 | T013–T042 | 30 | Crawler, ingestion, local storage |
| Phase 2 | T043–T074 | 32 | Question extraction pipeline |
| Phase 3 | T075–T087 | 13 | Metadata tagging, classification |
| Phase 4 | T088–T105 | 18 | Specification mapping |
| Phase 5 | T106–T122 | 17 | Mark scheme pairing, examiner reports |
| Phase 6 | T123–T159 | 37 | First UI: catalogue, question browser, search |
| Phase 7 | T160–T195 | 36 | Paper builder core |
| Phase 8 | T196–T225 | 30 | Preview + PDF export (HTML-first) |
| Phase 9 | T226–T241 | 16 | Cover page, watermarking, branding |
| Phase 10 | T242–T267 | 26 | QA mode, version history, batch gen |
| Phase 11 | T268–T282 | 15 | Differentiation, large print, accessibility |
| Phase 12 | T283–T303 | 21 | Collections, favourites, usage tracking |
| Phase 13 | T304–T317 | 14 | Spec coverage heatmap, analytics |
| Phase 14 | T318–T345 | 28 | Admin interface, polish |
| **Total** | | **345** | |

> **Note**: Task count increased from 340 to 345 due to 5 new tasks added during clarification resolution: T042 (board URL patterns and crawl edge cases, Phase 1), T073 (extraction edge case registry, Phase 2), T091–T093 (spec PDF download, algorithmic extraction, extraction edge case documentation, Phase 4), plus T099 (spec point mapping edge cases, Phase 4) and T208 (DOCX export via HTML-to-DOCX, Phase 8). All task numbers are sequential with no gaps or duplicates.

**Parallel tasks available**: 89 (marked with [P])

---

## Phase 0 — Project Bootstrap

**Goal**: Initialise the monorepo, install tooling, configure the development environment, and establish the database foundation.

### [x] T001: Initialise monorepo structure
Create the top-level directory layout per the plan's project structure.
- **File**: `exam-platform/` (root), `backend/`, `frontend/`, `templates/`
- **Action**: Create all directories: `backend/app/`, `backend/app/models/`, `backend/app/schemas/`, `backend/app/api/`, `backend/app/services/`, `backend/app/services/crawler/`, `backend/app/services/extraction/`, `backend/app/services/paper_builder/`, `backend/app/services/export/`, `backend/app/services/search/`, `backend/app/services/auth/`, `backend/app/tasks/`, `backend/tests/unit/`, `backend/tests/integration/`, `backend/tests/fixtures/`, `backend/seed_data/`, `backend/extraction_rules/`, `frontend/src/`, `frontend/src/components/`, `frontend/src/hooks/`, `frontend/src/store/`, `frontend/src/services/`, `frontend/src/pages/`, `frontend/src/styles/`, `frontend/src/utils/`, `frontend/src/types/`, `frontend/public/`, `templates/export/`, `templates/export/styles/`
- **Gate**: All directories exist; `ls -R` confirms structure

### [x] T002: Initialise Python backend with pyproject.toml and requirements
- **File**: `exam-platform/backend/pyproject.toml`, `exam-platform/backend/requirements.txt`
- **Action**: Configure Python 3.12+, FastAPI, SQLAlchemy, Alembic, pdfplumber, PyMuPDF, Celery, Redis, httpx, BeautifulSoup4, bcrypt, pydantic, pytest, pytest-asyncio
- **Gate**: `pip install -r requirements.txt` succeeds

### [x] T003: [P] Initialise frontend with Vite + React + TypeScript
- **File**: `exam-platform/frontend/package.json`, `exam-platform/frontend/vite.config.ts`, `exam-platform/frontend/tsconfig.json`, `exam-platform/frontend/tailwind.config.ts`
- **Action**: Scaffold with `npm create vite@latest` using react-ts template; add Tailwind CSS, Headless UI, Zustand; configure path aliases
- **Gate**: `npm run dev` starts dev server; `npm run build` succeeds

### [x] T004: [P] Create Docker Compose configuration (minimal Phase 0 setup)
- **File**: `exam-platform/docker-compose.yml`
- **Action**: Define only the Phase 0 core services: `backend` (Python/FastAPI) and the database (SQLite via volume, or PostgreSQL service if preferred). Volume mounts for `/exam-platform-data/`. Do NOT include Redis, Celery workers, or other services yet — these are added to docker-compose.yml as their respective phases introduce them. Comment the compose file with phase annotations so it is clear which phase introduced each service
- **Gate**: `docker compose config` validates; `docker compose up backend` starts FastAPI with database access

### [x] T005: [P] Create Makefile with common commands
- **File**: `exam-platform/Makefile`
- **Action**: Define targets: `setup`, `dev-backend`, `dev-frontend`, `test-backend`, `test-frontend`, `lint`, `migrate`, `crawl`, `docker-up`, `docker-down`
- **Gate**: `make setup` runs without error

### [x] T006: Create FastAPI application entry point
- **File**: `exam-platform/backend/app/__init__.py`, `exam-platform/backend/app/main.py`
- **Action**: Create FastAPI app with CORS middleware, health check endpoint (`/api/health`), lifespan event for startup/shutdown
- **Gate**: `uvicorn app.main:app` starts; `GET /api/health` returns 200

### [x] T007: Create configuration module
- **File**: `exam-platform/backend/app/config.py`, `exam-platform/backend/app/constants/answer_space.py`
- **Action**: Define `Settings` class using Pydantic BaseSettings: `DATA_ROOT` (default `/exam-platform-data/`), `DATABASE_URL`, `REDIS_URL`, `CRAWL_RATE_LIMIT_PER_SECOND` (default 1), `METADATA_CONFIDENCE_THRESHOLD` (default 0.7), `EXTRACTION_CONFIDENCE_THRESHOLD` (default 0.7), `SPEC_MAPPING_AUTO_APPROVE_THRESHOLD` (default 0.85), per-board crawl schedule config. Also create `constants/answer_space.py` documenting UK exam answer space heuristics: `LINES_PER_MARK_STRUCTURED = 6` (6 ruled lines per mark for structured questions), `EXTENDED_WRITING_FULL_PAGE_THRESHOLD = 8` (full page of answer space for questions worth 8+ marks), `CALCULATION_SPACE_TYPE = "boxed_grid"` (boxed working area for calculation questions), `MCQ_ANSWER_SPACE = None` (no answer lines for MCQ), `DIAGRAM_ANNOTATION_SPACE = "half_page"` (half-page annotation area for diagram-based questions). Document rationale for each constant with comments. These constants are used by T180/AnswerSpace component
- **Gate**: Settings load from environment variables and `.env` file; constants file importable; unit test validates constant values are within sensible ranges

### [x] T008: Create SQLAlchemy database engine and session factory
- **File**: `exam-platform/backend/app/database.py`
- **Action**: Configure SQLAlchemy engine for SQLite (with `check_same_thread=False`), create `SessionLocal` factory, `Base` declarative base, `get_db` dependency
- **Gate**: Session connects to SQLite database file

### [x] T009: Initialise Alembic for database migrations
- **File**: `exam-platform/backend/alembic/`, `exam-platform/backend/alembic.ini`, `exam-platform/backend/alembic/env.py`
- **Action**: Run `alembic init alembic`, configure `env.py` to import Base metadata from models
- **Gate**: `alembic revision --autogenerate -m "init"` creates migration

### [x] T010: Define Python enum types for all domain enums
- **File**: `exam-platform/backend/app/models/__init__.py`
- **Action**: Define enums: `ExamBoard` (AQA, OCR, Edexcel, WJEC, CCEA, CAIE), `QualificationLevel` (GCSE, AS_Level, A_Level, IGCSE), `DocumentType` (PastPaper, MarkScheme, ExaminerReport, SpecimenPaper, GradeBoundaries, ReferenceSupplement), `QuestionType` (MCQ, Structured, ExtendedWriting, DiagramBased, Calculation, DataResponse), `Tier` (Foundation, Higher, Core, Extended), `Session` (January, MayJune, OctoberNovember, Specimen), `AvailabilityStatus` (Available, LoginRequired, Unavailable, Moved), `ExtractionStatus` (Pending, InProgress, Completed, Failed, FlaggedForReview), `Region` (England, Wales, NorthernIreland, International), `Segment` (Public, Private), `GroupType` (MultiPart, SharedStimulus), `InsightType` (CommonError, Misconception, ExaminerAdvice, HighPerformance, Other), `ReviewStatus` (PendingReview, AdminApproved, AdminRejected), `PaperStatus` (Draft, Final, Archived), `SpecVersion` (PreReform2017, PostReform2017, Current), `MarkSchemeStatus` (Paired, NoPairFound, PairingFailed), `ImageType` (LineGraph, BarChart, PieChart, ScatterPlot, GeographicMap, BiologicalDiagram, CircuitDiagram, GeometricFigure, DataTableImage, SourceDocument, Photograph, Other), `EquationFormat` (LaTeX, MathML, FallbackImage), `EquationDisplayType` (Inline, Display), `UserRole` (Student, Teacher, ElevatedTeacher, Administrator)
- **Gate**: All enums importable; unit test validates enum members

### [x] T011: Create local disk store directory initialisation script
- **File**: `exam-platform/backend/app/services/storage_init.py`
- **Action**: Create function `initialise_storage(data_root)` that creates the full directory tree under `/exam-platform-data/`: `public/[board]/[subject]/[year]/`, `private/`, `questions/images/`, `questions/equations/`, `questions/tables/`, `mark_schemes/extracted/`, `examiner_insights/`, `exports/`, `logs/`
- **Gate**: Script creates directories; idempotent on re-run

### [x] T012: Write unit tests for enums and config
- **File**: `exam-platform/backend/tests/unit/test_enums.py`, `exam-platform/backend/tests/unit/test_config.py`
- **Action**: Test all enum values are correct; test config loads defaults and overrides
- **Gate**: `pytest backend/tests/unit/test_enums.py backend/tests/unit/test_config.py` passes

---

## Phase 1 — Crawler + Ingestion Pipeline + Local Storage

**Goal**: Establish the data foundation. Crawl AQA and OCR, download PDFs, extract metadata, store locally, and provide crawl health API endpoints.

**Requirements Addressed**: FR-001 through FR-015, NFR-004, NFR-007

### [x] T013: Write tests for Resource ORM model
- **File**: `exam-platform/backend/tests/unit/test_models_resource.py`
- **Action**: Test Resource creation with all fields, enum validation, JSON serialisation of `alternate_urls` and `file_hash_history`, relationship to ResourceGroup
- **Gate**: Tests pass (model not yet implemented — tests will fail; TDD red phase)

### [x] T014: Implement Resource and ResourceGroup ORM models
- **File**: `exam-platform/backend/app/models/resource.py`
- **Action**: Define `Resource` model with all fields from spec data model (id, title, original_filename, exam_board, subject, subject_code, qualification_level, year, session, tier, component, document_type, source_url, alternate_urls, local_path, segment, file_hash, file_hash_history, file_size_bytes, availability_status, last_verified, first_discovered, metadata_confidence, extraction_status, region, is_pre_reform). Define `ResourceGroup` model (id, board, subject, year, component, with relationship to resources)
- **Gate**: T013 tests pass

### [x] T015: Implement CrawlLog ORM model
- **File**: `exam-platform/backend/app/models/crawl_log.py`
- **Action**: Define `CrawlLog` model: id, board, crawl_type (Full/Incremental), started_at, completed_at, status, resources_discovered, resources_updated, resources_failed, errors (JSON), anomalies_detected (JSON)
- **Gate**: Model creates table; unit test validates creation

### [x] T016: Generate Alembic migration for Phase 1 models
- **File**: `exam-platform/backend/alembic/versions/001_phase1_models.py`
- **Action**: `alembic revision --autogenerate -m "phase1_resource_crawllog"`; review and apply
- **Gate**: `alembic upgrade head` succeeds; tables exist in SQLite

### [x] T017: Write tests for robots.txt handler
- **File**: `exam-platform/backend/tests/unit/test_robots_handler.py`
- **Action**: Test parsing robots.txt content, checking allowed/disallowed paths, caching per domain, operator override config
- **Gate**: Tests defined (red phase)

### [x] T018: Implement robots.txt handler
- **File**: `exam-platform/backend/app/services/crawler/robots_handler.py`
- **Action**: Fetch and parse robots.txt per domain, cache results, check path against rules, support operator override flag per board in config, log all decisions
- **Gate**: T017 tests pass

### [x] T019: Write tests for BaseBoardAdapter interface
- **File**: `exam-platform/backend/tests/unit/test_base_adapter.py`
- **Action**: Test that BaseBoardAdapter defines required abstract methods: `discover_resources()`, `download_resource()`, `extract_metadata_from_filename()`, `extract_metadata_from_content()`, `get_board_name()`, `get_rate_limit()`
- **Gate**: Tests defined (red phase)

### [x] T020: Implement BaseBoardAdapter abstract base class
- **File**: `exam-platform/backend/app/services/crawler/base_adapter.py`
- **Action**: Define ABC with abstract methods: `discover_resources()` -> list of discovered URLs with initial metadata, `download_resource(url)` -> bytes + headers, `extract_metadata_from_filename(filename)` -> dict, `extract_metadata_from_content(pdf_bytes)` -> dict. Include concrete methods: `apply_rate_limit()`, `handle_http_error(status_code)` with exponential backoff on 429, User-Agent header `ExamPaperCollector/1.0`
- **Gate**: T019 tests pass

### [x] T021: Write tests for SHA-256 deduplication logic
- **File**: `exam-platform/backend/tests/unit/test_deduplication.py`
- **Action**: Test: identical content yields same hash, different content yields different hash, duplicate detection merges records, renamed file detection (different filename same hash), content change at same URL creates archive entry
- **Gate**: Tests defined (red phase)

### [x] T022: Implement deduplication service
- **File**: `exam-platform/backend/app/services/crawler/deduplication.py`
- **Action**: Functions: `compute_hash(pdf_bytes)` -> SHA-256 hex, `check_duplicate(hash, db_session)` -> existing Resource or None, `merge_duplicate(existing, new_url)` -> updates alternate_urls, `detect_content_change(resource, new_hash)` -> archives old hash in file_hash_history, `periodic_rehash(data_root, db_session)` -> verify stored files match DB hashes
- **Gate**: T021 tests pass

### [x] T023: Write tests for metadata extraction from filenames
- **File**: `exam-platform/backend/tests/unit/test_metadata_extraction.py`
- **Action**: Test AQA filename patterns (e.g., `AQA-74071-QP-JUN23.PDF` -> board=AQA, subject_code=7407/1, type=PastPaper, session=MayJune, year=2023). Test OCR filename patterns. Test confidence scoring (complete metadata = 1.0, partial = lower). Test pre-reform detection (year < 2017)
- **Gate**: Tests defined (red phase)

### [x] T024: [P] Write tests for metadata extraction from PDF content
- **File**: `exam-platform/backend/tests/unit/test_metadata_content_extraction.py`
- **Action**: Test extraction of subject name, copyright notice, board name from first two pages of sample PDFs. Test reference supplement detection (formula sheets, data booklets)
- **Gate**: Tests defined (red phase)

### [x] T025: Implement metadata extraction service
- **File**: `exam-platform/backend/app/services/crawler/metadata_extractor.py`
- **Action**: Functions: `extract_from_filename(filename, board)` with board-specific regex patterns for AQA and OCR, `extract_from_content(pdf_bytes)` using pdfplumber to read first two pages, `extract_from_url(url)` for URL path analysis, `compute_confidence(metadata_dict)` -> float 0.0-1.0, `detect_pre_reform(year)` -> bool, `detect_reference_supplement(pdf_bytes, filename)` -> bool
- **Gate**: T023 and T024 tests pass

### [x] T026: Write integration tests for AQA board adapter
- **File**: `exam-platform/backend/tests/integration/test_aqa_adapter.py`
- **Action**: Test against saved HTML fixture pages from AQA website. Test: `discover_resources()` finds expected PDF links, `extract_metadata_from_filename()` parses AQA naming conventions, handles pagination, respects robots.txt
- **Fixtures**: `exam-platform/backend/tests/fixtures/aqa/` with sample HTML pages and sample PDFs
- **Gate**: Tests defined (red phase)

### [x] T027: Implement AQA board adapter
- **File**: `exam-platform/backend/app/services/crawler/aqa_adapter.py`
- **Action**: Concrete implementation of BaseBoardAdapter for AQA. URL pattern configuration, pagination handling, filename regex for AQA convention, content extraction rules
- **Gate**: T026 integration tests pass

### [x] T028: Write integration tests for OCR board adapter
- **File**: `exam-platform/backend/tests/integration/test_ocr_adapter.py`
- **Action**: Same structure as T026 but for OCR website patterns
- **Fixtures**: `exam-platform/backend/tests/fixtures/ocr/` with sample HTML pages and sample PDFs
- **Gate**: Tests defined (red phase)

### [x] T029: Implement OCR board adapter
- **File**: `exam-platform/backend/app/services/crawler/ocr_adapter.py`
- **Action**: Concrete implementation of BaseBoardAdapter for OCR. URL pattern configuration, pagination handling, filename regex for OCR convention
- **Gate**: T028 integration tests pass

### [x] T030: Write tests for anomaly detector
- **File**: `exam-platform/backend/tests/unit/test_anomaly_detector.py`
- **Action**: Test: detects significant deviation in URL patterns between crawl cycles, detects missing expected resource counts, flags affected resources
- **Gate**: Tests defined (red phase)

### [x] T031: Implement structural anomaly detector
- **File**: `exam-platform/backend/app/services/crawler/anomaly_detector.py`
- **Action**: Compare current crawl URL patterns and resource counts against previous cycle. Alert on >20% deviation. Flag affected resources with anomaly status. Record anomalies in CrawlLog
- **Gate**: T030 tests pass

### [x] T032: Write tests for crawl scheduler
- **File**: `exam-platform/backend/tests/unit/test_scheduler.py`
- **Action**: Test: weekly full crawl schedule, daily incremental during exam seasons (Apr-Jun, Oct-Nov), weekly incremental off-season, manual trigger, per-board configurable schedule
- **Gate**: Tests defined (red phase)

### [x] T033: Implement crawl scheduler
- **File**: `exam-platform/backend/app/services/crawler/scheduler.py`
- **Action**: Functions: `schedule_crawl(board, crawl_type)`, `is_exam_season(date)`, `get_next_crawl_time(board)`, `trigger_manual_crawl(board, crawl_type)`. Integrate with Celery beat for periodic scheduling. Resume from checkpoint on failure (FR-011)
- **Gate**: T032 tests pass

### [x] T034: Write tests for crawl orchestration (full pipeline)
- **File**: `exam-platform/backend/tests/integration/test_crawl_pipeline.py`
- **Action**: Test end-to-end: adapter discovers -> downloads -> dedup checks -> metadata extracts -> stores to disk -> creates DB record -> logs crawl. Use fixture data
- **Gate**: Tests defined (red phase)

### [x] T035: Implement crawl orchestration Celery tasks
- **File**: `exam-platform/backend/app/tasks/crawl_tasks.py`, `exam-platform/docker-compose.yml` (extend)
- **Action**: Define tasks: `run_board_crawl(board, crawl_type)` orchestrating the full pipeline: discover -> filter known -> download -> dedup -> metadata extract -> store -> record. Create `CrawlLog` record per run. Handle errors with retry and logging. **Also add Redis and Celery worker services to `docker-compose.yml`** at this point (per incremental compose strategy from T004): add `redis` service and `celery_worker` service with appropriate dependencies
- **Gate**: T034 integration tests pass; `docker compose up` starts Redis and Celery worker alongside backend

### [x] T036: [P] Implement Pydantic schemas for Resource and CrawlLog
- **File**: `exam-platform/backend/app/schemas/resource.py`, `exam-platform/backend/app/schemas/crawl_log.py`
- **Action**: Request/response schemas for Resource (list, detail, filter params) and CrawlLog (list, detail). Include filter schema: board, subject, year, document_type, availability_status
- **Gate**: Schema validation tests pass

### [x] T037: Write tests for crawl health API endpoints
- **File**: `exam-platform/backend/tests/integration/test_api_crawl_health.py`
- **Action**: Test: `GET /api/admin/crawl/health` returns per-board health, `GET /api/admin/crawl/logs` returns paginated logs, `POST /api/admin/crawl/trigger` starts crawl, authentication required
- **Gate**: Tests defined (red phase)

### [x] T038: Implement crawl health API endpoints
- **File**: `exam-platform/backend/app/api/admin.py`
- **Action**: FastAPI router with: `GET /api/admin/crawl/health` (per-board: last crawl time, success rate, new resources, errors, anomaly status, robots.txt compliance), `GET /api/admin/crawl/logs` (paginated, filterable), `POST /api/admin/crawl/trigger` (board, crawl_type params)
- **Gate**: T037 tests pass

### [x] T039: Implement local disk storage service
- **File**: `exam-platform/backend/app/services/storage_service.py`
- **Action**: Functions: `store_pdf(pdf_bytes, resource_metadata)` -> local_path following convention `[segment]/[board]/[subject]/[year]/[filename]`, `get_pdf_path(resource)` -> absolute path, `archive_old_version(resource, old_hash)`, `get_storage_stats()` -> disk usage breakdown
- **Gate**: Unit tests for path generation and storage

### [x] T040: Write end-to-end crawl integration test with real file storage
- **File**: `exam-platform/backend/tests/integration/test_crawl_e2e.py`
- **Action**: Using fixture HTML and sample PDFs, run full crawl pipeline for one board and verify: PDFs stored in correct directory structure, DB records created with correct metadata, dedup works, CrawlLog created
- **Gate**: Full pipeline test passes

### [x] T041: Phase 1 gate validation
- **File**: N/A (validation task)
- **Action**: Run all Phase 1 tests. Verify gate criteria: AQA and OCR adapters discover and download; PDFs stored correctly; dedup handles identical files; crawl logs recorded; metadata confidence scoring flags low-confidence resources
- **Gate**: All Phase 1 gate criteria pass

### [x] T042: Document board-specific URL patterns and crawl edge cases
- **File**: `spec/20260403-pdf-exam-collector/research/crawl-edge-cases.md`, `exam-platform/backend/app/services/crawler/url_patterns.py`
- **Action**: Research and document known crawl edge cases for AQA and OCR: (a) URL structure changes post-exam season (AQA and OCR reorganise URLs after each series — document the 2022–2025 pattern evolution and how the adapters should handle URL migrations), (b) papers behind soft-auth (some resources require a logged-in account even though they appear publicly listed — document detection heuristics: 302 redirect to login page, content-type mismatch, file size < 5KB for a claimed PDF), (c) subject landing page URL patterns for AQA (`/subjects/{subject}/past-papers/`) vs OCR (`/qualifications/{code}/`), (d) pagination patterns (AQA uses `?page=N`, OCR uses category URLs), (e) known resources that are intentionally unavailable (embargoed recent papers — detect via 403/restricted message and set AvailabilityStatus=LoginRequired). Create `url_patterns.py` containing compiled regex constants per board for URL classification. This document is a living reference: update it whenever a new crawl anomaly is discovered
- **Gate**: Document exists and covers all five edge case categories; `url_patterns.py` compiles without error; AQA and OCR adapters reference it

---

## Phase 2 — Question Extraction

**Goal**: Parse stored PDFs to extract individual questions with text, images, equations, and tables using purely algorithmic and rule-based techniques (pdfplumber, PyMuPDF, regex, coordinate-based region detection). No AI models, machine learning, or neural networks are used in this phase.

**Requirements Addressed**: FR-016 through FR-024g

### [x] T043: Write tests for PDF text extractor
- **File**: `exam-platform/backend/tests/unit/test_text_extractor.py`
- **Action**: Test: extracts text with position data (x, y, font_size, font_name), preserves layout (columns, indentation), handles multi-column layouts
- **Fixtures**: Sample PDF pages in `backend/tests/fixtures/pdf_samples/`
- **Gate**: Tests defined (red phase)

### [x] T044: Implement PDF text extractor
- **File**: `exam-platform/backend/app/services/extraction/text_extractor.py`
- **Action**: Use pdfplumber to extract text with position data. Return structured data: list of text blocks with (text, x, y, width, height, font_size, font_name, page_number). Handle multi-column detection
- **Gate**: T042 tests pass

### [x] T045: Write tests for question boundary detection
- **File**: `exam-platform/backend/tests/unit/test_structure_detector.py`
- **Action**: Test: detects numbered question patterns (1., 2., (a), (b), Q1, Question 1), detects mark annotations ([2 marks], (3)), identifies section headers, detects page layout cues (answer lines, answer boxes), assigns boundary confidence scores
- **Fixtures**: Extracted text blocks from sample AQA and OCR papers
- **Gate**: Tests defined (red phase)

### [x] T046: Implement question boundary detection
- **File**: `exam-platform/backend/app/services/extraction/structure_detector.py`
- **Action**: Heuristic-based detection: regex patterns for question numbers, mark annotations, section headers. Use font size changes and spatial gaps for boundary inference. Return list of `QuestionBoundary` objects with (start_position, end_position, question_number, marks, confidence, page_range)
- **Gate**: T044 tests pass

### [x] T047: Write tests for QuestionGroup detection
- **File**: `exam-platform/backend/tests/unit/test_group_detector.py`
- **Action**: Test: identifies multi-part sub-questions (Q3a, Q3b, Q3c), creates MultiPart groups, identifies shared-stimulus questions, extracts stimulus material, returns correct group type
- **Gate**: Tests defined (red phase)

### [x] T048: Implement QuestionGroup detection
- **File**: `exam-platform/backend/app/services/extraction/group_detector.py`
- **Action**: Analyse detected question boundaries for sub-part patterns. Create `MultiPart` groups for sub-questions. Detect shared-stimulus by identifying common preamble text/images before a set of questions. Return `QuestionGroupResult` objects
- **Gate**: T046 tests pass

### [x] T049: Write tests for image extraction and classification
- **File**: `exam-platform/backend/tests/unit/test_image_extractor.py`
- **Action**: Test: extracts image regions with bounding boxes from PDF, saves as high-res PNG (300 DPI target), classifies image type (LineGraph, BarChart, BiologicalDiagram, etc.), extracts captions, generates basic alt-text
- **Fixtures**: Sample PDF pages with known diagrams
- **Gate**: Tests defined (red phase)

### [x] T050: Implement image extraction and classification
- **File**: `exam-platform/backend/app/services/extraction/image_extractor.py`
- **Action**: Use PyMuPDF (fitz) to extract images with bounding box analysis. Save as PNG to `questions/images/[question_id]/`. Create `ImageAssetResult` with type classification using the algorithmic heuristics documented in R-003 (T071): aspect ratio analysis, colour histogram (line-art vs photograph), axis label detection, caption text keyword matching, position-on-page heuristics. Extract captions from nearby text blocks. Generate basic alt-text from classification type + caption text
- **Gate**: T048 tests pass

### [x] T051: Write tests for equation detection and extraction
- **File**: `exam-platform/backend/tests/unit/test_equation_extractor.py`
- **Action**: Test: detects mathematical content regions using font analysis, converts to LaTeX, falls back to image crop on failure, handles inline/display equations, fractions, exponents, Greek letters
- **Fixtures**: Sample PDF pages with equations from maths papers
- **Gate**: Tests defined (red phase)

### [x] T052: [P] Research task R-001: Document algorithmic equation detection heuristics
- **File**: `spec/20260403-pdf-exam-collector/research/R-001-equation-detection.md`
- **Action**: Research and document purely algorithmic approaches to equation detection in UK exam PDFs: (a) font-name detection (Symbol, MT Extra, Cambria Math, Euclid fonts signal mathematical content), (b) Unicode character range detection (Mathematical Operators U+2200–U+22FF, Letterlike Symbols U+2100–U+214F, Greek letters U+0391–U+03C9 in text blocks), (c) special character sequences signalling LaTeX-like patterns (e.g. fractions indicated by spatial stacking of text blocks, superscript/subscript via y-coordinate offsets in pdfplumber), (d) MathML markers in PDF metadata or XML layers, (e) heuristics for display vs inline equations (standalone text block with only mathematical content = display; mathematical content embedded mid-sentence = inline). Document which heuristics apply to AQA maths papers specifically. This research informs T052
- **Gate**: Written report covering all five detection strategies with example PDF coordinates from sample papers

### [x] T053: Implement equation extraction
- **File**: `exam-platform/backend/app/services/extraction/equation_extractor.py`
- **Action**: Algorithmic equation extraction — no ML models. Detect math content regions using: (1) font-name analysis (Symbol/math fonts), (2) Unicode character range detection (mathematical operators, Greek letters), (3) spatial heuristics for display equations (isolated text block, consistent math character density). Attempt rule-based LaTeX reconstruction: identify superscripts via y-offset, fractions via stacked text blocks, known Greek/operator Unicode -> LaTeX symbol mapping. Fallback to high-res image crop (via PyMuPDF) when algorithmic LaTeX conversion confidence is low. Return `EquationResult` objects with format (LaTeX/FallbackImage), content, display_type (Inline/Display), position_index. Store fallback images to `questions/equations/[question_id]/`
- **Gate**: T050 tests pass

### [x] T054: Write tests for table extraction
- **File**: `exam-platform/backend/tests/unit/test_table_extractor.py`
- **Action**: Test: detects table structures, extracts as JSON (rows/columns), stores to `questions/tables/[question_id]/`
- **Gate**: Tests defined (red phase)

### [x] T055: Implement table extraction
- **File**: `exam-platform/backend/app/services/extraction/table_extractor.py`
- **Action**: Use pdfplumber's table detection to find and extract tables. Convert to JSON structure. Store under `questions/tables/[question_id]/`
- **Gate**: T053 tests pass

### [x] T056: Write tests for reference supplement detection
- **File**: `exam-platform/backend/tests/unit/test_reference_classifier.py`
- **Action**: Test: classifies formula sheets, data booklets, periodic tables as ReferenceSupplement, skips question boundary detection for these, triggers formula extraction for formula sheets
- **Gate**: Tests defined (red phase)

### [x] T057: Implement reference supplement classifier
- **File**: `exam-platform/backend/app/services/extraction/reference_classifier.py`
- **Action**: Classify PDFs as ReferenceSupplement based on filename patterns and content analysis (e.g., "Formula Sheet", "Data Booklet" in title/headers). Return classification result
- **Gate**: T055 tests pass

### [x] T058: Write tests for formula extraction from formula sheets
- **File**: `exam-platform/backend/tests/unit/test_formula_extractor.py`
- **Action**: Test: extracts individual formulas from formula sheet PDFs, tags by subject/topic/board, creates FormulaLibraryEntry records
- **Gate**: Tests defined (red phase)

### [x] T059: Implement formula extractor
- **File**: `exam-platform/backend/app/services/extraction/formula_extractor.py`
- **Action**: Process formula sheet PDFs to extract individual formulas. Use equation extraction pipeline for LaTeX conversion. Tag each formula with subject, topic. Return `FormulaLibraryEntry` records
- **Gate**: T057 tests pass

### [x] T060: Implement Question ORM model
- **File**: `exam-platform/backend/app/models/question.py`
- **Action**: Define `Question` model with all fields from spec: id, source_resource_id, question_group_id, question_number, question_stem, question_type, marks, mark_scheme_content (JSON), mark_scheme_status, topic_tags (JSON), spec_point_ids (JSON), extraction_confidence, extraction_rule_version, is_pre_reform, is_flagged_for_review, equations (relationship), images (relationship), tables (JSON), mcq_options (JSON), answer_space_override (JSON), created_at, updated_at. Define `Equation` model (id, question_id, format, content, raw_extracted_text, display_type, position_index, fallback_image_path). Define `ImageAsset` model (id, question_id, image_type, file_path, alt_text, caption, width, height, position_index)
- **Gate**: Unit tests for model creation pass

### [x] T061: [P] Implement QuestionGroup ORM model
- **File**: `exam-platform/backend/app/models/question_group.py`
- **Action**: Define `QuestionGroup` model: id, group_type (MultiPart/SharedStimulus), stimulus_text, stimulus_images (relationship to ImageAsset), question_ids (relationship), source_resource_id, created_at
- **Gate**: Unit tests pass

### [x] T062: [P] Implement ReferenceDocument and FormulaLibraryEntry models
- **File**: `exam-platform/backend/app/models/reference_document.py`
- **Action**: Define `ReferenceDocument` model: id, resource_id, document_subtype, subject, board, is_verified. Define `FormulaLibraryEntry`: id, reference_document_id, formula_latex, formula_description, subject, topic, board, is_verified
- **Gate**: Unit tests pass

### [x] T063: Generate Alembic migration for Phase 2 models
- **File**: `exam-platform/backend/alembic/versions/002_phase2_question_models.py`
- **Action**: Generate migration for Question, Equation, ImageAsset, QuestionGroup, ReferenceDocument, FormulaLibraryEntry tables
- **Gate**: `alembic upgrade head` succeeds

### [x] T064: Write tests for extraction rule versioning
- **File**: `exam-platform/backend/tests/unit/test_extraction_rules.py`
- **Action**: Test: rules load from versioned config files, pipeline records which version was used, re-run on processed PDF does not duplicate approved records
- **Gate**: Tests defined (red phase)

### [x] T065: Implement extraction rule versioning
- **File**: `exam-platform/backend/extraction_rules/`, `exam-platform/backend/app/services/extraction/rule_loader.py`
- **Action**: Create versioned JSON config files per board (e.g., `aqa_v1.json`, `ocr_v1.json`) containing question number regex, mark patterns, section header patterns. Loader returns current rule version and pattern config. Questions store `extraction_rule_version` on creation
- **Gate**: T063 tests pass

### [x] T066: Write tests for confidence scoring
- **File**: `exam-platform/backend/tests/unit/test_confidence_scorer.py`
- **Action**: Test: computes per-question confidence based on boundary clarity, marks detected, image/equation extraction success. Test threshold flagging (< 0.7 -> flagged)
- **Gate**: Tests defined (red phase)

### [x] T067: Implement extraction confidence scorer
- **File**: `exam-platform/backend/app/services/extraction/confidence_scorer.py`
- **Action**: Score each extracted question: boundary confidence (clear pattern match vs heuristic), marks detection (explicit vs inferred), image extraction completeness, equation conversion success rate. Composite score 0.0-1.0. Flag below threshold
- **Gate**: T065 tests pass

### [x] T068: Write tests for extraction pipeline orchestration
- **File**: `exam-platform/backend/tests/integration/test_extraction_pipeline.py`
- **Action**: Test full pipeline: PDF in -> text extract -> boundary detect -> group detect -> image extract -> equation extract -> table extract -> reference classify -> confidence score -> DB records created. Test re-run idempotency
- **Fixtures**: Sample AQA and OCR PDFs
- **Gate**: Tests defined (red phase)

### [x] T069: Implement extraction pipeline orchestrator
- **File**: `exam-platform/backend/app/services/extraction/pipeline.py`
- **Action**: Orchestrate the full extraction pipeline: text extraction -> structure detection -> group detection -> image extraction -> equation extraction -> table extraction -> reference classification -> formula extraction (if applicable) -> confidence scoring. Create Question, Equation, ImageAsset, QuestionGroup, ReferenceDocument, FormulaLibraryEntry records. Handle errors per stage with continuation
- **Gate**: T067 tests pass

### [x] T070: Implement extraction Celery tasks
- **File**: `exam-platform/backend/app/tasks/extraction_tasks.py`
- **Action**: Define tasks: `run_extraction_pipeline(resource_id)` triggered on PDF storage (event-driven per AD-6). Per-stage tasks for retry granularity: `extract_text(resource_id)`, `detect_boundaries(resource_id)`, `extract_images(resource_id)`, `extract_equations(resource_id)`, `extract_tables(resource_id)`
- **Gate**: Celery tasks execute correctly in integration test

### [x] T071: [P] Research task R-002: Benchmark question boundary detection
- **File**: Documentation in `spec/20260403-pdf-exam-collector/research/R-002-boundary-detection.md`
- **Action**: Run boundary detection on sample papers from AQA and OCR. Measure precision and recall per board. Identify papers requiring most tuning. Document board-specific heuristic adjustments
- **Gate**: Written report with accuracy metrics

### [x] T072: [P] Research task R-003: Document algorithmic image classification heuristics
- **File**: Documentation in `spec/20260403-pdf-exam-collector/research/R-003-image-classification.md`
- **Action**: Research and document rule-based heuristics for classifying exam paper image types without ML models: (a) aspect ratio rules (landscape wide images with two axes -> likely LineGraph or BarChart; square images -> likely GeometricFigure or BiologicalDiagram), (b) colour histogram analysis — predominantly grey/black line art vs full-colour photograph, (c) presence of axis labels (text blocks adjacent to image region containing numbers and units -> graph type), (d) presence of circuit symbols (PyMuPDF vector path analysis for standard circuit element shapes), (e) caption text analysis (nearby text containing "Figure", "Graph", "Diagram", "Map", "Table" keywords), (f) position-on-page heuristics (full-width image -> likely data table image or source document). Document accuracy expectations and known failure cases
- **Gate**: Written report with classification rules and expected accuracy per image type

### [x] T073: Create extraction edge case registry
- **File**: `spec/20260403-pdf-exam-collector/research/extraction-edge-cases.md`
- **Action**: Create a living document cataloguing known PDF parsing edge cases for UK exam papers. Document each edge case with: description, example paper(s) where it occurs, current handling approach, and known limitations. Initial registry must cover: (a) questions that span page breaks (text block of question part A on page 3, continuation on page 4 — boundary detection must not split these), (b) figures that interrupt question text (diagram inserted between question stem and sub-parts — extraction must keep question coherent), (c) footnotes and endnotes (asterisked terms with footnote definitions at page bottom — must not be treated as question content), (d) watermarks on scanned PDFs (diagonal text overlays degrade OCR/text extraction — document detection heuristic: low text extraction confidence + high image-to-text ratio), (e) two-column layouts (some AQA data response questions use two-column formats — coordinate-based column splitting required), (f) hybrid scanned+digital PDFs (some papers have digital cover page but scanned question pages — detect via pdfplumber text yield per page). Update this registry whenever a new edge case is discovered during development or testing
- **Gate**: Document exists with all six initial categories documented; linked from Phase 2 technical notes

### [x] T074: Phase 2 gate validation
- **File**: N/A (validation task)
- **Action**: Run all Phase 2 tests. Verify gate criteria: pipeline extracts questions from AQA and OCR samples, multi-part questions grouped correctly, equations extracted to LaTeX with >70% success on maths papers using algorithmic detection, images extracted and classified using rule-based heuristics, confidence scoring identifies low-confidence results, pipeline re-runnable without data loss, edge case registry created
- **Gate**: All Phase 2 gate criteria pass

---

## Phase 3 — Metadata Tagging

**Goal**: Enrich each extracted question with structured metadata.

**Requirements Addressed**: FR-021, FR-022

### [x] T075: Write tests for question type classifier
- **File**: `exam-platform/backend/tests/unit/test_question_type_classifier.py`
- **Action**: Test: MCQ detection (lettered options A/B/C/D), Structured detection (sub-parts with marks), Extended Writing (large answer space), Diagram-Based (contains image), Calculation (mathematical working expected), Data Response (data table/graph reference)
- **Gate**: Tests defined (red phase)

### [x] T076: Implement question type classifier
- **File**: `exam-platform/backend/app/services/extraction/metadata_tagger.py`
- **Action**: Rule-based classifier: analyse question stem for MCQ patterns (options A-D/a-d), sub-part marks pattern, answer space indicators, image presence, calculation keywords, data reference keywords. Assign `question_type` enum value
- **Gate**: T073 tests pass

### [x] T077: Write tests for metadata assignment from parent resource
- **File**: `exam-platform/backend/tests/unit/test_metadata_assignment.py`
- **Action**: Test: question inherits board, subject, year, session, component, is_pre_reform from source Resource; question_number assigned from extraction; marks assigned from mark annotations
- **Gate**: Tests defined (red phase)

### [x] T078: Implement metadata assignment service
- **File**: `exam-platform/backend/app/services/extraction/metadata_tagger.py` (extend)
- **Action**: Function `assign_metadata(question, source_resource)`: inherit board, subject, subject_code, qualification_level, year, session, component, region, is_pre_reform from source resource. Assign question_number and marks from extraction results
- **Gate**: T075 tests pass

### [x] T079: Write tests for topic tag taxonomy
- **File**: `exam-platform/backend/tests/unit/test_topic_taxonomy.py`
- **Action**: Test: seed taxonomy loads for Mathematics, Sciences, English; taxonomy is hierarchical; topic tags assignable to questions; admin can extend taxonomy via API
- **Gate**: Tests defined (red phase)

### [x] T080: Create seed topic taxonomies
- **File**: `exam-platform/backend/seed_data/topics_mathematics.json`, `exam-platform/backend/seed_data/topics_sciences.json`, `exam-platform/backend/seed_data/topics_english.json`, `exam-platform/backend/seed_data/topics_economics.json`, `exam-platform/backend/seed_data/topics_computer_science.json`
- **Action**: Create JSON files with hierarchical topic trees for each subject. Mathematics example from spec: Number, Algebra, Ratio/Proportion, Geometry/Measures, Probability/Statistics, each with subtopics
- **Gate**: JSON files validate; loader imports correctly

### [x] T081: Implement topic taxonomy loader and assignment
- **File**: `exam-platform/backend/app/services/extraction/metadata_tagger.py` (extend)
- **Action**: Load seed topic taxonomies. Assign `topic_tags` to questions based on keyword matching against question stem and spec point descriptions. Store as JSON array on Question record
- **Gate**: T077 tests pass

### [x] T082: Write tests for confidence scoring and admin flagging
- **File**: `exam-platform/backend/tests/unit/test_metadata_flagging.py`
- **Action**: Test: questions below 0.7 extraction_confidence flagged as PendingReview; flagged questions excluded from paper builder queries; admin review queue endpoint lists flagged questions
- **Gate**: Tests defined (red phase)

### [x] T083: Implement admin flagging and review queue API (backend only)
- **File**: `exam-platform/backend/app/api/questions.py` (partial)
- **Action**: Endpoints: `GET /api/admin/review/questions` (list questions with PendingReview status, paginated), `PUT /api/admin/review/questions/{id}/approve`, `PUT /api/admin/review/questions/{id}/reject`. Approved questions become available in paper builder
- **Gate**: T080 tests pass

### [x] T084: [P] Write Pydantic schemas for Question responses
- **File**: `exam-platform/backend/app/schemas/question.py`
- **Action**: Define schemas: `QuestionResponse` (all fields), `QuestionListItem` (summary for list views), `QuestionFilterParams` (board, subject, year, topic, type, marks_min, marks_max, has_diagram, has_equation, has_mark_scheme, not_used_months)
- **Gate**: Schema validation tests pass

### [x] T085: Write integration test for metadata tagging pipeline
- **File**: `exam-platform/backend/tests/integration/test_metadata_pipeline.py`
- **Action**: Test: given extracted questions from Phase 2, metadata tagging assigns all required fields, question type classification is correct, topic tags are assigned, low-confidence questions are flagged
- **Gate**: Tests defined and pass with sample data

### [x] T086: Integrate metadata tagging into extraction pipeline
- **File**: `exam-platform/backend/app/services/extraction/pipeline.py` (extend)
- **Action**: Add metadata tagging as the final stage of the extraction pipeline: after all extraction stages, run question type classification, metadata assignment, topic tag assignment, and flagging
- **Gate**: T083 integration tests pass

### [x] T087: Phase 3 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: all extracted questions have complete metadata, question type classification >85% accuracy on samples, low-confidence questions correctly flagged
- **Gate**: All Phase 3 gate criteria pass

---

## Phase 4 — Specification Mapping

**Goal**: Map every extracted question to official curriculum specification points using an entirely algorithmic approach: pattern matching, keyword overlap scoring, and heuristic rule-based classification. No AI models, embeddings, or neural networks are used.

**Requirements Addressed**: FR-025 through FR-028

### [x] T088: Write tests for SpecificationPoint model
- **File**: `exam-platform/backend/tests/unit/test_spec_point_model.py`
- **Action**: Test: model creation with all fields, hierarchical parent_code relationship, version streams (PreReform2017, PostReform2017, Current), active flag
- **Gate**: Tests defined (red phase)

### [x] T089: Implement SpecificationPoint ORM model
- **File**: `exam-platform/backend/app/models/specification.py`
- **Action**: Define model: id, exam_board, subject, qualification_level, code, description, spec_version, parent_code, is_active, created_at, updated_at. Index on (exam_board, subject, qualification_level, spec_version)
- **Gate**: T086 tests pass

### [x] T090: Generate Alembic migration for SpecificationPoint
- **File**: `exam-platform/backend/alembic/versions/003_phase4_specpoint.py`
- **Action**: Generate and apply migration
- **Gate**: `alembic upgrade head` succeeds

### [x] T091: Download official specification PDFs from exam board websites
- **File**: `exam-platform/backend/seed_data/raw_specs/` (directory for downloaded PDFs)
- **Action**: Manually download the current official specification PDFs from each board's website and store them locally: (a) OCR Economics GCSE specification from ocr.org.uk, (b) OCR Economics A-Level specification, (c) OCR Computer Science GCSE specification, (d) OCR Computer Science A-Level specification, (e) AQA Mathematics GCSE specification from aqa.org.uk, (f) AQA Mathematics A-Level specification. Also download the pre-reform (pre-2017) versions where available. Store filenames following the convention `[board]_[subject]_[level]_[version].pdf`. Document the source URLs and download dates in `seed_data/raw_specs/manifest.md`
- **Gate**: All six current spec PDFs downloaded and verified (file size > 100KB); manifest.md lists all files with source URLs

### [x] T092: Algorithmically extract spec point codes and descriptions from specification PDFs
- **File**: `exam-platform/backend/app/services/spec_extractor.py`, `exam-platform/backend/seed_data/specpoints_economics_ocr_gcse.json`, `exam-platform/backend/seed_data/specpoints_economics_ocr_alevel.json`, `exam-platform/backend/seed_data/specpoints_cs_ocr_gcse.json`, `exam-platform/backend/seed_data/specpoints_cs_ocr_alevel.json`, `exam-platform/backend/seed_data/specpoints_maths_aqa_gcse.json`, `exam-platform/backend/seed_data/specpoints_maths_aqa_alevel.json`
- **Action**: Implement `spec_extractor.py` using pdfplumber to extract spec point codes and descriptions from the downloaded PDFs (T089). Algorithmic extraction: (a) identify spec point codes via regex patterns matching each board's code format (OCR uses patterns like `4.1.1`, `4.1.2a`; AQA uses patterns like `3.1.1`, `3.1.2`), (b) extract description text following each code (text until next code or section header), (c) detect hierarchical parent codes from numbering depth, (d) detect spec version (check publication year in PDF metadata or footer). Handle edge cases (see T091 for edge case documentation). Output hierarchical JSON per spec with parent_code references. Run the extractor against all six downloaded PDFs and commit the resulting JSON seed files. Manual review and correction of output is expected
- **Gate**: Six JSON seed files created; each validates against SpecificationPoint schema; all spec points have valid parent references; loader imports correctly

### [x] T093: Document spec point extraction edge cases
- **File**: `spec/20260403-pdf-exam-collector/research/spec-extraction-edge-cases.md`
- **Action**: Document the edge cases encountered when extracting spec points from official PDF specifications. Must cover: (a) spec points split across pages (pdfplumber page boundary cuts through a spec point description — detection heuristic: text block ends mid-sentence at page bottom, continuation at top of next page with no new code), (b) sub-points with letter suffixes (e.g. `4.3.2a` vs `4.3.2b` — both are children of `4.3.2`, handle in parent_code logic), (c) multiple qualification levels in one document (some OCR specs cover AS and A-Level in a single PDF — detect via section headers "AS content" / "A Level content", tag spec points with appropriate qualification_level), (d) pre-reform vs post-reform versions in the same subject area (AQA Mathematics has distinct pre-2017 and post-2017 specs — detect via publication year in PDF, set spec_version flag accordingly), (e) spec points described in tables vs prose (some boards use table layouts for spec content — pdfplumber table extraction handles this differently from text flow; document which boards use tables). Update this document as new edge cases are found
- **Gate**: Document covers all five categories; linked from T090 implementation notes

### [x] T094: Implement SpecificationPoint seed data loader
- **File**: `exam-platform/backend/app/services/spec_loader.py`
- **Action**: Load JSON seed data files produced by T090, create SpecificationPoint records. Idempotent: skip existing records by matching on (exam_board, subject, code, spec_version). Support both pre-reform and current versions
- **Gate**: Loader creates all spec points from seed files; idempotent re-run produces no duplicates

### [x] T095: Write tests for algorithmic spec mapping pipeline
- **File**: `exam-platform/backend/tests/unit/test_spec_mapper.py`
- **Action**: Test: extracts keywords from question_stem text, computes keyword overlap and weighted term frequency score against spec point descriptions for matching board/subject/level, assigns confidence scores 0.0-1.0, auto-approves above 0.85 threshold, queues below threshold for admin review, pre-reform questions map only to PreReform2017 spec points, synoptic questions may match multiple spec points
- **Gate**: Tests defined (red phase)

### [x] T096: Implement algorithmic spec mapping pipeline
- **File**: `exam-platform/backend/app/services/extraction/spec_mapper.py`
- **Action**: Entirely algorithmic spec mapping — no ML or embeddings. Algorithm: (1) extract keywords from question_stem by removing stop words and stemming (use NLTK or simple rule-based stemmer), (2) pre-index all SpecificationPoint descriptions as keyword sets (filtered by board/subject/level/version), (3) for each question compute overlap score: intersection(question_keywords, spec_keywords) / union, weighted by term frequency and boosted for spec point code mentions in question text, (4) return top-N spec point matches with scores, (5) auto-approve above 0.85 threshold, queue below for admin review
- **Gate**: T093 tests pass

### [x] T097: Write tests for pre-reform handling in spec mapping
- **File**: `exam-platform/backend/tests/unit/test_spec_mapper_prereform.py`
- **Action**: Test: pre-reform questions (year < 2017) only matched against PreReform2017 spec points, not Current/PostReform2017
- **Gate**: Tests defined (red phase)

### [x] T098: Implement pre-reform filtering in spec mapper
- **File**: `exam-platform/backend/app/services/extraction/spec_mapper.py` (extend)
- **Action**: Add pre-reform filtering: if `question.is_pre_reform`, restrict candidate spec points to `spec_version=PreReform2017` only
- **Gate**: T095 tests pass

### [x] T099: Document spec point mapping edge cases
- **File**: `spec/20260403-pdf-exam-collector/research/spec-mapping-edge-cases.md`
- **Action**: Create a living document cataloguing edge cases in mapping extracted questions to specification points. Must cover: (a) questions that span multiple spec points (e.g. a structured question with parts (a), (b), (c) covering different spec points — algorithmic mapper should assign top match per sub-question, not one match for the whole group), (b) synoptic questions that are board-specific cross-topic (some A-Level papers include questions explicitly designed to span multiple topics — detect via "synoptic" keyword in question text or examiner report; map to all relevant spec points rather than forcing a single match), (c) legacy questions with no modern spec equivalent (pre-reform questions on topics removed from post-reform specifications — flag these as `spec_version=PreReform2017` only; do not force-map to current spec points even if keyword overlap appears high). Document detection heuristics for each case and the expected mapping output
- **Gate**: Document covers all three categories with example questions and expected mapper output

### [x] T100: Write tests for spec mapping admin API
- **File**: `exam-platform/backend/tests/integration/test_api_spec_mapping.py`
- **Action**: Test: CRUD for SpecificationPoint records, review queue lists low-confidence mappings, approve/adjust/reject actions, spec point coverage stats
- **Gate**: Tests defined (red phase)

### [x] T101: Implement spec mapping admin API endpoints
- **File**: `exam-platform/backend/app/api/admin.py` (extend)
- **Action**: Endpoints: `GET /api/admin/specpoints` (list, filter by board/subject/level), `POST /api/admin/specpoints` (create), `PUT /api/admin/specpoints/{id}` (update), `DELETE /api/admin/specpoints/{id}`, `GET /api/admin/review/specmappings` (pending review queue), `PUT /api/admin/review/specmappings/{question_id}/approve` (with optional adjusted spec_point_ids), `PUT /api/admin/review/specmappings/{question_id}/reject`
- **Gate**: T098 tests pass

### [x] T102: [P] Implement Pydantic schemas for SpecificationPoint
- **File**: `exam-platform/backend/app/schemas/specification.py`
- **Action**: Define schemas: `SpecPointResponse`, `SpecPointCreate`, `SpecPointUpdate`, `SpecMappingReviewItem`, `SpecPointFilterParams`
- **Gate**: Schema validation tests pass

### [x] T103: Integrate spec mapping into extraction pipeline
- **File**: `exam-platform/backend/app/services/extraction/pipeline.py` (extend)
- **Action**: Add spec mapping as pipeline stage after metadata tagging. Only runs if SpecificationPoint data exists for the question's board/subject/level
- **Gate**: Integration test verifies spec mapping runs as part of pipeline

### [x] T104: Write integration test for full spec mapping pipeline
- **File**: `exam-platform/backend/tests/integration/test_spec_mapping_e2e.py`
- **Action**: Test: given sample questions with known spec points, algorithmic pipeline correctly maps them, auto-approves high-confidence, queues low-confidence
- **Gate**: Tests pass

### [x] T105: Phase 4 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: official spec PDFs downloaded, spec library seeded for all six priority subject/level combinations, algorithmic mapping achieves >70% auto-approval on manually verified samples, admin review queue surfaces low-confidence mappings, pre-reform questions map only to legacy spec points, spec point and mapping edge case documents created
- **Gate**: All Phase 4 gate criteria pass

---

## Phase 5 — Mark Scheme Pairing + Examiner Reports

**Goal**: Pair mark scheme content per question and extract examiner report insights.

**Requirements Addressed**: FR-029 through FR-036, FR-024f, FR-024g

### [x] T106: Write tests for mark scheme content extraction
- **File**: `exam-platform/backend/tests/unit/test_mark_scheme_pairer.py`
- **Action**: Test: processes mark scheme PDF, extracts per-question-number content, matches to questions based on question number and source paper, sets mark_scheme_status correctly (Paired, NoPairFound, PairingFailed), flags unmatched content
- **Gate**: Tests defined (red phase)

### [x] T107: Implement mark scheme content extraction and pairing
- **File**: `exam-platform/backend/app/services/extraction/mark_scheme_pairer.py`
- **Action**: Process mark scheme PDFs: extract text, identify per-question sections (using question number patterns similar to boundary detection). Match to Question records by question_number and source paper (via ResourceGroup). Store matched content as `mark_scheme_content` JSON on Question. Set `mark_scheme_status`. Flag unmatched for admin review. Store extracted content under `mark_schemes/extracted/[question_id]/`
- **Gate**: T102 tests pass

### [x] T108: Write tests for examiner report processing
- **File**: `exam-platform/backend/tests/unit/test_examiner_processor.py`
- **Action**: Test: processes examiner report PDF, identifies per-question commentary sections, classifies insight types (CommonError, Misconception, ExaminerAdvice, HighPerformance, Other), creates ExaminerInsight records linked to Questions, all insights enter PendingReview status
- **Gate**: Tests defined (red phase)

### [x] T109: Implement ExaminerInsight ORM model
- **File**: `exam-platform/backend/app/models/examiner_insight.py`
- **Action**: Define model: id, question_id, source_resource_id, insight_text, insight_type, review_status (default PendingReview), created_at
- **Gate**: Unit tests pass

### [x] T110: Generate Alembic migration for ExaminerInsight
- **File**: `exam-platform/backend/alembic/versions/004_phase5_examiner_insight.py`
- **Action**: Generate and apply migration
- **Gate**: `alembic upgrade head` succeeds

### [x] T111: Implement examiner report processor with fallback
- **File**: `exam-platform/backend/app/services/extraction/examiner_processor.py`
- **Action**: Process examiner report PDFs with a two-stage approach: (1) Attempt partial extraction — extract text, identify per-question commentary sections using section headers and question number references (regex patterns). Classify each insight by type via keyword matching ("common error" -> CommonError, "misconception" -> Misconception, "advice" -> ExaminerAdvice, "high performance" -> HighPerformance). Track confidence of extraction. (2) Fallback — if per-question extraction confidence falls below 0.4 (e.g., examiner report is free-text narrative without clear question references), store the entire report as a `ReferenceSupplement` record linked to the paper's ResourceGroup rather than creating per-question ExaminerInsight records. Set a `fallback_used` flag on the ReferenceSupplement so the admin UI can surface it. All extracted insights enter PendingReview
- **Gate**: T104 tests pass; fallback path tested with a free-text examiner report fixture

### [x] T112: [P] Research task R-007: Evaluate examiner report parsing reliability
- **File**: Documentation in `spec/20260403-pdf-exam-collector/research/R-007-examiner-reports.md`
- **Action**: Analyse examiner report structure across AQA and OCR. Document how structured the per-question commentary is. Identify which boards have machine-parseable per-question structures vs unstructured narrative (which will trigger the ReferenceSupplement fallback in T107). Document confidence threshold calibration: what extraction confidence score should trigger the full-document fallback
- **Gate**: Written report with parsing strategy per board and recommended confidence threshold

### [x] T113: Write tests for ReferenceDocument CRUD
- **File**: `exam-platform/backend/tests/unit/test_reference_document.py`
- **Action**: Test: CRUD operations for ReferenceDocument, FormulaLibraryEntry creation from formula sheet processing, admin verification workflow
- **Gate**: Tests defined (red phase)

### [x] T114: Implement ReferenceDocument CRUD API
- **File**: `exam-platform/backend/app/api/admin.py` (extend)
- **Action**: Endpoints: `GET /api/admin/reference-documents`, `POST /api/admin/reference-documents`, `PUT /api/admin/reference-documents/{id}`, `GET /api/admin/formula-library` (list, filter by subject/board), `PUT /api/admin/formula-library/{id}/verify`
- **Gate**: T109 tests pass

### [x] T115: Write tests for examiner insight admin review API
- **File**: `exam-platform/backend/tests/integration/test_api_examiner_review.py`
- **Action**: Test: review queue lists pending insights, confirm/edit/reject actions work, approved insights become visible to teachers, rejected insights are hidden
- **Gate**: Tests defined (red phase)

### [x] T116: Implement examiner insight review API
- **File**: `exam-platform/backend/app/api/admin.py` (extend)
- **Action**: Endpoints: `GET /api/admin/review/examiner-insights` (pending queue, paginated), `PUT /api/admin/review/examiner-insights/{id}/approve`, `PUT /api/admin/review/examiner-insights/{id}/edit` (update text/type), `PUT /api/admin/review/examiner-insights/{id}/reject`
- **Gate**: T111 tests pass

### [x] T117: Integrate mark scheme pairing into extraction pipeline
- **File**: `exam-platform/backend/app/services/extraction/pipeline.py` (extend)
- **Action**: After question extraction, check if a mark scheme Resource exists in the same ResourceGroup. If so, trigger mark scheme pairing. Similarly trigger examiner report processing if examiner report exists
- **Gate**: Integration test verifies pairing runs as part of pipeline

### [x] T118: [P] Implement Pydantic schemas for ExaminerInsight and ReferenceDocument
- **File**: `exam-platform/backend/app/schemas/examiner_insight.py`, `exam-platform/backend/app/schemas/reference_document.py`
- **Action**: Define request/response schemas for both entities
- **Gate**: Schema validation tests pass

### [x] T119: Write integration test for mark scheme pairing e2e
- **File**: `exam-platform/backend/tests/integration/test_mark_scheme_e2e.py`
- **Action**: Test: given a question paper and its mark scheme, pipeline correctly pairs content per question. Verify >80% pairing success on sample data
- **Gate**: Tests pass

### [x] T120: Write integration test for examiner report processing e2e
- **File**: `exam-platform/backend/tests/integration/test_examiner_e2e.py`
- **Action**: Test: given a question paper and examiner report, insights are extracted and linked to correct questions
- **Gate**: Tests pass

### [x] T121: Write integration test for formula library population
- **File**: `exam-platform/backend/tests/integration/test_formula_library_e2e.py`
- **Action**: Test: given a formula sheet PDF, formulas are extracted and FormulaLibraryEntry records created
- **Gate**: Tests pass

### [x] T122: Phase 5 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: mark scheme content paired for >80% of questions where MS PDF exists, examiner insights extracted and linked correctly, formula library populated from at least one board's formula sheet, all insights in PendingReview status
- **Gate**: All Phase 5 gate criteria pass

---

## Phase 6 — Question Browser + Search + Filtering (Core UI)

**Goal**: Build the first user-facing web interface.

**Requirements Addressed**: FR-042 through FR-056, NFR-001, NFR-002

### [x] T123: Write tests for User ORM model
- **File**: `exam-platform/backend/tests/unit/test_user_model.py`
- **Action**: Test: user creation, password hashing (bcrypt), roles (Student, Teacher, ElevatedTeacher, Administrator), UserPreference storage, session management
- **Gate**: Tests defined (red phase)

### [x] T124: Implement User, UserPreference ORM models
- **File**: `exam-platform/backend/app/models/user.py`
- **Action**: Define `User` model: id, username, email, password_hash, role, is_active, created_at, updated_at. Define `UserPreference`: id, user_id, favourite_question_ids (JSON), favourite_resource_ids (JSON), preferred_boards (JSON), preferred_subjects (JSON). Define `StudentProfile`: id, user_id (tutor), student_name, created_at
- **Gate**: T119 tests pass

### [x] T125: Generate Alembic migration for User models
- **File**: `exam-platform/backend/alembic/versions/005_phase6_user.py`
- **Action**: Generate and apply migration for User, UserPreference, StudentProfile tables
- **Gate**: `alembic upgrade head` succeeds

### [x] T126: Write tests for authentication service
- **File**: `exam-platform/backend/tests/unit/test_auth_service.py`
- **Action**: Test: register user, login with correct password, reject wrong password, session creation, session validation, logout
- **Gate**: Tests defined (red phase)

### [x] T127: Implement authentication service
- **File**: `exam-platform/backend/app/services/auth/auth_service.py`
- **Action**: Functions: `register_user(username, email, password, role)`, `login(username, password)` -> session token, `validate_session(token)` -> User, `logout(token)`. Use bcrypt for password hashing. Session stored in database or Redis
- **Gate**: T122 tests pass

### [x] T128: Write tests for RBAC middleware
- **File**: `exam-platform/backend/tests/unit/test_rbac.py`
- **Action**: Test: Student cannot access admin endpoints, Teacher can access builder but not admin, Administrator can access everything, ElevatedTeacher can access private corpus
- **Gate**: Tests defined (red phase)

### [x] T129: Implement RBAC middleware
- **File**: `exam-platform/backend/app/services/auth/rbac.py`
- **Action**: FastAPI dependency `require_role(roles: list[UserRole])` that checks session and user role. Route-level decorators for role enforcement
- **Gate**: T124 tests pass

### [x] T130: Implement auth API endpoints
- **File**: `exam-platform/backend/app/api/auth.py`
- **Action**: Endpoints: `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` (current user). Apply RBAC where needed
- **Gate**: Integration tests pass

### [x] T131: Write tests for catalogue search API
- **File**: `exam-platform/backend/tests/integration/test_api_catalogue.py`
- **Action**: Test: `GET /api/catalogue/search` with filters (board, subject, qualification_level, year, session, tier, component, document_type), AND logic, pagination, result count, ResourceGroup grouping, free-text search
- **Gate**: Tests defined (red phase)

### [x] T132: Implement catalogue search and filter API
- **File**: `exam-platform/backend/app/api/catalogue.py`, `exam-platform/backend/app/services/search/catalogue_search.py`
- **Action**: `GET /api/catalogue/search` with query params for all filters. Service builds SQLAlchemy query with dynamic filter composition. Results grouped by ResourceGroup. Paginated with total count. Free-text search on title and metadata. Response time <1 second (NFR-002)
- **Gate**: T127 tests pass

### [x] T133: Write tests for question browser API
- **File**: `exam-platform/backend/tests/integration/test_api_questions.py`
- **Action**: Test: `GET /api/questions` with filter chips (Board, Subject, QualificationLevel, Year, Topic, SpecPoint, Marks range, QuestionType, has_diagram, has_equation, has_mark_scheme, not_used_months), full-text search, pagination, relevance ranking
- **Gate**: Tests defined (red phase)

### [x] T134: Implement FTS5 full-text search index
- **File**: `exam-platform/backend/app/services/search/full_text.py`
- **Action**: Create FTS5 virtual table indexing: question_stem, mcq_options text, equation raw_extracted_text, image alt_text, topic_tags, spec point descriptions. Functions: `search_questions(query, filters)` with relevance ranking. Combined search + filter support
- **Gate**: Search returns relevant results within 1 second on test data

### [x] T135: Implement question browser API
- **File**: `exam-platform/backend/app/api/questions.py` (extend)
- **Action**: `GET /api/questions` with all filter params from T082 schema plus full-text search query param. Combine FTS5 results with structured filters. Return `QuestionListItem` with thumbnail_url, marks, type, year, board, spec_point_tags, has_mark_scheme, favourite status. Paginated
- **Gate**: T129 tests pass

### [x] T136: [P] Research task R-006: Evaluate FTS5 at scale
- **File**: Documentation in `spec/20260403-pdf-exam-collector/research/R-006-fts5-scale.md`
- **Action**: Generate synthetic data (10M question records), load into FTS5 index, benchmark search performance. Document results and whether Meilisearch/Typesense migration is needed
- **Gate**: Written report with performance metrics

### [x] T137: Write tests for resource detail API
- **File**: `exam-platform/backend/tests/integration/test_api_resource_detail.py`
- **Action**: Test: `GET /api/catalogue/{id}` returns full metadata, download URL, related resources, question count, pre-reform badge
- **Gate**: Tests defined (red phase)

### [x] T138: Implement resource detail API
- **File**: `exam-platform/backend/app/api/catalogue.py` (extend)
- **Action**: `GET /api/catalogue/{resource_id}` returning full Resource with related resources from same ResourceGroup, question count link, download URL
- **Gate**: T133 tests pass

### [x] T139: Write tests for favourites API
- **File**: `exam-platform/backend/tests/integration/test_api_favourites.py`
- **Action**: Test: star/unstar question, star/unstar resource, get favourites list, persistence across sessions
- **Gate**: Tests defined (red phase)

### [x] T140: Implement favourites API
- **File**: `exam-platform/backend/app/api/collections.py` (partial)
- **Action**: Endpoints: `POST /api/favourites/questions/{id}` (toggle star), `POST /api/favourites/resources/{id}` (toggle star), `GET /api/favourites/questions`, `GET /api/favourites/resources`. Stored in UserPreference
- **Gate**: T135 tests pass

### [x] T141: [P] Implement download API for source PDFs
- **File**: `exam-platform/backend/app/api/downloads.py`
- **Action**: Endpoints: `GET /api/downloads/resource/{id}` (individual PDF download from local disk), `POST /api/downloads/pack` (create ZIP download pack filtered by scope: board, subject, year range). ZIP uses hierarchy: `[Board]/[Subject]/[Year]/[Component]-[Type].pdf` with `manifest.txt`
- **Gate**: Integration tests pass

### [x] T142: Scaffold frontend application shell
- **File**: `exam-platform/frontend/src/App.tsx`, `exam-platform/frontend/src/pages/`, `exam-platform/frontend/src/components/shared/`
- **Action**: Create React Router setup with routes: `/` (catalogue), `/catalogue/:id` (resource detail), `/questions` (question browser), `/builder` (paper builder — placeholder), `/collections` (placeholder), `/admin` (placeholder), `/login`, `/register`. Create shared components: `Button`, `Modal`, `Badge`, `FilterChip`, `Pagination`, `LoadingSpinner`
- **Gate**: App renders all routes; shared components display correctly

### [x] T143: Implement API client service layer
- **File**: `exam-platform/frontend/src/services/api.ts`, `exam-platform/frontend/src/services/catalogue.ts`, `exam-platform/frontend/src/services/questions.ts`, `exam-platform/frontend/src/services/auth.ts`
- **Action**: Create typed API client using fetch/axios. Service functions for: catalogue search, resource detail, question list, question detail, login, register, logout, favourites
- **Gate**: TypeScript compiles; services callable

### [x] T144: [P] Create TypeScript type definitions
- **File**: `exam-platform/frontend/src/types/resource.ts`, `exam-platform/frontend/src/types/question.ts`, `exam-platform/frontend/src/types/user.ts`, `exam-platform/frontend/src/types/enums.ts`
- **Action**: Define all TypeScript interfaces matching Pydantic schemas: Resource, ResourceGroup, Question, QuestionListItem, User, FilterParams, enums
- **Gate**: Types compile without errors

### [x] T145: Implement Zustand store for authentication state
- **File**: `exam-platform/frontend/src/store/authStore.ts`
- **Action**: Auth store: user, token, isAuthenticated, login(), logout(), checkSession(). Persist token in localStorage
- **Gate**: Store tests pass

### [x] T146: Implement login and registration pages
- **File**: `exam-platform/frontend/src/pages/LoginPage.tsx`, `exam-platform/frontend/src/pages/RegisterPage.tsx`
- **Action**: Login form (username, password), registration form (username, email, password, role selection). Connect to auth API. Redirect on success
- **Gate**: Login/register flow works end-to-end

### [x] T147: Implement catalogue search page with filters
- **File**: `exam-platform/frontend/src/pages/CataloguePage.tsx`, `exam-platform/frontend/src/components/catalogue/SearchBar.tsx`, `exam-platform/frontend/src/components/catalogue/FilterSidebar.tsx`, `exam-platform/frontend/src/components/catalogue/ResourceCard.tsx`
- **Action**: Home page with search bar, quick filter chips for board and subject. Results page with sidebar filters (board, subject, qualification_level, year, session, tier, component, document_type). AND logic. Result count display. ResourceGroup cards showing paper + mark scheme + examiner report together. Availability badges. Pagination. URL-encoded filter state
- **Gate**: Search and filter work correctly; results match API response

### [x] T148: Implement resource detail view
- **File**: `exam-platform/frontend/src/pages/ResourceDetailPage.tsx`, `exam-platform/frontend/src/components/catalogue/ResourceDetail.tsx`
- **Action**: Full metadata display, download button, links to related resources (mark scheme, examiner report), question count with link to pre-filtered question browser, pre-reform badge
- **Gate**: Detail page renders all metadata; download works

### [x] T149: Implement question browser page
- **File**: `exam-platform/frontend/src/pages/QuestionBrowserPage.tsx`, `exam-platform/frontend/src/components/question-browser/FilterChipBar.tsx`, `exam-platform/frontend/src/components/question-browser/QuestionCard.tsx`, `exam-platform/frontend/src/components/question-browser/QuestionExpanded.tsx`
- **Action**: Filter chip bar with all chips (Board, Subject, QualificationLevel, Year, Topic/SpecPoint, Marks, QuestionType, Difficulty, HasDiagram, HasEquation, HasMarkScheme, NotUsedRecently). Dismissible chips with "Clear all". Question cards: thumbnail preview, marks badge, type icon, year/board badge, spec point tags, star icon for favourites. Hover/expand: full rendered question with KaTeX equations, images, mark scheme toggle. Examiner insight indicator (teacher/admin only). Read-only mode for students
- **Gate**: All filter chips work; question cards render correctly; KaTeX equations display

### [x] T150: Integrate KaTeX for equation rendering
- **File**: `exam-platform/frontend/src/components/shared/EquationRenderer.tsx`
- **Action**: React component wrapping KaTeX for rendering LaTeX equations. Support both inline and display mode. Fallback to image display for FallbackImage format equations. Handle rendering errors gracefully
- **Gate**: LaTeX equations render correctly; fallback images display

### [x] T151: Implement full-text search in question browser
- **File**: `exam-platform/frontend/src/components/question-browser/SearchBar.tsx` (extend)
- **Action**: Search input in question browser. Searches across question_stem, mcq options, equation text, image alt-text, topic tags, spec point descriptions. Combined search + filter. Debounced input (300ms)
- **Gate**: Search returns relevant results; combined with filters correctly

### [x] T152: [P] Implement favourites page
- **File**: `exam-platform/frontend/src/pages/FavouritesPage.tsx`, `exam-platform/frontend/src/components/collections/FavouritesList.tsx`
- **Action**: Page listing favourite questions and favourite resources. Organise/remove/download options. Star toggle from any question card updates this page
- **Gate**: Favourites persist; toggle works from question browser and favourites page

### [x] T153: Implement collections page (basic structure)
- **File**: `exam-platform/frontend/src/pages/CollectionsPage.tsx`, `exam-platform/frontend/src/components/collections/CollectionList.tsx`
- **Action**: Create named collections, add questions from browser. Collections page: list with counts, last modified. Basic CRUD (full sharing deferred to Phase 12)
- **Gate**: Collections create, rename, delete work; questions addable from browser

### [x] T154: Write frontend unit tests for catalogue components
- **File**: `exam-platform/frontend/src/__tests__/catalogue/`
- **Action**: Vitest + React Testing Library tests for: SearchBar, FilterSidebar, ResourceCard, ResourceDetail components. Test rendering, filter interactions, search input
- **Gate**: All tests pass

### [x] T155: [P] Write frontend unit tests for question browser components
- **File**: `exam-platform/frontend/src/__tests__/question-browser/`
- **Action**: Tests for: FilterChipBar, QuestionCard, QuestionExpanded, SearchBar, EquationRenderer. Test rendering, filter chip interactions, expand/collapse, equation rendering
- **Gate**: All tests pass

### [x] T156: Write E2E test for student search and browse journey
- **File**: `exam-platform/frontend/src/__tests__/e2e/student-browse.spec.ts`
- **Action**: Playwright E2E: student logs in, searches "AQA A-Level Biology 2023", sees grouped results, clicks resource, views detail, marks as favourite, downloads PDF
- **Gate**: E2E test passes

### [x] T157: Write E2E test for question browser filtering
- **File**: `exam-platform/frontend/src/__tests__/e2e/question-filter.spec.ts`
- **Action**: Playwright E2E: teacher logs in, opens question browser, applies filters (board, subject, topic), sees filtered results, expands question card, sees equation and mark scheme, stars question
- **Gate**: E2E test passes

### [x] T158: [P] Implement RBAC-based UI route guards
- **File**: `exam-platform/frontend/src/components/shared/RouteGuard.tsx`
- **Action**: React component wrapping protected routes. Redirect to login if unauthenticated. Hide/disable features based on role (student: no builder access; teacher: builder access; admin: full access)
- **Gate**: Students cannot access builder routes; teachers cannot access admin routes

### [x] T159: Phase 6 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: catalogue search returns <1s, all filter chips work with AND logic, question cards render equations and images, full-text search returns relevant results, RBAC correctly restricts features, favourites and collections persist
- **Gate**: All Phase 6 gate criteria pass

---

## Phase 7 — Paper Builder Core

**Goal**: Implement the three-panel paper builder with drag-drop, sections, marks counter, and draft saving.

**Requirements Addressed**: FR-061 through FR-079

### [x] T160: Implement PaperBuild, PaperSection, PaperQuestion ORM models
- **File**: `exam-platform/backend/app/models/paper_build.py`
- **Action**: Define `PaperBuild`: id, title, subject, board_attribution, qualification_level, tier, tiered_mode, date, duration_minutes, instructions, total_marks, status (Draft/Final/Archived), watermark_text, cover_page_config (JSON), reference_supplement_id, created_by, current_version_id, created_at, updated_at. Define `PaperSection`: id, paper_build_id, title, instructions, question_type_descriptor, order_index, marks (computed). Define `PaperQuestion`: id, paper_section_id, question_id, order_index, answer_space_override (JSON), tier_assignment (Foundation/Higher/Shared), custom_marks. Define `PaperVersion`: id, paper_build_id, version_number, version_label, snapshot (JSON), created_by, created_at
- **Gate**: Unit tests pass

### [x] T161: [P] Implement Collection ORM model
- **File**: `exam-platform/backend/app/models/collection.py`
- **Action**: Define `Collection`: id, name, description, user_id, question_ids (JSON), is_shared (default False, reserved for deferred sharing feature), shared_with (JSON, reserved), created_at, updated_at. Add a comment on `is_shared` and `shared_with`: "# DEFERRED: sharing not implemented — fields reserved for future use"
- **Gate**: Unit tests pass

### [x] T162: Generate Alembic migration for Phase 7 models
- **File**: `exam-platform/backend/alembic/versions/006_phase7_paper_build.py`
- **Action**: Generate and apply migration for PaperBuild, PaperSection, PaperQuestion, PaperVersion, Collection tables
- **Gate**: `alembic upgrade head` succeeds

### [x] T163: Write tests for paper builder CRUD API
- **File**: `exam-platform/backend/tests/integration/test_api_paper_builder.py`
- **Action**: Test: create paper build, add sections, add questions to sections, reorder questions, remove questions, update paper metadata, save draft, load draft, delete draft. Role enforcement: only Teacher+ can access
- **Gate**: Tests defined (red phase)

### [x] T164: Implement paper builder service
- **File**: `exam-platform/backend/app/services/paper_builder/builder_service.py`
- **Action**: Functions: `create_paper(title, subject, ...)` -> PaperBuild, `add_section(paper_id, title, ...)`, `add_question(section_id, question_id, order)`, `remove_question(section_id, question_id)`, `reorder_questions(section_id, ordered_question_ids)`, `reorder_sections(paper_id, ordered_section_ids)`, `update_paper_metadata(paper_id, ...)`, `get_paper(paper_id)` -> full paper with sections and questions, `list_user_papers(user_id)` -> drafts list, `compute_total_marks(paper_id)` -> int, `auto_number_questions(paper_id)` -> renumbered list
- **Gate**: T159 tests pass

### [x] T165: Implement paper builder API endpoints
- **File**: `exam-platform/backend/app/api/paper_builder.py`
- **Action**: CRUD endpoints: `POST /api/builder/papers` (create), `GET /api/builder/papers` (list user's papers), `GET /api/builder/papers/{id}` (detail with sections and questions), `PUT /api/builder/papers/{id}` (update metadata), `DELETE /api/builder/papers/{id}`, `POST /api/builder/papers/{id}/sections` (add section), `PUT /api/builder/papers/{id}/sections/{sid}` (update section), `DELETE /api/builder/papers/{id}/sections/{sid}`, `POST /api/builder/papers/{id}/sections/{sid}/questions` (add question), `DELETE /api/builder/papers/{id}/sections/{sid}/questions/{qid}`, `PUT /api/builder/papers/{id}/sections/{sid}/questions/reorder` (reorder), `PUT /api/builder/papers/{id}/sections/reorder` (reorder sections)
- **Gate**: All CRUD operations work; integration tests pass

### [x] T166: Write tests for QuestionGroup integrity enforcement
- **File**: `exam-platform/backend/tests/unit/test_group_integrity.py`
- **Action**: Test: adding one part of MultiPart group auto-adds all parts, removing any part warns and removes all, MultiPart parts cannot be reordered relative to each other, SharedStimulus stimulus renders before dependent questions
- **Gate**: Tests defined (red phase)

### [x] T167: Implement QuestionGroup integrity in builder service
- **File**: `exam-platform/backend/app/services/paper_builder/builder_service.py` (extend)
- **Action**: On add_question: check if question belongs to a MultiPart group; if so, auto-add all group members. On remove_question: if multi-part, require confirmation and remove all. On reorder: prevent reordering within multi-part group. SharedStimulus: ensure stimulus precedes dependent questions
- **Gate**: T162 tests pass

### [x] T168: Write tests for smart suggest service
- **File**: `exam-platform/backend/tests/unit/test_smart_suggest.py`
- **Action**: Test: analyses current paper spec coverage and marks, returns complementary questions balancing coverage, respects current filters, excludes questions already on paper
- **Gate**: Tests defined (red phase)

### [x] T169: Implement smart suggest service
- **File**: `exam-platform/backend/app/services/paper_builder/smart_suggest.py`
- **Action**: Function `suggest_questions(paper_id)`: analyse spec points covered, find uncovered spec points, query question bank for questions matching uncovered points with appropriate marks to reach target total. Return ranked suggestions
- **Gate**: T164 tests pass

### [x] T170: Write tests for duplicate/similar detection
- **File**: `exam-platform/backend/tests/unit/test_duplicate_detector.py`
- **Action**: Test: detects same question added twice, detects similar questions (same stem, same source, nearby year), returns warning
- **Gate**: Tests defined (red phase)

### [x] T171: Implement duplicate/similar question detector
- **File**: `exam-platform/backend/app/services/paper_builder/duplicate_detector.py`
- **Action**: On add: check for exact duplicate (same question_id), check for similar (FTS5 similarity on stem text, same source resource, similar question number from adjacent year). Return warning with similarity score
- **Gate**: T166 tests pass

### [x] T172: [P] Implement Pydantic schemas for PaperBuild
- **File**: `exam-platform/backend/app/schemas/paper_build.py`
- **Action**: Define schemas: `PaperBuildCreate`, `PaperBuildResponse`, `PaperBuildList`, `PaperSectionCreate`, `PaperSectionResponse`, `PaperQuestionAdd`, `ReorderRequest`, `SmartSuggestResponse`, `DuplicateWarning`
- **Gate**: Schema validation tests pass

### [x] T173: Implement Zustand store for paper builder state
- **File**: `exam-platform/frontend/src/store/builderStore.ts`
- **Action**: Paper builder state: currentPaper, sections, questions, totalMarks, estimatedDuration, specCoverage, isDirty, addQuestion(), removeQuestion(), reorderQuestions(), addSection(), removeSection(), reorderSections(), updateMetadata(), save(), load()
- **Gate**: Store logic tests pass

### [x] T174: Implement three-panel layout component
- **File**: `exam-platform/frontend/src/components/paper-builder/BuilderLayout.tsx`
- **Action**: Three-panel layout: left sidebar (question browser + filters), main canvas (paper assembly), right panel (paper settings + marks summary + spec coverage). Minimum 1200px viewport. Resizable panels
- **Gate**: Layout renders correctly at various viewport sizes

### [x] T175: Implement question browser integration in builder
- **File**: `exam-platform/frontend/src/components/paper-builder/BuilderQuestionBrowser.tsx`
- **Action**: Reuse filter chip bar and question cards from Phase 6. Add "Already on paper" indicator on question cards for questions already in the current paper. Drag handle for drag-to-canvas. "+" button alternative to add to paper
- **Gate**: Filter, search, and "already on paper" indicators work

### [x] T176: Implement canvas component with drag-and-drop
- **File**: `exam-platform/frontend/src/components/paper-builder/Canvas.tsx`, `exam-platform/frontend/src/components/paper-builder/CanvasQuestion.tsx`
- **Action**: Ordered question list with drag handles (use react-dnd or @dnd-kit). Auto-assigned question numbers that renumber on reorder/delete. Marks indicator per question (right-aligned). Delete button with confirmation for multi-part groups. Section dividers with labels and marks
- **Gate**: Drag-and-drop works; question numbers auto-renumber; marks display correctly

### [x] T177: Implement marks counter component
- **File**: `exam-platform/frontend/src/components/paper-builder/MarksCounter.tsx`
- **Action**: Prominent display at top of canvas: "Total: N marks | Est. N minutes" (1 mark/minute). Live update on add/remove/reorder
- **Gate**: Counter updates live and accurately

### [x] T178: Implement section management UI
- **File**: `exam-platform/frontend/src/components/paper-builder/SectionManager.tsx`, `exam-platform/frontend/src/components/paper-builder/SectionHeader.tsx`
- **Action**: "Add Section" button. Default names: "Section A", "Section B", etc. (editable). Per-section: name, instructions, question type descriptor, marks (auto-calculated). Section reordering via drag. Question numbering sequential across sections
- **Gate**: Sections create, rename, reorder, delete correctly; marks auto-calculate

### [x] T179: Implement QuestionGroup integrity enforcement in UI
- **File**: `exam-platform/frontend/src/components/paper-builder/GroupIntegrityHandler.tsx`
- **Action**: When user drags one part of multi-part question, auto-add all parts with notification toast. Warn with confirmation modal before removing any part. Prevent reordering within group (visual lock icon). SharedStimulus: stimulus block always renders before dependent questions
- **Gate**: Group integrity rules enforced in UI with appropriate notifications

### [x] T180: Implement answer space auto-calibration
- **File**: `exam-platform/frontend/src/components/paper-builder/AnswerSpace.tsx`
- **Action**: Rules per question type: Structured: 6 lines/mark, ExtendedWriting: proportional, MCQ: no answer lines, Calculation: grid area, DiagramBased: annotation space. User override per question via right-click or settings panel
- **Gate**: Answer space sizes correctly per type; override works

### [x] T181: Implement smart suggest UI
- **File**: `exam-platform/frontend/src/components/paper-builder/SmartSuggest.tsx`
- **Action**: "Suggest Questions" button in right panel. Shows suggested questions as cards with reason (e.g., "Covers uncovered spec point 4.3.2"). "Add" button per suggestion. "Add All Suggested" bulk action
- **Gate**: Suggestions display; add works; coverage updates

### [x] T182: Implement duplicate detection UI
- **File**: `exam-platform/frontend/src/components/paper-builder/DuplicateWarning.tsx`
- **Action**: When a question is added that triggers duplicate detection, show warning banner with similarity info. "Add Anyway" and "Cancel" buttons
- **Gate**: Warning appears for duplicates/similar questions

### [x] T183: Implement paper settings panel (right panel)
- **File**: `exam-platform/frontend/src/components/paper-builder/PaperSettings.tsx`
- **Action**: Form fields: title, subject, qualification_level, date, session, duration (auto-estimated, overridable), board_attribution, instructions. Tiered Paper mode toggle (UI state only in Phase 7; full export in Phase 11). Marks summary and estimated duration display
- **Gate**: Settings save and persist; tiered mode toggles

### [x] T184: Implement spec coverage display in right panel
- **File**: `exam-platform/frontend/src/components/paper-builder/SpecCoverage.tsx`
- **Action**: Compact list of spec points covered by current paper. Count of uncovered spec points. Coverage percentage. Updates live as questions are added/removed
- **Gate**: Coverage data is accurate and updates live

### [x] T185: Implement draft save and load
- **File**: `exam-platform/frontend/src/components/paper-builder/DraftManager.tsx`, `exam-platform/frontend/src/pages/DraftsPage.tsx`
- **Action**: Save button saves current paper state to backend. "My Drafts" page: list saved papers with status, version count, last modified. Load and continue editing. Auto-save indicator
- **Gate**: Drafts save and reload without data loss

### [x] T186: Implement usage tracking recording
- **File**: `exam-platform/backend/app/services/paper_builder/usage_tracker.py`
- **Action**: On paper export: record `QuestionUsageRecord` for each question used (question_id, paper_build_id, user_id, used_at). Stored in new table (or JSON on Question record)
- **Gate**: Usage records created on export; queryable by user and question

### [x] T187: Write frontend unit tests for paper builder components
- **File**: `exam-platform/frontend/src/__tests__/paper-builder/`
- **Action**: Tests for: BuilderLayout, Canvas, CanvasQuestion, MarksCounter, SectionManager, PaperSettings, SmartSuggest, DuplicateWarning, SpecCoverage, DraftManager
- **Gate**: All tests pass

### [x] T188: Write E2E test for teacher paper building journey
- **File**: `exam-platform/frontend/src/__tests__/e2e/teacher-build.spec.ts`
- **Action**: Playwright E2E: teacher logs in, opens builder, creates paper, applies filters, drags questions to canvas, sees marks update, adds sections, reorders questions, saves draft, reloads draft
- **Gate**: E2E test passes

### [x] T189: Write E2E test for multi-part group integrity
- **File**: `exam-platform/frontend/src/__tests__/e2e/group-integrity.spec.ts`
- **Action**: Playwright E2E: add one part of multi-part question -> all parts auto-added; try to remove one part -> confirmation shown -> all removed; try to reorder within group -> blocked
- **Gate**: E2E test passes

### [x] T190: [P] Implement paper builder API for smart suggest endpoint
- **File**: `exam-platform/backend/app/api/paper_builder.py` (extend)
- **Action**: `GET /api/builder/papers/{id}/suggest` -> SmartSuggestResponse with list of suggested questions and reasons
- **Gate**: Integration test passes

### [x] T191: [P] Implement paper builder API for duplicate check endpoint
- **File**: `exam-platform/backend/app/api/paper_builder.py` (extend)
- **Action**: `POST /api/builder/papers/{id}/check-duplicate` (body: question_id) -> DuplicateWarning or null
- **Gate**: Integration test passes

### [x] T192: [P] Implement question detail endpoint with full rendering data
- **File**: `exam-platform/backend/app/api/questions.py` (extend)
- **Action**: `GET /api/questions/{id}` returning full question with equations (LaTeX content), images (URLs), tables (JSON), mark scheme content, examiner insights (teacher/admin only), spec point mappings
- **Gate**: Integration test passes

### [x] T193: [P] Write backend integration test for usage tracking
- **File**: `exam-platform/backend/tests/integration/test_usage_tracking.py`
- **Action**: Test: on simulated export, usage records created for all questions in paper; querying usage by user returns correct records; "not used in N months" filter works
- **Gate**: Tests pass

### [x] T194: Implement "not used recently" filter in question browser API
- **File**: `exam-platform/backend/app/api/questions.py` (extend)
- **Action**: Add `not_used_months` filter parameter to question list endpoint. Query joins usage records for current user. Exclude questions used within N months
- **Gate**: Filter correctly excludes recently used questions

### [x] T195: Phase 7 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: drag-and-drop works reliably, multi-part group integrity enforced, marks counter updates live, section management works, drafts save/reload without data loss, smart suggest returns relevant questions
- **Gate**: All Phase 7 gate criteria pass

---

## Phase 8 — Preview + PDF Export Engine

**Goal**: Render exam papers as HTML/CSS (the single source of truth for layout). The visual preview IS the HTML render. PDF export is produced by Puppeteer/Playwright printing the same HTML to PDF. DOCX export is produced by HTML-to-DOCX conversion. There is no separate PDF rendering engine.

**Architectural decision**: HTML-first rendering. The `templates/export/` directory contains the canonical paper layout as HTML + CSS. The React preview component renders this same HTML client-side. Playwright headless Chromium prints it server-side for PDF. This ensures pixel-perfect consistency between preview and all export formats.

**Requirements Addressed**: FR-101 through FR-112, NFR-006

### [x] T196: Create HTML/CSS print layout templates (canonical source of truth)
- **File**: `exam-platform/templates/export/paper.html`, `exam-platform/templates/export/styles/print.css`, `exam-platform/templates/export/styles/screen.css`
- **Action**: These templates ARE the rendering engine — both preview and PDF export use them. A4 page dimensions (210mm x 297mm), 2cm margins. Use CSS `@page` rules and `@media print` for print layout. Question type rendering templates for: MCQ (lettered options with circles), Structured (sub-parts with marks), Extended Writing (large answer space), Diagram-Based (image with annotation area), Calculation (working area grid), Data Response (graph/table reference). Section headers with marks. Question numbering and mark annotations. Answer space rendering (ruled lines, working areas). Page break logic (CSS `break-before: page`, `break-after: page`, `break-inside: avoid`). Screen CSS adds A4 shadow/border for preview fidelity. No separate preview rendering engine needed — the HTML is the preview
- **Gate**: Templates render correctly as standalone HTML files in both browser (screen CSS) and print preview (`@media print`)

### [x] T197: [P] Create mark scheme layout template
- **File**: `exam-platform/templates/export/mark-scheme.html`
- **Action**: Template for mark scheme content: question number, mark allocation, mark scheme text with points/levels. Match paper structure (same sections, same question numbering). Extra working space pages (ruled), transitional page ("The next page contains the mark scheme"), mark scheme pages
- **Gate**: Template renders correctly

### [x] T198: [P] Research task R-005: Validate Playwright PDF fidelity against HTML preview
- **File**: Documentation in `spec/20260403-pdf-exam-collector/research/R-005-playwright-pdf.md`
- **Action**: Test Playwright headless Chromium PDF generation against the HTML templates from T192: verify bleed/crop marks via CSS, embedded fonts via `@font-face`, A4 dimensions match `@page` rules, KaTeX renders before Playwright captures the page, images embedded at full resolution. Document any known Chromium print limitations (e.g. CSS grid support in print mode, `@page` margin box support). Since the HTML IS the preview, any Playwright PDF limitation is also a preview limitation — document these as known constraints
- **Gate**: Written report with findings and any CSS workarounds required

### [x] T199: Write tests for preview renderer service
- **File**: `exam-platform/backend/tests/unit/test_preview_renderer.py`
- **Action**: Test: generates HTML preview from PaperBuild data, renders all question types, includes equations (KaTeX markup), includes images at correct URLs, includes section headers, question numbers, marks, page breaks
- **Gate**: Tests defined (red phase)

### [x] T200: Implement preview renderer service (backend)
- **File**: `exam-platform/backend/app/services/export/preview_renderer.py`
- **Action**: Function `render_preview(paper_build)` -> HTML string. Use Jinja2 templates. Render each question type. Embed KaTeX markup for equations. Image URLs pointing to local API. Section headers, question numbering, marks annotations. Cover page as first page
- **Gate**: T195 tests pass

### [x] T201: Implement preview API endpoint
- **File**: `exam-platform/backend/app/api/export.py`
- **Action**: `GET /api/builder/papers/{id}/preview` returning rendered HTML. `GET /api/builder/papers/{id}/preview/page/{page_num}` for paginated access
- **Gate**: Returns valid HTML; renders in browser

### [x] T202: Implement visual preview React component
- **File**: `exam-platform/frontend/src/components/preview/PreviewPanel.tsx`, `exam-platform/frontend/src/components/preview/A4Page.tsx`
- **Action**: React component rendering the paper HTML directly (from the preview API endpoint T197). The preview IS the HTML render — no separate preview engine needed. Render the HTML in an iframe or as injected DOM with screen.css applied. Each A4 page rendered as a distinct div with visible page break separation. Cover page rendering (first page). KaTeX equation rendering (client-side via KaTeX JS). Image rendering. Live update within 1 second of canvas changes. Scroll through pages. Zoom controls (CSS scale transform). Because preview and PDF use the same HTML, "what you see is what you get" in export
- **Gate**: Preview matches expected layout; updates live on changes; visual comparison against Playwright-generated PDF shows no layout differences

### [x] T203: Write tests for PDF export engine
- **File**: `exam-platform/backend/tests/unit/test_pdf_renderer.py`
- **Action**: Test: generates PDF from PaperBuild, equations render as vector (not rasterised), images embedded at full resolution, fonts embedded, A4 portrait, correct page count
- **Gate**: Tests defined (red phase)

### [x] T204: Implement PDF export engine (Playwright printing HTML)
- **File**: `exam-platform/backend/app/services/export/pdf_renderer.py`
- **Action**: Function `render_pdf(paper_build, options)` -> PDF bytes. Use Playwright headless Chromium: (1) render the same HTML as the preview (from `preview_renderer.py`), (2) wait for KaTeX and images to fully load, (3) call `page.pdf()` with format=A4, margin 2cm, print_background=True. The HTML is the source of truth — no separate rendering step. Options: print-ready (high DPI CSS scale, bleed/crop marks via CSS), screen-optimised (no bleed marks, compressed). Fonts embedded via CSS `@font-face` in the template. PDF output is guaranteed to match the HTML preview
- **Gate**: T199 tests pass; visual diff between HTML preview screenshot and PDF page shows no layout differences

### [x] T205: Write tests for mark scheme PDF export
- **File**: `exam-platform/backend/tests/unit/test_mark_scheme_export.py`
- **Action**: Test: generates separate mark scheme PDF, matches paper structure, extra working space pages calculated correctly, transitional page present, mark scheme pages in correct order
- **Gate**: Tests defined (red phase)

### [x] T206: Implement mark scheme PDF export
- **File**: `exam-platform/backend/app/services/export/pdf_renderer.py` (extend)
- **Action**: Function `render_mark_scheme_pdf(paper_build)`: generate mark scheme PDF using mark-scheme.html template. Include extra working space pages (calculated from total pages and marks per question), transitional page, mark scheme pages in question order
- **Gate**: T201 tests pass

### [x] T207: Write tests for interleaved PDF export
- **File**: `exam-platform/backend/tests/unit/test_interleaved_export.py`
- **Action**: Test: generates interleaved PDF (question page, full mark scheme page, alternating)
- **Gate**: Tests defined (red phase)

### [x] T208: Implement interleaved PDF export
- **File**: `exam-platform/backend/app/services/export/pdf_renderer.py` (extend)
- **Action**: Function `render_interleaved_pdf(paper_build)`: alternating question page and mark scheme page for each question (mark scheme as full separate page, not simulating double-sided)
- **Gate**: T203 tests pass

### [x] T209: [P] Implement screen-optimised PDF export
- **File**: `exam-platform/backend/app/services/export/pdf_renderer.py` (extend)
- **Action**: `render_screen_pdf(paper_build)`: same layout but 150 DPI, no bleed/crop marks, compressed images
- **Gate**: Generates smaller file size than print-ready version

### [x] T210: [P] Implement DOCX export via HTML-to-DOCX conversion
- **File**: `exam-platform/backend/app/services/export/docx_exporter.py`
- **Action**: Function `render_docx(paper_build)` -> DOCX bytes. Convert the same HTML output (from `preview_renderer.py`) to DOCX using html-docx-js (Node.js subprocess) or pandoc (system binary). No separate DOCX template needed — HTML is converted directly. Document known conversion limitations (e.g. complex CSS not translating to DOCX styles — fallback to simplified DOCX structure for these elements). Return DOCX bytes
- **Gate**: DOCX file opens in LibreOffice/Microsoft Word; question text and structure are readable

### [x] T211: [P] Implement JSON build file export
- **File**: `exam-platform/backend/app/services/export/json_exporter.py`
- **Action**: Function `export_json(paper_build)` -> JSON string with full PaperBuild structure including sections, questions, metadata, spec mappings
- **Gate**: Valid JSON; can be reimported to recreate paper build

### [x] T212: Implement reference supplement appendix in PDF
- **File**: `exam-platform/backend/app/services/export/pdf_renderer.py` (extend)
- **Action**: If paper has `reference_supplement_id`, append the reference document as final pages in the PDF export
- **Gate**: Reference supplement renders as appendix

### [x] T213: Implement export API endpoints
- **File**: `exam-platform/backend/app/api/export.py` (extend)
- **Action**: Endpoints: `POST /api/builder/papers/{id}/export` (body: list of format options). Generates selected formats. Saves to `/exam-platform-data/exports/[user_id]/[paper_build_id]/`. Returns download URLs. Creates export metadata record (timestamp, user, formats, file paths)
- **Gate**: All export formats generate and download correctly

### [x] T214: Implement export panel UI
- **File**: `exam-platform/frontend/src/components/paper-builder/ExportPanel.tsx`
- **Action**: Export button opening modal with format checkboxes: Print-ready PDF, Screen-optimised PDF, Mark Scheme PDF, Interleaved PDF, JSON Build File. Export button with progress indicator. Download links for generated files
- **Gate**: Export triggers correctly; files download

### [x] T215: Write tests for KaTeX server-side rendering
- **File**: `exam-platform/backend/tests/unit/test_katex_ssr.py`
- **Action**: Test: LaTeX equations render to SVG/HTML via KaTeX Node.js server-side rendering. Inline and display modes. Error handling for invalid LaTeX
- **Gate**: Tests pass

### [x] T216: Implement KaTeX server-side rendering service
- **File**: `exam-platform/backend/app/services/export/katex_renderer.py`
- **Action**: Node.js subprocess or HTTP microservice that renders LaTeX to HTML/SVG using KaTeX. Called by pdf_renderer before Playwright rendering. Cache rendered equations
- **Gate**: T210 tests pass

### [x] T217: [P] Implement direct print from preview
- **File**: `exam-platform/frontend/src/components/preview/PrintButton.tsx`
- **Action**: "Print" button in preview panel that triggers `window.print()` on the preview iframe/container with correct print styles applied
- **Gate**: Print dialog opens with correct layout

### [x] T218: Write PDF fidelity integration tests
- **File**: `exam-platform/backend/tests/integration/test_pdf_fidelity.py`
- **Action**: Generate PDFs from test papers covering all question types, equations, images. Compare against baseline renders (visual regression or structural checks: page count, text extraction, image presence)
- **Gate**: Exported PDFs match expected structure

### [x] T219: Write export performance test
- **File**: `exam-platform/backend/tests/integration/test_export_performance.py`
- **Action**: Generate PDF for 30-question paper. Assert completes within 10 seconds (NFR-006). Test with equations and images present
- **Gate**: Export time < 10 seconds

### [x] T220: [P] Implement export record storage
- **File**: `exam-platform/backend/app/models/export_record.py`
- **Action**: Define ExportRecord model: id, paper_build_id, user_id, formats_generated (JSON), file_paths (JSON), created_at. Store on every export
- **Gate**: Records created and queryable

### [x] T221: Write E2E test for preview and export flow
- **File**: `exam-platform/frontend/src/__tests__/e2e/preview-export.spec.ts`
- **Action**: Playwright E2E: build paper, click preview, verify renders, click export, select formats, wait for generation, download files
- **Gate**: E2E test passes

### [x] T222: [P] Write frontend tests for preview component
- **File**: `exam-platform/frontend/src/__tests__/preview/`
- **Action**: Tests for PreviewPanel, A4Page, PrintButton. Test rendering, page navigation, zoom, live update trigger
- **Gate**: All tests pass

### [x] T223: Implement image serving endpoint for preview/export
- **File**: `exam-platform/backend/app/api/export.py` (extend)
- **Action**: `GET /api/images/questions/{question_id}/{image_id}` serving stored question images at full resolution. `GET /api/images/equations/{question_id}/{equation_id}` for fallback equation images
- **Gate**: Images serve correctly from local disk

### [x] T224: Write ZIP pack exporter for multi-format downloads
- **File**: `exam-platform/backend/app/services/export/zip_packer.py`
- **Action**: Function `pack_exports(paper_build_id, export_record_id)` -> ZIP file containing all generated formats for a single export operation
- **Gate**: ZIP contains all exported files with correct naming

### [x] T225: Phase 8 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: HTML preview and PDF export are visually identical (HTML is source of truth), equations render correctly in both preview and PDF, images at full resolution in PDF, export <10s for 30 questions, all defined formats generate correctly, DOCX export generated via HTML-to-DOCX conversion
- **Gate**: All Phase 8 gate criteria pass

---

## Phase 9 — Cover Page, Watermarking, Branding

**Goal**: Implement cover page builder, watermarking, and branding options.

**Requirements Addressed**: FR-080 through FR-084, FR-091 through FR-093

### [x] T226: Create cover page HTML template
- **File**: `exam-platform/templates/export/cover-page.html`
- **Action**: Template with placeholders: institution name, institution logo, subject, paper number, exam board logo, date, time allowed, total marks, instructions (editable), candidate details box (Name, Candidate Number, Centre Number — each toggleable), confidentiality marking. Starter template variants: GCSE Standard, A-Level Standard, Multiple Choice, Custom
- **Gate**: Template renders with all field combinations

### [x] T227: Write tests for cover page builder service
- **File**: `exam-platform/backend/tests/unit/test_cover_page.py`
- **Action**: Test: generates cover page HTML from PaperBuild cover_page_config, all fields render, optional fields can be toggled, logos render from stored paths
- **Gate**: Tests defined (red phase)

### [x] T228: Implement cover page generation service
- **File**: `exam-platform/backend/app/services/export/cover_page.py`
- **Action**: Function `render_cover_page(paper_build)` -> HTML string using cover-page.html template. Read cover_page_config JSON from PaperBuild. Render all configured fields. Handle optional logos, candidate detail box toggles
- **Gate**: T222 tests pass

### [x] T229: Write tests for watermark service
- **File**: `exam-platform/backend/tests/unit/test_watermark.py`
- **Action**: Test: applies watermark text to PDF pages, supports options (None, school name, DRAFT, MOCK EXAM, NOT FOR DISTRIBUTION, CONFIDENTIAL, custom), Draft status auto-applies DRAFT, Final status switches to school branding
- **Gate**: Tests defined (red phase)

### [x] T230: Implement watermark service
- **File**: `exam-platform/backend/app/services/export/watermark.py`
- **Action**: Function `apply_watermark(html, watermark_config)`: inject CSS watermark overlay (light grey diagonal text) into export HTML. Cover page uses text block confidentiality marking instead of page watermark. Options enum matching spec
- **Gate**: T224 tests pass

### [x] T231: Write tests for header/footer branding
- **File**: `exam-platform/backend/tests/unit/test_branding.py`
- **Action**: Test: configurable header (institution name/logo, left or right aligned), configurable footer (page number, paper title, confidentiality note)
- **Gate**: Tests defined (red phase)

### [x] T232: Implement header/footer branding
- **File**: `exam-platform/backend/app/services/export/watermark.py` (extend)
- **Action**: Inject header/footer CSS into export HTML templates. Header: institution name or logo (configurable alignment). Footer: page number, paper title, confidentiality note. Managed through PaperBuild metadata
- **Gate**: T226 tests pass

### [x] T233: Implement logo upload API
- **File**: `exam-platform/backend/app/api/admin.py` (extend)
- **Action**: `POST /api/settings/logo` (upload institution logo PNG/JPEG, stored locally, persisted across builds). `POST /api/builder/papers/{id}/logo` (upload exam board logo for specific paper). Validate image format and size
- **Gate**: Logos upload, store, and serve correctly

### [x] T234: Implement Draft/Final status management
- **File**: `exam-platform/backend/app/services/paper_builder/builder_service.py` (extend)
- **Action**: `PUT /api/builder/papers/{id}/status` with Draft/Final. Draft auto-applies DRAFT watermark (unless overridden). "Mark as Final" removes DRAFT, applies school branding watermark (or none). Status change creates version snapshot
- **Gate**: Status transitions work; watermark behaviour matches spec

### [x] T235: Implement cover page builder UI
- **File**: `exam-platform/frontend/src/components/cover-page/CoverPageBuilder.tsx`
- **Action**: Form with all cover page fields: institution name, institution logo upload, subject, paper number, exam board logo upload, date, time allowed, total marks, instructions (text editor with starter templates), candidate details box (toggleable fields). Starter template selector (GCSE Standard, A-Level Standard, Multiple Choice, Custom). Live preview in adjacent panel
- **Gate**: All fields configurable; live preview updates

### [x] T236: [P] Implement watermark configuration UI
- **File**: `exam-platform/frontend/src/components/paper-builder/WatermarkConfig.tsx`
- **Action**: Watermark dropdown in paper settings: None, School name, DRAFT, MOCK EXAM, NOT FOR DISTRIBUTION, CONFIDENTIAL, Custom text input. Preview updates to show watermark effect
- **Gate**: Watermark selection persists; preview shows effect

### [x] T237: Integrate cover page into preview and export pipeline
- **File**: `exam-platform/backend/app/services/export/preview_renderer.py` (extend), `exam-platform/backend/app/services/export/pdf_renderer.py` (extend)
- **Action**: Cover page renders as first page in both preview and PDF export. Watermark applied to all subsequent pages. Header/footer branding on all pages (except cover page)
- **Gate**: Preview and PDF show cover page first, watermarks, branding

### [x] T238: Write integration tests for cover page + watermark in PDF
- **File**: `exam-platform/backend/tests/integration/test_cover_watermark_pdf.py`
- **Action**: Generate PDF with configured cover page and watermark. Verify cover page content, watermark text present in PDF, header/footer content
- **Gate**: Tests pass

### [x] T239: Write E2E test for cover page builder flow
- **File**: `exam-platform/frontend/src/__tests__/e2e/cover-page.spec.ts`
- **Action**: Playwright E2E: configure cover page fields, upload logo, select template, verify preview, export PDF
- **Gate**: E2E test passes

### [x] T240: Write frontend unit tests for cover page and watermark components
- **File**: `exam-platform/frontend/src/__tests__/cover-page/`
- **Action**: Tests for CoverPageBuilder, WatermarkConfig components
- **Gate**: All tests pass

### [x] T241: Phase 9 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: cover page renders with all fields, watermarks appear on exported PDFs, Draft/Final toggle changes watermark, logo uploads persist
- **Gate**: All Phase 9 gate criteria pass

---

## Phase 10 — QA Mode, Version History, Batch Generation

**Goal**: Implement QA review gate, version history, and batch paper generation.

**Requirements Addressed**: FR-094 through FR-100, FR-113 through FR-118

### [x] T242: Write tests for QA check engine
- **File**: `exam-platform/backend/tests/unit/test_qa_checker.py`
- **Action**: Test each check: total marks correct (Critical), multi-part groups intact (Critical), no duplicate questions (Critical), mark scheme availability (Warning/Critical), images rendering (Critical), equations rendering (Warning for fallback), time estimate reasonable (Warning if >20% deviation), spec coverage adequate (Warning if <50%), sections have questions (Warning), cover page complete (Warning). Test export blocking on critical failures
- **Gate**: Tests defined (red phase)

### [x] T243: Implement QA check engine
- **File**: `exam-platform/backend/app/services/paper_builder/qa_checker.py`
- **Action**: Function `run_qa_checks(paper_build)` -> QAReport with per-check results (pass/warn/fail, severity, message). Checks: total_marks_correct, multipart_groups_intact, no_duplicates, mark_scheme_available, images_valid, equations_valid, time_estimate_reasonable, spec_coverage_adequate, sections_have_questions, cover_page_complete. Critical failures block export
- **Gate**: T237 tests pass

### [x] T244: Implement QA API endpoint
- **File**: `exam-platform/backend/app/api/paper_builder.py` (extend)
- **Action**: `GET /api/builder/papers/{id}/qa-report` -> QAReport JSON. `POST /api/builder/papers/{id}/export` now checks QA: block on critical, warn on non-critical, allow "Export Anyway" for warnings only
- **Gate**: Integration tests pass

### [x] T245: Write tests for time estimation service
- **File**: `exam-platform/backend/tests/unit/test_time_estimation.py`
- **Action**: Test: auto-estimate = total_marks * 1.0 minutes, user override accepted, QA warning if override differs >20% from estimate
- **Gate**: Tests defined (red phase)

### [x] T246: Implement time estimation
- **File**: `exam-platform/backend/app/services/paper_builder/builder_service.py` (extend)
- **Action**: Auto-calculate duration_minutes = total_marks. Allow user override. QA check compares override to estimate
- **Gate**: T240 tests pass

### [x] T247: Write tests for version history service
- **File**: `exam-platform/backend/tests/unit/test_version_service.py`
- **Action**: Test: auto-save creates version, explicit save creates named version, export creates version, "Mark as Final" creates version, version list returns all versions reverse-chronological, restore creates snapshot of current then applies restored version
- **Gate**: Tests defined (red phase)

### [x] T248: Implement version history service
- **File**: `exam-platform/backend/app/services/paper_builder/version_service.py`
- **Action**: Functions: `create_version(paper_build_id, label, trigger)` -> PaperVersion with JSON snapshot of full PaperBuild state. `list_versions(paper_build_id)` -> list reverse-chronological. `get_version(version_id)` -> PaperVersion. `restore_version(paper_build_id, version_id)` -> creates snapshot of current, then applies restored version as current. Triggers: auto-save (every 5 min idle or 10 changes), explicit save, export, mark-as-final
- **Gate**: T242 tests pass

### [x] T249: Write tests for diff view service
- **File**: `exam-platform/backend/tests/unit/test_version_diff.py`
- **Action**: Test: compares two version snapshots, shows questions added (green), removed (red), reordered (from/to), metadata changes
- **Gate**: Tests defined (red phase)

### [x] T250: Implement version diff service
- **File**: `exam-platform/backend/app/services/paper_builder/version_service.py` (extend)
- **Action**: Function `diff_versions(version_id_a, version_id_b)` -> DiffResult with lists of added questions, removed questions, reordered questions, metadata changes
- **Gate**: T244 tests pass

### [x] T251: Implement version history API endpoints
- **File**: `exam-platform/backend/app/api/paper_builder.py` (extend)
- **Action**: Endpoints: `GET /api/builder/papers/{id}/versions` (list), `GET /api/builder/papers/{id}/versions/{vid}` (detail), `POST /api/builder/papers/{id}/versions` (explicit save with label), `POST /api/builder/papers/{id}/versions/{vid}/restore`, `GET /api/builder/papers/{id}/versions/{vid_a}/diff/{vid_b}` (diff view)
- **Gate**: Integration tests pass

### [x] T252: Write tests for batch variant generation
- **File**: `exam-platform/backend/tests/unit/test_batch_generator.py`
- **Action**: Test: generates N variants with randomised question order within sections, each variant labelled (A, B, etc.), mark schemes generated per variant matching order, within 60 seconds for 5 variants
- **Gate**: Tests defined (red phase)

### [x] T253: Implement batch variant generation service
- **File**: `exam-platform/backend/app/services/paper_builder/batch_generator.py`
- **Action**: Function `generate_variants(paper_build_id, num_variants, randomise_scope, seed)` -> list of PaperBuild records. Randomise question order within sections or across paper. Label each variant. Generate mark schemes per variant matching randomised order. Celery task for async execution
- **Gate**: T247 tests pass

### [x] T254: Write tests for different-paper batch generation
- **File**: `exam-platform/backend/tests/unit/test_batch_different.py`
- **Action**: Test: generates N entirely different papers from same filter criteria, draws without repetition between variants, warns if pool insufficient, each paper is separate PaperBuild record
- **Gate**: Tests defined (red phase)

### [x] T255: Implement different-paper batch generation
- **File**: `exam-platform/backend/app/services/paper_builder/batch_generator.py` (extend)
- **Action**: Function `generate_different_papers(filter_criteria, num_papers, marks_per_paper)` -> list of PaperBuild records. Algorithm: query question bank, distribute questions across papers without repetition. Warn if insufficient questions
- **Gate**: T249 tests pass

### [x] T256: Implement batch generation Celery tasks
- **File**: `exam-platform/backend/app/tasks/batch_tasks.py`
- **Action**: Async tasks for variant generation and different-paper generation. Progress reporting. Timeout handling
- **Gate**: Tasks execute correctly; within performance bounds

### [x] T257: Implement batch generation API endpoints
- **File**: `exam-platform/backend/app/api/paper_builder.py` (extend)
- **Action**: `POST /api/builder/papers/{id}/batch-variants` (num_variants, randomise_scope, seed), `POST /api/builder/batch-generate` (filter_criteria, num_papers, marks_per_paper). Returns task IDs for async tracking. `GET /api/builder/batch/{task_id}/status`
- **Gate**: Integration tests pass

### [x] T258: Implement QA review mode UI
- **File**: `exam-platform/frontend/src/components/paper-builder/QAReview.tsx`
- **Action**: "Run QA Check" button. QA report overlay: summary bar (N pass, N warn, N fail), per-check row with pass/warn/fail icon, severity badge, message. Export blocked on critical (button disabled with tooltip). "Export Anyway" available for warning-only states
- **Gate**: QA report displays correctly; export blocking works

### [x] T259: Implement time estimation display
- **File**: `exam-platform/frontend/src/components/paper-builder/TimeEstimate.tsx`
- **Action**: Display in right panel: "Estimated duration: N minutes". Auto-updates with marks. Override input field. Warning if override differs >20% from auto-estimate. Option to display on cover page
- **Gate**: Time estimate updates live; override works

### [x] T260: Implement version history UI
- **File**: `exam-platform/frontend/src/components/paper-builder/VersionHistory.tsx`, `exam-platform/frontend/src/components/paper-builder/VersionDiff.tsx`
- **Action**: Version history panel: list all versions (auto and named), reverse chronological. Per version: number, label, timestamp, change summary. "Name this version" for explicit saves. "Restore" button with confirmation. Diff view: compare two selected versions, show added/removed/reordered with colour coding
- **Gate**: Version list, naming, restore, and diff all work correctly

### [x] T261: [P] Implement batch generation UI
- **File**: `exam-platform/frontend/src/components/paper-builder/BatchGenerate.tsx`
- **Action**: Batch generation modal: Variant mode (number of variants, randomise scope, seed). Different-paper mode (filter criteria, num papers, marks per paper). Progress indicator. Generated papers appear in "My Drafts" list
- **Gate**: Batch generation triggers and completes; papers appear in drafts

### [x] T262: Write batch generation performance test
- **File**: `exam-platform/backend/tests/integration/test_batch_performance.py`
- **Action**: Generate 5 batch variants from a paper with 30 questions. Assert completes within 60 seconds (NFR-009)
- **Gate**: Performance within bounds

### [x] T263: Write E2E test for QA review flow
- **File**: `exam-platform/frontend/src/__tests__/e2e/qa-review.spec.ts`
- **Action**: Playwright E2E: build paper with known issues (missing mark scheme, broken image), trigger QA, see failures, fix issues, re-run QA, pass, export
- **Gate**: E2E test passes

### [x] T264: Write E2E test for version history flow
- **File**: `exam-platform/frontend/src/__tests__/e2e/version-history.spec.ts`
- **Action**: Playwright E2E: build paper, save version "V1", make changes, save "V2", view diff, restore V1, verify paper state
- **Gate**: E2E test passes

### [x] T265: [P] Write frontend tests for QA, version history, batch components
- **File**: `exam-platform/frontend/src/__tests__/qa-version-batch/`
- **Action**: Unit tests for QAReview, VersionHistory, VersionDiff, BatchGenerate, TimeEstimate components
- **Gate**: All tests pass

### [x] T266: [P] Implement auto-save logic in builder
- **File**: `exam-platform/frontend/src/hooks/useAutoSave.ts`
- **Action**: Custom hook: auto-save after 5 minutes of inactivity or every 10 changes. Creates auto-save version. Indicator in UI showing last save time
- **Gate**: Auto-save triggers correctly; versions created

### [x] T267: Phase 10 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: QA checks identify all critical failures and warnings, export blocked on critical, version history captures all changes, diff view accurate, restore preserves current state, 5 batch variants within 60 seconds
- **Gate**: All Phase 10 gate criteria pass

---

## Phase 11 — Differentiation, Large Print, Accessibility

**Goal**: Implement tiered paper mode (Foundation/Higher) and large print export.

**Requirements Addressed**: FR-085 through FR-090

### [x] T268: Write tests for tiered paper splitting service
- **File**: `exam-platform/backend/tests/unit/test_tiered_export.py`
- **Action**: Test: splits paper into Foundation (Foundation-only + Shared) and Higher (Higher-only + Shared), independent question numbering per tier, cover page indicates tier, produces four PDFs (Foundation Paper, Foundation MS, Higher Paper, Higher MS)
- **Gate**: Tests defined (red phase)

### [x] T269: Implement tiered paper splitting and export
- **File**: `exam-platform/backend/app/services/export/tiered_export.py`
- **Action**: Function `generate_tiered_exports(paper_build)` -> dict with Foundation Paper PDF, Foundation Mark Scheme PDF, Higher Paper PDF, Higher Mark Scheme PDF. Filter PaperQuestion by tier_assignment. Independent question numbering. Tier label on cover page. Consistent section structure within each tier
- **Gate**: T263 tests pass

### [x] T270: Implement tiered paper mode UI
- **File**: `exam-platform/frontend/src/components/paper-builder/TieredMode.tsx`
- **Action**: Toggle in right panel. When active: per-question tier selector (Foundation Only / Shared / Higher Only, default Shared). Colour-coded overlay on canvas: blue (Foundation), orange (Higher), grey (Shared). Marks summary breakdown by tier in right panel. Export panel shows four-PDF output option
- **Gate**: Tier assignment persists; colour coding displays; marks breakdown accurate

### [x] T271: Write tests for large print PDF generation
- **File**: `exam-platform/backend/tests/unit/test_large_print.py`
- **Action**: Test: font size 18pt (from 11-12pt), line spacing 1.5x, margins 2.5cm (from 2cm), images scaled proportionally, MCQ options enlarged, answer lines increased height, completes within 15 seconds for 30 questions
- **Gate**: Tests defined (red phase)

### [x] T272: Create large print HTML template
- **File**: `exam-platform/templates/export/large-print.html`, `exam-platform/templates/export/styles/large-print.css`
- **Action**: Override CSS: font-size 18pt, line-height 1.5, margins 2.5cm, enlarged MCQ option spacing, increased answer line height, proportionally scaled images
- **Gate**: Template renders correctly with enlarged text and spacing

### [x] T273: Implement large print PDF export
- **File**: `exam-platform/backend/app/services/export/large_print.py`
- **Action**: Function `render_large_print_pdf(paper_build)` -> PDF bytes. Use large-print.html template with Playwright rendering. Same content, enlarged format per spec
- **Gate**: T266 tests pass

### [x] T274: Add large print to export panel
- **File**: `exam-platform/frontend/src/components/paper-builder/ExportPanel.tsx` (extend)
- **Action**: Add "Large Print PDF" checkbox to export format options. One-click "Large Print Version" button for convenience
- **Gate**: Large print export triggers and generates correctly

### [x] T275: Implement extensible accessibility variant architecture
- **File**: `exam-platform/backend/app/services/export/accessibility_base.py`
- **Action**: Define base class `AccessibilityVariant` with methods: `get_variant_name()`, `get_css_overrides()`, `get_template()`. LargePrint as first concrete implementation. Architecture designed for future variants (modified contrast, etc.) without refactoring
- **Gate**: Large print uses the extensible architecture; new variants can be added by subclassing

### [x] T276: Integrate tiered export into export API
- **File**: `exam-platform/backend/app/api/export.py` (extend)
- **Action**: When tiered_mode is active and tiered formats selected, export endpoint generates four PDFs (Foundation Paper, Foundation MS, Higher Paper, Higher MS). Export record tracks all generated files
- **Gate**: Integration tests pass

### [x] T277: Write integration test for tiered export e2e
- **File**: `exam-platform/backend/tests/integration/test_tiered_e2e.py`
- **Action**: Create paper with mixed tier assignments, export tiered, verify four PDFs generated with correct questions per tier
- **Gate**: Tests pass

### [x] T278: Write large print performance test
- **File**: `exam-platform/backend/tests/integration/test_large_print_performance.py`
- **Action**: Generate large print PDF for 30-question paper. Assert completes within 15 seconds (NFR-010)
- **Gate**: Performance within bounds

### [x] T279: Write E2E test for tiered paper flow
- **File**: `exam-platform/frontend/src/__tests__/e2e/tiered-paper.spec.ts`
- **Action**: Playwright E2E: activate tiered mode, assign tiers to questions, see colour coding, export, verify four PDFs generated
- **Gate**: E2E test passes

### [x] T280: [P] Write E2E test for large print export
- **File**: `exam-platform/frontend/src/__tests__/e2e/large-print.spec.ts`
- **Action**: Playwright E2E: build paper, click "Large Print Version", verify export generates
- **Gate**: E2E test passes

### [x] T281: [P] Write frontend tests for tiered mode and large print components
- **File**: `exam-platform/frontend/src/__tests__/differentiation/`
- **Action**: Unit tests for TieredMode component (toggle, tier selectors, colour overlay, marks breakdown)
- **Gate**: All tests pass

### [x] T282: Phase 11 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: tiered mode correctly produces Foundation and Higher PDFs, question numbering independent per tier, large print meets font/spacing/margin requirements, large print <15 seconds
- **Gate**: All Phase 11 gate criteria pass

---

## Phase 12 — Collections, Favourites, Usage Tracking

**Goal**: Complete collections system, per-student usage tracking, and remaining export formats. Collections are private to the single operator — no sharing or permission model in this phase. Collection sharing is a deferred feature.

**Requirements Addressed**: FR-051 through FR-060, FR-111, FR-112

### [x] T283: Write tests for collections full feature
- **File**: `exam-platform/backend/tests/unit/test_collections_full.py`
- **Action**: Test: create/name/describe collections, add questions from browser or paper build, list collections with counts and last modified date, remove questions from collection, delete collection. No sharing tests (deferred feature — see below)
- **Gate**: Tests defined (red phase)

### [x] T284: Implement collections full feature (backend)
- **File**: `exam-platform/backend/app/api/collections.py` (extend), `exam-platform/backend/app/services/collections_service.py`
- **Action**: Full CRUD for single-user collections: `POST /api/collections` (create), `GET /api/collections` (list with counts, last modified), `PUT /api/collections/{id}` (update name/description), `DELETE /api/collections/{id}`, `POST /api/collections/{id}/questions` (add), `DELETE /api/collections/{id}/questions/{qid}` (remove). No sharing endpoints in this phase. The Collection model's `is_shared` and `shared_with` fields remain in the schema for future use but no API surface exposes them yet. Add a `// DEFERRED: sharing` comment in the API router
- **Gate**: T278 tests pass

### [x] T285: Write tests for per-student usage tracking
- **File**: `exam-platform/backend/tests/unit/test_student_usage.py`
- **Action**: Test: StudentProfile CRUD for tutor accounts, QuestionUsageRecord associated with StudentProfile, "not used with [Student] in last N months" filter, question cards show usage per student
- **Gate**: Tests defined (red phase)

### [x] T286: Implement per-student usage tracking
- **File**: `exam-platform/backend/app/services/usage_service.py`
- **Action**: StudentProfile management (CRUD) for tutor-role users. QuestionUsageRecord extended with optional student_profile_id. Endpoints: `GET /api/students` (list tutor's students), `POST /api/students` (create), `PUT /api/students/{id}`, `DELETE /api/students/{id}`. Question browser gains "student context" filter param (student_profile_id). "Not used with [Student] in last N months" query
- **Gate**: T280 tests pass

### [x] T287: Implement per-student usage tracking API endpoints
- **File**: `exam-platform/backend/app/api/questions.py` (extend)
- **Action**: Add `student_id` and `not_used_with_student_months` filter params to question list endpoint. Question response includes per-student usage data when student context is active
- **Gate**: Integration tests pass

### [x] T288: Implement collections full UI
- **File**: `exam-platform/frontend/src/components/collections/CollectionDetail.tsx`
- **Action**: Collection detail page: list questions, remove, add from browser. Create/rename/delete collections. No sharing UI in this phase (sharing is a deferred feature — do not implement ShareModal yet). Leave a `// TODO (deferred): sharing` comment in CollectionsPage where sharing controls would appear
- **Gate**: Full single-user collection workflow works; no sharing UI present

### [x] T289: Implement student context in question browser UI
- **File**: `exam-platform/frontend/src/components/question-browser/StudentContext.tsx`
- **Action**: Dropdown in question browser: "Student context: [dropdown of tutor's students | None]". When active: question cards show "Last used with [Name]: [date]", "Already seen by [Name]" indicator. "Not used with [Student] in N months" filter chip
- **Gate**: Student context filters correctly; usage indicators display

### [x] T290: [P] Implement usage display in question cards
- **File**: `exam-platform/frontend/src/components/question-browser/QuestionCard.tsx` (extend)
- **Action**: "Last used: N months ago" on question cards. "Used N times" count badge on hover. Greyed out style for recently used questions when "Not Used Recently" filter is active
- **Gate**: Usage data displays correctly

### [x] T291: Implement complete export format panel
- **File**: `exam-platform/frontend/src/components/paper-builder/ExportPanel.tsx` (extend)
- **Action**: All format options: Print PDF, Screen PDF, Mark Scheme PDF, Interleaved PDF, Large Print PDF, Foundation PDF (if tiered), Higher PDF (if tiered), JSON Build File. All selected formats generated in single export. Available as individual downloads or ZIP
- **Gate**: All formats selectable and generate correctly

### [x] T292: [P] Implement time estimation display on cover page
- **File**: `exam-platform/backend/app/services/export/cover_page.py` (extend)
- **Action**: Add optional time estimate display to cover page template. Configurable via cover_page_config
- **Gate**: Time estimate appears on cover page when enabled

### [x] T293: Write integration test for per-student tracking e2e
- **File**: `exam-platform/backend/tests/integration/test_student_tracking_e2e.py`
- **Action**: Create tutor account, create student profiles, build paper, export, verify usage records per student, filter questions excluding recently used per student
- **Gate**: Tests pass

### [x] T294: Write E2E test for collections workflow
- **File**: `exam-platform/frontend/src/__tests__/e2e/collections.spec.ts`
- **Action**: Playwright E2E: create collection, add questions from browser, rename collection, remove a question, delete collection. No sharing steps (deferred)
- **Gate**: E2E test passes

### [x] T295: Write E2E test for per-student usage flow
- **File**: `exam-platform/frontend/src/__tests__/e2e/student-usage.spec.ts`
- **Action**: Playwright E2E: tutor creates student, sets student context, builds paper, exports, verifies usage recorded, filters exclude used questions
- **Gate**: E2E test passes

### [x] T296: [P] Write frontend tests for collections and usage components
- **File**: `exam-platform/frontend/src/__tests__/collections-usage/`
- **Action**: Unit tests for CollectionDetail, ShareModal, StudentContext, usage display components
- **Gate**: All tests pass

### [x] T297: [P] Implement Pydantic schemas for Collection and StudentProfile
- **File**: `exam-platform/backend/app/schemas/collection.py`, `exam-platform/backend/app/schemas/student_profile.py`
- **Action**: Request/response schemas for Collection CRUD, sharing, StudentProfile CRUD
- **Gate**: Schema validation tests pass

### [x] T298: [P] Implement download pack API enhancements
- **File**: `exam-platform/backend/app/api/downloads.py` (extend)
- **Action**: Extend download pack to support: "Complete Set" download for ResourceGroup (paper + mark scheme + examiner report as ZIP), scoped download packs for student profiles
- **Gate**: Integration tests pass

### [x] T299: Implement "Add to Collection" from paper builder
- **File**: `exam-platform/frontend/src/components/paper-builder/AddToCollection.tsx`
- **Action**: Right-click or context menu on question in canvas: "Add to Collection" option. Select existing collection or create new. Also available via bulk action on selected questions
- **Gate**: Questions add to collections from builder

### [x] T300: [P] DEFERRED — Collection sharing (placeholder task)
- **File**: `exam-platform/backend/tests/integration/test_collection_sharing.py` (stub file only)
- **Action**: Create a stub test file with a single skipped test and a comment explaining sharing is a deferred feature. The Collection model already has `is_shared` and `shared_with` fields — do not remove them. No sharing implementation in Phase 12. When sharing is later enabled, this task becomes the entry point
- **Gate**: Stub file created; no sharing code implemented

### [x] T301: [P] Implement question usage recording on export
- **File**: `exam-platform/backend/app/services/paper_builder/usage_tracker.py` (extend)
- **Action**: On export: for each question in paper, create/update QuestionUsageRecord with user_id, paper_build_id, student_profile_id (if set), timestamp. Update question's last_used and times_used counts
- **Gate**: Usage records created correctly on export

### [x] T302: [P] Implement "not used in N months" filter chip options
- **File**: `exam-platform/frontend/src/components/question-browser/FilterChipBar.tsx` (extend)
- **Action**: Add "Not Used in Last N Months" filter chip with options: 3 months, 6 months, 1 year, 2 years. Works with both general usage and per-student context
- **Gate**: Filter chip works correctly

### [x] T303: Phase 12 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: collections CRUD works for single operator (sharing confirmed deferred), per-student usage tracking filters correctly, all export formats generate from single action, usage data persists. Confirm sharing placeholder task exists with comment
- **Gate**: All Phase 12 gate criteria pass

---

## Phase 13 — Spec Coverage Heatmap, Analytics

**Goal**: Provide visual specification coverage analytics.

**Requirements Addressed**: Spec section "Specification Coverage Heatmap"

### [x] T304: Write tests for heatmap data service
- **File**: `exam-platform/backend/tests/unit/test_heatmap_service.py`
- **Action**: Test: generates heatmap data from spec points and question bank. Cell states: on current paper (dark green), in bank not on paper (light green), pre-reform only (amber), not in bank (red/empty). Per paper and per bank-wide
- **Gate**: Tests defined (red phase)

### [x] T305: Implement heatmap data service
- **File**: `exam-platform/backend/app/services/heatmap_service.py`
- **Action**: Functions: `get_paper_coverage_heatmap(paper_build_id, board, subject, level)` -> grid data (rows = top-level spec topics, columns = sub-topics, cell state), `get_bank_coverage_heatmap(board, subject, level)` -> bank-wide coverage, `get_coverage_stats(paper_build_id)` -> covered count, uncovered count, percentage
- **Gate**: T299 tests pass

### [x] T306: Implement heatmap API endpoints
- **File**: `exam-platform/backend/app/api/paper_builder.py` (extend)
- **Action**: `GET /api/builder/papers/{id}/coverage-heatmap` (paper-specific), `GET /api/admin/coverage-heatmap` (bank-wide, with board/subject/level params), `GET /api/builder/papers/{id}/coverage-stats` (summary stats)
- **Gate**: Integration tests pass

### [x] T307: Implement heatmap React component
- **File**: `exam-platform/frontend/src/components/heatmap/SpecHeatmap.tsx`
- **Action**: Grid/table visualisation: rows = top-level spec topics, columns = sub-topics. Cell colours: dark green (on current paper), light green (in bank, not on paper), amber (pre-reform only), red/empty (not in bank). Hover shows spec point code and description. Click navigates to filtered question browser
- **Gate**: Heatmap renders with correct colours; hover/click work

### [x] T308: Implement compact heatmap in builder right panel
- **File**: `exam-platform/frontend/src/components/paper-builder/CompactHeatmap.tsx`
- **Action**: Collapsed by default in right panel. Shows coverage percentage and "View Full Heatmap" button. Expands to show compact grid. Updates live as questions added/removed
- **Gate**: Compact heatmap updates live; expands correctly

### [x] T309: Implement full-page heatmap overlay
- **File**: `exam-platform/frontend/src/pages/HeatmapPage.tsx`
- **Action**: Full-page version accessible via "View Full Heatmap" button. Shows complete spec coverage grid with all detail. Subject/board/level selectors. Paper selector (or bank-wide)
- **Gate**: Full heatmap renders with all spec points

### [x] T310: Implement live spec coverage in builder (extend)
- **File**: `exam-platform/frontend/src/components/paper-builder/SpecCoverage.tsx` (extend)
- **Action**: Integrate with heatmap data: compact list of spec points covered, uncovered count, coverage percentage, live update
- **Gate**: Coverage data accurate and live

### [x] T311: Implement standalone admin coverage report
- **File**: `exam-platform/frontend/src/components/admin/CoverageReport.tsx`
- **Action**: Bank-wide spec coverage report (not tied to specific paper). Per subject/board/level statistics. Table or grid showing which spec points have questions and how many
- **Gate**: Admin report shows accurate bank-wide coverage

### [x] T312: [P] Implement per-paper coverage report export
- **File**: `exam-platform/backend/app/services/export/coverage_report.py`
- **Action**: Function `export_coverage_report(paper_build_id)` -> PDF or HTML showing grid of spec points covered by the paper. Optional additional export alongside paper PDF
- **Gate**: Coverage report generates correctly

### [x] T313: Write integration test for heatmap data accuracy
- **File**: `exam-platform/backend/tests/integration/test_heatmap_accuracy.py`
- **Action**: Create paper with known spec coverage, generate heatmap, verify cell states match expected coverage
- **Gate**: Tests pass

### [x] T314: Write E2E test for heatmap in builder
- **File**: `exam-platform/frontend/src/__tests__/e2e/heatmap.spec.ts`
- **Action**: Playwright E2E: build paper, view compact heatmap in right panel, expand to full heatmap, verify coverage updates when questions added
- **Gate**: E2E test passes

### [x] T315: [P] Write frontend tests for heatmap components
- **File**: `exam-platform/frontend/src/__tests__/heatmap/`
- **Action**: Unit tests for SpecHeatmap, CompactHeatmap, CoverageReport components
- **Gate**: All tests pass

### [x] T316: [P] Implement Pydantic schemas for heatmap data
- **File**: `exam-platform/backend/app/schemas/heatmap.py`
- **Action**: Define schemas: HeatmapCell, HeatmapRow, HeatmapResponse, CoverageStats
- **Gate**: Schema validation tests pass

### [x] T317: Phase 13 gate validation
- **File**: N/A (validation task)
- **Action**: Verify gate criteria: heatmap correctly reflects paper coverage vs bank availability, live coverage updates in builder, standalone admin report accurate
- **Gate**: All Phase 13 gate criteria pass

---

## Phase 14 — Admin Interface

**Goal**: Build the full admin dashboard with all review queues, management views, user management, keyboard shortcuts, and final polish.

**Requirements Addressed**: FR-119 through FR-128, spec sections: Admin Interface, Keyboard Shortcuts

### [x] T318: Implement crawl health dashboard UI
- **File**: `exam-platform/frontend/src/components/admin/CrawlDashboard.tsx`, `exam-platform/frontend/src/components/admin/BoardHealthPanel.tsx`
- **Action**: Per-board panel: last crawl time, success rate, new resources, errors, anomaly status, robots.txt compliance. Manual trigger buttons (full/incremental, per board or all). Auto-refresh every 30 seconds
- **Gate**: Dashboard shows correct data; manual trigger works

### [x] T319: [P] Implement crawl log viewer UI
- **File**: `exam-platform/frontend/src/components/admin/CrawlLogViewer.tsx`
- **Action**: Filterable list of crawl runs. Expandable detail per run: resources discovered, updated, failed, errors. Filter by board, date range, status
- **Gate**: Log viewer renders and filters correctly

### [x] T320: Implement resource review queue UI
- **File**: `exam-platform/frontend/src/components/admin/ResourceReviewQueue.tsx`
- **Action**: List resources flagged for low metadata confidence. Per resource: current metadata, confidence score, source URL. Admin actions: approve (metadata correct), edit metadata (inline form), reject (mark unavailable)
- **Gate**: Review queue loads; admin actions work

### [x] T321: Implement question review queue UI
- **File**: `exam-platform/frontend/src/components/admin/QuestionReviewQueue.tsx`
- **Action**: Flagged questions with low extraction confidence. Per question: rendered preview, extraction metadata, confidence score. Admin actions: approve, edit boundaries/metadata, reject
- **Gate**: Review queue loads; admin actions work

### [x] T322: Implement spec mapping review queue UI
- **File**: `exam-platform/frontend/src/components/admin/SpecMappingReviewQueue.tsx`
- **Action**: Questions with low-confidence spec mappings. Per question: question text, proposed spec points with confidence scores. Admin: approve, adjust (select different spec points), reject. Bulk approve for high-confidence batches
- **Gate**: Review queue loads; all admin actions work

### [x] T323: Implement examiner insight review queue UI
- **File**: `exam-platform/frontend/src/components/admin/ExaminerInsightReviewQueue.tsx`
- **Action**: Extracted insights pending approval. Per insight: insight text, type, linked question preview. Admin: confirm (approve as-is), edit (modify text/type), reject
- **Gate**: Review queue loads; admin actions work

### [x] T324: Implement specification map management UI
- **File**: `exam-platform/frontend/src/components/admin/SpecMapManager.tsx`
- **Action**: Browse, search, add, edit, version SpecificationPoint records. Tree view showing hierarchical structure. Per spec point: code, description, version, coverage count (how many questions mapped). Inline edit. "Add Spec Point" form
- **Gate**: CRUD operations work; tree view renders correctly

### [x] T325: Implement private corpus upload UI
- **File**: `exam-platform/frontend/src/components/admin/PrivateUpload.tsx`
- **Action**: Upload form: PDF file selector, fields for board, subject, qualification_level, year, session, component, document_type. Upload stores to private segment, triggers extraction pipeline. Progress indicator. Success/error feedback
- **Gate**: Upload works; extraction triggers; paper appears in private segment

### [x] T326: Implement storage monitor UI
- **File**: `exam-platform/frontend/src/components/admin/StorageMonitor.tsx`
- **Action**: Disk usage breakdown: public PDFs, private PDFs, question images, mark schemes, exports, database. Visualised as bar chart or gauge. Warning at 80% capacity
- **Gate**: Storage stats display correctly

### [x] T327: Write tests for user management API
- **File**: `exam-platform/backend/tests/integration/test_api_user_management.py`
- **Action**: Test: create user, edit user, disable user, assign role, list users, manage student profiles. Admin-only access
- **Gate**: Tests defined (red phase)

### [x] T328: Implement user management API
- **File**: `exam-platform/backend/app/api/admin.py` (extend)
- **Action**: Endpoints: `GET /api/admin/users` (list), `POST /api/admin/users` (create), `PUT /api/admin/users/{id}` (edit), `PUT /api/admin/users/{id}/disable`, `PUT /api/admin/users/{id}/role` (assign role). Admin-only access
- **Gate**: T322 tests pass

### [x] T329: Implement user management UI
- **File**: `exam-platform/frontend/src/components/admin/UserManager.tsx`
- **Action**: User list with search, role filter. Create user form. Edit user inline. Disable/enable toggle. Role assignment dropdown. Manage student profiles for tutor accounts
- **Gate**: Full user management workflow works

### [x] T330: Implement keyboard shortcuts
- **File**: `exam-platform/frontend/src/utils/keyboardShortcuts.ts`, `exam-platform/frontend/src/hooks/useKeyboardShortcuts.ts`
- **Action**: Implement all paper builder shortcuts per spec. Help overlay accessible via `?`. Shortcuts include: save (Ctrl+S), undo (Ctrl+Z), preview (Ctrl+P), export (Ctrl+E), add section (Ctrl+Shift+S), search focus (Ctrl+K), QA check (Ctrl+Q). Global registration with conflict prevention
- **Gate**: All shortcuts trigger correct actions; help overlay displays

### [x] T331: [P] Implement keyboard shortcuts help overlay
- **File**: `exam-platform/frontend/src/components/shared/ShortcutsHelp.tsx`
- **Action**: Modal showing all keyboard shortcuts grouped by context (global, builder, browser, admin). Triggered by `?` key
- **Gate**: Help overlay displays all shortcuts

### [x] T332: Write storage monitor API endpoint
- **File**: `exam-platform/backend/app/api/admin.py` (extend)
- **Action**: `GET /api/admin/storage` returning disk usage breakdown per segment (public, private, images, mark_schemes, exports, database). Warning threshold at 80%
- **Gate**: Integration test passes

### [x] T333: Implement private corpus upload API endpoint
- **File**: `exam-platform/backend/app/api/admin.py` (extend)
- **Action**: `POST /api/admin/upload` accepting PDF file + metadata. Stores to private segment, creates Resource record with segment=Private, triggers extraction pipeline
- **Gate**: Integration test passes

### [x] T334: WCAG 2.1 AA compliance audit and fixes
- **File**: Multiple frontend files
- **Action**: Audit all components for WCAG 2.1 Level AA: colour contrast ratios, keyboard navigation, ARIA labels, focus management, screen reader compatibility. Fix identified issues. Add skip navigation links. Ensure all interactive elements are keyboard-accessible
- **Gate**: Automated accessibility audit passes (axe-core); manual keyboard navigation verified

### [x] T335: [P] Implement responsive refinement
- **File**: `exam-platform/frontend/src/styles/responsive.css`
- **Action**: Responsive down to 768px for catalogue browsing and question browser (paper builder remains 1200px min). Breakpoint-specific layouts for catalogue cards, filter sidebar collapse, navigation menu
- **Gate**: Catalogue usable at 768px; builder shows message at narrow viewports

### [x] T336: Implement loading, error, and empty states
- **File**: `exam-platform/frontend/src/components/shared/LoadingState.tsx`, `exam-platform/frontend/src/components/shared/ErrorState.tsx`, `exam-platform/frontend/src/components/shared/EmptyState.tsx`
- **Action**: Consistent loading spinners/skeletons, error messages with retry buttons, empty state illustrations with action prompts. Applied across all pages: catalogue, questions, builder, collections, admin
- **Gate**: All pages show appropriate states

### [x] T337: Implement admin dashboard page (aggregated view)
- **File**: `exam-platform/frontend/src/pages/AdminPage.tsx`
- **Action**: Admin landing page with summary cards: crawl health summary, review queue counts (resources, questions, spec mappings, examiner insights), storage usage, user count. Links to individual admin views
- **Gate**: Dashboard shows correct aggregate data

### [x] T338: Write E2E test for admin crawl dashboard flow
- **File**: `exam-platform/frontend/src/__tests__/e2e/admin-crawl.spec.ts`
- **Action**: Playwright E2E: admin logs in, views crawl dashboard, triggers manual crawl, views crawl logs, checks health metrics
- **Gate**: E2E test passes

### [x] T339: Write E2E test for admin review queue flow
- **File**: `exam-platform/frontend/src/__tests__/e2e/admin-review.spec.ts`
- **Action**: Playwright E2E: admin views review queues (resources, questions, spec mappings, insights), performs approve/edit/reject actions
- **Gate**: E2E test passes

### [x] T340: Write E2E test for private upload flow
- **File**: `exam-platform/frontend/src/__tests__/e2e/admin-upload.spec.ts`
- **Action**: Playwright E2E: admin uploads private PDF, fills metadata, verifies extraction triggered, paper appears in private catalogue
- **Gate**: E2E test passes

### [x] T341: [P] Write frontend tests for admin components
- **File**: `exam-platform/frontend/src/__tests__/admin/`
- **Action**: Unit tests for all admin components: CrawlDashboard, CrawlLogViewer, ResourceReviewQueue, QuestionReviewQueue, SpecMappingReviewQueue, ExaminerInsightReviewQueue, SpecMapManager, PrivateUpload, StorageMonitor, UserManager
- **Gate**: All tests pass

### [x] T342: Write performance tests for search at scale
- **File**: `exam-platform/backend/tests/integration/test_search_performance.py`
- **Action**: Load synthetic data (200K resources, 10M questions). Verify catalogue search <1s, question search <1s. Load test with 500 concurrent simulated users
- **Gate**: Performance targets met

### [x] T343: Write PDF visual regression tests
- **File**: `exam-platform/backend/tests/integration/test_pdf_visual_regression.py`
- **Action**: Generate PDFs from standardised test papers covering all question types, equations, images. Compare against baseline renders. Flag visual regressions
- **Gate**: No visual regressions detected

### [x] T344: [P] Create README and deployment documentation
- **File**: `exam-platform/README.md`
- **Action**: Setup instructions, environment requirements, Docker Compose guide, Makefile usage, configuration guide, development workflow, testing guide
- **Gate**: New developer can set up and run the project following README

### [x] T345: Phase 14 gate validation (Final gate)
- **File**: N/A (validation task)
- **Action**: Verify all Phase 14 gate criteria: admin dashboard views functional, review queues work, user management CRUD with role enforcement, keyboard shortcuts functional, WCAG 2.1 AA compliance verified. Run full test suite across all phases
- **Gate**: All gate criteria for all phases pass; system ready for deployment

---

## Dependency Graph

```
Phase 0 (T001-T012)
  |
  v
Phase 1 (T013-T041)
  |
  v
Phase 2 (T042-T072)
  |
  v
Phase 3 (T073-T085)
  |
  v
Phase 4 (T086-T101) ----+
  |                      |
  v                      |
Phase 5 (T102-T118) ----+---> Phase 6 (T119-T155)
                                |
                                v
                          Phase 7 (T156-T191)
                                |
                                v
                          Phase 8 (T192-T220)
                                |
                          +-----+-----+
                          |           |
                          v           v
                    Phase 9      Phase 10
                   (T221-T236) (T237-T262)
                          |           |
                          +-----+-----+
                                |
                          +-----+-----+
                          |           |
                          v           v
                    Phase 11     Phase 12
                   (T263-T277) (T278-T298)
                          |           |
                          +-----+-----+
                                |
                                v
                          Phase 13 (T299-T312)
                                |
                                v
                          Phase 14 (T313-T340)
```

### Intra-Phase Dependencies

**Phase 0**: T001 -> T002, T006, T007, T008 -> T009 -> T010 -> T011, T012. T003, T004, T005 are parallel.

**Phase 1**: T013 -> T014 -> T016. T017 -> T018. T019 -> T020. T021 -> T022. T023/T024 -> T025. T026 -> T027. T028 -> T029. T030 -> T031. T032 -> T033. T034 -> T035. T037 -> T038. T036 is parallel with any. T039 parallel with adapters. T040 depends on T035, T039.

**Phase 2**: T042 -> T043. T044 -> T045. T046 -> T047. T048 -> T049. T050 -> T052 (after T051). T053 -> T054. T055 -> T056. T057 -> T058. T059, T060, T061 are parallel. T062 depends on T059-T061. T063 -> T064. T065 -> T066. T067 -> T068 -> T069.

**Phase 6**: T119-T126 (auth) before T127+ (UI requiring auth). T138-T154 (frontend) depend on T127-T137 (backend APIs).

**Phase 7**: T156-T158 (models) before T159-T163 (builder service) before T169-T181 (frontend).

---

## Parallel Execution Guide

Within each phase, tasks marked [P] can be executed simultaneously. Examples:

**Phase 0**: T003, T004, T005 can all run in parallel after T001 and T002.

**Phase 1**: T036 (Pydantic schemas) can run while adapter implementations (T027, T029) are in progress.

**Phase 2**: T051 (research), T060, T061, T070, T071 can run in parallel with the main extraction pipeline work.

**Phase 6**: T132 (FTS5 research), T137 (download API), T140 (TypeScript types), T148 (favourites page), T151 (frontend tests), T154 (route guards) are all parallel.

**Phase 7**: T157, T168, T186, T187, T188, T189 can execute in parallel.

---

## Validation Checklist

- [ ] All 14 phases have corresponding task sections
- [ ] All spec FRs (FR-001 through FR-132) are covered by at least one task
- [ ] All NFRs (NFR-001 through NFR-010) have corresponding test tasks
- [ ] Tests come before implementation in TDD pairs
- [ ] Every task has an exact file path
- [ ] Parallel tasks [P] are truly independent
- [ ] Multi-part question integrity (FR-037 through FR-041) covered in Phase 7
- [ ] All six export formats (FR-111) covered in Phase 8/12
- [ ] Mark scheme layout (extra working space, transitional page, mark scheme pages) covered in Phase 8
- [ ] All four personas' journeys are supported by the task set
- [ ] Research tasks R-001 through R-007 have corresponding tasks
- [ ] Phase gate validations are present for all 14 phases
- [ ] Alembic migrations generated for each phase introducing new models
- [ ] Seed data tasks for topic taxonomies and spec points are present
- [ ] Admin review queues covered for: resources, questions, spec mappings, examiner insights
- [ ] Keyboard shortcuts covered in Phase 14
- [ ] WCAG 2.1 AA audit covered in Phase 14
- [ ] Performance tests for search, export, and batch generation present

---

## Clarifications

### Resolved (2026-04-03)

All clarifications have been answered. Decisions are encoded directly in the relevant tasks above. Summary for reference:

1. **Answer space heuristics** — Developer's discretion using UK exam conventions. Heuristics documented as constants in `backend/app/constants/answer_space.py` (T007): 6 lines/mark for structured, full page for 8+ mark extended writing, boxed grid for calculations, no lines for MCQ, half-page annotation area for diagram-based.

2. **NOT AI — algorithmic only** — The extraction pipeline (Phase 2) and spec mapping pipeline (Phase 4) are entirely algorithmic: rule-based PDF parsing (pdfplumber/PyMuPDF), regex and pattern matching, coordinate-based region detection, keyword overlap scoring. All references to AI models, ML, GPU, neural networks, embeddings, CLIP, pix2tex, nougat, and sentence-transformers have been removed from the tasks. Research tasks R-001, R-003, R-004 now document algorithmic heuristics.

3. **Spec point seed data** — Official specification PDFs are downloaded from exam board websites (T089) and algorithmically extracted using pdfplumber (T090). Edge cases (split pages, sub-points, multiple levels, pre-reform versions, table vs prose layouts) are documented in T091. The six target specs are: OCR Economics GCSE/A-Level, OCR Computer Science GCSE/A-Level, AQA Mathematics GCSE/A-Level.

4. **Examiner report fallback** — Partial extraction attempted first (T111). If per-question confidence < 0.4, entire report stored as a `ReferenceSupplement` linked to the paper with `fallback_used=True`. Research task R-007 calibrates the confidence threshold.

5. **Rendering architecture — HTML-first** — Phase 8 goal and tasks updated. HTML/CSS templates are the canonical source of truth. Preview IS the HTML render (no separate engine). PDF export = Playwright printing HTML. DOCX export = HTML-to-DOCX conversion (T210). Task T202 updated to clarify preview and PDF are the same HTML.

6. **Shared collections — deferred** — Single-user system. Collections are private to the single operator. Sharing model is fully deferred: Collection model retains `is_shared`/`shared_with` fields (marked with deferred comments), no sharing API or UI implemented. T300 is a stub placeholder task. Phase 12 gate updated accordingly.

7. **Docker Compose — incremental** — Phase 0 (T004) starts with backend + database only. Redis and Celery worker added to compose in Phase 1 (T035) when Celery tasks are introduced. Other services added as their phases introduce them.

---

*Tasks generated from plan: `spec/20260403-pdf-exam-collector/plan.md`*
*Tasks document status: Ready for Review*
*Clarifications resolved: 2026-04-03*
