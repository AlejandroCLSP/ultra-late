# Architecture Audit — Exam Platform

> Living document. Update this when making structural changes.
> Last reviewed: 2026-04-06

---

## What This System Does

UK exam paper collection and builder platform:
1. **Crawl** — Scrapes exam board sites (AQA, OCR) to download question papers, mark schemes, examiner reports
2. **Extract** — 10-stage pipeline processes each PDF to extract questions, equations, images, tables
3. **Browse** — Teachers/tutors filter the question catalogue with FTS5 full-text search
4. **Build** — Drag-and-drop paper builder assembles questions into custom exam papers
5. **Export** — Papers exported as PDF, DOCX, large-print variants, tiered bundles

---

## Stack

| Layer | Technology |
|---|---|
| Backend API | Python 3.12 + FastAPI |
| ORM / DB | SQLAlchemy + SQLite (Alembic migrations) |
| Async tasks | Celery (crawl + extraction jobs) |
| PDF processing | pdfplumber (text), PyMuPDF (images) |
| Frontend | React 18 + TypeScript + Vite |
| State management | Zustand (authStore, builderStore, setupStore) |
| Styling | Tailwind CSS |

---

## Backend Structure

```
app/
  main.py           — FastAPI app factory, CORS, router mounting
  config.py         — Settings via pydantic-settings
  database.py       — SQLAlchemy engine + get_db dependency
  models/           — SQLAlchemy ORM models (one file per entity)
  schemas/          — Pydantic request/response schemas
  api/              — FastAPI routers (thin — delegates to services)
  services/
    auth/           — JWT auth + RBAC
    crawler/        — Board-specific crawl adapters (AQA, OCR)
    extraction/     — 10-stage PDF extraction pipeline
    export/         — PDF/DOCX/zip export renderers
    paper_builder/  — Paper build business logic
    search/         — FTS5 full-text search
  tasks/            — Celery task definitions (crawl, extraction, batch)
```

### INVARIANT: API layer is thin
API endpoints in `app/api/` must only:
- Validate inputs (via FastAPI + Pydantic)
- Call a service function
- Return a serialised response

Do NOT put business logic in API endpoints. Query-building, filtering, and 
computation belong in `app/services/`.

### INVARIANT: Services are DB-aware, pipeline is not
The extraction pipeline (`app/services/extraction/pipeline.py`) runs 
outside a DB request context. It operates on raw bytes and returns a 
`PipelineResult`. The Celery task layer (`app/tasks/extraction_tasks.py`) 
is responsible for persisting `PipelineResult` to the DB.

### INVARIANT: Models mirror a single migration squash
When adding a model column, you need:
1. A new Alembic migration file
2. The column on the SQLAlchemy model
3. A field on the relevant Pydantic schema (if it should be in responses)
All three must stay in sync.

---

## Frontend Structure

```
src/
  App.tsx           — BrowserRouter + NavBar + route definitions
  pages/            — Page-level components (one per route)
  components/       — Feature components, organised by domain
    admin/          — Admin panel components
    catalogue/      — Resource catalogue
    collections/    — Collection management
    paper-builder/  — Builder canvas, sections, questions
    preview/        — A4 preview panel
    question-browser/ — Question filter + card
    shared/         — Reusable primitives (Button, Modal, Badge, etc.)
  store/
    authStore.ts    — Auth state + JWT token management
    builderStore.ts — Paper builder state (current paper, sections, questions)
    setupStore.ts   — First-run wizard state
  services/
    api.ts          — Base fetch client with auth token injection
    paperBuilder.ts — Paper builder API calls
    catalogue.ts    — Resource catalogue API calls
    questions.ts    — Question browser API calls
    (others)
  types/            — TypeScript type definitions (mirrors backend schemas)
  hooks/            — Custom React hooks
```

### INVARIANT: Single source of truth for paper state
`builderStore.ts` owns all paper state. Components must NOT maintain local 
copies of paper/section/question data. Read from store, call store actions.

### INVARIANT: API client is in services/api.ts
Never write raw `fetch()` calls in components or stores. Use the typed `api` 
object from `services/api.ts`. This ensures consistent auth header injection 
and error handling.

---

## Data Flow: PDF → Question

```
AQA website
    ↓  (Playwright crawl)
CrawlLog + Resource (DB) + PDF file (disk)
    ↓  (Celery: extraction_tasks.py)
ExtractionPipeline.run(pdf_bytes)
    ↓
PipelineResult
    ├── questions_extracted = N
    ├── groups_extracted = N
    ├── errors = [...]
    └── overall_confidence = 0.0–1.0
    ↓  (Celery task persists to DB)
Question records (review_status = PendingReview if confidence < 0.7)
    ↓  (Admin approves via /api/admin/review/questions)
Question.review_status = AdminApproved
    ↓  (available in question browser)
Teacher searches, adds to paper, exports
```

---

## Auth & RBAC

Roles (ascending privilege): `STUDENT` < `TEACHER` < `ELEVATED_TEACHER` < `ADMINISTRATOR`

- `get_current_user` — extracts user from JWT, raises 401 if invalid
- `require_role([UserRole.ADMINISTRATOR])` — FastAPI dependency, raises 403

Auth IS fully implemented as of Phase 14. Any comment saying "auth to be added 
in Phase 14" is stale and should be removed when encountered.

---

## Known Stale Patterns (Do Not Repeat)

1. **Phase N comments** — "Phase 3 endpoints", "Phase 14 TODO" etc. are 
   obsolete. The app is no longer being built phase-by-phase. Remove on sight.

2. **`except Exception: pass`** — Never swallow exceptions silently. 
   At minimum: `logger.warning("...", exc_info=True)`.

3. **Full paper reload after every mutation** — `builderStore` currently calls 
   `getPaper()` after every addSection/addQuestion/etc. This causes 6+ extra 
   network round-trips per user action. The correct pattern is optimistic 
   update → confirm in background.

4. **Lazy imports inside try blocks in pipeline** — Each pipeline stage does 
   `from app.services.extraction.xxx import xxx` inside a try block. This was 
   done to isolate import failures but makes the dependency graph invisible. 
   Prefer top-level imports with explicit error handling.
