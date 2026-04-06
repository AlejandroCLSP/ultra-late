# Implementation Tasks: Registration, Admin Access Controls, and Role Enforcement

**Project**: UK Exam Paper Platform
**Document**: Implementation Tasks
**Date**: 2026-04-04
**Status**: Completed
**Spec Reference**: `spec/20260404-registration-admin/spec.md`
**Plan Reference**: `spec/20260404-registration-admin/plan.md`

---

## Table of Contents

1. [Overview](#overview)
2. [Phase 1 -- Backend Registration Hardening](#phase-1----backend-registration-hardening)
3. [Phase 2 -- Backend RBAC Guards for Admin Endpoints](#phase-2----backend-rbac-guards-for-admin-endpoints)
4. [Phase 3 -- Backend Self-Modification Guards](#phase-3----backend-self-modification-guards)
5. [Phase 4 -- Frontend Registration Cleanup](#phase-4----frontend-registration-cleanup)
6. [Phase 5 -- Frontend Admin Auth Headers](#phase-5----frontend-admin-auth-headers)
7. [Phase 6 -- Frontend NavBar Drafts Link](#phase-6----frontend-navbar-drafts-link)
8. [Phase 7 -- Frontend Self-Modification Controls](#phase-7----frontend-self-modification-controls)
9. [Dependency Graph](#dependency-graph)
10. [Parallel Execution Guide](#parallel-execution-guide)
11. [Validation Checklist](#validation-checklist)

---

## Overview

**Total tasks**: 37
**Phases**: 7 (sequential phase gates; tasks within a phase may be parallel)
**Developer**: Solo
**Estimated effort**: ~2 hours including testing

### Files Modified (6 total)

| File | Phases |
|------|--------|
| `backend/app/api/auth.py` | 1 |
| `backend/app/api/admin.py` | 2, 3 |
| `frontend/src/pages/RegisterPage.tsx` | 4 |
| `frontend/src/types/user.ts` | 4 |
| `frontend/src/components/admin/UserManager.tsx` | 5, 7 |
| `frontend/src/App.tsx` | 6 |

### Task Legend

- **[P]** -- Parallel-safe: can run concurrently with other [P] tasks in the same phase
- Tasks without [P] are sequential and must complete before the next task starts
- TDD order: test tasks precede implementation tasks within each phase

---

## Phase 1 -- Backend Registration Hardening

**Goal**: Remove `role` from registration request schema; hardcode `UserRole.TEACHER` for all registrations. Preserve first-user auto-promotion.

**File**: `backend/app/api/auth.py`

### T001 [x] -- Write test: registration creates Teacher by default

Write a test that sends `POST /api/auth/register` with `{username, email, password}` (no `role` field) and asserts the created user has role `Teacher`.

- **File**: `backend/tests/test_auth_registration.py`
- **Function**: `test_register_creates_teacher_by_default`
- **Assertion**: Response user role is `Teacher`

### T002 [x][P] -- Write test: registration ignores role field

Write a test that sends `POST /api/auth/register` with `{username, email, password, role: "Administrator"}` and asserts the created user has role `Teacher` (the `role` field is ignored or rejected).

- **File**: `backend/tests/test_auth_registration.py`
- **Function**: `test_register_ignores_role_field`
- **Assertion**: Response user role is `Teacher`, not `Administrator`

### T003 [x][P] -- Write test: first user auto-promotes to Administrator

Write a test that registers the first user on an empty database and asserts the user is promoted to `Administrator`.

- **File**: `backend/tests/test_auth_registration.py`
- **Function**: `test_register_first_user_auto_promotes`
- **Assertion**: First user role is `Administrator`

### T004 [x] -- Remove `role` field from `RegisterRequest` schema

Remove the `role: UserRole = UserRole.STUDENT` line from the `RegisterRequest` Pydantic model (lines 41-45).

- **File**: `backend/app/api/auth.py`
- **Before**: `RegisterRequest` has 4 fields (username, email, password, role)
- **After**: `RegisterRequest` has 3 fields (username, email, password)

### T005 [x] -- Hardcode `UserRole.TEACHER` in the register handler

Rewrite the `register` handler (lines 93-141) to: (a) remove the Administrator self-registration check block (lines 109-117), (b) hardcode `role=UserRole.TEACHER` in the `register_user()` call, (c) update the docstring to state all registrations create Teacher accounts.

- **File**: `backend/app/api/auth.py`
- **Key change**: `register_user(..., role=UserRole.TEACHER, ...)`
- **Preserve**: `was_auto_promoted` attribute handling, auto-login flow, `AuthTokenResponse` return

### T006 [x] -- Run Phase 1 tests and verify gate criteria

Run the three registration tests from T001-T003. Manually verify:

1. `POST /api/auth/register` with `role=Administrator` creates a Teacher
2. `POST /api/auth/register` without `role` creates a Teacher
3. First user on empty platform still promotes to Administrator
4. `POST /api/auth/setup` still works unchanged

- **Command**: `pytest backend/tests/test_auth_registration.py -v`

---

## Phase 2 -- Backend RBAC Guards for Admin Endpoints

**Goal**: Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` to all seven user management endpoints so only Administrators can access them.

**File**: `backend/app/api/admin.py`

### T007 [x] -- Write test: list_users requires authentication

Send `GET /api/admin/users` without a Bearer token and assert 401.

- **File**: `backend/tests/test_admin_rbac.py`
- **Function**: `test_admin_users_requires_auth`
- **Assertion**: Status code 401

### T008 [x][P] -- Write test: list_users requires Administrator role

Send `GET /api/admin/users` with a Teacher-role token and assert 403.

- **File**: `backend/tests/test_admin_rbac.py`
- **Function**: `test_admin_users_requires_admin_role`
- **Assertion**: Status code 403

### T009 [x][P] -- Write test: list_users accessible by Administrator

Send `GET /api/admin/users` with an Administrator-role token and assert 200.

- **File**: `backend/tests/test_admin_rbac.py`
- **Function**: `test_admin_users_accessible_by_admin`
- **Assertion**: Status code 200

### T010 [x][P] -- Write test: assign_role requires Administrator role

Send `PUT /api/admin/users/{id}/role` with a Teacher-role token and assert 403.

- **File**: `backend/tests/test_admin_rbac.py`
- **Function**: `test_assign_role_requires_admin`
- **Assertion**: Status code 403

### T011 [x][P] -- Write test: create_user requires Administrator role

Send `POST /api/admin/users` with a Teacher-role token and assert 403.

- **File**: `backend/tests/test_admin_rbac.py`
- **Function**: `test_admin_create_user_requires_admin`
- **Assertion**: Status code 403

### T012 [x][P] -- Write test: disable_user requires Administrator role

Send `PUT /api/admin/users/{id}/disable` with a Teacher-role token and assert 403.

- **File**: `backend/tests/test_admin_rbac.py`
- **Function**: `test_admin_disable_requires_admin`
- **Assertion**: Status code 403

### T013 [x][P] -- Write test: enable_user requires Administrator role

Send `PUT /api/admin/users/{id}/enable` with a Teacher-role token and assert 403.

- **File**: `backend/tests/test_admin_rbac.py`
- **Function**: `test_admin_enable_requires_admin`
- **Assertion**: Status code 403

### T014 [x] -- Verify required imports exist in admin.py

Check that the following imports are present at the top of `admin.py`. Add any that are missing:

```python
from app.services.auth.rbac import require_role
from app.models.user import User
from app.models import UserRole
```

- **File**: `backend/app/api/admin.py`

### T015 [x] -- Add RBAC guard to `list_users` endpoint

Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` parameter to the `list_users` handler (line 1227).

- **File**: `backend/app/api/admin.py`

### T016 [x][P] -- Add RBAC guard to `get_user` endpoint

Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` parameter to the `get_user` handler (line 1254).

- **File**: `backend/app/api/admin.py`

### T017 [x][P] -- Add RBAC guard to `create_user` endpoint

Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` parameter to the `create_user` handler (line 1272).

- **File**: `backend/app/api/admin.py`

### T018 [x][P] -- Add RBAC guard to `edit_user` endpoint

Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` parameter to the `edit_user` handler (line 1308).

- **File**: `backend/app/api/admin.py`

### T019 [x][P] -- Add RBAC guard to `disable_user` endpoint

Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` parameter to the `disable_user` handler (line 1333).

- **File**: `backend/app/api/admin.py`

### T020 [x][P] -- Add RBAC guard to `enable_user` endpoint

Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` parameter to the `enable_user` handler (line 1355).

- **File**: `backend/app/api/admin.py`

### T021 [x][P] -- Add RBAC guard to `assign_role` endpoint

Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` parameter to the `assign_role` handler (line 1377).

- **File**: `backend/app/api/admin.py`

### T022 [x] -- Run Phase 2 tests and verify gate criteria

Run the seven RBAC tests from T007-T013. Verify:

1. All seven user management endpoints reject unauthenticated requests (401)
2. All seven endpoints reject non-admin tokens (403)
3. All seven endpoints accept admin tokens (200)
4. Existing admin endpoints with RBAC guards still work

- **Command**: `pytest backend/tests/test_admin_rbac.py -v`

---

## Phase 3 -- Backend Self-Modification Guards

**Goal**: Prevent administrators from changing their own role or disabling their own account.

**File**: `backend/app/api/admin.py`

### T023 [x] -- Write test: assign_role blocks self-change

Send `PUT /api/admin/users/{own_id}/role` with an Administrator token targeting the admin's own user ID. Assert 400 with message containing "cannot change your own role".

- **File**: `backend/tests/test_admin_self_modification.py`
- **Function**: `test_assign_role_blocks_self_change`
- **Assertion**: Status code 400, detail contains "cannot change your own role"

### T024 [x][P] -- Write test: disable_user blocks self-disable

Send `PUT /api/admin/users/{own_id}/disable` with an Administrator token targeting the admin's own user ID. Assert 400 with message containing "cannot disable your own account".

- **File**: `backend/tests/test_admin_self_modification.py`
- **Function**: `test_disable_user_blocks_self`
- **Assertion**: Status code 400, detail contains "cannot disable your own account"

### T025 [x] -- Add self-role-change guard to `assign_role`

Add an early check in `assign_role` (line 1377): if `user_id == current_user.id`, raise `HTTPException(status_code=400, detail="You cannot change your own role. Ask another administrator to make this change.")`. Place the check before any database operations.

- **File**: `backend/app/api/admin.py`
- **Note**: `current_user` parameter was added in Phase 2 (T021)

### T026 [x][P] -- Add self-disable guard to `disable_user`

Add an early check in `disable_user` (line 1333): if `user_id == current_user.id`, raise `HTTPException(status_code=400, detail="You cannot disable your own account.")`. Place the check before any database operations.

- **File**: `backend/app/api/admin.py`
- **Note**: `current_user` parameter was added in Phase 2 (T019)

### T027 [x] -- Run Phase 3 tests and verify gate criteria

Run the two self-modification tests from T023-T024. Verify:

1. Admin changing own role receives 400
2. Admin disabling own account receives 400
3. Admin can still change other users' roles (200)
4. Admin can still disable other users (200)

- **Command**: `pytest backend/tests/test_admin_self_modification.py -v`

---

## Phase 4 -- Frontend Registration Cleanup

**Goal**: Remove role picker from registration form; remove `role` from `RegisterRequest` TypeScript interface.

### T028 [x] -- Remove `role?` field from `RegisterRequest` interface

Remove the `role?: UserRole` field from the `RegisterRequest` interface.

- **File**: `frontend/src/types/user.ts`
- **Before**: Interface has 4 fields (username, email, password, role?)
- **After**: Interface has 3 fields (username, email, password)

### T029 [x] -- Remove role picker from RegisterPage

Apply four changes to `RegisterPage.tsx`:

1. Remove `import { UserRole } from "../types/enums"` (if it becomes unused)
2. Remove `const [role, setRole] = useState<UserRole>(UserRole.STUDENT)` state variable
3. Remove the entire role picker `<div>` block containing the "I am a..." label and `<select>` element (approximately lines 106-119)
4. In `handleSubmit`, change the payload from `{ username, email, password, role }` to `{ username, email, password }`

- **File**: `frontend/src/pages/RegisterPage.tsx`

### T030 [x] -- Verify Phase 4 gate criteria

Verify:

1. Registration page renders with exactly three input fields: username, email, password
2. No `<select>` element for role is present in the rendered form
3. Form submission sends `{ username, email, password }` only (verify via network tab)
4. Registration still works end-to-end: user registers, receives Teacher role, is logged in

---

## Phase 5 -- Frontend Admin Auth Headers

**Goal**: Add Bearer token authentication headers to all `fetch()` calls in `UserManager.tsx`.

**File**: `frontend/src/components/admin/UserManager.tsx`

### T031 [x] -- Add `getAuthHeaders()` utility function

Add the auth header utility at the top of the file (or inside the component):

```typescript
function getAuthHeaders(): HeadersInit {
  const token = localStorage.getItem("exam_platform_token");
  const headers: HeadersInit = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}
```

- **File**: `frontend/src/components/admin/UserManager.tsx`

### T032 [x] -- Update all five fetch calls to use `getAuthHeaders()`

Apply `headers: getAuthHeaders()` to each fetch call:

1. `fetchUsers` -- add `{ headers: getAuthHeaders() }`
2. `createUser` -- replace inline `Content-Type` header with `getAuthHeaders()`
3. `disableUser` -- add `{ headers: getAuthHeaders(), method: "PUT" }`
4. `enableUser` -- add `{ headers: getAuthHeaders(), method: "PUT" }`
5. `assignRole` -- replace inline `Content-Type` header with `getAuthHeaders()`

- **File**: `frontend/src/components/admin/UserManager.tsx`

### T033 [x] -- Verify Phase 5 gate criteria

Verify:

1. Admin navigates to UserManager; user list loads (200, not 401)
2. Non-admin user (if they bypass RouteGuard) sees 403 errors in network tab
3. All CRUD operations (create user, change role, disable/enable) work for admin users

---

## Phase 6 -- Frontend NavBar Drafts Link

**Goal**: Add "Drafts" entry to `NAV_ITEMS` so Teacher+ roles can access drafts from the navigation bar.

**File**: `frontend/src/App.tsx`

### T034 [x] -- Add Drafts entry to `NAV_ITEMS` array

Add the following entry after "Builder" and before "Coverage" in the `NAV_ITEMS` array:

```typescript
{
  label: "Drafts",
  to: "/drafts",
  roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR],
},
```

- **File**: `frontend/src/App.tsx`
- **Position**: After Builder (index 6), before Coverage (index 7 after insertion)

### T035 [x] -- Verify Phase 6 gate criteria

Verify:

1. Teacher user sees "Drafts" link in the NavBar
2. ElevatedTeacher user sees "Drafts" link in the NavBar
3. Administrator user sees "Drafts" link in the NavBar
4. Student user does NOT see "Drafts" link
5. Clicking "Drafts" navigates to `/drafts`
6. NavBar does not overflow at narrow viewports (visual check)

---

## Phase 7 -- Frontend Self-Modification Controls

**Goal**: Disable role dropdown and Disable button on the current admin's own row in `UserManager`.

**File**: `frontend/src/components/admin/UserManager.tsx`

### T036 [x] -- Implement self-modification UI guard in UserManager

Apply four changes:

1. **Import auth store**: Add `import { useAuthStore } from "../../store/authStore"`
2. **Get current user**: Add `const { user: currentUser } = useAuthStore()` in the `UserManager` component
3. **Pass current user ID to UserRow**: Add `currentUserId={currentUser?.id}` prop when rendering each `UserRow`
4. **Disable controls for self in UserRow**: When `user.id === currentUserId`:
   - Set `disabled` on the role `<select>` dropdown
   - Set `disabled` on the "Disable" button
   - Add `aria-disabled="true"` for accessibility
   - Apply Tailwind `opacity-50 cursor-not-allowed` class to disabled controls
   - Show text: "Cannot modify your own account" (muted, `text-xs text-gray-500`)

- **File**: `frontend/src/components/admin/UserManager.tsx`

### T037 [x] -- Verify Phase 7 gate criteria

Verify:

1. Admin's own row shows disabled role dropdown
2. Admin's own row shows disabled Disable button
3. "Cannot modify your own account" text is visible on the admin's own row
4. Other users' rows have fully functional controls
5. Disabled controls have `aria-disabled="true"` attributes

---

## Dependency Graph

```
Phase 1 (Backend Registration)
  T001, T002[P], T003[P]  -->  T004  -->  T005  -->  T006
                                 |
Phase 2 (Backend RBAC)           |
  T007, T008-T013[P]  -->  T014  -->  T015, T016-T021[P]  -->  T022
                                                                  |
Phase 3 (Backend Self-Mod)                                        |
  T023, T024[P]  -->  T025, T026[P]  -->  T027
                                            |
Phase 4 (Frontend Registration)             |  (depends on Phase 1)
  T028  -->  T029  -->  T030
                          |
Phase 5 (Frontend Auth Headers)             |  (depends on Phase 2)
  T031  -->  T032  -->  T033
                          |
Phase 6 (Frontend NavBar)                   |  (independent)
  T034  -->  T035
               |
Phase 7 (Frontend Self-Mod)                 |  (depends on Phases 3, 5)
  T036  -->  T037
```

### Cross-Phase Dependencies

| Task | Depends On | Reason |
|------|------------|--------|
| T028 (frontend RegisterRequest) | T004 (backend RegisterRequest) | Backend must stop accepting `role` before frontend stops sending it |
| T031 (getAuthHeaders) | T022 (Phase 2 gate) | Auth headers needed because backend now requires them |
| T036 (frontend self-mod) | T027 (Phase 3 gate) | Backend guard is authoritative; frontend is defense-in-depth |

---

## Parallel Execution Guide

Within each phase, tasks marked [P] can be executed concurrently. Here are the parallel batches:

### Phase 1

- **Batch A (parallel)**: T001, T002, T003 -- all three registration tests can be written simultaneously
- **Sequential**: T004 then T005 then T006

### Phase 2

- **Batch A (parallel)**: T007, T008, T009, T010, T011, T012, T013 -- all seven RBAC tests
- **Sequential**: T014
- **Batch B (parallel)**: T015, T016, T017, T018, T019, T020, T021 -- all seven RBAC guard additions
- **Sequential**: T022

### Phase 3

- **Batch A (parallel)**: T023, T024 -- both self-modification tests
- **Batch B (parallel)**: T025, T026 -- both self-modification guards
- **Sequential**: T027

### Phase 4

- **Sequential**: T028, T029, T030 (same-file dependencies)

### Phase 5

- **Sequential**: T031, T032, T033 (same-file dependencies)

### Phase 6

- **Sequential**: T034, T035

### Phase 7

- **Sequential**: T036, T037

---

## Validation Checklist

### Completeness

- [x] All 7 admin user management endpoints have RBAC guard tasks (T015-T021)
- [x] All 5 fetch calls in UserManager have auth header update tasks (T032)
- [x] Both self-modification guards have tasks (T025 self-role, T026 self-disable)
- [x] Registration schema change covers both backend (T004) and frontend (T028)
- [x] Registration handler change covers both backend (T005) and frontend (T029)
- [x] NavBar Drafts link has a dedicated task (T034)
- [x] Frontend self-modification UI guard has a dedicated task (T036)

### TDD Compliance

- [x] Phase 1: Tests T001-T003 precede implementation T004-T005
- [x] Phase 2: Tests T007-T013 precede implementation T014-T021
- [x] Phase 3: Tests T023-T024 precede implementation T025-T026
- [x] Phases 4-7: Frontend phases use gate verification tasks in lieu of formal unit tests

### Gate Verification

- [x] Phase 1 gate: T006
- [x] Phase 2 gate: T022
- [x] Phase 3 gate: T027
- [x] Phase 4 gate: T030
- [x] Phase 5 gate: T033
- [x] Phase 6 gate: T035
- [x] Phase 7 gate: T037

### Security Coverage

- [x] Privilege escalation via registration blocked (Phase 1)
- [x] Unauthenticated admin API access blocked (Phase 2)
- [x] Non-admin admin API access blocked (Phase 2)
- [x] Self-demotion blocked at backend (Phase 3)
- [x] Self-disable blocked at backend (Phase 3)
- [x] Self-modification disabled at frontend (Phase 7, defense-in-depth)

---

*Tasks generated 2026-04-04. Status: Completed 2026-04-04. All 37 tasks complete.*
