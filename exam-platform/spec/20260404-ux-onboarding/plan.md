# UX and Onboarding Overhaul -- Implementation Plan

**Project**: UK Exam Paper Platform
**Document**: Implementation Plan
**Date**: 2026-04-04
**Status**: Ready for Review
**Specification**: `spec/20260404-ux-onboarding/spec.md`
**Phase**: 15 (Post-launch UX remediation)

---

## Table of Contents

1. [Plan Overview](#1-plan-overview)
2. [Technical Context](#2-technical-context)
3. [Implementation Phases](#3-implementation-phases)
   - Phase 1: [Backend -- Auto-Admin, System Status, Fixture Tagging](#phase-1-backend-auto-admin-system-status-fixture-tagging)
   - Phase 2: [Backend -- Wizard API, Crawl GUI Endpoints, Live Progress](#phase-2-backend-wizard-api-crawl-gui-endpoints-live-progress)
   - Phase 3: [Frontend -- Setup Wizard](#phase-3-frontend-setup-wizard)
   - Phase 4: [Frontend -- Home Page and Catalogue Route Move](#phase-4-frontend-home-page-and-catalogue-route-move)
   - Phase 5: [Frontend -- Empty States](#phase-5-frontend-empty-states)
   - Phase 6: [Frontend -- Role-Based NavBar](#phase-6-frontend-role-based-navbar)
   - Phase 7: [Frontend -- Admin Crawl GUI](#phase-7-frontend-admin-crawl-gui)
   - Phase 8: [Frontend -- Onboarding Checklist Widget](#phase-8-frontend-onboarding-checklist-widget)
   - Phase 9: [Frontend -- Catalogue Deduplication](#phase-9-frontend-catalogue-deduplication)
   - Phase 10: [Frontend -- Builder Tooltip Onboarding](#phase-10-frontend-builder-tooltip-onboarding)
4. [Testing Strategy](#4-testing-strategy)
5. [File Inventory](#5-file-inventory)
6. [Risk Register](#6-risk-register)
7. [Assumptions](#7-assumptions)

---

## 1. Plan Overview

This plan transforms the spec's eleven features into ten sequenced implementation phases. The sequencing prioritises backend foundations first (database schema, API endpoints) so that every frontend phase has stable contracts to code against. Within the frontend phases, the ordering follows the critical user path: setup wizard first (unlocks the platform), then home/catalogue (entry point), then supporting UX (empty states, nav, crawl GUI, onboarding, dedup, tooltips).

**Estimated total effort**: 3--4 solo-developer weeks at quality-first pace.

---

## 2. Technical Context

### 2.1 Runtime and Frameworks

| Layer | Technology | Location |
|-------|-----------|----------|
| Backend | Python 3.11+, FastAPI, SQLAlchemy (async), Alembic, Celery | `backend/` |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Zustand | `frontend/` |
| Database | SQLite (WAL mode) | `exam-platform.db` |
| Rendering | HTML-first (server-rendered catalogue + SPA shell) | -- |

### 2.2 Key Existing Files Referenced

| File | Role |
|------|------|
| `backend/app/services/auth/auth_service.py` | User registration, role assignment |
| `backend/app/routers/admin.py` | Admin endpoints including crawl trigger |
| `backend/app/routers/auth.py` | Auth endpoints (register, login) |
| `backend/alembic/versions/` | Migration history |
| `frontend/src/App.tsx` | Route definitions, NavBar, layout shell |
| `frontend/src/pages/CataloguePage.tsx` | Current `/` route |
| `frontend/src/pages/RegisterPage.tsx` | Registration form, default Student role |
| `frontend/src/pages/LoginPage.tsx` | Login form |
| `frontend/src/pages/AdminPage.tsx` | Admin panel with nav items |
| `frontend/src/components/admin/CrawlDashboard.tsx` | Existing crawl health view |
| `frontend/src/components/shared/EmptyState.tsx` | Reusable empty state component |
| `frontend/src/components/shared/RouteGuard.tsx` | RBAC route guard |
| `frontend/src/components/catalogue/ResourceCard.tsx` | Catalogue card display |

---

## 3. Implementation Phases

---

### Phase 1: Backend -- Auto-Admin, System Status, Fixture Tagging

**Goal**: Establish the database schema additions and core backend endpoints that every subsequent phase depends on.

**Gate**: All three new tables exist, fixture resources are tagged, system status endpoint returns correct data, first-user auto-admin logic works.

#### 1.1 Alembic Migration

Create `backend/alembic/versions/XXXX_phase15_ux_onboarding.py`:

**Step A -- Add `is_fixture` column to `resources` table**

```python
op.add_column('resources', sa.Column('is_fixture', sa.Boolean(), nullable=False, server_default=sa.text('0')))
```

**Step B -- Create `system_config` table**

```sql
CREATE TABLE system_config (
    key VARCHAR(100) PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Seed initial rows:
- `show_fixtures_in_catalogue` = `"false"`
- `crawl_subjects` = `"[]"`
- `onboarding_completed` = `"false"`
- `platform_name` = `"Exam Platform"`

**Step C -- Create `crawl_progress` table**

```sql
CREATE TABLE crawl_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    crawl_id INTEGER NOT NULL REFERENCES crawl_logs(id) ON DELETE CASCADE,
    phase VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    message TEXT NOT NULL DEFAULT '',
    detail_json TEXT NOT NULL DEFAULT '{}',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_crawl_progress_crawl_id ON crawl_progress(crawl_id);
```

**Step D -- Tag fixture resources (data migration)**

Run UPDATE statements to set `is_fixture = TRUE` where:
- Title matches regex `Test Paper [0-9a-f]{4,}` (SQLite `LIKE` + application-level regex via Alembic `op.execute` with a Python loop or raw SQL `REGEXP` if registered)
- Title contains `AccuracyTest`
- Title contains `Fixture`
- Title contains `Seed`
- `source_url` starts with `file://` or `test://`

For the regex pattern (`Test Paper` + hex suffix), since SQLite lacks native regex in migrations, use multiple `LIKE` conditions or execute a Python-based update within the migration:

```python
from alembic import op
import sqlalchemy as sa

def tag_fixtures():
    conn = op.get_bind()
    # Simple pattern matches
    conn.execute(sa.text(
        "UPDATE resources SET is_fixture = 1 WHERE "
        "title LIKE '%AccuracyTest%' OR "
        "title LIKE '%Fixture%' OR "
        "title LIKE '%Seed%' OR "
        "source_url LIKE 'file://%' OR "
        "source_url LIKE 'test://%'"
    ))
    # Hex-suffix pattern: fetch candidates and filter in Python
    rows = conn.execute(sa.text(
        "SELECT id, title FROM resources WHERE title LIKE '%Test Paper %'"
    )).fetchall()
    import re
    pattern = re.compile(r'Test Paper [0-9a-f]{4,}')
    ids_to_tag = [r[0] for r in rows if pattern.search(r[1])]
    if ids_to_tag:
        conn.execute(sa.text(
            f"UPDATE resources SET is_fixture = 1 WHERE id IN ({','.join(str(i) for i in ids_to_tag)})"
        ))
```

#### 1.2 SQLAlchemy Models

**File**: `backend/app/models/system_config.py` (new)

```python
class SystemConfig(Base):
    __tablename__ = "system_config"
    key = Column(String(100), primary_key=True)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
```

**File**: `backend/app/models/crawl_progress.py` (new)

```python
class CrawlProgress(Base):
    __tablename__ = "crawl_progress"
    id = Column(Integer, primary_key=True, autoincrement=True)
    crawl_id = Column(Integer, ForeignKey("crawl_logs.id", ondelete="CASCADE"), nullable=False, index=True)
    phase = Column(String(30), nullable=False)
    status = Column(String(20), nullable=False, default="pending")
    message = Column(Text, nullable=False, default="")
    detail_json = Column(Text, nullable=False, default="{}")
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
```

**File**: `backend/app/models/resource.py` (modify)

Add `is_fixture = Column(Boolean, nullable=False, server_default=text('0'))` to the `Resource` model.

#### 1.3 System Status Endpoint

**File**: `backend/app/routers/system.py` (new)

Endpoint: `GET /api/system/status` (public, no auth required)

Response schema (`SystemStatusResponse`):

```python
class SystemStatusResponse(BaseModel):
    is_first_run: bool           # True if no admin user exists
    has_admin_user: bool
    has_real_resources: bool      # True if non-fixture resources exist
    total_users: int
    total_resources: int
    fixture_resource_count: int
    real_resource_count: int
    total_questions: int
    reviewed_question_count: int
    paper_count: int
    distinct_subjects: int
    active_crawl: Optional[dict]  # {crawl_id, board, status} or null
```

Implementation queries:
- `has_admin_user`: `SELECT COUNT(*) FROM users WHERE role = 'Administrator'` > 0
- `is_first_run`: inverse of `has_admin_user`
- `fixture_resource_count`: `SELECT COUNT(*) FROM resources WHERE is_fixture = 1`
- `real_resource_count`: `total_resources - fixture_resource_count`
- `has_real_resources`: `real_resource_count > 0`
- `reviewed_question_count`: `SELECT COUNT(*) FROM questions WHERE review_status IN ('approved', 'rejected')`
- `paper_count`: `SELECT COUNT(*) FROM papers` (or drafts table)
- `distinct_subjects`: `SELECT COUNT(DISTINCT subject) FROM resources WHERE is_fixture = 0`
- `active_crawl`: `SELECT id, board, status FROM crawl_logs WHERE status = 'running' LIMIT 1`

Register router in `backend/app/main.py` with prefix `/api/system`.

#### 1.4 Auto-Admin First User

**File**: `backend/app/services/auth/auth_service.py` (modify `register_user`)

Before creating the user:

```python
user_count = await db.scalar(select(func.count()).select_from(User))
if user_count == 0:
    role = UserRole.ADMINISTRATOR  # Override regardless of submitted role
```

If `user_count >= 1`, preserve existing behaviour (block self-registration as Administrator).

Add a return flag `was_auto_promoted: bool` to the registration response so the frontend can detect the override and show a toast.

#### 1.5 Fixture Filtering in Catalogue API

**File**: `backend/app/routers/catalogue.py` (modify)

Modify `GET /api/catalogue/resources`:
- Default query filter: `WHERE is_fixture = FALSE`
- Accept optional query param `include_fixtures: bool = False`
- When `include_fixtures=True`, require Administrator role (check via dependency injection); if non-admin, ignore the flag

#### 1.6 Tests for Phase 1

| Test | Type | File |
|------|------|------|
| System status returns correct `is_first_run` for empty DB | Unit | `backend/tests/test_system_status.py` |
| System status returns `has_admin_user: true` after admin creation | Unit | same |
| System status returns correct resource counts with fixtures | Unit | same |
| Auto-admin: first user gets Administrator role | Unit | `backend/tests/test_auth_auto_admin.py` |
| Auto-admin: second user keeps submitted role | Unit | same |
| Auto-admin: second user cannot self-assign Administrator | Unit | same |
| Catalogue excludes fixtures by default | Unit | `backend/tests/test_catalogue_fixtures.py` |
| Catalogue includes fixtures with flag + admin role | Unit | same |
| Catalogue rejects `include_fixtures` from non-admin | Unit | same |
| Alembic migration runs without error | Integration | `backend/tests/test_migration.py` |
| Fixture tagging correctly identifies known patterns | Integration | same |

**Deliverables**:
- `backend/alembic/versions/XXXX_phase15_ux_onboarding.py`
- `backend/app/models/system_config.py`
- `backend/app/models/crawl_progress.py`
- `backend/app/models/resource.py` (modified)
- `backend/app/routers/system.py`
- `backend/app/services/auth/auth_service.py` (modified)
- `backend/app/routers/catalogue.py` (modified)
- `backend/app/schemas/system.py` (new -- Pydantic response models)
- Tests as listed above

---

### Phase 2: Backend -- Wizard API, Crawl GUI Endpoints, Live Progress

**Goal**: Deliver all remaining backend endpoints needed by the frontend wizard, crawl GUI, and progress panel.

**Gate**: Setup endpoint creates admin on first-run and rejects repeat calls. Crawl progress endpoint returns structured phase data. Fixture purge endpoint cascades correctly. System config CRUD works.

**Depends on**: Phase 1 (tables, models, system status)

#### 2.1 Setup Endpoint

**File**: `backend/app/routers/auth.py` (modify) or `backend/app/routers/system.py` (add)

Endpoint: `POST /api/auth/setup`

- Accepts: `{ username, email, password }` (no role field)
- Logic:
  1. Check if any Administrator exists: `SELECT COUNT(*) FROM users WHERE role = 'Administrator'`
  2. If count > 0, return `409 Conflict` with body `{ "detail": "An administrator account already exists." }`
  3. If count == 0, create user with `role = UserRole.ADMINISTRATOR`
  4. Generate auth token (reuse existing `create_access_token` logic)
  5. Return `201 Created` with `AuthTokenResponse`

Request schema:

```python
class SetupRequest(BaseModel):
    username: str = Field(min_length=3)
    email: EmailStr
    password: str = Field(min_length=8)
```

#### 2.2 Crawl Progress Endpoint

**File**: `backend/app/routers/admin.py` (modify)

Endpoint: `GET /api/admin/crawl/{crawl_id}/progress` (Administrator role required)

- Query `crawl_progress` table for all rows with matching `crawl_id`
- Query `crawl_logs` for the parent crawl metadata (board, subject, type, started_at, status)
- Return `CrawlProgressResponse`:

```python
class CrawlProgressStep(BaseModel):
    phase: str       # discovery | download | extraction | indexing
    status: str      # pending | running | completed | failed
    message: str
    detail: dict

class CrawlProgressSummary(BaseModel):
    pdfs_found: int
    pdfs_downloaded: int
    pdfs_failed: int
    questions_extracted: int
    errors: list[str]

class CrawlProgressResponse(BaseModel):
    crawl_id: int
    board: str
    subject: Optional[str]
    crawl_type: str
    status: str
    started_at: datetime
    elapsed_seconds: int
    steps: list[CrawlProgressStep]
    summary: CrawlProgressSummary
```

If `crawl_id` does not exist, return `404`.

#### 2.3 Crawl Task Progress Writes

**File**: `backend/app/tasks/crawl.py` (modify -- or wherever the Celery crawl task lives)

At each phase transition (discovery start, download start/progress, extraction start/progress, indexing start, completion), write/update rows in `crawl_progress`:

```python
async def update_crawl_progress(db, crawl_id, phase, status, message, detail=None):
    existing = await db.execute(
        select(CrawlProgress).where(
            CrawlProgress.crawl_id == crawl_id,
            CrawlProgress.phase == phase
        )
    )
    row = existing.scalar_one_or_none()
    if row:
        row.status = status
        row.message = message
        row.detail_json = json.dumps(detail or {})
        row.updated_at = datetime.utcnow()
    else:
        db.add(CrawlProgress(
            crawl_id=crawl_id, phase=phase, status=status,
            message=message, detail_json=json.dumps(detail or {})
        ))
    await db.commit()
```

Insert initial four rows (all `pending`) when a crawl starts. Update each phase as the task progresses. During the download phase, update every 5 PDFs (not every single one) to limit DB writes.

#### 2.4 Fixture Purge Endpoint

**File**: `backend/app/routers/admin.py` (modify)

Endpoint: `DELETE /api/admin/fixtures` (Administrator role required)

- Count fixture resources: `SELECT COUNT(*) FROM resources WHERE is_fixture = 1`
- Delete with cascades: `DELETE FROM resources WHERE is_fixture = 1`
  - SQLAlchemy cascade rules or explicit pre-deletion of child rows (questions linked to these resources, relevant crawl log entries if all resources from that crawl are fixtures)
- Return `200 OK` with `{ "deleted_count": N }`

#### 2.5 System Config Endpoints

**File**: `backend/app/routers/admin.py` (modify)

`GET /api/admin/system-config` (Administrator):
- Return all rows from `system_config` as a key-value object

`PUT /api/admin/system-config` (Administrator):
- Accept `{ key: value, ... }` pairs
- Upsert each pair into `system_config`
- Return updated config

#### 2.6 Modify Crawl Trigger for Subject-Level Selection

**File**: `backend/app/routers/admin.py` (modify)

Extend `POST /api/admin/crawl/trigger` request body to accept:

```python
class CrawlTriggerRequest(BaseModel):
    boards: Optional[list[str]] = None          # Existing: ["aqa", "ocr"]
    subjects: Optional[list[dict]] = None       # New: [{"board": "aqa", "subject": "mathematics", "level": "a-level"}]
    crawl_type: str = "incremental"             # "incremental" | "full"
```

If `subjects` is provided, use it for targeted crawling. If only `boards` is provided, crawl all subjects for those boards (backward compatible).

#### 2.7 Tests for Phase 2

| Test | Type | File |
|------|------|------|
| Setup creates admin when no admin exists | Unit | `backend/tests/test_auth_setup.py` |
| Setup returns 409 when admin exists | Unit | same |
| Setup validates input (short username, bad email, short password) | Unit | same |
| Setup returns auth token on success | Unit | same |
| Crawl progress returns structured phases | Unit | `backend/tests/test_crawl_progress.py` |
| Crawl progress returns 404 for invalid ID | Unit | same |
| Fixture purge deletes only fixture resources | Unit | `backend/tests/test_fixture_purge.py` |
| Fixture purge cascades to child records | Unit | same |
| System config GET returns all config | Unit | `backend/tests/test_system_config.py` |
| System config PUT upserts values | Unit | same |
| Crawl trigger accepts subject-level selection | Unit | `backend/tests/test_crawl_trigger.py` |

**Deliverables**:
- `backend/app/routers/auth.py` (modified -- setup endpoint)
- `backend/app/routers/admin.py` (modified -- progress, purge, config, trigger)
- `backend/app/tasks/crawl.py` (modified -- progress writes)
- `backend/app/schemas/admin.py` (modified -- new request/response models)
- `backend/app/schemas/auth.py` (modified -- SetupRequest)
- Tests as listed above

---

### Phase 3: Frontend -- Setup Wizard

**Goal**: Build the four-step first-run wizard that takes a new operator from zero to a running platform entirely in-browser.

**Gate**: Fresh database loads `/setup` automatically. All four steps complete without terminal access. Admin account is created, crawl is triggered, progress is visible, and the user lands on the admin panel.

**Depends on**: Phase 1 (system status), Phase 2 (setup endpoint, crawl trigger, crawl progress)

#### 3.1 System Service

**File**: `frontend/src/services/system.ts` (new)

```typescript
export async function getSystemStatus(): Promise<SystemStatusResponse> { ... }
```

Interface `SystemStatusResponse` matching the backend schema from Phase 1.3.

#### 3.2 Setup Store

**File**: `frontend/src/store/setupStore.ts` (new)

Zustand store tracking:
- `currentStep: 1 | 2 | 3 | 4`
- `adminCreated: boolean`
- `selectedSubjects: SubjectSelection[]`
- `crawlId: number | null`
- `crawlComplete: boolean`
- Actions: `nextStep()`, `setAdminCreated()`, `setSelectedSubjects()`, `setCrawlId()`, `setCrawlComplete()`

#### 3.3 Wizard Page and Step Components

**File**: `frontend/src/pages/SetupWizardPage.tsx` (new)

Full-screen page, no NavBar. Renders the current step based on `setupStore.currentStep`. Progress indicator at top (step 1/4, 2/4, etc.).

**File**: `frontend/src/components/setup/WizardStep.tsx` (new)

Generic wrapper: heading, subheading, content slot, navigation buttons (Back/Next/Skip).

**Step 1 -- Create Admin Account**:
- Form fields: username (min 3), email, password (min 8), confirm password
- Client-side validation: required fields, password match, minimum lengths
- Submit calls `POST /api/auth/setup`
- On success: store auth token, advance to step 2
- On 409: display "An admin account already exists" and redirect to `/login`

**Step 2 -- Configure Subjects**:

**File**: `frontend/src/components/setup/SubjectSelector.tsx` (new)

- Grouped checkboxes: AQA > Mathematics > [GCSE, A-Level]; OCR > Computer Science > [GCSE, A-Level]; OCR > Economics > [GCSE, A-Level]
- "Select All" toggle
- At least one selection required to enable "Next"
- Store selections in `setupStore`

**Step 3 -- Trigger Crawl**:
- Read-only summary of selected subjects
- "Start Crawl" button calls `POST /api/admin/crawl/trigger` with subject selections
- On acknowledgement (crawl ID returned), store `crawlId` and advance to step 4
- Button shows spinner + disabled state after click

**Step 4 -- Live Progress**:

**File**: `frontend/src/components/setup/CrawlProgress.tsx` (new)

- Embeds `CrawlProgressPanel` (shared component from Phase 7, but built here first as it is needed)
- "Continue to Dashboard" button appears after crawl completes, or after 10 seconds (whichever is first)
- Navigates to `/admin`

#### 3.4 First-Run Redirect Logic

**File**: `frontend/src/App.tsx` (modify)

On mount, call `getSystemStatus()`. If `is_first_run === true` and user is not authenticated:
- Redirect all routes to `/setup`
- Add `/setup` route as a public route outside the normal layout (no NavBar)

After wizard completion, re-fetch status. Once `is_first_run === false`, resume normal routing.

#### 3.5 Auth Service Extension

**File**: `frontend/src/services/auth.ts` (modify)

Add `setup(data: { username, email, password }): Promise<AuthTokenResponse>` method calling `POST /api/auth/setup`.

#### 3.6 Accessibility

- Each step transition moves focus to the step heading (`ref` + `focus()`)
- Step progress announced via `aria-live="polite"` region
- All form fields have associated `<label>` elements with `htmlFor`
- Keyboard navigation: Enter submits forms, Tab moves between fields
- Skip-nav link at top of wizard page

#### 3.7 Tests for Phase 3

| Test | Type |
|------|------|
| Wizard renders step 1 on first-run | Integration (RTL) |
| Step 1 validates inputs and shows errors | Unit (RTL) |
| Step 1 creates admin and advances | Integration (RTL, mocked API) |
| Step 2 requires at least one selection | Unit (RTL) |
| Step 3 triggers crawl and shows spinner | Integration (RTL, mocked API) |
| Step 4 shows progress and enables continue | Integration (RTL, mocked API) |
| App redirects to `/setup` when `is_first_run` is true | Integration (RTL) |

**Deliverables**:
- `frontend/src/services/system.ts`
- `frontend/src/store/setupStore.ts`
- `frontend/src/pages/SetupWizardPage.tsx`
- `frontend/src/components/setup/WizardStep.tsx`
- `frontend/src/components/setup/SubjectSelector.tsx`
- `frontend/src/components/setup/CrawlProgress.tsx`
- `frontend/src/components/admin/CrawlProgressPanel.tsx` (shared -- built here, reused in Phase 7)
- `frontend/src/services/auth.ts` (modified)
- `frontend/src/App.tsx` (modified)

---

### Phase 4: Frontend -- Home Page and Catalogue Route Move

**Goal**: Replace the catalogue as the default `/` route with a proper landing page. Move the catalogue to `/catalogue`.

**Gate**: `/` renders `HomePage` with hero, stats, getting-started, and recent papers sections. `/catalogue` renders `CataloguePage`. All internal links updated.

**Depends on**: Phase 1 (system status for stats), Phase 3 (system service already created)

#### 4.1 Home Page

**File**: `frontend/src/pages/HomePage.tsx` (new)

**Hero Section**:
- Platform name (from system config or hardcoded "Exam Platform")
- Tagline: "Browse, extract, and build UK exam papers from AQA, OCR, and more."
- CTA buttons:
  - "Browse Papers" -> `/catalogue` (always visible)
  - "Build a Paper" -> `/builder` (visible if authenticated with Teacher+ role, checked via `useAuthStore()`)
  - "Admin Setup" -> `/admin` (visible if authenticated with Administrator role)

**Quick Stats Section** (conditional: shown when `has_real_resources === true`):
- Three stat cards: "N Papers", "N Questions", "N Subjects"
- Data from `getSystemStatus()` (already available from Phase 3)

**Getting Started Section** (conditional: shown when `has_real_resources === false`):
- Three numbered steps with completion checkmarks:
  1. "Set up your admin account" (check: `has_admin_user`)
  2. "Run a crawl to fetch past papers" (check: `has_real_resources`)
  3. "Build custom papers from extracted questions" (check: `paper_count > 0`)
- Each step links to the relevant page

**Recent Papers Section** (conditional: shown when `has_real_resources === true`):
- Horizontal scroll of 6 most recent non-fixture resources as `ResourceCard` components
- "View all" link to `/catalogue`

#### 4.2 Route Changes

**File**: `frontend/src/App.tsx` (modify)

```typescript
// Before:
<Route path="/" element={<CataloguePage />} />

// After:
<Route path="/" element={<HomePage />} />
<Route path="/catalogue" element={<CataloguePage />} />
```

#### 4.3 Internal Link Audit

Search all frontend files for links to `/` that intend the catalogue. Update them to `/catalogue`:
- NavBar links
- Breadcrumbs
- Back buttons on resource detail pages
- Empty state CTAs
- Any hardcoded `/` references that mean "catalogue" rather than "home"

#### 4.4 Tests for Phase 4

| Test | Type |
|------|------|
| HomePage shows hero with CTAs | Unit (RTL) |
| HomePage shows stats when data exists | Unit (RTL, mocked status) |
| HomePage shows getting-started when empty | Unit (RTL, mocked status) |
| HomePage shows recent papers section | Unit (RTL, mocked data) |
| `/catalogue` renders CataloguePage | Integration (RTL) |
| `/` renders HomePage, not CataloguePage | Integration (RTL) |

**Deliverables**:
- `frontend/src/pages/HomePage.tsx`
- `frontend/src/App.tsx` (modified -- routes)
- Various files (modified -- internal link updates)

---

### Phase 5: Frontend -- Empty States

**Goal**: Wire the existing `EmptyState` component into every page that can be empty, with role-aware CTAs.

**Gate**: Every listed page shows a contextual empty state when it has no data. Admin users see admin CTAs; non-admin users see informational text.

**Depends on**: Phase 1 (fixture filtering), Phase 4 (catalogue at `/catalogue`)

#### 5.1 Pages to Wire

| Page File | Condition | Icon | Title | Description | Admin CTA | Non-Admin Text |
|-----------|-----------|------|-------|-------------|-----------|----------------|
| `CataloguePage.tsx` | Zero non-fixture resources | `search` | "No exam papers yet" | "Run a crawl to fetch real past papers from exam boards." | "Go to Admin Panel" -> `/admin` | "Contact your administrator to run a crawl." |
| `QuestionBrowserPage.tsx` | Zero questions | `document` | "No questions extracted" | "Questions are extracted from past papers during a crawl." | "Run a Crawl" -> `/admin` | "Contact your administrator to run a crawl." |
| `BuilderPage.tsx` | No questions available | `document` | "No questions available" | "The question bank is empty. Run a crawl to fetch past papers." | "Run a Crawl" -> `/admin` | "Contact your administrator to populate the question bank." |
| Favourites page | No favourites | `collection` | "No favourites yet" | "Browse questions or papers and click the star icon to save them here." | "Browse Questions" -> `/questions` | Same |
| Collections page | No collections | `collection` | "No collections yet" | "Create a collection to organise related questions or papers." | "Browse Questions" -> `/questions` | Same |
| Drafts page | No drafts | `document` | "No drafts yet" | "Start building a paper in the Paper Builder." | "Open Builder" -> `/builder` | Same |

#### 5.2 Implementation Pattern

In each page component, after data fetch:

```typescript
const { user } = useAuthStore();
const isAdmin = user?.role === UserRole.ADMINISTRATOR;

if (data.length === 0) {
  return (
    <EmptyState
      icon="search"
      title="No exam papers yet"
      description="Run a crawl to fetch real past papers from exam boards."
      actionLabel={isAdmin ? "Go to Admin Panel" : undefined}
      actionHref={isAdmin ? "/admin" : undefined}
      secondaryText={!isAdmin ? "Contact your administrator to run a crawl." : undefined}
    />
  );
}
```

For catalogue specifically: treat "all resources are fixtures" as empty. The backend already excludes fixtures by default (Phase 1.5), so a zero-length response means "no real resources".

#### 5.3 Tests for Phase 5

| Test | Type |
|------|------|
| Each page shows EmptyState when data is empty | Unit (RTL) per page |
| Admin user sees admin CTA button | Unit (RTL) |
| Non-admin user sees informational text, no admin CTA | Unit (RTL) |
| Catalogue treats all-fixtures as empty | Unit (RTL, mocked API) |

**Deliverables**:
- `frontend/src/pages/CataloguePage.tsx` (modified)
- `frontend/src/pages/QuestionBrowserPage.tsx` (modified)
- `frontend/src/pages/BuilderPage.tsx` (modified)
- Favourites, Collections, Drafts pages (modified)
- `frontend/src/components/shared/EmptyState.tsx` (modified if `secondaryText` prop needed)

---

### Phase 6: Frontend -- Role-Based NavBar

**Goal**: NavBar shows only links appropriate to the current user's role. Login redirect explains why access was denied.

**Gate**: Unauthenticated users see Home, Browse Papers, Questions, Login, Register. Students add Favourites, Collections. Teachers add Builder, Coverage. Admins add Admin Panel. Login page shows role requirement message when redirected.

**Depends on**: Phase 4 (Home link exists, catalogue at `/catalogue`)

#### 6.1 NavBar Restructure

**File**: `frontend/src/App.tsx` (modify the NavBar function/component)

Replace the current unconditional link list with role-conditional rendering:

```typescript
const navItems = [
  { label: "Home", to: "/", roles: "all" },
  { label: "Browse Papers", to: "/catalogue", roles: "all" },
  { label: "Questions", to: "/questions", roles: "all" },
  { label: "Favourites", to: "/favourites", roles: "authenticated" },
  { label: "Collections", to: "/collections", roles: "authenticated" },
  { label: "Builder", to: "/builder", roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR] },
  { label: "Coverage", to: "/heatmap", roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR] },
  { label: "Admin Panel", to: "/admin", roles: [UserRole.ADMINISTRATOR] },
];
```

Render logic:
- `"all"`: always visible
- `"authenticated"`: visible when user is logged in (any role)
- Array of roles: visible when user's role is in the array

Auth actions (right side of NavBar):
- Unauthenticated: "Login" and "Register" buttons
- Authenticated: "Username" display and "Logout" button

Remove the unconditional Admin link (currently around line 90 of `App.tsx`).

#### 6.2 RouteGuard Redirect Enhancement

**File**: `frontend/src/components/shared/RouteGuard.tsx` (modify)

When redirecting to `/login`, include `requiredRoles` in location state:

```typescript
<Navigate
  to={redirectTo}
  state={{ from: location, requiredRoles: allowedRoles }}
  replace
/>
```

#### 6.3 Login Page Role Message

**File**: `frontend/src/pages/LoginPage.tsx` (modify)

Check `location.state?.requiredRoles`. If present, display a contextual banner above the login form:

```
"This page requires a {role} account. Please log in with an appropriate account, or register for one."
```

Format the role name(s) in a readable way (e.g., "Teacher or Administrator").

#### 6.4 Tests for Phase 6

| Test | Type |
|------|------|
| Unauthenticated user sees Home, Browse Papers, Questions, Login, Register | Unit (RTL) |
| Student sees Favourites, Collections; no Builder, Admin | Unit (RTL) |
| Teacher sees Builder, Coverage; no Admin | Unit (RTL) |
| Administrator sees Admin Panel | Unit (RTL) |
| RouteGuard passes requiredRoles in redirect state | Unit (RTL) |
| LoginPage shows role requirement message | Unit (RTL) |
| LoginPage does not show message when no redirect state | Unit (RTL) |

**Deliverables**:
- `frontend/src/App.tsx` (modified -- NavBar)
- `frontend/src/components/shared/RouteGuard.tsx` (modified)
- `frontend/src/pages/LoginPage.tsx` (modified)

---

### Phase 7: Frontend -- Admin Crawl GUI

**Goal**: Replace the board-only crawl trigger with a subject-level selector, add a crawl history table with inline progress, and unify the crawl admin view.

**Gate**: Admin can select specific board/subject/level combinations and trigger a crawl. Running crawls show live progress inline. History table is paginated and filterable.

**Depends on**: Phase 2 (crawl trigger accepts subjects, progress endpoint), Phase 3 (`CrawlProgressPanel` component already built)

#### 7.1 Subject-Level Selector in Crawl Dashboard

**File**: `frontend/src/components/admin/CrawlDashboard.tsx` (modify)

Add a "New Crawl" panel above the existing health grid:
- Reuse `SubjectSelector` component from Phase 3 (or extract into shared)
- Crawl type toggle: "Incremental" (default) / "Full"
- "Run Crawl Now" button
- On click: `POST /api/admin/crawl/trigger` with `{ subjects: [...], crawl_type: "incremental" | "full" }`

#### 7.2 Crawl History Table

**File**: `frontend/src/components/admin/CrawlHistoryTable.tsx` (new)

- Data source: `GET /api/admin/crawl/logs`
- Columns: Crawl ID, Board, Subject, Type, Started, Duration, Status, PDFs Found, Questions Extracted
- Pagination: 20 rows per page
- Filterable by board and status (dropdown filters above table)
- Running crawls: blue left-border, animated status dot
- Clicking a running crawl row expands to show `CrawlProgressPanel` inline

#### 7.3 Admin Nav Merge

**File**: `frontend/src/pages/AdminPage.tsx` (modify)

Update `NAV_ITEMS`:
- Rename "Crawl Health" to "Crawl"
- Remove separate "Logs" entry
- The "Crawl" section now contains: subject selector, health grid, history table (all in one view)

#### 7.4 Fixture Manager

**File**: `frontend/src/components/admin/FixtureManager.tsx` (new)

Rendered in AdminPage under a "Data Management" section:
- "Clear Test Data" button with confirmation dialog
- Shows count of fixture resources before confirm
- Calls `DELETE /api/admin/fixtures` on confirm
- "Show fixture data in catalogue" toggle switch
- Toggle calls `PUT /api/admin/system-config` with `{ show_fixtures_in_catalogue: "true" | "false" }`
- After purge, button changes to "No test data found" (disabled)

#### 7.5 Tests for Phase 7

| Test | Type |
|------|------|
| Subject selector renders all board/subject/level options | Unit (RTL) |
| Crawl trigger sends correct payload | Unit (RTL, mocked API) |
| History table renders paginated rows | Unit (RTL) |
| Running crawl row expands with progress panel | Integration (RTL) |
| Fixture purge shows confirmation dialog | Unit (RTL) |
| Fixture toggle updates system config | Unit (RTL, mocked API) |

**Deliverables**:
- `frontend/src/components/admin/CrawlDashboard.tsx` (modified)
- `frontend/src/components/admin/CrawlHistoryTable.tsx` (new)
- `frontend/src/components/admin/FixtureManager.tsx` (new)
- `frontend/src/pages/AdminPage.tsx` (modified)
- `frontend/src/components/setup/SubjectSelector.tsx` (possibly extracted to `shared/` if reused)

---

### Phase 8: Frontend -- Onboarding Checklist Widget

**Goal**: Persistent floating widget guiding administrators through the four setup milestones.

**Gate**: Widget appears for admin users, tracks completion of four items, collapses/expands, and dismisses permanently.

**Depends on**: Phase 1 (system status with checklist fields), Phase 3 (system service)

#### 8.1 Checklist Component

**File**: `frontend/src/components/shared/OnboardingChecklist.tsx` (new)

**Collapsed state**: Small floating badge in bottom-right corner. Shows "N/4 complete" with a circular progress ring. Click to expand.

**Expanded state**: Card overlaying bottom-right corner:
- Title: "Getting Started"
- Four checklist items, each with:
  - Green checkmark (complete) or grey circle (incomplete)
  - Item label (clickable link for incomplete items)
  - Links: (1) `/setup`, (2) `/admin` crawl section, (3) `/admin` questions review, (4) `/builder`
- When all 4 complete: "Setup complete!" message with "Dismiss" button
- Dismiss writes `onboarding_dismissed: true` to `localStorage`

**Data source**: Polls `GET /api/system/status` every 60 seconds. Completion conditions:
1. `has_admin_user === true`
2. `has_real_resources === true`
3. `reviewed_question_count > 0`
4. `paper_count > 0`

**Render condition** (in `App.tsx`):
- User is authenticated AND `user.role === UserRole.ADMINISTRATOR`
- `localStorage.getItem("onboarding_dismissed") !== "true"`

**Accessibility**:
- `role="listitem"` with `aria-checked` on each item
- Collapse/expand toggle is a button with `aria-expanded`
- Progress ring has `aria-label="N of 4 setup steps complete"`

#### 8.2 Integration in App Layout

**File**: `frontend/src/App.tsx` (modify)

Add `<OnboardingChecklist />` inside `AppContent`, after `<NavBar />`, conditionally rendered.

#### 8.3 Tests for Phase 8

| Test | Type |
|------|------|
| Widget renders for admin users | Unit (RTL) |
| Widget hidden for non-admin users | Unit (RTL) |
| Widget hidden when dismissed in localStorage | Unit (RTL) |
| Checklist shows correct completion state | Unit (RTL, mocked status) |
| Dismiss button sets localStorage and hides widget | Unit (RTL) |
| Incomplete items are clickable links | Unit (RTL) |
| Collapse/expand toggles visibility | Unit (RTL) |

**Deliverables**:
- `frontend/src/components/shared/OnboardingChecklist.tsx`
- `frontend/src/App.tsx` (modified)

---

### Phase 9: Frontend -- Catalogue Deduplication

**Goal**: Catalogue shows deduplicated entries with copy-count badges. Resource detail page shows all copies.

**Gate**: Catalogue displays one card per unique resource with "N copies" badge. Resource detail page lists all copies with source URLs.

**Depends on**: Phase 1 (fixture filtering already in place)

#### 9.1 Backend Deduplication Query

**File**: `backend/app/routers/catalogue.py` (modify)

Modify the catalogue query to group by composite key:

```sql
SELECT
    MIN(id) as id,
    title, exam_board, subject, year, session, document_type, component,
    MAX(metadata_confidence) as metadata_confidence,
    COUNT(*) as duplicate_count,
    ... other aggregate fields ...
FROM resources
WHERE is_fixture = FALSE
GROUP BY title, exam_board, subject, year, session, document_type, component
ORDER BY ... (existing sort)
```

Add composite index for performance:

```sql
CREATE INDEX idx_resources_dedup ON resources(title, exam_board, subject, year, session, document_type, component);
```

This index should be added to the Phase 1 migration (or as a separate small migration in this phase).

Add `duplicate_count` to the response schema for catalogue items.

#### 9.2 Resource Card Badge

**File**: `frontend/src/components/catalogue/ResourceCard.tsx` (modify)

When `duplicate_count > 1`, render a badge:
- Position: top-right corner of the card
- Text: "{N} copies" (e.g., "10 copies")
- Style: small grey pill (Tailwind: `bg-gray-200 text-gray-600 text-xs px-2 py-0.5 rounded-full`)

#### 9.3 Resource Detail Copies Section

**File**: `frontend/src/pages/ResourceDetailPage.tsx` (modify)

When the resource has duplicates, add a "Copies" section:
- Section heading: "Other copies of this resource"
- Fetch duplicates via a new or modified API call (e.g., `GET /api/catalogue/resources/{id}/copies` or query by composite key)
- Table columns: Source URL, Discovered Date, File Hash, File Size

#### 9.4 Backend Copies Endpoint

**File**: `backend/app/routers/catalogue.py` (modify)

New endpoint: `GET /api/catalogue/resources/{id}/copies`
- Find the resource by ID, extract its composite key fields
- Query all resources with matching composite key
- Return list of `{ id, source_url, discovered_at, file_hash, file_size }`

#### 9.5 Tests for Phase 9

| Test | Type |
|------|------|
| Catalogue returns deduplicated results with correct counts | Unit (backend) |
| Composite index exists after migration | Integration (backend) |
| ResourceCard shows badge when `duplicate_count > 1` | Unit (RTL) |
| ResourceCard hides badge when `duplicate_count === 1` | Unit (RTL) |
| Copies endpoint returns all matching resources | Unit (backend) |
| ResourceDetailPage shows copies section for duplicates | Unit (RTL) |

**Deliverables**:
- `backend/app/routers/catalogue.py` (modified -- GROUP BY query + copies endpoint)
- `backend/alembic/versions/XXXX_dedup_index.py` (if separate migration)
- `frontend/src/components/catalogue/ResourceCard.tsx` (modified)
- `frontend/src/pages/ResourceDetailPage.tsx` (modified)

---

### Phase 10: Frontend -- Builder Tooltip Onboarding

**Goal**: Four-step guided tooltip sequence on first visit to the builder.

**Gate**: First-time builder visitors see sequential tooltips highlighting each panel. Completing or skipping sets localStorage flag. "Reset Tutorial" re-triggers the sequence.

**Depends on**: None (standalone, but scheduled last as lowest priority)

#### 10.1 Onboarding Component

**File**: `frontend/src/components/paper-builder/BuilderOnboarding.tsx` (new)

**State**: Tracks `currentTooltip: 0 | 1 | 2 | 3 | null` (null = dismissed). Checks `localStorage.getItem("builder_onboarding_complete")` on mount.

**Tooltip sequence**:

| # | Target | Content | Position |
|---|--------|---------|----------|
| 1 | Left panel (Question Browser) | "This is your question bank. Search and filter questions, then drag them onto the canvas." | Right of panel |
| 2 | Centre panel (Canvas) | "This is your paper canvas. Arrange questions, add sections, and preview your layout." | Left of panel |
| 3 | Right panel (Settings/Preview) | "Use the settings panel to configure paper metadata, marks, timing, and export options." | Left of panel |
| 4 | Export button (top-right) | "When you're ready, export your paper as a formatted PDF. You can also save drafts." | Below button |

**Rendering**:
- Dark overlay (`bg-black/50`) covering entire viewport
- "Cutout" for the highlighted panel (using `clip-path` or positioned overlay segments)
- Tooltip card positioned relative to target using `getBoundingClientRect()`
- Recalculate position on window resize
- "Next" button advances `currentTooltip`
- "Skip" button sets `currentTooltip = null` and writes localStorage
- After tooltip 4, "Got it!" button completes the sequence

**Minimum width check**: If viewport width < 1024px, skip tooltips entirely and show a static "Getting Started" card instead.

**Accessibility**:
- Focus trapped within tooltip (focus the "Next"/"Skip" button on each step)
- Escape key dismisses all tooltips
- `aria-live="polite"` announces tooltip content
- Overlay prevents interaction with background elements
- Tooltips respect `prefers-reduced-motion` (no transition animations)

#### 10.2 Reset Tutorial

**File**: `frontend/src/pages/BuilderPage.tsx` (modify)

Add a "Reset Tutorial" option in the builder's help menu or settings panel:
- Clicking it removes `builder_onboarding_complete` from localStorage
- Sets component state to re-trigger the tooltip sequence

#### 10.3 Integration

**File**: `frontend/src/pages/BuilderPage.tsx` (modify)

Render `<BuilderOnboarding />` inside the builder page, conditionally:

```typescript
const showOnboarding = !localStorage.getItem("builder_onboarding_complete");
return (
  <>
    {showOnboarding && <BuilderOnboarding onComplete={() => setShowOnboarding(false)} />}
    {/* existing builder content */}
  </>
);
```

#### 10.4 Tests for Phase 10

| Test | Type |
|------|------|
| Tooltips show on first visit (no localStorage flag) | Unit (RTL) |
| Tooltips do not show when localStorage flag is set | Unit (RTL) |
| "Next" advances through all 4 tooltips | Unit (RTL) |
| "Skip" dismisses all and sets localStorage | Unit (RTL) |
| "Got it!" on last tooltip sets localStorage | Unit (RTL) |
| Escape key dismisses tooltips | Unit (RTL) |
| Reset Tutorial clears flag and re-shows tooltips | Unit (RTL) |
| Tooltips hidden below 1024px viewport | Unit (RTL) |

**Deliverables**:
- `frontend/src/components/paper-builder/BuilderOnboarding.tsx`
- `frontend/src/pages/BuilderPage.tsx` (modified)

---

## 4. Testing Strategy

### 4.1 Backend Testing

All backend tests use pytest with `httpx.AsyncClient` for endpoint testing and SQLAlchemy test sessions for database-level tests.

| Category | Count (approx) | Runner |
|----------|----------------|--------|
| Unit tests (endpoints, services) | ~30 | `pytest backend/tests/` |
| Integration tests (migrations, cascades) | ~5 | `pytest backend/tests/ -m integration` |

### 4.2 Frontend Testing

All frontend tests use Vitest + React Testing Library (RTL). Mock API responses with `msw` or manual mocks.

| Category | Count (approx) | Runner |
|----------|----------------|--------|
| Unit tests (components) | ~35 | `npm test` / `vitest` |
| Integration tests (page-level flows) | ~10 | `vitest` |

### 4.3 End-to-End Tests (Playwright)

Five critical user journeys:

| # | Scenario | Validates |
|---|----------|-----------|
| 1 | Full first-run flow | Fresh DB -> `/setup` redirect -> wizard complete -> admin panel accessible |
| 2 | Auto-admin registration | Fresh DB -> `/register` -> Student selected -> role is Administrator |
| 3 | Fixture purge | Fixtures visible -> admin purge -> catalogue empty state |
| 4 | Empty state navigation | Empty DB -> each page shows empty state -> CTAs navigate correctly |
| 5 | Role-based navigation | Student, Teacher, Admin each see correct NavBar items |

### 4.4 Test Execution Order

Tests should be run after each phase. Each phase's tests must pass before moving to the next. Run the full suite after all phases complete to catch integration issues.

---

## 5. File Inventory

### 5.1 New Files

| File | Phase | Type |
|------|-------|------|
| `backend/alembic/versions/XXXX_phase15_ux_onboarding.py` | 1 | Migration |
| `backend/app/models/system_config.py` | 1 | Model |
| `backend/app/models/crawl_progress.py` | 1 | Model |
| `backend/app/routers/system.py` | 1 | Router |
| `backend/app/schemas/system.py` | 1 | Schema |
| `backend/tests/test_system_status.py` | 1 | Test |
| `backend/tests/test_auth_auto_admin.py` | 1 | Test |
| `backend/tests/test_catalogue_fixtures.py` | 1 | Test |
| `backend/tests/test_migration.py` | 1 | Test |
| `backend/tests/test_auth_setup.py` | 2 | Test |
| `backend/tests/test_crawl_progress.py` | 2 | Test |
| `backend/tests/test_fixture_purge.py` | 2 | Test |
| `backend/tests/test_system_config.py` | 2 | Test |
| `backend/tests/test_crawl_trigger.py` | 2 | Test |
| `frontend/src/services/system.ts` | 3 | Service |
| `frontend/src/store/setupStore.ts` | 3 | Store |
| `frontend/src/pages/SetupWizardPage.tsx` | 3 | Page |
| `frontend/src/pages/HomePage.tsx` | 4 | Page |
| `frontend/src/components/setup/WizardStep.tsx` | 3 | Component |
| `frontend/src/components/setup/SubjectSelector.tsx` | 3 | Component |
| `frontend/src/components/setup/CrawlProgress.tsx` | 3 | Component |
| `frontend/src/components/admin/CrawlProgressPanel.tsx` | 3 | Component |
| `frontend/src/components/admin/CrawlHistoryTable.tsx` | 7 | Component |
| `frontend/src/components/admin/FixtureManager.tsx` | 7 | Component |
| `frontend/src/components/shared/OnboardingChecklist.tsx` | 8 | Component |
| `frontend/src/components/paper-builder/BuilderOnboarding.tsx` | 10 | Component |

### 5.2 Modified Files

| File | Phase(s) | Changes |
|------|----------|---------|
| `backend/app/models/resource.py` | 1 | Add `is_fixture` column |
| `backend/app/services/auth/auth_service.py` | 1 | Add first-user auto-admin logic |
| `backend/app/routers/catalogue.py` | 1, 9 | Fixture filter, dedup GROUP BY, copies endpoint |
| `backend/app/routers/auth.py` | 2 | Add setup endpoint |
| `backend/app/routers/admin.py` | 2 | Progress, purge, config endpoints; extended trigger |
| `backend/app/tasks/crawl.py` | 2 | Progress writes during crawl execution |
| `backend/app/schemas/admin.py` | 2 | New request/response models |
| `backend/app/schemas/auth.py` | 2 | SetupRequest schema |
| `backend/app/main.py` | 1 | Register system router |
| `frontend/src/App.tsx` | 3, 4, 6, 8 | Routes, first-run redirect, NavBar, checklist |
| `frontend/src/services/auth.ts` | 3 | Add `setup()` method |
| `frontend/src/pages/CataloguePage.tsx` | 5 | Empty state |
| `frontend/src/pages/QuestionBrowserPage.tsx` | 5 | Empty state |
| `frontend/src/pages/BuilderPage.tsx` | 5, 10 | Empty state, onboarding tooltips |
| `frontend/src/pages/RegisterPage.tsx` | 3 | Auto-admin toast |
| `frontend/src/pages/LoginPage.tsx` | 6 | Role requirement message |
| `frontend/src/pages/AdminPage.tsx` | 7 | Fixture manager, nav merge, history table |
| `frontend/src/components/admin/CrawlDashboard.tsx` | 7 | Subject selector, progress integration |
| `frontend/src/components/catalogue/ResourceCard.tsx` | 9 | Duplicate badge |
| `frontend/src/pages/ResourceDetailPage.tsx` | 9 | Copies section |
| `frontend/src/components/shared/RouteGuard.tsx` | 6 | Pass requiredRoles in redirect state |
| `frontend/src/components/shared/EmptyState.tsx` | 5 | Possibly add secondaryText prop |
| Favourites, Collections, Drafts pages | 5 | Empty states |

---

## 6. Risk Register

| # | Risk | Phase | Likelihood | Impact | Mitigation |
|---|------|-------|-----------|--------|------------|
| R1 | Fixture pattern matching tags real resources | 1 | Low | High | Conservative patterns. Admin toggle to verify before purging. Manual un-tag capability. |
| R2 | First-user auto-admin after DB wipe creates security exposure | 1 | Medium | Medium | `/api/auth/setup` only works when zero admins exist. Document in deployment guide. |
| R3 | Crawl progress polling overloads SQLite | 2 | Low | Medium | 3-second interval caps reads. SQLite WAL mode handles concurrency. Progress table is small. |
| R4 | Catalogue GROUP BY degrades on large datasets | 9 | Low | Medium | Composite index mitigates. Monitor query times. Fallback to frontend dedup if needed. |
| R5 | Route change `/` -> `/catalogue` breaks bookmarks | 4 | High | Low | Old `/` now shows HomePage (still useful). Consider a one-release redirect parameter. |
| R6 | Builder tooltips misalign on different screens | 10 | Medium | Low | `getBoundingClientRect()` for dynamic positioning. Tested at 1024/1280/1440px. Disabled below 1024px. |

---

## 7. Assumptions

| # | Assumption | Rationale |
|---|-----------|-----------|
| A1 | SQLite remains the database | No Redis/PostgreSQL dependency. Progress uses DB-backed polling. |
| A2 | Celery with existing broker handles crawl tasks | Spec extends with progress tracking, does not change infrastructure. |
| A3 | Only AQA and OCR crawlers are implemented | Subject selector limited to AQA Mathematics, OCR CS/Economics. |
| A4 | Existing `EmptyState` component API is sufficient | Already supports icon, title, description, action button. |
| A5 | `localStorage` is acceptable for client-side onboarding state | Single-operator deployment; per-browser state is fine. |
| A6 | Catalogue currently returns flat resource lists | Dedup requires GROUP BY, compatible with SQLite. |
| A7 | `resources.title` is populated for all fixture resources | Fixture naming conventions are reliable for pattern matching. |

---

## Document History

| Date | Version | Author | Changes |
|------|---------|--------|---------|
| 2026-04-04 | 1.0 | Plan Generator | Initial implementation plan |
