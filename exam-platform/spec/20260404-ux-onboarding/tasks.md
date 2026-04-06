# UX and Onboarding Overhaul -- Implementation Tasks

**Project**: UK Exam Paper Platform
**Document**: Implementation Tasks
**Date**: 2026-04-04
**Status**: Ready for Review
**Specification**: `spec/20260404-ux-onboarding/spec.md`
**Plan**: `spec/20260404-ux-onboarding/plan.md`
**Phase**: 15 (Post-launch UX remediation)

---

## Table of Contents

1. [Phase 1: Backend -- Auto-Admin, System Status, Fixture Tagging](#phase-1-backend--auto-admin-system-status-fixture-tagging) (T001--T011)
2. [Phase 2: Backend -- Wizard API, Crawl GUI Endpoints, Live Progress](#phase-2-backend--wizard-api-crawl-gui-endpoints-live-progress) (T012--T023)
3. [Phase 3: Frontend -- Setup Wizard](#phase-3-frontend--setup-wizard) (T024--T037)
4. [Phase 4: Frontend -- Home Page and Catalogue Route Move](#phase-4-frontend--home-page-and-catalogue-route-move) (T038--T045)
5. [Phase 5: Frontend -- Empty States](#phase-5-frontend--empty-states) (T046--T054)
6. [Phase 6: Frontend -- Role-Based NavBar](#phase-6-frontend--role-based-navbar) (T055--T062)
7. [Phase 7: Frontend -- Admin Crawl GUI](#phase-7-frontend--admin-crawl-gui) (T063--T073)
8. [Phase 8: Frontend -- Onboarding Checklist Widget](#phase-8-frontend--onboarding-checklist-widget) (T074--T080)
9. [Phase 9: Frontend -- Catalogue Deduplication](#phase-9-frontend--catalogue-deduplication) (T081--T090)
10. [Phase 10: Frontend -- Builder Tooltip Onboarding](#phase-10-frontend--builder-tooltip-onboarding) (T091--T099)

---

## Dependencies Graph

```
Phase 1 ──> Phase 2 ──> Phase 3 ──> Phase 4
                │                       │
                │                       ├──> Phase 5
                │                       │
                │                       └──> Phase 6
                │
                └──────────────────────> Phase 7
                                          │
Phase 1 ──────────────────────────────> Phase 8
Phase 1 ──────────────────────────────> Phase 9
(none) ───────────────────────────────> Phase 10
```

- Phase 2 depends on Phase 1 (tables, models, system status)
- Phase 3 depends on Phase 1 + 2 (system status, setup endpoint, crawl trigger, progress)
- Phase 4 depends on Phase 1 + 3 (system status + system service)
- Phase 5 depends on Phase 1 + 4 (fixture filtering, catalogue route)
- Phase 6 depends on Phase 4 (Home link, catalogue route)
- Phase 7 depends on Phase 2 + 3 (crawl trigger, progress endpoint, CrawlProgressPanel)
- Phase 8 depends on Phase 1 + 3 (system status, system service)
- Phase 9 depends on Phase 1 (fixture filtering)
- Phase 10 depends on nothing (standalone)

---

## Phase 1: Backend -- Auto-Admin, System Status, Fixture Tagging

**Goal**: Establish database schema additions and core backend endpoints that every subsequent phase depends on.

**Gate**: All three new tables exist, fixture resources are tagged, system status endpoint returns correct data, first-user auto-admin logic works.

---

### T001: Create Alembic migration for Phase 15 schema changes

**File**: `backend/alembic/versions/XXXX_phase15_ux_onboarding.py` (new)

Create a single Alembic migration that performs all four schema operations:

**Step A** -- Add `is_fixture` boolean column to `resources` table with `server_default=sa.text('0')`, nullable=False.

**Step B** -- Create `system_config` table with columns: `key` (VARCHAR(100), primary key), `value` (TEXT, NOT NULL), `updated_at` (DATETIME, server_default CURRENT_TIMESTAMP). Seed initial rows:
- `show_fixtures_in_catalogue` = `"false"`
- `crawl_subjects` = `"[]"`
- `onboarding_completed` = `"false"`
- `platform_name` = `"Exam Platform"`

**Step C** -- Create `crawl_progress` table with columns: `id` (INTEGER, PK, autoincrement), `crawl_id` (INTEGER, FK to `crawl_logs.id`, ON DELETE CASCADE), `phase` (VARCHAR(30), NOT NULL), `status` (VARCHAR(20), NOT NULL, default `'pending'`), `message` (TEXT, NOT NULL, default `''`), `detail_json` (TEXT, NOT NULL, default `'{}'`), `updated_at` (DATETIME, server_default CURRENT_TIMESTAMP). Create index `idx_crawl_progress_crawl_id` on `crawl_id`.

**Step D** -- Data migration: tag fixture resources by setting `is_fixture = 1` where:
- `title LIKE '%AccuracyTest%'`
- `title LIKE '%Fixture%'`
- `title LIKE '%Seed%'`
- `source_url LIKE 'file://%'`
- `source_url LIKE 'test://%'`
- For hex-suffix pattern (`Test Paper [0-9a-f]{4,}`): fetch candidates with `title LIKE '%Test Paper %'`, then filter in Python with `re.compile(r'Test Paper [0-9a-f]{4,}')` and batch-update matching IDs.

Include a `downgrade()` that drops the `crawl_progress` and `system_config` tables, and removes the `is_fixture` column from `resources`.

**Verification**: Run `alembic upgrade head` without errors. Confirm tables exist via `sqlite3 exam-platform.db ".tables"`. Confirm fixture rows are tagged via `SELECT COUNT(*) FROM resources WHERE is_fixture = 1`.

---

### T002: Create SystemConfig SQLAlchemy model [P]

**File**: `backend/app/models/system_config.py` (new)

Define the `SystemConfig` model class inheriting from `Base`:
- `__tablename__ = "system_config"`
- `key`: `Column(String(100), primary_key=True)`
- `value`: `Column(Text, nullable=False)`
- `updated_at`: `Column(DateTime, server_default=func.now(), onupdate=func.now())`

Register the import in `backend/app/models/__init__.py` (if an `__init__.py` barrel file exists).

**Verification**: Import `SystemConfig` from the models package in a Python shell without errors. Confirm the class has the expected columns via `SystemConfig.__table__.columns.keys()`.

---

### T003: Create CrawlProgress SQLAlchemy model [P]

**File**: `backend/app/models/crawl_progress.py` (new)

Define the `CrawlProgress` model class inheriting from `Base`:
- `__tablename__ = "crawl_progress"`
- `id`: `Column(Integer, primary_key=True, autoincrement=True)`
- `crawl_id`: `Column(Integer, ForeignKey("crawl_logs.id", ondelete="CASCADE"), nullable=False, index=True)`
- `phase`: `Column(String(30), nullable=False)`
- `status`: `Column(String(20), nullable=False, default="pending")`
- `message`: `Column(Text, nullable=False, default="")`
- `detail_json`: `Column(Text, nullable=False, default="{}")`
- `updated_at`: `Column(DateTime, server_default=func.now(), onupdate=func.now())`

Register the import in the models barrel file.

**Verification**: Import `CrawlProgress` from the models package without errors. Confirm FK relationship points to `crawl_logs.id`.

---

### T004: Add `is_fixture` column to Resource model [P]

**File**: `backend/app/models/resource.py` (modify)

Add the column to the existing `Resource` model class:

```python
is_fixture = Column(Boolean, nullable=False, server_default=text('0'))
```

Ensure the import of `text` from `sqlalchemy` is present.

**Verification**: `Resource.__table__.columns['is_fixture']` exists and has `server_default` of `text('0')`.

---

### T005: Create Pydantic response schemas for system status

**File**: `backend/app/schemas/system.py` (new)

Define the following Pydantic `BaseModel` classes:

```python
class SystemStatusResponse(BaseModel):
    is_first_run: bool
    has_admin_user: bool
    has_real_resources: bool
    total_users: int
    total_resources: int
    fixture_resource_count: int
    real_resource_count: int
    total_questions: int
    reviewed_question_count: int
    paper_count: int
    distinct_subjects: int
    active_crawl: Optional[dict] = None  # {crawl_id, board, status} or null
```

**Verification**: Instantiate `SystemStatusResponse` with sample data in a Python shell. Confirm `.model_dump()` returns expected shape.

---

### T006: Create system status router and endpoint

**File**: `backend/app/routers/system.py` (new)

Create an APIRouter with prefix `/api/system`.

Implement `GET /api/system/status` (public, no auth required) that returns `SystemStatusResponse` by running these queries:
- `has_admin_user`: `SELECT COUNT(*) FROM users WHERE role = 'Administrator'` > 0
- `is_first_run`: inverse of `has_admin_user`
- `total_users`: `SELECT COUNT(*) FROM users`
- `total_resources`: `SELECT COUNT(*) FROM resources`
- `fixture_resource_count`: `SELECT COUNT(*) FROM resources WHERE is_fixture = 1`
- `real_resource_count`: `total_resources - fixture_resource_count`
- `has_real_resources`: `real_resource_count > 0`
- `total_questions`: `SELECT COUNT(*) FROM questions`
- `reviewed_question_count`: `SELECT COUNT(*) FROM questions WHERE review_status IN ('approved', 'rejected')`
- `paper_count`: `SELECT COUNT(*) FROM papers` (or the equivalent drafts table)
- `distinct_subjects`: `SELECT COUNT(DISTINCT subject) FROM resources WHERE is_fixture = 0`
- `active_crawl`: `SELECT id, board, status FROM crawl_logs WHERE status = 'running' LIMIT 1` (return dict or None)

**Verification**: Start the backend, call `GET /api/system/status` with curl/httpie. Confirm the response matches `SystemStatusResponse` schema with correct counts.

---

### T007: Register system router in main application

**File**: `backend/app/main.py` (modify)

Import the system router and register it:

```python
from app.routers.system import router as system_router
app.include_router(system_router)
```

**Verification**: Start the backend. Confirm `GET /api/system/status` returns 200 (not 404).

---

### T008: Add auto-admin first-user logic to auth service

**File**: `backend/app/services/auth/auth_service.py` (modify)

In the `register_user` function, before creating the user:

1. Count existing users: `user_count = await db.scalar(select(func.count()).select_from(User))`
2. If `user_count == 0`: override role to `UserRole.ADMINISTRATOR` regardless of submitted role
3. If `user_count >= 1`: preserve existing behaviour (block self-registration as Administrator)
4. Add `was_auto_promoted: bool` to the return data so the frontend can detect the override and show a toast

**Verification**: With an empty users table, call `POST /api/auth/register` with `role=Student`. Confirm the returned user has `role=Administrator` and `was_auto_promoted=true`. Register a second user with `role=Student`, confirm they remain `Student`.

---

### T009: Add fixture filtering to catalogue API

**File**: `backend/app/routers/catalogue.py` (modify)

Modify `GET /api/catalogue/resources`:
- Add default query filter: `WHERE is_fixture = FALSE`
- Accept optional query parameter `include_fixtures: bool = False`
- When `include_fixtures=True`, require Administrator role via dependency injection. If caller is non-admin, silently ignore the flag (keep filtering fixtures).

**Verification**: Call `GET /api/catalogue/resources` -- confirm fixture resources are excluded. Call with `?include_fixtures=true` as admin -- confirm fixtures are included. Call with `?include_fixtures=true` as non-admin -- confirm fixtures still excluded.

---

### T010: Write backend tests for Phase 1 -- system status and auto-admin [P]

**Files**:
- `backend/tests/test_system_status.py` (new)
- `backend/tests/test_auth_auto_admin.py` (new)

**Tests for system status** (`test_system_status.py`):
1. `test_system_status_first_run_empty_db` -- empty DB returns `is_first_run=True`, `has_admin_user=False`, counts at zero
2. `test_system_status_after_admin_creation` -- after creating an admin user, returns `has_admin_user=True`, `is_first_run=False`
3. `test_system_status_resource_counts_with_fixtures` -- with a mix of fixture/real resources, returns correct `fixture_resource_count`, `real_resource_count`, `has_real_resources`
4. `test_system_status_active_crawl` -- with a running crawl, returns `active_crawl` dict
5. `test_system_status_no_active_crawl` -- with no running crawl, returns `active_crawl=None`

**Tests for auto-admin** (`test_auth_auto_admin.py`):
1. `test_first_user_gets_administrator_role` -- register with `role=Student` on empty DB, verify role is `Administrator`
2. `test_second_user_keeps_submitted_role` -- register second user with `role=Student`, verify they remain `Student`
3. `test_second_user_cannot_self_assign_administrator` -- register second user with `role=Administrator`, verify it is rejected

**Verification**: Run `pytest backend/tests/test_system_status.py backend/tests/test_auth_auto_admin.py -v`. All tests pass.

---

### T011: Write backend tests for Phase 1 -- catalogue fixture filtering and migration [P]

**Files**:
- `backend/tests/test_catalogue_fixtures.py` (new)
- `backend/tests/test_migration.py` (new)

**Tests for catalogue fixtures** (`test_catalogue_fixtures.py`):
1. `test_catalogue_excludes_fixtures_by_default` -- create fixture + real resources, call catalogue API, confirm only real resources returned
2. `test_catalogue_includes_fixtures_with_flag_and_admin_role` -- call with `?include_fixtures=true` as admin, confirm all resources returned
3. `test_catalogue_rejects_include_fixtures_from_non_admin` -- call with `?include_fixtures=true` as Student, confirm fixtures still excluded

**Tests for migration** (`test_migration.py`):
1. `test_migration_runs_without_error` -- apply migration, confirm no exceptions
2. `test_fixture_tagging_identifies_known_patterns` -- seed resources with fixture-like titles, run migration, confirm `is_fixture=1` on matching rows and `is_fixture=0` on non-matching rows

**Verification**: Run `pytest backend/tests/test_catalogue_fixtures.py backend/tests/test_migration.py -v`. All tests pass.

---

## Phase 2: Backend -- Wizard API, Crawl GUI Endpoints, Live Progress

**Goal**: Deliver all remaining backend endpoints needed by the frontend wizard, crawl GUI, and progress panel.

**Gate**: Setup endpoint creates admin on first-run and rejects repeat calls. Crawl progress endpoint returns structured phase data. Fixture purge endpoint cascades correctly. System config CRUD works.

**Depends on**: Phase 1

---

### T012: Create setup endpoint for first-run admin creation

**File**: `backend/app/routers/auth.py` (modify)

Add endpoint `POST /api/auth/setup`:

Create a `SetupRequest` Pydantic schema in `backend/app/schemas/auth.py` (modify):
```python
class SetupRequest(BaseModel):
    username: str = Field(min_length=3)
    email: EmailStr
    password: str = Field(min_length=8)
```

Endpoint logic:
1. Check if any Administrator exists: `SELECT COUNT(*) FROM users WHERE role = 'Administrator'`
2. If count > 0, return `409 Conflict` with body `{"detail": "An administrator account already exists."}`
3. If count == 0, create user with `role = UserRole.ADMINISTRATOR`
4. Generate auth token using existing `create_access_token` logic
5. Return `201 Created` with `AuthTokenResponse`

**Verification**: Call `POST /api/auth/setup` on empty DB -- returns 201 with token. Call again -- returns 409.

---

### T013: Create crawl progress endpoint [P]

**File**: `backend/app/routers/admin.py` (modify)

Add endpoint `GET /api/admin/crawl/{crawl_id}/progress` (Administrator role required).

Create response schemas in `backend/app/schemas/admin.py` (modify):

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

Endpoint logic:
- Query `crawl_progress` table for all rows matching `crawl_id`, ordered by phase
- Query `crawl_logs` for parent crawl metadata (board, subject, type, started_at, status)
- Compute `elapsed_seconds` from `started_at` to now (or to completion time)
- Build `summary` from the progress steps' detail_json fields
- Return 404 if `crawl_id` does not exist

**Verification**: Seed a crawl with progress rows. Call `GET /api/admin/crawl/{id}/progress` -- returns structured response. Call with invalid ID -- returns 404.

---

### T014: Add crawl progress writes to Celery crawl task [P]

**File**: `backend/app/tasks/crawl.py` (modify, or wherever the Celery crawl task lives)

Create a helper function:

```python
async def update_crawl_progress(db, crawl_id, phase, status, message, detail=None):
    # Upsert logic: update existing row for (crawl_id, phase) or insert new
```

At crawl start: insert four initial rows (discovery, download, extraction, indexing -- all `pending`).

At each phase transition, call `update_crawl_progress`:
- Discovery start/complete
- Download start, progress (every 5 PDFs), complete
- Extraction start, progress (periodic), complete
- Indexing start/complete

**Verification**: Trigger a crawl. Query `crawl_progress` table directly. Confirm rows exist and statuses update as the crawl progresses.

---

### T015: Create fixture purge endpoint [P]

**File**: `backend/app/routers/admin.py` (modify)

Add endpoint `DELETE /api/admin/fixtures` (Administrator role required).

Logic:
1. Count fixture resources: `SELECT COUNT(*) FROM resources WHERE is_fixture = 1`
2. Delete with cascades: `DELETE FROM resources WHERE is_fixture = 1`
   - Handle cascade deletion of child records (questions linked to these resources, relevant crawl log entries if all resources from that crawl are fixtures)
   - Use SQLAlchemy cascade rules or explicit pre-deletion of child rows
3. Return `200 OK` with `{"deleted_count": N}`

**Verification**: Seed fixture and real resources. Call `DELETE /api/admin/fixtures`. Confirm only fixture resources deleted. Confirm child records (questions) also deleted. Confirm real resources untouched.

---

### T016: Create system config CRUD endpoints [P]

**File**: `backend/app/routers/admin.py` (modify)

Add two endpoints:

`GET /api/admin/system-config` (Administrator role required):
- Return all rows from `system_config` as a key-value JSON object

`PUT /api/admin/system-config` (Administrator role required):
- Accept `{ key: value, ... }` pairs in request body
- Upsert each pair into `system_config` table
- Return updated config object

**Verification**: Call `GET /api/admin/system-config` -- returns seeded defaults. Call `PUT` with `{"platform_name": "My Platform"}`. Call `GET` again -- confirm updated value.

---

### T017: Extend crawl trigger for subject-level selection [P]

**File**: `backend/app/routers/admin.py` (modify)

Modify `POST /api/admin/crawl/trigger` request body to accept:

```python
class CrawlTriggerRequest(BaseModel):
    boards: Optional[list[str]] = None
    subjects: Optional[list[dict]] = None  # [{"board": "aqa", "subject": "mathematics", "level": "a-level"}]
    crawl_type: str = "incremental"        # "incremental" | "full"
```

If `subjects` is provided, use it for targeted crawling. If only `boards` is provided, crawl all subjects for those boards (backward compatible). Update the schema in `backend/app/schemas/admin.py`.

**Verification**: Call `POST /api/admin/crawl/trigger` with `subjects` payload -- confirm crawl starts for specified subjects. Call with only `boards` -- confirm backward-compatible behaviour.

---

### T018: Write tests for setup endpoint [P]

**File**: `backend/tests/test_auth_setup.py` (new)

Tests:
1. `test_setup_creates_admin_when_no_admin_exists` -- returns 201, user has Administrator role
2. `test_setup_returns_409_when_admin_exists` -- returns 409 with detail message
3. `test_setup_validates_short_username` -- username < 3 chars, returns 422
4. `test_setup_validates_bad_email` -- invalid email, returns 422
5. `test_setup_validates_short_password` -- password < 8 chars, returns 422
6. `test_setup_returns_auth_token_on_success` -- response includes access token

**Verification**: Run `pytest backend/tests/test_auth_setup.py -v`. All tests pass.

---

### T019: Write tests for crawl progress endpoint [P]

**File**: `backend/tests/test_crawl_progress.py` (new)

Tests:
1. `test_crawl_progress_returns_structured_phases` -- seed progress data, call endpoint, verify response shape matches `CrawlProgressResponse`
2. `test_crawl_progress_returns_404_for_invalid_id` -- call with non-existent crawl_id, returns 404
3. `test_crawl_progress_computes_elapsed_seconds` -- verify elapsed_seconds is computed correctly
4. `test_crawl_progress_requires_admin_role` -- call as non-admin, returns 403

**Verification**: Run `pytest backend/tests/test_crawl_progress.py -v`. All tests pass.

---

### T020: Write tests for fixture purge endpoint [P]

**File**: `backend/tests/test_fixture_purge.py` (new)

Tests:
1. `test_fixture_purge_deletes_only_fixtures` -- seed both fixture and real resources, purge, confirm only fixtures deleted
2. `test_fixture_purge_cascades_to_child_records` -- seed fixture resources with associated questions, purge, confirm questions also deleted
3. `test_fixture_purge_returns_deleted_count` -- confirm response includes correct `deleted_count`
4. `test_fixture_purge_requires_admin_role` -- call as non-admin, returns 403

**Verification**: Run `pytest backend/tests/test_fixture_purge.py -v`. All tests pass.

---

### T021: Write tests for system config endpoints [P]

**File**: `backend/tests/test_system_config.py` (new)

Tests:
1. `test_get_system_config_returns_all_config` -- verify seeded defaults are returned
2. `test_put_system_config_upserts_values` -- update existing key, verify new value
3. `test_put_system_config_creates_new_key` -- insert new key, verify it exists in GET response
4. `test_system_config_requires_admin_role` -- call GET and PUT as non-admin, returns 403

**Verification**: Run `pytest backend/tests/test_system_config.py -v`. All tests pass.

---

### T022: Write tests for extended crawl trigger [P]

**File**: `backend/tests/test_crawl_trigger.py` (new)

Tests:
1. `test_crawl_trigger_accepts_subject_level_selection` -- send `subjects` array, confirm crawl starts
2. `test_crawl_trigger_backward_compatible_with_boards_only` -- send `boards` only, confirm crawl starts
3. `test_crawl_trigger_validates_crawl_type` -- send invalid `crawl_type`, confirm rejection

**Verification**: Run `pytest backend/tests/test_crawl_trigger.py -v`. All tests pass.

---

### T023: Run full Phase 1 + Phase 2 backend test suite

Run the complete backend test suite to confirm no regressions:

```bash
pytest backend/tests/ -v
```

**Verification**: All tests pass. No existing tests broken by the new code.

---

## Phase 3: Frontend -- Setup Wizard

**Goal**: Build the four-step first-run wizard that takes a new operator from zero to a running platform entirely in-browser.

**Gate**: Fresh database loads `/setup` automatically. All four steps complete without terminal access. Admin account is created, crawl is triggered, progress is visible, and the user lands on the admin panel.

**Depends on**: Phase 1 (system status), Phase 2 (setup endpoint, crawl trigger, crawl progress)

---

### T024: Create system API service

**File**: `frontend/src/services/system.ts` (new)

Define TypeScript interface `SystemStatusResponse` matching the backend schema:

```typescript
export interface SystemStatusResponse {
  is_first_run: boolean;
  has_admin_user: boolean;
  has_real_resources: boolean;
  total_users: number;
  total_resources: number;
  fixture_resource_count: number;
  real_resource_count: number;
  total_questions: number;
  reviewed_question_count: number;
  paper_count: number;
  distinct_subjects: number;
  active_crawl: { crawl_id: number; board: string; status: string } | null;
}
```

Export function:
```typescript
export async function getSystemStatus(): Promise<SystemStatusResponse> { ... }
```

Use the project's existing HTTP client pattern (axios or fetch wrapper).

**Verification**: Import `getSystemStatus` in a test file. Confirm the TypeScript interface compiles without errors.

---

### T025: Add `setup()` method to auth service

**File**: `frontend/src/services/auth.ts` (modify)

Add a new exported function:

```typescript
export async function setup(data: { username: string; email: string; password: string }): Promise<AuthTokenResponse> {
  // POST /api/auth/setup
}
```

Use the project's existing HTTP client pattern and error handling.

**Verification**: Import `setup` from auth service. Confirm TypeScript compiles without errors.

---

### T026: Create setup Zustand store [P]

**File**: `frontend/src/store/setupStore.ts` (new)

Create a Zustand store tracking:
- `currentStep: 1 | 2 | 3 | 4`
- `adminCreated: boolean`
- `selectedSubjects: { board: string; subject: string; level: string }[]`
- `crawlId: number | null`
- `crawlComplete: boolean`

Actions:
- `nextStep()`: increment `currentStep` (max 4)
- `prevStep()`: decrement `currentStep` (min 1)
- `setAdminCreated(value: boolean)`
- `setSelectedSubjects(subjects: SubjectSelection[])`
- `setCrawlId(id: number)`
- `setCrawlComplete(value: boolean)`
- `reset()`: reset all state to initial values

**Verification**: Import the store in a test. Call each action, verify state changes.

---

### T027: Create WizardStep generic wrapper component [P]

**File**: `frontend/src/components/setup/WizardStep.tsx` (new)

Props:
- `heading: string`
- `subheading: string`
- `children: ReactNode` (content slot)
- `stepNumber: number`
- `totalSteps: number`
- `onBack?: () => void` (hide Back button if undefined)
- `onNext?: () => void` (hide Next button if undefined)
- `nextLabel?: string` (default "Next")
- `nextDisabled?: boolean`
- `isLoading?: boolean`

Renders:
- Step progress indicator at top ("Step N of M")
- Heading with `<h1>` tag and `ref` for focus management
- Subheading
- Content slot (`children`)
- Navigation buttons (Back / Next) at bottom

Accessibility:
- Heading receives focus on mount via `useEffect` + `ref.current.focus()`
- Step progress announced via `aria-live="polite"` region
- `aria-current="step"` on active step indicator

**Verification**: Render `WizardStep` in a test with sample props. Confirm heading, subheading, and buttons render. Confirm focus moves to heading on mount.

---

### T028: Create SubjectSelector component [P]

**File**: `frontend/src/components/setup/SubjectSelector.tsx` (new)

Props:
- `selectedSubjects: SubjectSelection[]`
- `onChange: (subjects: SubjectSelection[]) => void`

Renders grouped checkboxes organized by exam board, then subject, then level:

| Board | Subject | Levels |
|-------|---------|--------|
| AQA | Mathematics | GCSE, A-Level |
| OCR | Computer Science | GCSE, A-Level |
| OCR | Economics | GCSE, A-Level |

Features:
- "Select All" toggle at the top
- Each combination is an independent checkbox
- Visual grouping with board headers
- All checkboxes have associated `<label>` elements with `htmlFor`
- Reports whether at least one subject is selected (for parent validation)

**Verification**: Render in a test. Click "Select All" -- all 6 checkboxes checked. Uncheck one -- "Select All" unchecked. Confirm `onChange` fires with correct data.

---

### T029: Create CrawlProgressPanel shared component

**File**: `frontend/src/components/admin/CrawlProgressPanel.tsx` (new)

Props:
- `crawlId: number`
- `onComplete?: () => void` (callback when crawl completes)

Behaviour:
- Polls `GET /api/admin/crawl/{crawl_id}/progress` every 3 seconds while `status !== "completed" && status !== "failed"`
- Stops polling on unmount (cleanup interval)
- Calls `onComplete` when crawl reaches `completed` or `failed` status

Renders:
- Vertical step indicator (stepper) with four phases: Discovery, Download, Extraction, Indexing
- Each phase shows: status icon (spinner for running, checkmark for completed, circle for pending, X for failed), phase name, message text
- Summary line below stepper: "N PDFs found | N downloaded | N questions extracted"
- Error details in a collapsible panel (expandable)
- Completion: green banner "Crawl completed successfully" or red banner "Crawl failed with N errors"

Accessibility:
- Phase updates announced via `role="status"`
- `aria-live="polite"` on the summary region

**Verification**: Render with a mock crawl ID. Mock API to return progress data. Confirm stepper renders all 4 phases. Mock completion -- confirm `onComplete` fires and banner shows.

---

### T030: Create CrawlProgress wizard step component [P]

**File**: `frontend/src/components/setup/CrawlProgress.tsx` (new)

Props:
- `crawlId: number`
- `onContinue: () => void`

Wraps `CrawlProgressPanel` with wizard-specific UI:
- "Continue to Dashboard" button appears after crawl completes, OR after 10 seconds (whichever comes first)
- Button navigates to `/admin` via `onContinue` callback

**Verification**: Render with a mock crawl ID. Confirm "Continue" button appears after 10 seconds even if crawl is still running. Confirm button fires `onContinue`.

---

### T031: Create SetupWizardPage

**File**: `frontend/src/pages/SetupWizardPage.tsx` (new)

Full-screen page (no NavBar). Renders the current step based on `setupStore.currentStep`:

- **Step 1**: Create Admin Account form
  - Fields: Username (min 3), Email, Password (min 8), Confirm Password
  - Client-side validation: required fields, password match, minimum lengths
  - On submit: call `POST /api/auth/setup` via `setup()` service
  - On success: store auth token in auth store, call `setAdminCreated(true)`, advance to step 2
  - On 409: display "An admin account already exists" and redirect to `/login`

- **Step 2**: Configure Subjects
  - Renders `SubjectSelector` component
  - "Next" disabled until at least one subject selected
  - Stores selections in `setupStore`

- **Step 3**: Trigger First Crawl
  - Read-only summary of selected subjects
  - "Start Crawl" button calls `POST /api/admin/crawl/trigger` with subject selections
  - Button shows spinner + disabled state after click
  - On acknowledgement (crawl ID returned): store `crawlId`, advance to step 4

- **Step 4**: Live Crawl Progress
  - Renders `CrawlProgress` component with `crawlId`
  - "Continue to Dashboard" navigates to `/admin`

Accessibility:
- Skip-nav link at top of page
- Each step transition moves focus to step heading
- All form fields have `<label>` with `htmlFor`
- Enter submits forms, Tab moves between fields

**Verification**: Render on a mock first-run state. Step through all 4 steps with mocked API calls. Confirm each step validates, submits, and advances correctly.

---

### T032: Add first-run redirect logic to App.tsx

**File**: `frontend/src/App.tsx` (modify)

On mount, call `getSystemStatus()`:
- If `is_first_run === true` and user is not authenticated: redirect all routes to `/setup`
- Add `/setup` route as a public route outside the normal layout (no NavBar)
- After wizard completion, re-fetch status. Once `is_first_run === false`, resume normal routing

Store the system status in a React state or context so other components can access it without re-fetching.

**Verification**: Start the app against an empty database. Confirm navigating to `/` redirects to `/setup`. Complete the wizard. Confirm `/` now shows the normal home page.

---

### T033: Add auto-admin toast to RegisterPage

**File**: `frontend/src/pages/RegisterPage.tsx` (modify)

After successful registration via the normal `/register` flow:
- Check if the response indicates `was_auto_promoted === true` (or if `user.role === "Administrator"` and the user did not select Administrator)
- If so, show an informational toast notification: "You are the first user on this platform and have been automatically assigned the Administrator role."

Use the project's existing toast/notification system.

**Verification**: Register as the first user via `/register` with role=Student. Confirm toast appears with the auto-admin message. Register as a second user. Confirm no toast.

---

### T034: Write tests for SetupWizardPage [P]

**File**: `frontend/src/pages/__tests__/SetupWizardPage.test.tsx` (new) or equivalent test location

Tests (using React Testing Library):
1. `test_wizard_renders_step_1_on_first_run` -- mock system status as first-run, render wizard, confirm step 1 heading visible
2. `test_step_1_validates_inputs_and_shows_errors` -- submit with empty fields, confirm validation errors
3. `test_step_1_creates_admin_and_advances` -- mock API success, fill form, submit, confirm step 2 renders
4. `test_step_1_redirects_to_login_on_409` -- mock 409 response, confirm redirect to `/login`
5. `test_step_2_requires_at_least_one_selection` -- confirm "Next" is disabled with no subjects selected
6. `test_step_3_triggers_crawl_and_shows_spinner` -- mock crawl trigger, click "Start Crawl", confirm spinner
7. `test_step_4_shows_progress_and_enables_continue` -- mock progress data, confirm stepper and "Continue" button

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T035: Write test for first-run redirect in App [P]

**File**: `frontend/src/App.test.tsx` (modify or new dedicated test file)

Test:
1. `test_app_redirects_to_setup_when_first_run` -- mock `getSystemStatus` returning `is_first_run: true`, render App, confirm navigation to `/setup`
2. `test_app_shows_normal_routes_when_not_first_run` -- mock `getSystemStatus` returning `is_first_run: false`, render App, confirm normal routing

**Verification**: Run the test file. Both tests pass.

---

### T036: Write tests for setupStore [P]

**File**: `frontend/src/store/__tests__/setupStore.test.ts` (new)

Tests:
1. `test_initial_state` -- confirm default values (step 1, no admin, no subjects, etc.)
2. `test_nextStep_increments` -- call nextStep, confirm step advances
3. `test_setSelectedSubjects` -- set subjects, confirm stored
4. `test_setCrawlId` -- set ID, confirm stored
5. `test_reset` -- modify state, reset, confirm back to defaults

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T037: Write tests for SubjectSelector and WizardStep [P]

**File**: `frontend/src/components/setup/__tests__/SubjectSelector.test.tsx` (new)
**File**: `frontend/src/components/setup/__tests__/WizardStep.test.tsx` (new)

**SubjectSelector tests**:
1. `test_renders_all_board_subject_level_combinations` -- confirm 6 checkboxes rendered
2. `test_select_all_toggles_all_checkboxes` -- click Select All, confirm all selected
3. `test_onChange_fires_with_correct_data` -- check one box, confirm onChange payload

**WizardStep tests**:
1. `test_renders_heading_and_subheading` -- confirm heading text
2. `test_focus_moves_to_heading_on_mount` -- confirm heading has focus
3. `test_back_button_hidden_when_onBack_undefined` -- confirm no Back button
4. `test_next_button_disabled_when_nextDisabled_true` -- confirm button disabled

**Verification**: Run `vitest run` for both test files. All tests pass.

---

## Phase 4: Frontend -- Home Page and Catalogue Route Move

**Goal**: Replace the catalogue as the default `/` route with a proper landing page. Move the catalogue to `/catalogue`.

**Gate**: `/` renders HomePage with hero, stats, getting-started, and recent papers sections. `/catalogue` renders CataloguePage. All internal links updated.

**Depends on**: Phase 1 (system status for stats), Phase 3 (system service already created)

---

### T038: Create HomePage component

**File**: `frontend/src/pages/HomePage.tsx` (new)

**Hero Section**:
- Platform name: "Exam Platform" (or from system config if available)
- Tagline: "Browse, extract, and build UK exam papers from AQA, OCR, and more."
- CTA buttons:
  - "Browse Papers" -> `/catalogue` (always visible)
  - "Build a Paper" -> `/builder` (visible if authenticated with Teacher+ role via `useAuthStore()`)
  - "Admin Setup" -> `/admin` (visible if authenticated with Administrator role)

**Quick Stats Section** (conditional: shown when `has_real_resources === true`):
- Three stat cards in a row: "N Papers" (real_resource_count), "N Questions" (total_questions), "N Subjects" (distinct_subjects)
- Data from `getSystemStatus()`

**Getting Started Section** (conditional: shown when `has_real_resources === false`):
- Three numbered steps with completion checkmarks:
  1. "Set up your admin account" (check: `has_admin_user`) -> links to `/register` or `/setup`
  2. "Run a crawl to fetch past papers" (check: `has_real_resources`) -> links to `/admin`
  3. "Build custom papers from extracted questions" (check: `paper_count > 0`) -> links to `/builder`

**Recent Papers Section** (conditional: shown when `has_real_resources === true`):
- Horizontal scroll of 6 most recent non-fixture resources using `ResourceCard` components
- "View all" link to `/catalogue`

Accessibility: Skip-nav link at top.

**Verification**: Render with mocked system status (both empty and populated states). Confirm correct sections render for each state. Confirm CTAs navigate to correct routes.

---

### T039: Update routes in App.tsx -- move catalogue to /catalogue

**File**: `frontend/src/App.tsx` (modify)

Change route definitions:

```typescript
// Before:
<Route path="/" element={<CataloguePage />} />

// After:
<Route path="/" element={<HomePage />} />
<Route path="/catalogue" element={<CataloguePage />} />
```

Import `HomePage` at the top of the file.

**Verification**: Start the dev server. Navigate to `/` -- confirm `HomePage` renders. Navigate to `/catalogue` -- confirm `CataloguePage` renders.

---

### T040: Audit and update all internal links from `/` to `/catalogue`

**Files**: Multiple frontend files (search and update)

Search all frontend files for links that point to `/` but intend the catalogue. Update to `/catalogue`:
- NavBar links (if any point to `/` meaning catalogue)
- Breadcrumbs in resource detail pages
- Back buttons on `ResourceDetailPage`
- Any `<Link to="/">` or `navigate("/")` that semantically means "catalogue"
- Do NOT change links that genuinely mean "home"

Run a project-wide search for `to="/"`, `to={"/"}`, `navigate("/")`, `href="/"` and evaluate each occurrence.

**Verification**: Search the codebase for `/catalogue` references -- confirm all catalogue links updated. Click through the app: breadcrumbs, back buttons, and nav links all go to the correct destination.

---

### T041: Write tests for HomePage [P]

**File**: `frontend/src/pages/__tests__/HomePage.test.tsx` (new)

Tests:
1. `test_homepage_shows_hero_with_ctas` -- confirm hero heading, tagline, and "Browse Papers" button render
2. `test_homepage_shows_stats_when_data_exists` -- mock status with `has_real_resources: true`, confirm stat cards visible
3. `test_homepage_shows_getting_started_when_empty` -- mock status with `has_real_resources: false`, confirm three steps visible
4. `test_homepage_shows_recent_papers` -- mock status with resources, confirm ResourceCard components render
5. `test_builder_cta_visible_for_teacher` -- mock authenticated Teacher, confirm "Build a Paper" button visible
6. `test_builder_cta_hidden_for_student` -- mock authenticated Student, confirm "Build a Paper" button hidden

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T042: Write tests for route changes [P]

**File**: `frontend/src/__tests__/routes.test.tsx` (new or modify existing)

Tests:
1. `test_root_route_renders_homepage` -- navigate to `/`, confirm HomePage renders (not CataloguePage)
2. `test_catalogue_route_renders_catalogue_page` -- navigate to `/catalogue`, confirm CataloguePage renders

**Verification**: Run the test file. Both tests pass.

---

### T043: Fetch recent papers for HomePage

**File**: `frontend/src/services/system.ts` (modify) or `frontend/src/services/catalogue.ts` (modify)

Add a function to fetch the 6 most recent non-fixture resources for the HomePage "Recent Papers" section. This may be:
- A new API call like `GET /api/catalogue/resources?limit=6&sort=recent`
- Or use the existing catalogue API with appropriate parameters

Ensure the function returns resources sorted by discovery date, limited to 6, excluding fixtures.

**Verification**: Call the function, confirm it returns at most 6 resources sorted by recency. Confirm fixture resources are excluded.

---

### T044: Add `aria-current="page"` to active NavBar links [P]

**File**: `frontend/src/App.tsx` (modify) or NavBar component

When rendering NavBar links, add `aria-current="page"` to the link matching the current route. Use `useLocation()` from React Router to determine the active route.

**Verification**: Navigate to `/catalogue`. Inspect the "Browse Papers" nav link -- confirm `aria-current="page"` is set. Navigate to `/` -- confirm "Home" link has `aria-current="page"`.

---

### T045: Run full frontend test suite after Phase 4

Run the complete frontend test suite:

```bash
cd frontend && npx vitest run
```

**Verification**: All tests pass. No existing tests broken by route changes.

---

## Phase 5: Frontend -- Empty States

**Goal**: Wire the existing `EmptyState` component into every page that can be empty, with role-aware CTAs.

**Gate**: Every listed page shows a contextual empty state when it has no data. Admin users see admin CTAs; non-admin users see informational text.

**Depends on**: Phase 1 (fixture filtering), Phase 4 (catalogue at `/catalogue`)

---

### T046: Add `secondaryText` prop to EmptyState component (if needed)

**File**: `frontend/src/components/shared/EmptyState.tsx` (modify)

Check if the existing `EmptyState` component supports a `secondaryText` prop for displaying non-admin informational text (e.g., "Contact your administrator to run a crawl.") without a CTA button.

If not, add:
- `secondaryText?: string` prop
- Render it below the description when present and `actionLabel` is not provided
- Style it as muted/secondary text

**Verification**: Render `EmptyState` with `secondaryText` but no `actionLabel`. Confirm the secondary text renders. Render with `actionLabel` -- confirm button renders (secondaryText hidden or below).

---

### T047: Wire empty state into CataloguePage [P]

**File**: `frontend/src/pages/CataloguePage.tsx` (modify)

After data fetch, check if the result is empty (zero items -- the backend already excludes fixtures by default). If empty:

```typescript
const { user } = useAuthStore();
const isAdmin = user?.role === UserRole.ADMINISTRATOR;

if (data.length === 0) {
  return (
    <EmptyState
      icon="search"
      title="No exam papers yet"
      description="Run a crawl to fetch real past papers from exam boards. Papers will appear here once the crawl completes."
      actionLabel={isAdmin ? "Go to Admin Panel" : undefined}
      actionHref={isAdmin ? "/admin" : undefined}
      secondaryText={!isAdmin ? "Contact your administrator to run a crawl and populate the platform." : undefined}
    />
  );
}
```

**Verification**: With no real resources, visit `/catalogue` as admin -- see empty state with "Go to Admin Panel" button. Visit as Student -- see empty state with informational text, no admin button.

---

### T048: Wire empty state into QuestionBrowserPage [P]

**File**: `frontend/src/pages/QuestionBrowserPage.tsx` (modify)

After data fetch, if zero questions:
- Icon: `document`
- Title: "No questions extracted"
- Description: "Questions are extracted from past papers during a crawl. Run a crawl first, then extracted questions will appear here for browsing and filtering."
- Admin CTA: "Run a Crawl" -> `/admin`
- Non-admin text: "Contact your administrator to run a crawl."

**Verification**: With no questions, visit `/questions` as admin -- see empty state with CTA. Visit as Student -- see informational text.

---

### T049: Wire empty state into BuilderPage [P]

**File**: `frontend/src/pages/BuilderPage.tsx` (modify)

After data fetch, if no questions available:
- Icon: `document`
- Title: "No questions available"
- Description: "The question bank is empty. Run a crawl to fetch past papers and extract questions, then return here to build custom papers."
- Admin CTA: "Run a Crawl" -> `/admin`
- Non-admin text: "Contact your administrator to populate the question bank."

**Verification**: With empty question bank, visit `/builder` as admin -- see empty state with CTA. Visit as Teacher -- see informational text.

---

### T050: Wire empty state into Favourites page [P]

**File**: Favourites page file (e.g., `frontend/src/pages/FavouritesPage.tsx`) (modify)

If user has no favourites:
- Icon: `collection`
- Title: "No favourites yet"
- Description: "Browse questions or papers and click the star icon to save them here for quick access."
- CTA: "Browse Questions" -> `/questions` (same for all roles)

**Verification**: Visit Favourites with no saved items -- see empty state with "Browse Questions" button.

---

### T051: Wire empty state into Collections page [P]

**File**: Collections page file (e.g., `frontend/src/pages/CollectionsPage.tsx`) (modify)

If user has no collections:
- Icon: `collection`
- Title: "No collections yet"
- Description: "Create a collection to organise related questions or papers together for easy reference."
- CTA: "Browse Questions" -> `/questions` (same for all roles)

**Verification**: Visit Collections with no items -- see empty state with "Browse Questions" button.

---

### T052: Wire empty state into Drafts page [P]

**File**: Drafts page file (e.g., `frontend/src/pages/DraftsPage.tsx`) (modify)

If user has no paper drafts:
- Icon: `document`
- Title: "No drafts yet"
- Description: "Start building a paper in the Paper Builder. Your work-in-progress papers will appear here."
- CTA: "Open Builder" -> `/builder` (same for all roles)

**Verification**: Visit Drafts with no items -- see empty state with "Open Builder" button.

---

### T053: Write tests for empty states [P]

**File**: `frontend/src/pages/__tests__/EmptyStates.test.tsx` (new)

Tests (per page):
1. `test_catalogue_shows_empty_state_when_no_data` -- mock empty API response, confirm EmptyState renders
2. `test_catalogue_admin_sees_admin_cta` -- mock admin role, confirm "Go to Admin Panel" button
3. `test_catalogue_nonadmin_sees_informational_text` -- mock Student role, confirm text without button
4. `test_questions_shows_empty_state` -- similar pattern
5. `test_builder_shows_empty_state` -- similar pattern
6. `test_favourites_shows_empty_state` -- confirm "Browse Questions" CTA
7. `test_collections_shows_empty_state` -- confirm "Browse Questions" CTA
8. `test_drafts_shows_empty_state` -- confirm "Open Builder" CTA

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T054: Run frontend test suite after Phase 5

Run the complete frontend test suite:

```bash
cd frontend && npx vitest run
```

**Verification**: All tests pass.

---

## Phase 6: Frontend -- Role-Based NavBar

**Goal**: NavBar shows only links appropriate to the current user's role. Login redirect explains why access was denied.

**Gate**: Unauthenticated users see Home, Browse Papers, Questions, Login, Register. Students add Favourites, Collections. Teachers add Builder, Coverage. Admins add Admin Panel. Login page shows role requirement message when redirected.

**Depends on**: Phase 4 (Home link exists, catalogue at `/catalogue`)

---

### T055: Restructure NavBar for role-based rendering

**File**: `frontend/src/App.tsx` (modify -- the NavBar function/component)

Replace the current unconditional link list with a role-conditional data-driven approach:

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

Auth actions (right side):
- Unauthenticated: "Login" and "Register" buttons/links
- Authenticated: Username display and "Logout" button

Remove the unconditional Admin link (currently around line 90).

**Verification**: Render app as unauthenticated -- see only Home, Browse Papers, Questions, Login, Register. Login as Student -- see Favourites, Collections added; no Builder, Admin. Login as Teacher -- see Builder, Coverage added. Login as Admin -- see Admin Panel.

---

### T056: Pass requiredRoles in RouteGuard redirect

**File**: `frontend/src/components/shared/RouteGuard.tsx` (modify)

When redirecting to `/login`, include the required role information in navigation state:

```typescript
<Navigate
  to={redirectTo}
  state={{ from: location, requiredRoles: allowedRoles }}
  replace
/>
```

**Verification**: Navigate to `/admin` without auth. Confirm redirect to `/login` with `location.state.requiredRoles` containing `[UserRole.ADMINISTRATOR]`.

---

### T057: Add role requirement message to LoginPage

**File**: `frontend/src/pages/LoginPage.tsx` (modify)

Check `location.state?.requiredRoles` on mount. If present, display a contextual banner above the login form:

> "This page requires a {role} account. Please log in with an appropriate account, or register for one."

Format role name(s) readably (e.g., "Teacher or Administrator"). Use a distinct visual style (info banner, blue or yellow background) to distinguish from error messages.

When no redirect state is present, do not show any banner (normal login form).

**Verification**: Navigate to `/admin` without auth -- redirected to `/login` with banner "This page requires an Administrator account." Navigate to `/login` directly -- no banner.

---

### T058: Write tests for role-based NavBar [P]

**File**: `frontend/src/__tests__/NavBar.test.tsx` (new)

Tests:
1. `test_unauthenticated_sees_public_links` -- confirm Home, Browse Papers, Questions, Login, Register visible; no Favourites, Builder, Admin
2. `test_student_sees_authenticated_links` -- mock Student, confirm Favourites, Collections visible; no Builder, Admin
3. `test_teacher_sees_teacher_links` -- mock Teacher, confirm Builder, Coverage visible; no Admin
4. `test_administrator_sees_admin_link` -- mock Administrator, confirm Admin Panel visible
5. `test_no_login_register_when_authenticated` -- mock any auth, confirm Login/Register hidden, Username/Logout shown

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T059: Write tests for RouteGuard redirect state [P]

**File**: `frontend/src/components/shared/__tests__/RouteGuard.test.tsx` (new or modify existing)

Tests:
1. `test_routeguard_passes_required_roles_in_redirect_state` -- render a guarded route without auth, confirm redirect includes `requiredRoles`
2. `test_routeguard_includes_from_location_in_state` -- confirm `from` location is in state

**Verification**: Run the test file. Both tests pass.

---

### T060: Write tests for LoginPage role message [P]

**File**: `frontend/src/pages/__tests__/LoginPage.test.tsx` (new or modify existing)

Tests:
1. `test_login_shows_role_requirement_message_on_redirect` -- render LoginPage with `location.state.requiredRoles`, confirm banner visible
2. `test_login_does_not_show_message_without_redirect_state` -- render LoginPage without state, confirm no banner
3. `test_login_formats_multiple_roles_readable` -- pass `[Teacher, Administrator]`, confirm "Teacher or Administrator" displayed

**Verification**: Run the test file. All tests pass.

---

### T061: Run frontend test suite after Phase 6

Run the complete frontend test suite:

```bash
cd frontend && npx vitest run
```

**Verification**: All tests pass.

---

### T062: Manual verification of role-based navigation flow

Walk through the following flows manually in the browser:

1. Open the app unauthenticated -- confirm NavBar shows only public links
2. Register as Student -- confirm NavBar adds Favourites, Collections
3. Try to access `/admin` -- confirm redirect to login with role message
4. Log out, register as Teacher -- confirm Builder and Coverage visible
5. Log out, register as Administrator (first user) -- confirm Admin Panel visible

**Verification**: All five flows behave as specified. No 403 pages reachable from visible NavBar links.

---

## Phase 7: Frontend -- Admin Crawl GUI

**Goal**: Replace the board-only crawl trigger with a subject-level selector, add crawl history table with inline progress, and unify the crawl admin view.

**Gate**: Admin can select specific board/subject/level combinations and trigger a crawl. Running crawls show live progress inline. History table is paginated and filterable.

**Depends on**: Phase 2 (crawl trigger accepts subjects, progress endpoint), Phase 3 (CrawlProgressPanel)

---

### T063: Add subject-level selector to CrawlDashboard

**File**: `frontend/src/components/admin/CrawlDashboard.tsx` (modify)

Add a "New Crawl" panel above the existing health grid:
- Reuse (or import) `SubjectSelector` component from `frontend/src/components/setup/SubjectSelector.tsx`
  - If SubjectSelector is currently in `setup/`, consider extracting to `shared/` or importing directly
- Crawl type toggle: "Incremental" (default) / "Full"
- "Run Crawl Now" button
- On click: `POST /api/admin/crawl/trigger` with `{ subjects: [...], crawl_type: "incremental" | "full" }`
- Button disabled and shows spinner while request is in flight

**Verification**: Open the admin crawl page. Confirm subject checkboxes render. Select AQA Mathematics GCSE, toggle to "Full", click "Run Crawl Now". Confirm API receives correct payload.

---

### T064: Create CrawlHistoryTable component

**File**: `frontend/src/components/admin/CrawlHistoryTable.tsx` (new)

Data source: `GET /api/admin/crawl/logs`

Columns: Crawl ID, Board, Subject, Type (Full/Incremental), Started, Duration, Status (Running/Completed/Failed), PDFs Found, Questions Extracted

Features:
- Pagination: 20 rows per page with prev/next controls
- Filterable by board (dropdown) and status (dropdown) above table
- Running crawls: blue left-border (`border-l-4 border-blue-500`) and animated status dot
- Clicking a running crawl row expands to show `CrawlProgressPanel` inline (accordion expand)
- Completed/failed rows are static (no expansion)

**Verification**: Render with mock crawl log data. Confirm table renders with correct columns. Confirm pagination controls work. Confirm running row expands to show progress panel.

---

### T065: Create FixtureManager component

**File**: `frontend/src/components/admin/FixtureManager.tsx` (new)

Rendered in AdminPage under a "Data Management" section.

Features:
- "Clear Test Data" button
  - On click: show confirmation dialog: "This will permanently delete N fixture resources and their associated data. This action cannot be undone."
  - N is fetched from `GET /api/system/status` -> `fixture_resource_count`
  - On confirm: call `DELETE /api/admin/fixtures`
  - After success: button changes to "No test data found" (disabled)

- "Show fixture data in catalogue" toggle switch
  - Current value from `GET /api/admin/system-config` -> `show_fixtures_in_catalogue`
  - Toggle calls `PUT /api/admin/system-config` with `{ show_fixtures_in_catalogue: "true" | "false" }`

**Verification**: Render with mock fixture count. Click "Clear Test Data" -- confirm dialog appears with correct count. Confirm toggle switch updates config API.

---

### T066: Update AdminPage navigation -- merge crawl sections

**File**: `frontend/src/pages/AdminPage.tsx` (modify)

Update `NAV_ITEMS`:
- Rename "Crawl Health" to "Crawl"
- Remove separate "Logs" entry
- The "Crawl" section now renders: subject selector panel, health grid, and history table in a single unified view

Add "Data Management" section that renders `FixtureManager`.

**Verification**: Open admin panel. Confirm sidebar shows "Crawl" (not "Crawl Health" + "Logs"). Click "Crawl" -- confirm unified view with selector, health, and history. Confirm "Data Management" section with fixture controls.

---

### T067: Extract SubjectSelector to shared location (if needed) [P]

**File**: `frontend/src/components/setup/SubjectSelector.tsx` -> potentially move to `frontend/src/components/shared/SubjectSelector.tsx`

If `SubjectSelector` is used in both the setup wizard (Phase 3) and the admin crawl dashboard (this phase), ensure it is importable from a shared location. Options:
- Move to `shared/`
- Or keep in `setup/` and import from there (acceptable for a solo project)

**Verification**: Both `SetupWizardPage` and `CrawlDashboard` import and render `SubjectSelector` without errors.

---

### T068: Write tests for CrawlDashboard subject selector [P]

**File**: `frontend/src/components/admin/__tests__/CrawlDashboard.test.tsx` (new or modify existing)

Tests:
1. `test_subject_selector_renders_all_options` -- confirm all board/subject/level checkboxes present
2. `test_crawl_trigger_sends_correct_payload` -- select subjects, click "Run Crawl Now", mock API, confirm correct payload
3. `test_crawl_type_toggle` -- toggle to "Full", confirm payload includes `crawl_type: "full"`

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T069: Write tests for CrawlHistoryTable [P]

**File**: `frontend/src/components/admin/__tests__/CrawlHistoryTable.test.tsx` (new)

Tests:
1. `test_renders_paginated_rows` -- mock 25 crawl logs, confirm 20 rows on first page, 5 on second
2. `test_running_crawl_row_expands_with_progress` -- mock a running crawl, click row, confirm CrawlProgressPanel renders inline
3. `test_filter_by_board` -- select board filter, confirm filtered results
4. `test_filter_by_status` -- select status filter, confirm filtered results

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T070: Write tests for FixtureManager [P]

**File**: `frontend/src/components/admin/__tests__/FixtureManager.test.tsx` (new)

Tests:
1. `test_purge_shows_confirmation_dialog` -- click "Clear Test Data", confirm dialog with fixture count
2. `test_purge_calls_delete_api_on_confirm` -- confirm dialog, mock API, confirm DELETE called
3. `test_purge_disables_button_after_success` -- after successful purge, confirm button shows "No test data found" and is disabled
4. `test_toggle_updates_system_config` -- toggle switch, mock API, confirm PUT called with correct value

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T071: Write tests for CrawlProgressPanel [P]

**File**: `frontend/src/components/admin/__tests__/CrawlProgressPanel.test.tsx` (new)

Tests:
1. `test_renders_four_phase_steps` -- confirm Discovery, Download, Extraction, Indexing steps visible
2. `test_polls_api_at_3_second_interval` -- mock API, use fake timers, confirm polling occurs every 3 seconds
3. `test_stops_polling_on_completion` -- mock completed status, confirm no further API calls
4. `test_calls_onComplete_when_crawl_finishes` -- mock completion, confirm callback fires
5. `test_shows_error_banner_on_failure` -- mock failed status, confirm red banner

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T072: Run frontend test suite after Phase 7

Run the complete frontend test suite:

```bash
cd frontend && npx vitest run
```

**Verification**: All tests pass.

---

### T073: Manual verification of admin crawl flow

Walk through manually in the browser:

1. Log in as admin -> navigate to Admin Panel -> Crawl section
2. Select AQA Mathematics GCSE + OCR Computer Science A-Level
3. Toggle to "Full" crawl type
4. Click "Run Crawl Now" -- confirm spinner and request
5. Confirm crawl appears in history table with "Running" status
6. Click the running row -- confirm progress panel expands inline
7. Verify "Data Management" section with fixture purge and toggle

**Verification**: All steps complete without errors.

---

## Phase 8: Frontend -- Onboarding Checklist Widget

**Goal**: Persistent floating widget guiding administrators through the four setup milestones.

**Gate**: Widget appears for admin users, tracks completion of four items, collapses/expands, and dismisses permanently.

**Depends on**: Phase 1 (system status with checklist fields), Phase 3 (system service)

---

### T074: Create OnboardingChecklist component

**File**: `frontend/src/components/shared/OnboardingChecklist.tsx` (new)

**Collapsed state**: Small floating badge fixed in bottom-right corner (`fixed bottom-4 right-4`). Shows "N/4 complete" with a circular progress ring (SVG or Tailwind). Click to expand.

**Expanded state**: Card overlaying bottom-right corner:
- Title: "Getting Started"
- Four checklist items:
  1. "Create admin account" -- green checkmark if `has_admin_user`, links to `/setup`
  2. "Run first crawl" -- green checkmark if `has_real_resources`, links to `/admin`
  3. "Review extracted questions" -- green checkmark if `reviewed_question_count > 0`, links to `/admin`
  4. "Build your first paper" -- green checkmark if `paper_count > 0`, links to `/builder`
- Each incomplete item is a clickable link
- When all 4 complete: "Setup complete!" message with "Dismiss" button
- Dismiss writes `onboarding_dismissed: true` to `localStorage`

**Data source**: Polls `GET /api/system/status` every 60 seconds (use `setInterval` with cleanup on unmount).

**Completion conditions** (from system status):
1. `has_admin_user === true`
2. `has_real_resources === true`
3. `reviewed_question_count > 0`
4. `paper_count > 0`

**Accessibility**:
- Checklist items: `role="listitem"` with `aria-checked`
- Collapse/expand toggle: `<button>` with `aria-expanded`
- Progress ring: `aria-label="N of 4 setup steps complete"`

**Verification**: Render with mock system status at 2/4 complete. Confirm 2 items checked, 2 unchecked. Click collapsed badge -- confirm expansion. Click "Dismiss" -- confirm `localStorage` set and widget hidden.

---

### T075: Integrate OnboardingChecklist into App layout

**File**: `frontend/src/App.tsx` (modify)

Add `<OnboardingChecklist />` inside `AppContent`, after `<NavBar />`, conditionally rendered:

```typescript
{user && user.role === UserRole.ADMINISTRATOR && localStorage.getItem("onboarding_dismissed") !== "true" && (
  <OnboardingChecklist />
)}
```

Do NOT render during the setup wizard (when on `/setup` route).

**Verification**: Log in as admin -- confirm checklist widget appears in bottom-right. Log in as Student -- confirm no widget. Dismiss the widget, refresh page -- confirm it stays hidden.

---

### T076: Write tests for OnboardingChecklist [P]

**File**: `frontend/src/components/shared/__tests__/OnboardingChecklist.test.tsx` (new)

Tests:
1. `test_renders_for_admin_users` -- mock admin auth, confirm widget renders
2. `test_hidden_for_non_admin_users` -- mock Student auth, confirm no widget
3. `test_hidden_when_dismissed_in_localStorage` -- set `onboarding_dismissed`, confirm no widget
4. `test_shows_correct_completion_count` -- mock 2/4 complete status, confirm "2/4 complete" badge
5. `test_dismiss_sets_localStorage_and_hides` -- click Dismiss, confirm localStorage set and widget gone
6. `test_incomplete_items_are_clickable_links` -- confirm incomplete items render as `<a>` or `<Link>` elements
7. `test_collapse_expand_toggles_visibility` -- click badge to expand, click again to collapse
8. `test_shows_setup_complete_when_all_done` -- mock 4/4 complete, confirm "Setup complete!" message

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T077: Persist checklist collapsed/expanded state in localStorage [P]

**File**: `frontend/src/components/shared/OnboardingChecklist.tsx` (modify, within T074)

Store the collapsed/expanded state in `localStorage`:
- Key: `onboarding_checklist_collapsed`
- On toggle: write `"true"` or `"false"` to localStorage
- On mount: read from localStorage to restore state

**Verification**: Expand the checklist, refresh page -- confirm it remains expanded. Collapse it, refresh -- confirm it remains collapsed.

---

### T078: Run frontend test suite after Phase 8

Run the complete frontend test suite:

```bash
cd frontend && npx vitest run
```

**Verification**: All tests pass.

---

### T079: Manual verification of onboarding checklist

Walk through manually:

1. Log in as admin on a fresh-ish platform (1/4 steps done)
2. Confirm floating badge shows "1/4 complete" in bottom-right
3. Click badge -- confirm expanded card with 1 checked, 3 unchecked
4. Click an incomplete item (e.g., "Run first crawl") -- confirm navigation to admin
5. Complete another step (trigger a crawl), wait 60 seconds -- confirm checklist updates to 2/4
6. Click Dismiss after all complete -- confirm widget permanently hidden
7. Log out, log in as Student -- confirm no widget

**Verification**: All steps behave as specified.

---

### T080: Verify OnboardingChecklist polling cleanup

**File**: `frontend/src/components/shared/OnboardingChecklist.tsx` (verify within T074)

Ensure the 60-second polling interval is cleaned up on component unmount:

```typescript
useEffect(() => {
  const interval = setInterval(() => { /* poll */ }, 60000);
  return () => clearInterval(interval);
}, []);
```

**Verification**: Navigate away from a page showing the checklist. Confirm no console errors or network requests after unmount. Use React DevTools to confirm no memory leaks.

---

## Phase 9: Frontend -- Catalogue Deduplication

**Goal**: Catalogue shows deduplicated entries with copy-count badges. Resource detail page shows all copies.

**Gate**: Catalogue displays one card per unique resource with "N copies" badge. Resource detail page lists all copies with source URLs.

**Depends on**: Phase 1 (fixture filtering already in place)

---

### T081: Add deduplication GROUP BY query to catalogue API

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

Add `duplicate_count: int` to the catalogue response schema for each item.

**Verification**: Seed 3 resources with identical composite keys. Call `GET /api/catalogue/resources`. Confirm only 1 result returned with `duplicate_count: 3`.

---

### T082: Create deduplication composite index via migration

**File**: `backend/alembic/versions/XXXX_dedup_index.py` (new, or add to Phase 1 migration if not yet applied)

```sql
CREATE INDEX idx_resources_dedup ON resources(title, exam_board, subject, year, session, document_type, component);
```

**Verification**: Run `alembic upgrade head`. Confirm index exists via `sqlite3 exam-platform.db ".indexes resources"`.

---

### T083: Create copies endpoint for resource detail

**File**: `backend/app/routers/catalogue.py` (modify)

Add endpoint `GET /api/catalogue/resources/{id}/copies`:
1. Find the resource by ID, extract its composite key fields (title, exam_board, subject, year, session, document_type, component)
2. Query all resources matching that composite key (excluding the original)
3. Return list of `{ id, source_url, discovered_at, file_hash, file_size }`

**Verification**: Seed duplicate resources. Call `GET /api/catalogue/resources/{id}/copies`. Confirm all copies returned with correct fields.

---

### T084: Write backend tests for deduplication [P]

**File**: `backend/tests/test_catalogue_dedup.py` (new)

Tests:
1. `test_catalogue_returns_deduplicated_results` -- seed duplicates, confirm single entry with correct `duplicate_count`
2. `test_dedup_respects_fixture_filter` -- seed fixture and real duplicates, confirm only real counted
3. `test_copies_endpoint_returns_all_copies` -- confirm copies endpoint returns correct list
4. `test_copies_endpoint_returns_404_for_invalid_id` -- confirm 404 for non-existent resource
5. `test_composite_index_exists` -- confirm the dedup index exists after migration

**Verification**: Run `pytest backend/tests/test_catalogue_dedup.py -v`. All tests pass.

---

### T085: Add duplicate count badge to ResourceCard

**File**: `frontend/src/components/catalogue/ResourceCard.tsx` (modify)

When `duplicate_count > 1` (prop passed from parent or from API response), render a badge:
- Position: top-right corner of the card (absolute positioning)
- Text: "{N} copies" (e.g., "10 copies")
- Style: `bg-gray-200 text-gray-600 text-xs px-2 py-0.5 rounded-full`
- Hidden when `duplicate_count === 1` or undefined

**Verification**: Render ResourceCard with `duplicate_count: 5` -- confirm "5 copies" badge visible. Render with `duplicate_count: 1` -- confirm no badge.

---

### T086: Add copies section to ResourceDetailPage

**File**: `frontend/src/pages/ResourceDetailPage.tsx` (modify)

When the resource has `duplicate_count > 1`, add a "Copies" section below existing content:
- Section heading: "Other copies of this resource"
- Fetch copies via `GET /api/catalogue/resources/{id}/copies`
- Display as a table with columns: Source URL, Discovered Date, File Hash, File Size
- Show loading state while fetching

**Verification**: Navigate to a resource with duplicates. Confirm "Other copies" section visible with table data. Navigate to a unique resource -- confirm no copies section.

---

### T087: Pass duplicate_count through CataloguePage to ResourceCard [P]

**File**: `frontend/src/pages/CataloguePage.tsx` (modify)

Ensure the `duplicate_count` field from the API response is passed through to each `ResourceCard` component:

```typescript
<ResourceCard
  key={resource.id}
  resource={resource}
  duplicateCount={resource.duplicate_count}
/>
```

**Verification**: Render CataloguePage with mock data including `duplicate_count`. Confirm ResourceCard receives and displays the badge.

---

### T088: Write frontend tests for deduplication display [P]

**File**: `frontend/src/components/catalogue/__tests__/ResourceCard.test.tsx` (new or modify existing)
**File**: `frontend/src/pages/__tests__/ResourceDetailPage.test.tsx` (new or modify existing)

**ResourceCard tests**:
1. `test_shows_badge_when_duplicate_count_greater_than_1` -- render with `duplicateCount: 5`, confirm "5 copies" badge
2. `test_hides_badge_when_duplicate_count_is_1` -- render with `duplicateCount: 1`, confirm no badge
3. `test_hides_badge_when_duplicate_count_undefined` -- render without prop, confirm no badge

**ResourceDetailPage tests**:
1. `test_shows_copies_section_for_duplicated_resource` -- mock copies API, confirm table renders
2. `test_hides_copies_section_for_unique_resource` -- mock empty copies, confirm no section

**Verification**: Run `vitest run` for both test files. All tests pass.

---

### T089: Run full test suite after Phase 9

Run both backend and frontend test suites:

```bash
pytest backend/tests/ -v
cd frontend && npx vitest run
```

**Verification**: All tests pass.

---

### T090: Manual verification of deduplication display

Walk through manually:

1. Ensure database has duplicate resources (same title/board/subject/year/etc.)
2. Navigate to `/catalogue` -- confirm only one card per unique resource, with "N copies" badges
3. Click a card with a badge -- navigate to detail page
4. Confirm "Other copies of this resource" section shows all copies with URLs and dates
5. Click a card without a badge -- confirm no copies section

**Verification**: All steps behave as specified.

---

## Phase 10: Frontend -- Builder Tooltip Onboarding

**Goal**: Four-step guided tooltip sequence on first visit to the builder.

**Gate**: First-time builder visitors see sequential tooltips highlighting each panel. Completing or skipping sets localStorage flag. "Reset Tutorial" re-triggers the sequence.

**Depends on**: None (standalone)

---

### T091: Create BuilderOnboarding component

**File**: `frontend/src/components/paper-builder/BuilderOnboarding.tsx` (new)

Props:
- `onComplete: () => void`

State: `currentTooltip: 0 | 1 | 2 | 3 | null` (null = dismissed). Check `localStorage.getItem("builder_onboarding_complete")` on mount.

**Tooltip sequence**:

| # | Target | Content | Position |
|---|--------|---------|----------|
| 1 | Left panel (Question Browser) | "This is your question bank. Search and filter questions, then drag them onto the canvas." | Right of panel |
| 2 | Centre panel (Canvas) | "This is your paper canvas. Arrange questions, add sections, and preview your layout." | Left of panel |
| 3 | Right panel (Settings/Preview) | "Use the settings panel to configure paper metadata, marks, timing, and export options." | Left of panel |
| 4 | Export button (top-right) | "When you're ready, export your paper as a formatted PDF. You can also save drafts." | Below button |

**Rendering**:
- Dark overlay (`bg-black/50 fixed inset-0 z-50`) covering entire viewport
- "Cutout" for highlighted panel (using `clip-path` polygon or positioned overlay segments)
- Tooltip card positioned relative to target using `getBoundingClientRect()`
- Recalculate position on `resize` event listener (with cleanup on unmount)
- "Next" button advances `currentTooltip`
- "Skip" button sets `currentTooltip = null` and writes `localStorage.setItem("builder_onboarding_complete", "true")`
- After tooltip 4: "Got it!" button completes the sequence and writes localStorage

**Minimum width check**: If `window.innerWidth < 1024`, skip tooltips entirely (call `onComplete` immediately). Optionally show a static "Getting Started" card.

**Accessibility**:
- Focus trapped within tooltip (focus "Next"/"Skip" button on each step)
- Escape key dismisses all tooltips
- `aria-live="polite"` announces tooltip content
- Overlay prevents interaction with background (`pointer-events: none` on background, `pointer-events: auto` on tooltip)
- Respect `prefers-reduced-motion`: disable transition animations

**Verification**: Render BuilderOnboarding with mock panel refs. Confirm first tooltip appears at correct position. Click "Next" 3 times -- confirm all 4 tooltips shown. Click "Got it!" -- confirm localStorage set and overlay removed.

---

### T092: Integrate BuilderOnboarding into BuilderPage

**File**: `frontend/src/pages/BuilderPage.tsx` (modify)

Add conditional rendering:

```typescript
const [showOnboarding, setShowOnboarding] = useState(
  !localStorage.getItem("builder_onboarding_complete")
);

return (
  <>
    {showOnboarding && (
      <BuilderOnboarding onComplete={() => setShowOnboarding(false)} />
    )}
    {/* existing builder content */}
  </>
);
```

Ensure the builder panels have `data-onboarding-target` attributes or refs that the onboarding component can locate:
- Left panel: `data-onboarding="question-browser"`
- Centre panel: `data-onboarding="canvas"`
- Right panel: `data-onboarding="settings"`
- Export button: `data-onboarding="export"`

**Verification**: Navigate to `/builder` for the first time -- confirm tooltip overlay appears. Complete or skip -- confirm builder is fully usable. Refresh page -- confirm no tooltips (localStorage flag set).

---

### T093: Add "Reset Tutorial" option to builder

**File**: `frontend/src/pages/BuilderPage.tsx` (modify)

Add a "Reset Tutorial" button or menu item in the builder's help/settings area:
- On click: remove `builder_onboarding_complete` from localStorage
- Set state to re-trigger the tooltip sequence: `setShowOnboarding(true)`

**Verification**: Complete the tutorial. Click "Reset Tutorial" -- confirm tooltips reappear from step 1.

---

### T094: Write tests for BuilderOnboarding [P]

**File**: `frontend/src/components/paper-builder/__tests__/BuilderOnboarding.test.tsx` (new)

Tests:
1. `test_shows_tooltips_on_first_visit` -- no localStorage flag, confirm first tooltip renders
2. `test_no_tooltips_when_localStorage_flag_set` -- set flag, confirm no overlay
3. `test_next_advances_through_all_4_tooltips` -- click Next 3 times + "Got it!", confirm each tooltip content
4. `test_skip_dismisses_all_and_sets_localStorage` -- click "Skip" on first tooltip, confirm localStorage set and overlay removed
5. `test_got_it_on_last_tooltip_sets_localStorage` -- advance to tooltip 4, click "Got it!", confirm localStorage set
6. `test_escape_key_dismisses_tooltips` -- press Escape, confirm overlay removed and localStorage set
7. `test_tooltips_hidden_below_1024px` -- mock `window.innerWidth = 800`, confirm no overlay
8. `test_reset_tutorial_clears_flag_and_reshows` -- set localStorage, call reset, confirm tooltips reappear

**Verification**: Run `vitest run` for the test file. All tests pass.

---

### T095: Write test for BuilderPage onboarding integration [P]

**File**: `frontend/src/pages/__tests__/BuilderPage.test.tsx` (modify or new)

Tests:
1. `test_builder_shows_onboarding_on_first_visit` -- no localStorage flag, confirm BuilderOnboarding renders
2. `test_builder_does_not_show_onboarding_when_complete` -- set localStorage flag, confirm no overlay
3. `test_reset_tutorial_re_shows_onboarding` -- click Reset Tutorial, confirm overlay reappears

**Verification**: Run the test file. All tests pass.

---

### T096: Test tooltip positioning at multiple viewport widths [P]

**File**: `frontend/src/components/paper-builder/__tests__/BuilderOnboarding.test.tsx` (additional tests within T094)

Tests:
1. `test_tooltip_position_at_1024px` -- mock viewport 1024px, confirm tooltip positioned correctly
2. `test_tooltip_position_at_1280px` -- mock viewport 1280px, confirm correct position
3. `test_tooltip_position_at_1440px` -- mock viewport 1440px, confirm correct position
4. `test_tooltip_recalculates_on_resize` -- trigger resize event, confirm `getBoundingClientRect` recalculated

**Verification**: Run the test file. All positioning tests pass.

---

### T097: Run full frontend test suite after Phase 10

Run the complete frontend test suite:

```bash
cd frontend && npx vitest run
```

**Verification**: All tests pass.

---

### T098: Run complete backend + frontend test suite (final)

Run all tests across both codebases:

```bash
pytest backend/tests/ -v
cd frontend && npx vitest run
```

**Verification**: All backend and frontend tests pass. Zero regressions.

---

### T099: Manual end-to-end verification of complete onboarding flow

Walk through the full first-run experience manually:

1. Start with a fresh database
2. Navigate to `/` -- confirm redirect to `/setup`
3. Complete wizard Step 1 (create admin) -- confirm account created
4. Complete Step 2 (select subjects) -- confirm selections saved
5. Complete Step 3 (trigger crawl) -- confirm crawl starts
6. Complete Step 4 (watch progress) -- confirm progress panel works
7. Click "Continue to Dashboard" -- confirm landing on admin panel
8. Confirm onboarding checklist widget visible in bottom-right (1/4 or 2/4 complete)
9. Navigate to `/` -- confirm HomePage renders with correct sections
10. Navigate to `/catalogue` -- confirm catalogue with deduplicated entries and badges
11. Navigate to `/builder` -- confirm tooltip onboarding sequence
12. Navigate to `/questions` -- confirm content or appropriate empty state
13. Verify NavBar shows correct links for admin role
14. Log out, register as Student -- confirm NavBar adapts
15. Navigate to `/admin` as Student -- confirm redirect to login with role message

**Verification**: All 15 steps complete as specified. The platform is usable by a first-time operator with zero terminal access.

---

## Summary

| Phase | Tasks | Count | Parallel |
|-------|-------|-------|----------|
| Phase 1: Backend -- Auto-Admin, System Status, Fixture Tagging | T001--T011 | 11 | 6 tasks marked [P] |
| Phase 2: Backend -- Wizard API, Crawl GUI Endpoints, Live Progress | T012--T023 | 12 | 10 tasks marked [P] |
| Phase 3: Frontend -- Setup Wizard | T024--T037 | 14 | 9 tasks marked [P] |
| Phase 4: Frontend -- Home Page and Catalogue Route Move | T038--T045 | 8 | 3 tasks marked [P] |
| Phase 5: Frontend -- Empty States | T046--T054 | 9 | 7 tasks marked [P] |
| Phase 6: Frontend -- Role-Based NavBar | T055--T062 | 8 | 3 tasks marked [P] |
| Phase 7: Frontend -- Admin Crawl GUI | T063--T073 | 11 | 5 tasks marked [P] |
| Phase 8: Frontend -- Onboarding Checklist Widget | T074--T080 | 7 | 2 tasks marked [P] |
| Phase 9: Frontend -- Catalogue Deduplication | T081--T090 | 10 | 3 tasks marked [P] |
| Phase 10: Frontend -- Builder Tooltip Onboarding | T091--T099 | 9 | 3 tasks marked [P] |
| **Total** | **T001--T099** | **99** | **51 parallel** |

---

## Document History

| Date | Version | Author | Changes |
|------|---------|--------|---------|
| 2026-04-04 | 1.0 | Tasks Generator | Initial task breakdown from plan and spec |
