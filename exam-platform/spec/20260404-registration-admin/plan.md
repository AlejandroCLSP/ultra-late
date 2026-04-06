# Implementation Plan: Registration, Admin Access Controls, and Role Enforcement

**Project**: UK Exam Paper Platform
**Document**: Implementation Plan
**Date**: 2026-04-04
**Status**: Ready for Review
**Spec Reference**: `spec/20260404-registration-admin/spec.md`
**Phase**: 16 (Post-launch security and access control hardening)

---

## Table of Contents

1. [Overview](#1-overview)
2. [Technical Context](#2-technical-context)
3. [Implementation Phases](#3-implementation-phases)
4. [Phase 1 -- Backend Registration Hardening](#4-phase-1----backend-registration-hardening)
5. [Phase 2 -- Backend RBAC Guards for Admin Endpoints](#5-phase-2----backend-rbac-guards-for-admin-endpoints)
6. [Phase 3 -- Backend Self-Modification Guards](#6-phase-3----backend-self-modification-guards)
7. [Phase 4 -- Frontend Registration Cleanup](#7-phase-4----frontend-registration-cleanup)
8. [Phase 5 -- Frontend Admin Auth Headers](#8-phase-5----frontend-admin-auth-headers)
9. [Phase 6 -- Frontend NavBar Drafts Link](#9-phase-6----frontend-navbar-drafts-link)
10. [Phase 7 -- Frontend Self-Modification Controls](#10-phase-7----frontend-self-modification-controls)
11. [Testing Strategy](#11-testing-strategy)
12. [Rollback Plan](#12-rollback-plan)
13. [Assumptions and Decisions](#13-assumptions-and-decisions)
14. [Complexity Tracking](#14-complexity-tracking)

---

## 1. Overview

This plan transforms the specification into seven sequential implementation phases that harden registration security, enforce RBAC on admin endpoints, prevent self-modification footguns, and clean up the frontend. Each phase is self-contained with its own gate criteria. The ordering ensures backend security is locked down before frontend changes depend on it.

**Developer context**: Solo developer, quality-first approach. All phases are sequential; each phase must pass its gate before proceeding.

**Files modified (6 total)**:

| File | Phases |
|------|--------|
| `backend/app/api/auth.py` | Phase 1 |
| `backend/app/api/admin.py` | Phases 2, 3 |
| `frontend/src/pages/RegisterPage.tsx` | Phase 4 |
| `frontend/src/types/user.ts` | Phase 4 |
| `frontend/src/components/admin/UserManager.tsx` | Phases 5, 7 |
| `frontend/src/App.tsx` | Phase 6 |

---

## 2. Technical Context

| Aspect | Detail |
|--------|--------|
| Backend framework | FastAPI (Python) |
| Frontend framework | React + TypeScript + Tailwind CSS |
| Auth mechanism | Bearer token in `localStorage` key `exam_platform_token` |
| RBAC system | `require_role()` dependency in `backend/app/services/auth/rbac.py` |
| User model | `backend/app/models/user.py` |
| UserRole enum (backend) | `backend/app/models/__init__.py` line 254 |
| UserRole enum (frontend) | `frontend/src/types/enums.ts` line 70 |
| Auth service | `backend/app/services/auth/auth_service.py` -- `register_user()` at line 40 |
| Auth store (frontend) | `frontend/src/store/authStore.ts` |
| Database changes | None required |

---

## 3. Implementation Phases

| # | Phase | Layer | Priority | Est. Time |
|---|-------|-------|----------|-----------|
| 1 | Backend: Harden registration (force Teacher, remove role from request body) | Backend | P1 | 20 min |
| 2 | Backend: Add RBAC guards to all admin user management endpoints | Backend | P0 | 25 min |
| 3 | Backend: Self-modification guards (can't change own role/status) | Backend | P0 | 15 min |
| 4 | Frontend: Remove role picker from RegisterPage | Frontend | P1 | 15 min |
| 5 | Frontend: Add auth headers to UserManager fetch calls | Frontend | P1 | 15 min |
| 6 | Frontend: Add missing Drafts link to NavBar | Frontend | P2 | 5 min |
| 7 | Frontend: Disable self-modification controls in UserManager | Frontend | P1 | 20 min |

**Total estimated effort**: ~2 hours (including testing between phases).

---

## 4. Phase 1 -- Backend Registration Hardening

### Goal

Remove the `role` field from the registration request schema and hardcode `UserRole.TEACHER` as the assigned role for all registrations. Preserve first-user auto-promotion to Administrator.

### File: `backend/app/api/auth.py`

#### Change 1: Remove `role` from `RegisterRequest` (lines 41-45)

**Before**:
```python
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=200)
    role: UserRole = UserRole.STUDENT
```

**After**:
```python
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=200)
```

#### Change 2: Simplify the `register` handler (lines 93-141)

Remove the Administrator self-registration check block (lines 109-117). Hardcode `role=UserRole.TEACHER` in the `register_user()` call:

```python
@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register(
    body: RegisterRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Create a new user account and return a session token.

    All registrations create Teacher accounts. The first user on the
    platform is auto-promoted to Administrator in the service layer.
    Administrator and ElevatedTeacher accounts can only be created
    by an existing admin via the admin panel.
    """
    try:
        user = register_user(
            username=body.username,
            email=body.email,
            password=body.password,
            role=UserRole.TEACHER,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    was_auto_promoted = getattr(user, 'was_auto_promoted', False)

    # Auto-login after registration
    token = login(body.username, body.password, db)

    return AuthTokenResponse(
        token=token,
        user_id=user.id,
        username=user.username,
        role=user.role,
        was_auto_promoted=was_auto_promoted,
    )
```

Key points:
- `role` parameter to `register_user` is hardcoded to `UserRole.TEACHER`.
- The service layer auto-promotion logic in `auth_service.py` (line 78) overrides to `UserRole.ADMINISTRATOR` when `user_count == 0`. No changes needed there.
- No request body field can influence the assigned role.
- The `POST /api/auth/setup` endpoint is unaffected (uses its own `SetupRequest` schema).

### Gate Criteria

- `POST /api/auth/register` with `{"username": "x", "email": "x@y.com", "password": "12345678", "role": "Administrator"}` creates a Teacher account.
- `POST /api/auth/register` with no `role` field creates a Teacher account.
- First user on empty platform is still promoted to Administrator.
- Setup wizard endpoint (`POST /api/auth/setup`) continues to work unchanged.

---

## 5. Phase 2 -- Backend RBAC Guards for Admin Endpoints

### Goal

Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` to all seven user management endpoints in `admin.py` so that only authenticated Administrators can access them.

### File: `backend/app/api/admin.py`

Add the `current_user` parameter with `require_role` dependency to each of the following seven handlers:

| # | Function | Approx. Line | Signature Addition |
|---|----------|--------------|-------------------|
| 1 | `list_users` | 1227 | `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` |
| 2 | `get_user` | 1254 | Same |
| 3 | `create_user` | 1272 | Same |
| 4 | `edit_user` | 1308 | Same |
| 5 | `disable_user` | 1333 | Same |
| 6 | `enable_user` | 1355 | Same |
| 7 | `assign_role` | 1377 | Same |

**Pattern** (applied to each endpoint):

```python
# Before
def list_users(
    role: str | None = Query(default=None, description="Filter by role"),
    search: str | None = Query(default=None, description="Search username or email"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:

# After
def list_users(
    role: str | None = Query(default=None, description="Filter by role"),
    search: str | None = Query(default=None, description="Search username or email"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[dict[str, Any]]:
```

#### Import Verification

Before making changes, verify that the following imports are present at the top of `admin.py`. If any are missing, add them:

```python
from app.services.auth.rbac import require_role
from app.models.user import User
from app.models import UserRole
```

#### Alternative: Router-Level Dependency

The spec recommends considering a router-level dependency as a broader improvement:

```python
router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_role([UserRole.ADMINISTRATOR]))],
)
```

**Decision for this plan**: Apply per-handler guards to the seven user management endpoints only. Router-level dependency is a broader architectural change that requires a full audit of all admin endpoints to confirm none are intentionally public. This can be a follow-up task (P3 from the spec). The per-handler approach is safer and more targeted.

### Gate Criteria

- `GET /api/admin/users` without token returns 401.
- `GET /api/admin/users` with a Teacher-role token returns 403.
- `GET /api/admin/users` with an Administrator-role token returns 200.
- All seven endpoints reject non-admin tokens with 403.
- Existing admin endpoints that already have RBAC guards continue to work.

---

## 6. Phase 3 -- Backend Self-Modification Guards

### Goal

Prevent administrators from changing their own role or disabling their own account, avoiding accidental lockout with no recovery path.

### File: `backend/app/api/admin.py`

#### Change 1: Self-role-change guard in `assign_role` (line 1377)

Add early return check before any database operations:

```python
def assign_role(
    user_id: int,
    payload: UserRoleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Change the role of a user. Cannot change own role."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="You cannot change your own role. Ask another administrator to make this change.",
        )

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    user.role = payload.role
    db.commit()
    db.refresh(user)
    logger.info(
        "Role changed: user id=%d new_role=%s by admin id=%d",
        user_id, payload.role, current_user.id
    )
    return _user_to_dict(user)
```

#### Change 2: Self-disable guard in `disable_user` (line 1333)

Add early return check:

```python
def disable_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Set is_active=False for a user. Cannot disable own account."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="You cannot disable your own account.",
        )
    # ... rest of existing handler unchanged
```

Note: The `current_user` parameter was already added in Phase 2. Phase 3 only adds the `if user_id == current_user.id` check to these two endpoints.

### Gate Criteria

- Admin calls `PUT /api/admin/users/{own_id}/role` with valid payload and receives 400 with message "You cannot change your own role..."
- Admin calls `PUT /api/admin/users/{own_id}/disable` and receives 400 with message "You cannot disable your own account."
- Admin can still change other users' roles successfully (200).
- Admin can still disable other users successfully (200).

---

## 7. Phase 4 -- Frontend Registration Cleanup

### Goal

Remove the role picker from the registration form and remove `role` from the `RegisterRequest` TypeScript interface, so the frontend sends only `{username, email, password}`.

### File 1: `frontend/src/types/user.ts`

Remove the `role?` field from `RegisterRequest`:

**Before**:
```typescript
export interface RegisterRequest {
  username: string;
  email: string;
  password: string;
  role?: UserRole;
}
```

**After**:
```typescript
export interface RegisterRequest {
  username: string;
  email: string;
  password: string;
}
```

### File 2: `frontend/src/pages/RegisterPage.tsx`

Four changes:

1. **Remove UserRole import**: Remove `import { UserRole } from "../types/enums"` (if it becomes unused after removing the role state).

2. **Remove role state variable**: Remove the line `const [role, setRole] = useState<UserRole>(UserRole.STUDENT)` or equivalent.

3. **Remove role picker JSX**: Remove the entire `<div>` block containing the "I am a..." label and `<select>` element (approximately lines 106-119).

4. **Remove role from submission payload**: In `handleSubmit`, change the payload from `{ username, email, password, role }` to `{ username, email, password }`. If the component calls `register()` from the auth store, ensure `role` is not passed.

### Files NOT modified

- `frontend/src/store/authStore.ts` -- the `register()` action accepts `RegisterRequest`, which will automatically lose the `role` field when the interface is updated. No code changes needed.
- `frontend/src/types/enums.ts` -- `UserRole` enum values are unchanged.

### Gate Criteria

- Registration page renders with exactly three input fields: username, email, password.
- No `<select>` element for role is present in the rendered form.
- Form submission sends `{ username, email, password }` only (verify in network tab or test).
- Registration still works end-to-end: user registers, receives Teacher role, is logged in.

---

## 8. Phase 5 -- Frontend Admin Auth Headers

### Goal

Add Bearer token authentication headers to all `fetch()` calls in `UserManager.tsx` so they pass the RBAC guards added in Phase 2.

### File: `frontend/src/components/admin/UserManager.tsx`

#### Step 1: Add auth header utility function

Add at the top of the file (or inside the component, before fetch calls):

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

#### Step 2: Update all fetch calls

Apply `headers: getAuthHeaders()` to each fetch call:

| Function | Current Headers | Updated Headers |
|----------|----------------|-----------------|
| `fetchUsers` | None (bare `fetch()`) | `{ headers: getAuthHeaders() }` |
| `createUser` | Inline `Content-Type` only | `{ headers: getAuthHeaders(), ... }` |
| `disableUser` | None or `Content-Type` only | `{ headers: getAuthHeaders(), method: "PUT" }` |
| `enableUser` | None or `Content-Type` only | `{ headers: getAuthHeaders(), method: "PUT" }` |
| `assignRole` | Inline `Content-Type` only | `{ headers: getAuthHeaders(), ... }` |

For GET requests (like `fetchUsers`), the `Content-Type` header is technically unnecessary but harmless. Using the shared utility keeps the pattern consistent.

### Gate Criteria

- Admin navigates to UserManager; user list loads successfully (200, not 401).
- Non-admin user navigating to admin page (if they bypass RouteGuard) sees 403 errors in network tab.
- All CRUD operations (create user, change role, disable/enable) work for admin users.

---

## 9. Phase 6 -- Frontend NavBar Drafts Link

### Goal

Add a "Drafts" entry to the `NAV_ITEMS` array so Teachers, ElevatedTeachers, and Administrators can access drafts from the navigation bar.

### File: `frontend/src/App.tsx`

Add the Drafts entry after "Builder" and before "Coverage" in the `NAV_ITEMS` array:

```typescript
{
  label: "Drafts",
  to: "/drafts",
  roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR],
},
```

The complete ordering should be:
1. Home (all)
2. Browse Papers (all)
3. Questions (all)
4. Favourites (authenticated)
5. Collections (authenticated)
6. Builder (Teacher+)
7. **Drafts (Teacher+)** -- new
8. Coverage (Teacher+)
9. Admin Panel (Administrator)

### Gate Criteria

- Teacher user sees "Drafts" link in the NavBar.
- ElevatedTeacher user sees "Drafts" link in the NavBar.
- Administrator user sees "Drafts" link in the NavBar.
- Student user does NOT see "Drafts" link in the NavBar.
- Clicking "Drafts" navigates to `/drafts` route.
- NavBar does not overflow or break layout at narrow viewports (visual check).

---

## 10. Phase 7 -- Frontend Self-Modification Controls

### Goal

Disable the role dropdown and Disable button on the current admin's own row in `UserManager`, providing a visual cue that self-modification is not allowed. This is a defense-in-depth measure; the backend guard from Phase 3 is the authoritative enforcement.

### File: `frontend/src/components/admin/UserManager.tsx`

#### Step 1: Import auth store

```typescript
import { useAuthStore } from "../../store/authStore";
```

#### Step 2: Get current user in UserManager component

```typescript
const { user: currentUser } = useAuthStore();
```

#### Step 3: Pass current user ID to UserRow

When rendering each user row, pass the current user's ID:

```typescript
<UserRow
  key={user.id}
  user={user}
  currentUserId={currentUser?.id}
  // ... other props
/>
```

#### Step 4: In UserRow, disable controls for self

When `user.id === currentUserId`:

- Set `disabled` on the role `<select>` dropdown.
- Set `disabled` on the "Disable" button.
- Add visual indicator: a muted tooltip or label such as "Cannot modify your own account".
- Add `aria-disabled="true"` for accessibility.
- Apply a Tailwind `opacity-50 cursor-not-allowed` class to the disabled controls.

Example:

```typescript
const isSelf = user.id === currentUserId;

// In JSX:
<select
  value={user.role}
  onChange={handleRoleChange}
  disabled={isSelf}
  aria-label={`Change role for ${user.username}`}
  aria-disabled={isSelf}
  className={isSelf ? "opacity-50 cursor-not-allowed" : ""}
>
  {/* options */}
</select>

{isSelf && (
  <span className="text-xs text-gray-500 ml-2">Cannot modify your own account</span>
)}

<button
  onClick={handleDisable}
  disabled={isSelf}
  aria-disabled={isSelf}
  className={isSelf ? "opacity-50 cursor-not-allowed" : ""}
>
  Disable
</button>
```

### Gate Criteria

- Admin's own row in UserManager shows disabled role dropdown.
- Admin's own row shows disabled Disable button.
- "Cannot modify your own account" text is visible on the admin's own row.
- Other users' rows have fully functional controls.
- Disabled controls have appropriate `aria-disabled` attributes.

---

## 11. Testing Strategy

### 11.1 Backend Tests (write alongside each phase)

| Phase | Test | Assertion |
|-------|------|-----------|
| 1 | `test_register_creates_teacher_by_default` | `POST /register` without role field creates Teacher |
| 1 | `test_register_ignores_role_field` | `POST /register` with `role=Administrator` still creates Teacher |
| 1 | `test_register_first_user_auto_promotes` | First user promoted to Administrator regardless |
| 2 | `test_admin_users_requires_auth` | `GET /admin/users` without token returns 401 |
| 2 | `test_admin_users_requires_admin_role` | `GET /admin/users` with Teacher token returns 403 |
| 2 | `test_admin_users_accessible_by_admin` | `GET /admin/users` with Admin token returns 200 |
| 2 | `test_assign_role_requires_admin` | `PUT /admin/users/{id}/role` with Teacher token returns 403 |
| 2 | `test_admin_create_user_requires_admin` | `POST /admin/users` with Teacher token returns 403 |
| 2 | `test_admin_disable_requires_admin` | `PUT /admin/users/{id}/disable` with Teacher token returns 403 |
| 2 | `test_admin_enable_requires_admin` | `PUT /admin/users/{id}/enable` with Teacher token returns 403 |
| 3 | `test_assign_role_blocks_self_change` | Admin changing own role returns 400 |
| 3 | `test_disable_user_blocks_self` | Admin disabling own account returns 400 |

### 11.2 Frontend Tests (write alongside each phase)

| Phase | Test | Assertion |
|-------|------|-----------|
| 4 | `test_register_page_no_role_picker` | No `<select>` element for role in rendered form |
| 4 | `test_register_submits_without_role` | Form submission payload has no `role` field |
| 6 | `test_navbar_shows_drafts_for_teacher` | "Drafts" link rendered for Teacher role |
| 6 | `test_navbar_hides_drafts_for_student` | "Drafts" link not rendered for Student role |
| 7 | `test_user_manager_disables_self_row` | Own row has disabled controls |

### 11.3 Integration / Manual Verification

| Scenario | Steps |
|----------|-------|
| Full registration flow | Register new user, verify Teacher role assigned, verify can access Teacher pages |
| First-user flow | Empty database, register first user, verify Administrator role |
| Privilege escalation blocked | Register as Teacher, call `PUT /api/admin/users/{self}/role` directly, verify 403 |
| Admin user management | Admin logs in, opens Users section, changes another user's role, verifies success |
| Self-modification blocked | Admin tries to change own role in UI, verifies controls are disabled |

---

## 12. Rollback Plan

Each phase is an independent, self-contained change. If issues arise:

| Situation | Action |
|-----------|--------|
| Phase 2 RBAC breaks legitimate admin access | Verify admin user's role in database; check token validity; revert RBAC addition if needed |
| Phase 5 auth headers cause CORS issues | Check backend CORS configuration allows `Authorization` header; this should already be configured |
| Registration breaks for first user | Verify `auth_service.py` auto-promotion logic is intact; the `register_user` function handles `user_count == 0` |
| General rollback | Each phase touches isolated code; `git revert` on a per-commit basis is safe |

---

## 13. Assumptions and Decisions

| # | Assumption/Decision | Rationale |
|---|---------------------|-----------|
| 1 | Per-handler RBAC over router-level dependency | Safer, more targeted; router-level requires full endpoint audit (deferred to P3) |
| 2 | `localStorage` key is `exam_platform_token` | Confirmed in spec Section 4.2.2 and Assumption 5 |
| 3 | `require_role` and `User` imports already exist in `admin.py` | Other admin endpoints already use them; verify during implementation |
| 4 | No database schema changes needed | Confirmed in spec Section 6 |
| 5 | `auth_service.py` auto-promotion is untouched | First-user logic (`user_count == 0`) remains as-is per spec Section 4.1.2 |
| 6 | All registrants are institutional staff | Teacher is the correct default role per institutional context |
| 7 | Self-modification guards use HTTP 400 (not 403) | This is a business logic validation error, not an authorization failure; the user IS authorized but the action is invalid |

---

## 14. Complexity Tracking

| Phase | Complexity | Risk | Notes |
|-------|-----------|------|-------|
| 1 - Registration hardening | Low | Low | Schema removal + hardcoded role; well-understood change |
| 2 - RBAC guards | Low | Medium | Seven endpoints to update; risk of missing one. Use checklist. |
| 3 - Self-modification guards | Low | Low | Two simple `if` checks; clear error messages |
| 4 - Frontend registration cleanup | Low | Low | Remove code; simpler form |
| 5 - Frontend auth headers | Low | Medium | Must hit all five fetch calls; risk of missing one. Test each. |
| 6 - NavBar Drafts link | Trivial | Low | Single array entry addition |
| 7 - Frontend self-modification | Low-Medium | Low | Requires threading `currentUserId` through component hierarchy |

**Overall complexity**: Low. All changes are targeted, well-scoped, and reversible. The primary risk is completeness (missing an endpoint or fetch call), mitigated by checklists and testing.

---

*Plan generated 2026-04-04. Ready for task breakdown via `/buddy:tasks`.*
