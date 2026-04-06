# UX and Onboarding Overhaul Specification

**Project**: UK Exam Paper Platform
**Document**: Feature Specification
**Date**: 2026-04-04
**Status**: Ready for Review
**Phase**: 15 (Post-launch UX remediation)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Goals and Success Criteria](#3-goals-and-success-criteria)
4. [Feature Specifications](#4-feature-specifications)
   - 4.1 [First-Run Setup Wizard](#41-first-run-setup-wizard)
   - 4.2 [Auto-Admin First User](#42-auto-admin-first-user)
   - 4.3 [Onboarding Checklist Widget](#43-onboarding-checklist-widget)
   - 4.4 [Admin Crawl GUI](#44-admin-crawl-gui)
   - 4.5 [Empty States with CTAs](#45-empty-states-with-ctas)
   - 4.6 [Hide/Purge Test Fixture Data](#46-hidepurge-test-fixture-data)
   - 4.7 [Live Crawl Progress Panel](#47-live-crawl-progress-panel)
   - 4.8 [Catalogue Deduplication Display](#48-catalogue-deduplication-display)
   - 4.9 [Home/Landing Page](#49-homelanding-page)
   - 4.10 [Role-Based Navigation](#410-role-based-navigation)
   - 4.11 [Builder Onboarding Tooltip Sequence](#411-builder-onboarding-tooltip-sequence)
5. [Backend API Changes](#5-backend-api-changes)
6. [Database Schema Changes](#6-database-schema-changes)
7. [Frontend Architecture Changes](#7-frontend-architecture-changes)
8. [Accessibility Requirements](#8-accessibility-requirements)
9. [Testing Strategy](#9-testing-strategy)
10. [Assumptions Made](#10-assumptions-made)
11. [Risks and Mitigations](#11-risks-and-mitigations)
12. [Implementation Priority](#12-implementation-priority)

---

## 1. Executive Summary

The UK Exam Paper Platform has completed 14 phases of development, producing a fully functional backend (FastAPI/Python/SQLite) and frontend (React 18/TypeScript/Tailwind CSS/Zustand). Despite this technical completeness, the platform is unusable for new users due to ten critical UX failures: visible test fixture data, missing onboarding, terminal-only crawl triggers, incorrect default role assignment, inaccessible admin panel, no first-run experience, absent progress feedback, duplicate catalogue entries, a confusing default home page, and an unclear login/role flow.

This specification defines eleven features that collectively transform the platform from a developer tool into a product that a first-time operator can deploy, configure, populate with real exam papers, and begin using -- all through the browser GUI, with zero terminal commands.

---

## 2. Problem Statement

### 2.1 Current State

A brand new operator installs the platform, opens the browser, and encounters the following experience:

1. **The home page is the catalogue** (`/` routes to `CataloguePage`), which shows 127 seeded fixture resources with names like "Tiered Test Paper 18a7ea" and "AccuracyTest Resource". There is no indication these are test data.

2. **The question browser shows "no questions"** with no explanation of how to populate it. The operator has no idea that a crawl must be run first.

3. **Running a crawl requires terminal access** -- the operator must execute Python scripts from the command line. There is no in-browser mechanism to start a crawl despite the existence of `CrawlDashboard.tsx` and the `/api/admin/crawl/trigger` endpoint.

4. **Registration defaults to Student role** (`RegisterPage.tsx` line 16: `useState<UserRole>(UserRole.STUDENT)`). The backend explicitly blocks self-registration as Administrator (`auth.py` line 101). A new operator registers, gets Student role, and cannot access the admin panel (`/admin` is guarded by `RouteGuard allowedRoles={[UserRole.ADMINISTRATOR]}`).

5. **There is no way to become an Administrator through the GUI**. The admin panel requires Administrator role, but the only way to assign that role is through direct database manipulation. This is a bootstrapping deadlock.

6. **The builder requires Teacher+ role** but redirects to `/login` with no explanation of what role is needed or why access was denied. The `RouteGuard` component shows a generic "403 Access Denied" with the user's current role but no guidance on how to obtain the correct role.

7. **Crawl progress is invisible**. After triggering a crawl (even via the existing admin button), there is no live progress indicator. The `CrawlDashboard` auto-refreshes every 30 seconds, but shows only aggregate board-level health, not per-crawl progress.

8. **The same resource appears many times** in the catalogue. For example, "AQA A-Level Biology Mark Scheme June 2023" may appear 10+ times because multiple crawl runs discover the same URL and create separate database entries without deduplication.

9. **The navigation bar exposes the Admin link to all users** (`App.tsx` line 90: comment reads "Admin always visible -- local deployment has no auth requirement"). After Phase 14 added RBAC to `/admin`, this link now leads to a 403 for non-admin users.

10. **There is no onboarding, tutorial, or getting-started flow** of any kind.

### 2.2 Impact

These problems make the platform entirely unusable for anyone who is not the original developer. No new operator can self-serve through the setup process. The platform cannot be handed off, demonstrated, or deployed by a non-technical user.

---

## 3. Goals and Success Criteria

### 3.1 Primary Goals

| # | Goal | Measurable Outcome |
|---|------|--------------------|
| G1 | A first-time operator can go from zero to a working platform in-browser | Operator completes first-run wizard, triggers a crawl, and sees extracted questions -- all without terminal access |
| G2 | The admin bootstrapping deadlock is resolved | The first registered user is automatically promoted to Administrator |
| G3 | Test fixture data does not confuse new users | Fixture resources are hidden from all public views; a one-click purge is available in admin |
| G4 | Every empty page explains what to do | All empty states include contextual guidance and a CTA linking to the appropriate action |
| G5 | Crawl progress is visible in real time | Operator sees live status updates during a crawl (PDFs found, questions extracted, errors) |
| G6 | Duplicate resources are not shown multiple times | Catalogue displays deduplicated entries with copy-count badges |
| G7 | Navigation adapts to user role | Unauthenticated, Student, Teacher, and Administrator users each see only relevant navigation items |

### 3.2 Non-Goals

- Redesigning the visual theme or component library (Tailwind CSS stays as-is)
- Adding new exam board crawlers (only configuring which existing crawlers to run)
- Multi-tenancy or multi-operator support
- Email verification or password reset flows
- Mobile-responsive redesign (current responsive behaviour is adequate)

---

## 4. Feature Specifications

### 4.1 First-Run Setup Wizard

#### 4.1.1 Detection

The wizard activates when the platform detects a "first-run" state. This is determined by a new backend endpoint:

```
GET /api/system/status
```

Response:

```json
{
  "is_first_run": true,
  "has_admin_user": false,
  "has_real_resources": false,
  "total_users": 0,
  "total_resources": 127,
  "fixture_resource_count": 127,
  "active_crawl": null
}
```

**First-run condition**: `has_admin_user === false`. This is defined as: zero users with `role = "Administrator"` exist in the `users` table.

When `is_first_run` is `true`, the frontend routes all unauthenticated traffic to `/setup` instead of the normal home page. Authenticated non-admin users see the normal application. The wizard is not shown again once an admin user exists.

#### 4.1.2 Wizard Steps

The wizard is a full-screen, step-by-step flow with four sequential steps:

**Step 1: Welcome and Create Admin Account**

- Heading: "Welcome to Exam Platform"
- Subheading: "Let's get your platform set up. First, create your administrator account."
- Fields: Username (min 3 chars), Email, Password (min 8 chars), Confirm Password
- On submit: calls `POST /api/auth/setup` (new endpoint, see Section 5) which creates the user with `role = Administrator` directly, bypassing the normal registration restriction
- Validation: client-side and server-side; password confirmation match
- The `/api/auth/setup` endpoint only works when `has_admin_user === false`. Returns 409 Conflict if an admin already exists.

**Step 2: Configure Subjects to Crawl**

- Heading: "Choose what to crawl"
- Subheading: "Select the exam boards, subjects, and levels you want to populate."
- Layout: grouped checkboxes organised by exam board, then subject, then level
- Pre-defined options (matching `seed_data/` and `SUPPORTED_BOARDS` in `admin.py`):

| Board | Subject | Levels Available |
|-------|---------|-----------------|
| AQA | Mathematics | GCSE, A-Level |
| OCR | Computer Science | GCSE, A-Level |
| OCR | Economics | GCSE, A-Level |

- Each combination is an independent checkbox. At least one must be selected to proceed.
- "Select All" toggle at the top.
- This step stores the selection in a new `system_config` table (see Section 6) and passes it to the crawl trigger in Step 3.

**Step 3: Trigger First Crawl**

- Heading: "Start your first crawl"
- Subheading: "We'll now fetch real past papers from the exam boards you selected."
- Summary of selected subjects displayed as a read-only list
- Single "Start Crawl" button
- On click: calls `POST /api/admin/crawl/trigger` with the selected board/subject combinations
- Button transitions to disabled state with spinner after click
- Automatically advances to Step 4 once the crawl job is acknowledged by the backend

**Step 4: Live Crawl Progress**

- Heading: "Crawling in progress..."
- Live progress panel (see Section 4.7 for full specification)
- Progress messages stream in: "Crawling AQA Mathematics... found 47 PDFs... extracting questions... 312 questions extracted"
- A "Continue to Dashboard" button appears once the crawl completes (or after 10 seconds if the user wants to skip waiting)
- Clicking "Continue" navigates to `/admin` (the admin panel overview)

#### 4.1.3 Frontend Component

- New page: `src/pages/SetupWizardPage.tsx`
- New components: `src/components/setup/WizardStep.tsx`, `src/components/setup/SubjectSelector.tsx`, `src/components/setup/CrawlProgress.tsx`
- Uses Zustand store: `src/store/setupStore.ts` to track wizard state (current step, selected subjects, crawl ID)
- Route: `/setup` -- added to `App.tsx` as a public route, outside the normal layout (no NavBar)

#### 4.1.4 Redirect Logic

In `App.tsx`, before rendering routes, the app calls `GET /api/system/status` on mount. If `is_first_run === true` and the user is not authenticated:

- Redirect from any route to `/setup`
- The only accessible routes during first-run are `/setup` and `/api/*` (API calls)

After the wizard completes (admin user exists), the redirect is removed and normal routing resumes.

---

### 4.2 Auto-Admin First User

#### 4.2.1 Backend Logic

Modify `app/services/auth/auth_service.py` in the `register_user` function:

1. Before creating the user, count existing users: `SELECT COUNT(*) FROM users`
2. If count is 0 (this is the first user ever registered), override the requested role to `UserRole.ADMINISTRATOR` regardless of what was submitted
3. If count is >= 1, preserve existing behaviour (default to submitted role, block Administrator self-registration)

This ensures that even if the operator bypasses the setup wizard and goes directly to `/register`, they still become an admin.

#### 4.2.2 Frontend Feedback

When the first user registers via `/register` (not the wizard), display a toast notification:

> "You are the first user on this platform and have been automatically assigned the Administrator role."

Modify `RegisterPage.tsx`:
- After successful registration, check if `user.role === "Administrator"` and the user did not select Administrator (they selected Student or Teacher)
- If so, show the informational toast
- The role dropdown remains unchanged; the override happens server-side

#### 4.2.3 New API Endpoint

```
POST /api/auth/setup
```

This is a dedicated first-run endpoint that:
- Accepts the same fields as `/api/auth/register` (username, email, password)
- Does NOT accept a role field (always creates Administrator)
- Returns 409 Conflict if any Administrator user already exists
- Returns 201 Created with `AuthTokenResponse` on success
- Auto-logs in the new admin (returns session token)

---

### 4.3 Onboarding Checklist Widget

#### 4.3.1 Behaviour

A persistent sidebar widget visible to Administrator users on every page until all checklist items are complete. The widget is positioned in the bottom-right corner, collapsible, and persists its open/closed state in `localStorage`.

#### 4.3.2 Checklist Items

| # | Item | Completion Condition | Detection |
|---|------|---------------------|-----------|
| 1 | Create admin account | An Administrator user exists | `GET /api/system/status` returns `has_admin_user: true` |
| 2 | Run first crawl | At least one crawl has completed | `GET /api/system/status` returns `has_real_resources: true` |
| 3 | Review extracted questions | At least one question has been reviewed (approved/rejected) in the admin queue | New field `reviewed_question_count` in `/api/system/status` |
| 4 | Build your first paper | At least one paper draft exists | New field `paper_count` in `/api/system/status` |

#### 4.3.3 Visual Design

- Collapsed state: small floating badge in bottom-right showing "N/4 complete" with a progress ring
- Expanded state: card with checklist, each item showing a checkmark (green) or circle (grey)
- Each incomplete item is a clickable link navigating to the relevant page:
  - "Create admin account" links to `/setup` (or shows checkmark if done)
  - "Run first crawl" links to `/admin` (crawl section)
  - "Review extracted questions" links to `/admin` (questions review section)
  - "Build your first paper" links to `/builder`
- When all 4 items are complete, the widget shows "Setup complete!" with a "Dismiss" button
- Dismissing writes `onboarding_dismissed: true` to `localStorage` and hides the widget permanently

#### 4.3.4 Frontend Component

- New component: `src/components/shared/OnboardingChecklist.tsx`
- Rendered in `App.tsx` inside `AppContent`, after `<NavBar />`, conditionally on:
  - User is authenticated AND has Administrator role
  - `localStorage.getItem("onboarding_dismissed")` is not `"true"`
- Polls `GET /api/system/status` every 60 seconds to update checklist state

---

### 4.4 Admin Crawl GUI

#### 4.4.1 Current State

The admin panel already has a `CrawlDashboard` component (`src/components/admin/CrawlDashboard.tsx`) that:
- Shows per-board crawl health panels via `GET /api/admin/crawl/health`
- Has "Incremental (all boards)" and "Full crawl (all boards)" buttons
- Triggers crawls via `POST /api/admin/crawl/trigger`
- Auto-refreshes every 30 seconds

#### 4.4.2 Enhancements Required

**A) Subject-Level Selection**

Replace the board-only trigger with a subject-level selector:

- Add a "New Crawl" panel above the existing health grid
- The panel contains grouped checkboxes matching the subjects from Step 2 of the wizard:

| Board | Subject | Levels |
|-------|---------|--------|
| AQA | Mathematics | GCSE, A-Level |
| OCR | Computer Science | GCSE, A-Level |
| OCR | Economics | GCSE, A-Level |

- "Run Crawl Now" button (replaces/supplements the existing trigger-all buttons)
- Crawl type toggle: "Incremental" (default) or "Full"

**B) Crawl History Table**

Add a new section below the health grid:

- Table columns: Crawl ID, Board, Subject, Type (Full/Incremental), Started, Duration, Status (Running/Completed/Failed), PDFs Found, Questions Extracted
- Data source: `GET /api/admin/crawl/logs` (already exists, returns `CrawlLogListItem[]`)
- Paginated, 20 rows per page
- Filterable by board and status
- Running crawls highlighted with a blue left-border and animated status indicator

**C) Per-Crawl Progress (Inline)**

When a crawl is running, its row in the history table expands to show the live progress panel (see Section 4.7). This replaces the need to navigate elsewhere to see progress.

#### 4.4.3 Modified Admin Navigation

Add "Crawl" as a distinct top-level section in the admin sidebar (it already exists as "Crawl Health" under the "Crawler" group). Rename "Crawl Health" to "Crawl" and merge the trigger, health, and history into a single unified view.

Update `NAV_ITEMS` in `AdminPage.tsx`:

```typescript
{ section: "crawl", label: "Crawl", group: "Crawler" },
// Remove separate "logs" entry; logs are now inline in the Crawl view
```

---

### 4.5 Empty States with CTAs

#### 4.5.1 Pages Requiring Empty States

The existing `EmptyState` component (`src/components/shared/EmptyState.tsx`) already supports icon, title, description, and action button. It must be wired into every page that can be empty.

| Page | Condition | Icon | Title | Description | CTA Label | CTA Target |
|------|-----------|------|-------|-------------|-----------|------------|
| Catalogue (`/`) | Zero non-fixture resources | `search` | "No exam papers yet" | "Run a crawl to fetch real past papers from exam boards. Papers will appear here once the crawl completes." | "Go to Admin Panel" | `/admin` (crawl section) |
| Question Browser (`/questions`) | Zero questions in database | `document` | "No questions extracted" | "Questions are extracted from past papers during a crawl. Run a crawl first, then extracted questions will appear here for browsing and filtering." | "Run a Crawl" | `/admin` (crawl section) |
| Builder (`/builder`) | No questions available to add | `document` | "No questions available" | "The question bank is empty. Run a crawl to fetch past papers and extract questions, then return here to build custom papers." | "Run a Crawl" | `/admin` (crawl section) |
| Favourites (`/favourites`) | User has no favourites | `collection` | "No favourites yet" | "Browse questions or papers and click the star icon to save them here for quick access." | "Browse Questions" | `/questions` |
| Collections (`/collections`) | User has no collections | `collection` | "No collections yet" | "Create a collection to organise related questions or papers together for easy reference." | "Browse Questions" | `/questions` |
| Drafts (`/drafts`) | User has no paper drafts | `document` | "No drafts yet" | "Start building a paper in the Paper Builder. Your work-in-progress papers will appear here." | "Open Builder" | `/builder` |

#### 4.5.2 Implementation

Each page component must check its data count after fetching. If the result is empty (zero items, or all items are fixtures), render the `EmptyState` component instead of the normal grid/list.

For the Catalogue page specifically: if all resources have `is_fixture === true`, treat it as empty. This requires the backend to include `is_fixture` in the catalogue API response (see Section 5).

#### 4.5.3 Role-Aware CTAs

Empty state CTAs that link to `/admin` should only be shown to users with Administrator role. For non-admin users, replace with:

- "Contact your administrator to run a crawl and populate the platform."
- No button (since they cannot access admin)

Check role via `useAuthStore().hasRole([UserRole.ADMINISTRATOR])`.

---

### 4.6 Hide/Purge Test Fixture Data

#### 4.6.1 Database Changes

Add a new boolean column to the `resources` table:

```sql
ALTER TABLE resources ADD COLUMN is_fixture BOOLEAN NOT NULL DEFAULT FALSE;
```

Run a one-time data migration that sets `is_fixture = TRUE` for all resources whose title matches known fixture patterns:
- Title contains "Test Paper" and a hex suffix (regex: `Test Paper [0-9a-f]{4,}`)
- Title contains "AccuracyTest"
- Title contains "Fixture"
- Title contains "Seed"
- `source_url` starts with `file://` or `test://`
- `metadata_confidence` is exactly `0.0` and `title` contains randomised characters

#### 4.6.2 Catalogue Filtering

Modify the catalogue API (`GET /api/catalogue/resources`) to exclude fixture resources by default:

```sql
WHERE is_fixture = FALSE
```

Add an optional query parameter `include_fixtures=true` that overrides this filter (admin use only -- require Administrator role when this flag is set).

#### 4.6.3 Admin Purge Button

Add a "Clear Test Data" button to the admin overview panel:

- Location: Admin Overview page, in a new "Data Management" section below "Quick Actions"
- Label: "Clear Test Data"
- Confirmation dialog: "This will permanently delete N fixture resources and their associated data. This action cannot be undone."
- On confirm: calls `DELETE /api/admin/fixtures` (new endpoint)
- The endpoint deletes all resources where `is_fixture = TRUE`, including cascading deletes to related questions, resource groups (if all members are fixtures), and crawl logs
- After deletion, the button changes to "No test data found" (disabled state)

#### 4.6.4 Admin Toggle

In addition to the purge button, add a toggle in the admin overview:

- "Show fixture data in catalogue" -- a switch that toggles a system config flag
- When ON, fixture resources appear in the catalogue (with a "Fixture" badge)
- When OFF (default), fixture resources are hidden from public views
- This toggle persists in the `system_config` table (see Section 6)

---

### 4.7 Live Crawl Progress Panel

#### 4.7.1 Communication Protocol

Use polling (not WebSocket) to keep complexity proportional. The frontend polls a new endpoint at a 3-second interval during an active crawl.

**New Endpoint:**

```
GET /api/admin/crawl/{crawl_id}/progress
```

Response:

```json
{
  "crawl_id": 42,
  "board": "AQA",
  "subject": "Mathematics",
  "crawl_type": "incremental",
  "status": "running",
  "started_at": "2026-04-04T14:30:00Z",
  "elapsed_seconds": 127,
  "steps": [
    {
      "phase": "discovery",
      "status": "completed",
      "message": "Discovered 47 PDF URLs",
      "detail": { "pdf_count": 47 }
    },
    {
      "phase": "download",
      "status": "running",
      "message": "Downloading PDFs... 32/47",
      "detail": { "downloaded": 32, "total": 47, "failed": 1 }
    },
    {
      "phase": "extraction",
      "status": "pending",
      "message": "Waiting for downloads to complete",
      "detail": {}
    },
    {
      "phase": "indexing",
      "status": "pending",
      "message": "",
      "detail": {}
    }
  ],
  "summary": {
    "pdfs_found": 47,
    "pdfs_downloaded": 32,
    "pdfs_failed": 1,
    "questions_extracted": 0,
    "errors": ["Failed to download: https://example.com/paper.pdf (403 Forbidden)"]
  }
}
```

#### 4.7.2 Backend Implementation

The crawl task (Celery) must write progress updates to a shared store during execution. Two options:

**Option A (Recommended): Database-backed progress**

- Add a `crawl_progress` table (see Section 6) with columns: `crawl_id`, `phase`, `status`, `message`, `detail_json`, `updated_at`
- The Celery task updates this table at each phase transition and periodically during long phases (e.g., every 5 downloads)
- The `/api/admin/crawl/{crawl_id}/progress` endpoint reads from this table

**Option B: Redis-backed progress (if Redis is available)**

- Store progress in Redis keys: `crawl:{crawl_id}:progress`
- TTL of 1 hour after crawl completion
- Faster reads, but requires Redis dependency

Proceed with Option A (database-backed) since the platform currently uses SQLite and does not have a Redis dependency.

#### 4.7.3 Frontend Component

- New component: `src/components/admin/CrawlProgressPanel.tsx`
- Props: `crawlId: number`
- Behaviour:
  - Polls `GET /api/admin/crawl/{crawl_id}/progress` every 3 seconds while `status !== "completed" && status !== "failed"`
  - Renders a vertical step indicator (similar to a stepper) with four phases: Discovery, Download, Extraction, Indexing
  - Each phase shows: status icon (spinner for running, checkmark for completed, circle for pending, X for failed), phase name, and message text
  - Below the stepper, a summary line: "47 PDFs found | 32 downloaded | 312 questions extracted"
  - Error details expandable in a collapsible panel
  - Completion state: green banner "Crawl completed successfully" or red banner "Crawl failed with N errors"

#### 4.7.4 Integration Points

- Used in the setup wizard (Step 4)
- Used in the admin crawl page (inline in the history table for running crawls)
- Reusable: accepts a `crawlId` prop and self-manages its polling lifecycle
- Cleans up interval on unmount

---

### 4.8 Catalogue Deduplication Display

#### 4.8.1 Approach: API-Level Deduplication

Deduplicate in the backend API query rather than the frontend. This avoids sending duplicate data over the network and keeps pagination accurate.

#### 4.8.2 Backend Changes

Modify `GET /api/catalogue/resources` to group resources by a composite key:

```
(title, exam_board, subject, year, session, document_type, component)
```

For each group, return a single representative resource (the one with the highest `metadata_confidence`, or the most recently discovered if confidence is equal) plus a `duplicate_count` field indicating how many resources share that composite key.

Updated response schema for each catalogue item:

```json
{
  "id": 123,
  "title": "AQA A-Level Biology Mark Scheme June 2023",
  "exam_board": "AQA",
  "subject": "Biology",
  "year": 2023,
  "session": "MayJune",
  "document_type": "MarkScheme",
  "duplicate_count": 10,
  ...existing fields...
}
```

#### 4.8.3 Frontend Changes

Modify `ResourceCard.tsx` to display a badge when `duplicate_count > 1`:

- Badge position: top-right corner of the card
- Badge text: "{N} copies" (e.g., "10 copies")
- Badge style: small, grey background, rounded pill
- Clicking the badge (or the card) navigates to the resource detail page, which lists all copies with their source URLs and discovery dates

#### 4.8.4 Resource Detail Page

Modify `ResourceDetailPage` to show a "Copies" section when the resource has duplicates:

- Section title: "Other copies of this resource"
- Table: Source URL, Discovered Date, File Hash, File Size
- This helps the operator identify and potentially clean up true duplicates vs. legitimate different versions

---

### 4.9 Home/Landing Page

#### 4.9.1 Purpose

Replace the catalogue as the default `/` route. The home page provides orientation for all user types and serves as the entry point for the platform.

#### 4.9.2 Layout

**Hero Section**

- Platform name: "Exam Platform" (or configurable via system config)
- Tagline: "Browse, extract, and build UK exam papers from AQA, OCR, and more."
- Two primary CTAs (button row):
  - "Browse Papers" -- navigates to `/catalogue`
  - "Build a Paper" -- navigates to `/builder` (shown only if authenticated with Teacher+ role)
- One secondary CTA:
  - "Admin Setup" -- navigates to `/admin` (shown only if authenticated with Administrator role)

**Quick Stats Section** (shown when platform has data)

- Three stat cards in a row:
  - "N Papers" -- total non-fixture resources
  - "N Questions" -- total extracted questions
  - "N Subjects" -- distinct subjects in the database
- Data fetched from `GET /api/system/status` (extended response)

**Getting Started Section** (shown when platform is empty or nearly empty)

- Conditional on `has_real_resources === false`
- Heading: "Getting Started"
- Three numbered steps with icons:
  1. "Set up your admin account" (links to `/register` or `/setup`)
  2. "Run a crawl to fetch past papers" (links to `/admin`)
  3. "Build custom papers from extracted questions" (links to `/builder`)
- Each step shows its completion status (checkmark if done)

**Recent Papers Section** (shown when platform has data)

- Heading: "Recently Added Papers"
- Horizontal scroll of 6 most recently added non-fixture resources as `ResourceCard` components
- "View all" link to `/catalogue`

#### 4.9.3 Route Change

In `App.tsx`, change:

```typescript
// Before
<Route path="/" element={<CataloguePage />} />

// After
<Route path="/" element={<HomePage />} />
<Route path="/catalogue" element={<CataloguePage />} />
```

The catalogue moves from `/` to `/catalogue`. All existing internal links to `/` that intend the catalogue must be updated to `/catalogue`.

#### 4.9.4 Frontend Component

- New page: `src/pages/HomePage.tsx`
- New service function in `src/services/api.ts`: `getSystemStatus()`
- The page is fully public (no authentication required)

---

### 4.10 Role-Based Navigation

#### 4.10.1 Current NavBar Issues

The current `NavBar` in `App.tsx`:
- Shows "Admin" link to all users (line 90), including unauthenticated users who will see a 403
- Shows "Questions" link to all users (fine, but should be labelled "Browse Papers" for consistency)
- Does not adapt enough for unauthenticated users

#### 4.10.2 New Navigation Structure

| Nav Item | Unauthenticated | Student | Teacher/ElevatedTeacher | Administrator |
|----------|----------------|---------|------------------------|---------------|
| Home | Yes | Yes | Yes | Yes |
| Browse Papers | Yes | Yes | Yes | Yes |
| Questions | Yes | Yes | Yes | Yes |
| Favourites | No | Yes | Yes | Yes |
| Collections | No | Yes | Yes | Yes |
| Builder | No | No | Yes | Yes |
| Coverage | No | No | Yes | Yes |
| Admin Panel | No | No | No | Yes |
| Login | Yes | No | No | No |
| Register | Yes | No | No | No |
| Username + Logout | No | Yes | Yes | Yes |

#### 4.10.3 Implementation

Modify the `NavBar` function in `App.tsx`:

1. Remove the unconditional Admin link (line 90)
2. Add Admin link inside the `isAdmin` conditional block
3. Add "Home" link (always shown, links to `/`)
4. Add "Browse Papers" link (always shown, links to `/catalogue`)
5. Keep "Questions" link (always shown, links to `/questions`)
6. Keep existing conditional blocks for authenticated and Teacher+ links
7. Move the Admin link into a new conditional block: `{isAdmin && <Link to="/admin">Admin</Link>}`

#### 4.10.4 Login Redirect Enhancement

When `RouteGuard` redirects to `/login`, pass the required role information in location state:

```typescript
<Navigate
  to={redirectTo}
  state={{ from: location, requiredRoles: allowedRoles }}
  replace
/>
```

Modify `LoginPage.tsx` to display a contextual message when `location.state?.requiredRoles` is present:

> "This page requires a {role} account. Please log in with an appropriate account, or register for one."

This resolves the problem of users not understanding why they are redirected to login.

---

### 4.11 Builder Onboarding Tooltip Sequence

#### 4.11.1 Trigger

The tooltip sequence shows the first time a user opens the builder (`/builder`). "First time" is determined by `localStorage.getItem("builder_onboarding_complete")`.

#### 4.11.2 Tooltip Sequence

Four sequential tooltips, each highlighting a specific panel of the `BuilderLayout`:

| # | Target Element | Tooltip Content | Pointer Position |
|---|---------------|-----------------|-----------------|
| 1 | Left panel (Question Browser) | "This is your question bank. Search and filter questions, then drag them onto the canvas to add them to your paper." | Right of panel |
| 2 | Centre panel (Canvas) | "This is your paper canvas. Arrange questions, add sections, and preview your paper layout here." | Left of panel |
| 3 | Right panel (Settings/Preview) | "Use the settings panel to configure paper metadata, marks, timing, and export options." | Left of panel |
| 4 | Export button (top-right) | "When you're ready, export your paper as a formatted PDF. You can also save drafts to continue later." | Below button |

#### 4.11.3 Behaviour

- Tooltips appear one at a time with a dark overlay dimming everything except the highlighted panel
- "Next" button advances to the next tooltip
- "Skip" button dismisses all remaining tooltips
- Completing or skipping sets `localStorage.setItem("builder_onboarding_complete", "true")`
- A "Reset Tutorial" option in the builder's settings or help menu allows re-triggering the sequence

#### 4.11.4 Frontend Component

- New component: `src/components/paper-builder/BuilderOnboarding.tsx`
- Uses CSS positioning to calculate tooltip placement relative to target elements
- Does not depend on external tooltip libraries; uses the existing Tailwind utility classes
- Rendered inside `BuilderPage.tsx`, conditionally on the localStorage flag

---

## 5. Backend API Changes

### 5.1 New Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/api/system/status` | Public | Returns platform status including first-run detection, user counts, resource counts, fixture counts, crawl state, reviewed question count, paper count |
| `POST` | `/api/auth/setup` | Public (first-run only) | Creates the first Administrator account. Returns 409 if an admin already exists. Accepts: `username`, `email`, `password`. Returns: `AuthTokenResponse` |
| `GET` | `/api/admin/crawl/{crawl_id}/progress` | Administrator | Returns live progress for a specific crawl job |
| `DELETE` | `/api/admin/fixtures` | Administrator | Permanently deletes all resources where `is_fixture = TRUE` and cascades to related records |
| `GET` | `/api/admin/system-config` | Administrator | Returns current system configuration (fixture visibility, crawl subjects, etc.) |
| `PUT` | `/api/admin/system-config` | Administrator | Updates system configuration |

### 5.2 Modified Endpoints

| Method | Path | Change |
|--------|------|--------|
| `GET` | `/api/catalogue/resources` | Add `is_fixture` exclusion filter (default: exclude fixtures). Add `include_fixtures` query param. Add `duplicate_count` to response items via SQL grouping. |
| `POST` | `/api/auth/register` | Add first-user auto-admin logic: if zero users exist, override role to Administrator |
| `GET` | `/api/admin/crawl/health` | No change to endpoint, but `CrawlDashboard.tsx` will render it differently |
| `GET` | `/api/admin/dashboard` | Add `fixture_count`, `has_real_resources`, and checklist completion fields to the response |

### 5.3 System Status Response Schema

```python
class SystemStatusResponse(BaseModel):
    is_first_run: bool           # True if no admin user exists
    has_admin_user: bool         # True if at least one Administrator exists
    has_real_resources: bool     # True if non-fixture resources exist
    total_users: int
    total_resources: int
    fixture_resource_count: int
    real_resource_count: int
    total_questions: int
    reviewed_question_count: int
    paper_count: int
    distinct_subjects: int
    active_crawl: Optional[dict] # {crawl_id, board, status} or null
```

---

## 6. Database Schema Changes

### 6.1 New Column: `resources.is_fixture`

```sql
ALTER TABLE resources ADD COLUMN is_fixture BOOLEAN NOT NULL DEFAULT FALSE;
```

Migration script must set `is_fixture = TRUE` for existing fixture data based on pattern matching (see Section 4.6.1).

### 6.2 New Table: `system_config`

```sql
CREATE TABLE system_config (
    key VARCHAR(100) PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Initial rows:

| Key | Default Value | Purpose |
|-----|--------------|---------|
| `show_fixtures_in_catalogue` | `"false"` | Controls fixture visibility in public views |
| `crawl_subjects` | `"[]"` (JSON array) | Selected board/subject/level combinations for crawling |
| `onboarding_completed` | `"false"` | Tracks whether the first-run wizard was completed |
| `platform_name` | `"Exam Platform"` | Configurable platform display name |

### 6.3 New Table: `crawl_progress`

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

Phases: `discovery`, `download`, `extraction`, `indexing`
Statuses: `pending`, `running`, `completed`, `failed`

### 6.4 Alembic Migration

Create a new migration file: `alembic/versions/XXXX_phase15_ux_onboarding.py`

The migration must:
1. Add `is_fixture` column to `resources`
2. Create `system_config` table
3. Create `crawl_progress` table
4. Run the fixture tagging logic (identify and tag existing fixture resources)

---

## 7. Frontend Architecture Changes

### 7.1 New Files

| File | Type | Purpose |
|------|------|---------|
| `src/pages/HomePage.tsx` | Page | Landing page replacing catalogue as `/` |
| `src/pages/SetupWizardPage.tsx` | Page | First-run setup wizard |
| `src/components/setup/WizardStep.tsx` | Component | Generic wizard step wrapper |
| `src/components/setup/SubjectSelector.tsx` | Component | Checkbox grid for board/subject/level selection |
| `src/components/setup/CrawlProgress.tsx` | Component | Crawl progress display for wizard context |
| `src/components/admin/CrawlProgressPanel.tsx` | Component | Reusable live crawl progress panel |
| `src/components/admin/CrawlHistoryTable.tsx` | Component | Crawl history with inline progress |
| `src/components/admin/FixtureManager.tsx` | Component | Purge/toggle fixture data in admin |
| `src/components/shared/OnboardingChecklist.tsx` | Component | Floating checklist widget |
| `src/components/paper-builder/BuilderOnboarding.tsx` | Component | Tooltip sequence for builder |
| `src/store/setupStore.ts` | Store | Zustand store for wizard state |
| `src/services/system.ts` | Service | API client for `/api/system/*` endpoints |

### 7.2 Modified Files

| File | Changes |
|------|---------|
| `src/App.tsx` | Add `/` -> `HomePage`, `/catalogue` -> `CataloguePage`, `/setup` -> `SetupWizardPage`. Add first-run redirect logic. Add `OnboardingChecklist` to layout. Restructure `NavBar` for role-based links. |
| `src/pages/CataloguePage.tsx` | Add empty state when zero non-fixture resources. Filter out fixtures from display. |
| `src/pages/QuestionBrowserPage.tsx` | Add empty state when zero questions. |
| `src/pages/BuilderPage.tsx` | Add `BuilderOnboarding` component. Add empty state when question bank is empty. |
| `src/pages/RegisterPage.tsx` | Add auto-admin toast notification. |
| `src/pages/LoginPage.tsx` | Add contextual message when redirected with required role info. |
| `src/pages/AdminPage.tsx` | Add "Data Management" section with fixture purge. Merge crawl health + logs into unified crawl view. Add crawl history table. |
| `src/components/admin/CrawlDashboard.tsx` | Add subject-level selector. Integrate `CrawlProgressPanel` for running crawls. |
| `src/components/catalogue/ResourceCard.tsx` | Add duplicate count badge display. |
| `src/pages/ResourceDetailPage.tsx` | Add "Copies" section for duplicated resources. |
| `src/components/shared/RouteGuard.tsx` | Pass `requiredRoles` in redirect location state. |
| `src/services/auth.ts` | Add `setup()` method for first-run admin creation. |

### 7.3 Route Table (After Changes)

| Path | Component | Auth Required | Roles |
|------|-----------|--------------|-------|
| `/` | `HomePage` | No | All |
| `/setup` | `SetupWizardPage` | No (first-run only) | N/A |
| `/catalogue` | `CataloguePage` | No | All |
| `/catalogue/:id` | `ResourceDetailPage` | No | All |
| `/questions` | `QuestionBrowserPage` | No | All |
| `/login` | `LoginPage` | No | N/A |
| `/register` | `RegisterPage` | No | N/A |
| `/favourites` | `FavouritesPage` | Yes | Any |
| `/collections` | `CollectionsPage` | Yes | Any |
| `/builder` | `BuilderPage` | Yes | Teacher+ |
| `/builder/:paperId` | `BuilderPage` | Yes | Teacher+ |
| `/drafts` | `DraftsPage` | Yes | Teacher+ |
| `/heatmap` | `HeatmapPage` | Yes | Teacher+ |
| `/admin` | `AdminPage` | Yes | Administrator |
| `/admin/*` | `AdminPage` | Yes | Administrator |

---

## 8. Accessibility Requirements

All new components must meet WCAG 2.1 AA, consistent with the existing codebase:

| Requirement | Implementation |
|-------------|---------------|
| Skip navigation | Setup wizard and home page include `<a href="#main-content" className="skip-nav">` |
| Focus management | Wizard step transitions move focus to the new step's heading. Tooltip sequence traps focus within the tooltip. |
| Keyboard navigation | All checkboxes, buttons, and interactive elements are reachable via Tab. Wizard steps navigable with Enter/Space. Tooltip dismissible with Escape. |
| Screen reader | Wizard progress announced via `aria-live="polite"`. Crawl progress updates use `role="status"`. Checklist items use `role="listitem"` with `aria-checked`. Empty states use `role="status"` (already implemented). |
| Colour contrast | All new text meets 4.5:1 contrast ratio. Badge colours tested against backgrounds. |
| Motion preferences | Tooltip transitions and progress animations respect `prefers-reduced-motion`. |
| Form labels | All wizard form fields have associated `<label>` elements with `htmlFor`. |

---

## 9. Testing Strategy

### 9.1 Backend Tests

| Area | Test Type | Coverage |
|------|-----------|----------|
| `GET /api/system/status` | Unit | Returns correct `is_first_run` for zero users, one admin, one non-admin. Correct resource counts. |
| `POST /api/auth/setup` | Unit | Creates admin when no admin exists. Returns 409 when admin exists. Validates input. |
| First-user auto-admin | Unit | Register with zero users produces Administrator. Register with one user produces submitted role. |
| `DELETE /api/admin/fixtures` | Unit | Deletes fixture resources. Does not delete non-fixture resources. Cascades to questions. |
| Catalogue deduplication | Unit | Groups identical resources. Returns correct `duplicate_count`. Respects `is_fixture` filter. |
| `GET /api/admin/crawl/{id}/progress` | Unit | Returns progress data. Returns 404 for invalid crawl_id. |
| Fixture tagging migration | Integration | Migration correctly identifies and tags known fixture patterns. |

### 9.2 Frontend Tests

| Area | Test Type | Coverage |
|------|-----------|----------|
| `SetupWizardPage` | Integration (RTL) | Renders all 4 steps sequentially. Submits admin account. Selects subjects. Triggers crawl. Shows progress. |
| `HomePage` | Integration (RTL) | Shows stats when data exists. Shows getting-started when empty. CTAs navigate correctly. |
| `NavBar` role-based | Unit (RTL) | Renders correct links for unauthenticated, Student, Teacher, Administrator. Admin link hidden for non-admins. |
| `OnboardingChecklist` | Unit (RTL) | Shows 0/4 initially. Updates as items complete. Dismisses permanently. Hidden for non-admins. |
| `CrawlProgressPanel` | Unit (RTL) | Renders progress phases. Updates on poll. Shows completion state. Shows error state. |
| `EmptyState` CTAs | Unit (RTL) | Correct CTA for each page. Role-aware CTA text. |
| `BuilderOnboarding` | Unit (RTL) | Shows 4 tooltips sequentially. Skip dismisses all. Sets localStorage flag. |
| `ResourceCard` duplicate badge | Unit (RTL) | Shows badge when `duplicate_count > 1`. Hidden when count is 1. |
| `RouteGuard` redirect state | Unit (RTL) | Passes `requiredRoles` in location state. |
| `LoginPage` role message | Unit (RTL) | Displays role requirement message when present in location state. |

### 9.3 End-to-End Tests (Playwright)

| Scenario | Steps |
|----------|-------|
| Full first-run flow | Fresh database -> `/` redirects to `/setup` -> complete wizard -> admin created -> crawl triggered -> progress shown -> navigate to admin panel -> all links work |
| Auto-admin registration | Fresh database -> navigate to `/register` -> register as Student -> verify role is Administrator -> admin panel accessible |
| Fixture purge | Database with fixtures -> login as admin -> admin panel -> "Clear Test Data" -> confirm -> catalogue shows no fixture resources |
| Empty state navigation | Empty database (after fixture purge) -> catalogue shows empty state -> click CTA -> navigates to admin crawl |
| Role-based nav | Login as Student -> verify no Admin/Builder links. Login as Teacher -> verify Builder visible, no Admin. Login as Admin -> verify all links visible. |

---

## 10. Assumptions Made

| # | Assumption | Rationale |
|---|-----------|-----------|
| A1 | The platform continues to use SQLite as its primary database | No Redis or PostgreSQL dependency is assumed. Crawl progress uses database-backed polling instead of WebSocket or Redis pub/sub. |
| A2 | Celery with the existing broker handles crawl tasks | The crawl trigger mechanism (`POST /api/admin/crawl/trigger`) already exists and enqueues Celery tasks. This spec extends it with progress tracking but does not change the task queue infrastructure. |
| A3 | Only AQA and OCR crawlers are implemented | The subject selector in the wizard and admin crawl GUI only offers AQA Mathematics and OCR Computer Science / Economics, matching `SUPPORTED_BOARDS = {"aqa", "ocr"}` in `admin.py` and the `seed_data/` specpoint files. |
| A4 | The existing `EmptyState` component API is sufficient | The component already supports icon, title, description, and action button. No API changes to the component are needed, only additional usage across pages. |
| A5 | `localStorage` is acceptable for client-side onboarding state | Tooltip completion and checklist dismissal are per-browser. If the user clears localStorage or switches browsers, they see the onboarding again. This is acceptable for a single-operator deployment. |
| A6 | The catalogue currently returns flat resource lists with no grouping | Deduplication requires modifying the SQL query to use `GROUP BY` with aggregate functions, which is compatible with SQLite. |
| A7 | The `resources.title` field is populated for all fixture resources and can be pattern-matched reliably | Based on the seeded fixture data naming conventions ("Tiered Test Paper 18a7ea", "AccuracyTest Resource"). |

---

## 11. Risks and Mitigations

| # | Risk | Likelihood | Impact | Mitigation |
|---|------|-----------|--------|------------|
| R1 | Fixture pattern matching tags real resources as fixtures | Low | High | Conservative regex patterns. Admin can toggle fixture visibility to verify before purging. The purge requires explicit confirmation dialog. Provide an admin UI to manually un-tag resources. |
| R2 | First-user auto-admin creates security hole if database is wiped | Medium | Medium | `POST /api/auth/setup` only works when zero admins exist. If the database is wiped, a new operator must complete setup again. Document this in deployment guide. |
| R3 | Crawl progress polling overloads SQLite with concurrent reads | Low | Medium | 3-second polling interval limits reads to ~20/minute per client. SQLite WAL mode (already configured) supports concurrent reads. Progress table is small (max ~50 rows per crawl). |
| R4 | Catalogue deduplication `GROUP BY` degrades query performance on large datasets | Low | Medium | Add composite index on `(title, exam_board, subject, year, session, document_type, component)`. Monitor query execution time. Fall back to frontend deduplication if needed. |
| R5 | Route change from `/` to `/catalogue` breaks bookmarks | High | Low | `CataloguePage` is now at `/catalogue`. The old `/` URL now shows `HomePage`. Add a deprecation notice or redirect query parameter `?redirect=catalogue` for one release cycle. |
| R6 | Builder onboarding tooltips misalign on different screen sizes | Medium | Low | Use `getBoundingClientRect()` for dynamic positioning. Test at 1024px, 1280px, and 1440px widths. Add a minimum width check and disable tooltips below 1024px (show a static guide instead). |

---

## 12. Implementation Priority

Features are ordered by dependency and user impact. Features that unblock the core user flow come first.

| Priority | Feature | Depends On | Effort Estimate |
|----------|---------|------------|----------------|
| P0 | 4.2 Auto-Admin First User | None | Small (backend logic + migration) |
| P0 | 4.6 Hide/Purge Test Fixture Data | Database migration | Medium (migration + API + admin UI) |
| P1 | 5.1 System Status Endpoint | 4.2, 4.6 | Small (new endpoint, aggregation queries) |
| P1 | 4.9 Home/Landing Page | System status endpoint | Medium (new page + route change) |
| P1 | 4.10 Role-Based Navigation | None | Small (NavBar refactor) |
| P1 | 4.5 Empty States with CTAs | 4.6 (fixture filtering) | Small (wiring existing component) |
| P2 | 4.1 First-Run Setup Wizard | 4.2, system status endpoint | Large (4-step wizard + new components) |
| P2 | 4.7 Live Crawl Progress Panel | Database migration (crawl_progress table) | Medium (backend progress tracking + frontend component) |
| P2 | 4.4 Admin Crawl GUI | 4.7 (progress panel) | Medium (subject selector + history table) |
| P3 | 4.3 Onboarding Checklist Widget | System status endpoint | Small (floating widget) |
| P3 | 4.8 Catalogue Deduplication Display | None | Medium (SQL grouping + frontend badge) |
| P3 | 4.11 Builder Onboarding Tooltip Sequence | None | Small (tooltip component + localStorage) |

**Estimated total effort**: 3-4 development sprints (assuming 1-week sprints, single developer)

---

## Document History

| Date | Version | Author | Changes |
|------|---------|--------|---------|
| 2026-04-04 | 1.0 | Specification Generator | Initial specification |
