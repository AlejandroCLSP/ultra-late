# Registration, Admin Access Controls, and Role Enforcement Specification

**Project**: UK Exam Paper Platform
**Document**: Feature Specification
**Date**: 2026-04-04
**Status**: Ready for Review
**Phase**: 16 (Post-launch security and access control hardening)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Goals and Success Criteria](#3-goals-and-success-criteria)
4. [Feature Specifications](#4-feature-specifications)
   - 4.1 [Registration Flow Redesign](#41-registration-flow-redesign)
   - 4.2 [Admin User Management Hardening](#42-admin-user-management-hardening)
   - 4.3 [Backend Admin Endpoint RBAC Enforcement](#43-backend-admin-endpoint-rbac-enforcement)
   - 4.4 [Role Hierarchy and Self-Modification Guards](#44-role-hierarchy-and-self-modification-guards)
   - 4.5 [NavBar Role Consistency Cleanup](#45-navbar-role-consistency-cleanup)
   - 4.6 [Previously Fixed Issues (Documentation Only)](#46-previously-fixed-issues-documentation-only)
5. [Backend API Changes](#5-backend-api-changes)
6. [Database Schema Changes](#6-database-schema-changes)
7. [Frontend Architecture Changes](#7-frontend-architecture-changes)
8. [Accessibility Requirements](#8-accessibility-requirements)
9. [Security Considerations](#9-security-considerations)
10. [Testing Strategy](#10-testing-strategy)
11. [Assumptions Made](#11-assumptions-made)
12. [Risks and Mitigations](#12-risks-and-mitigations)
13. [Implementation Priority](#13-implementation-priority)

---

## 1. Executive Summary

The UK Exam Paper Platform has a functioning authentication system with role-based access control (RBAC), a setup wizard for the first administrator, and a frontend RouteGuard that restricts admin panel access. However, three security and usability gaps remain that must be closed before the platform can be used in a real institutional setting:

1. **Registration allows role self-selection** -- any user can pick Student, Teacher, or ElevatedTeacher at signup, and the backend partially allows Administrator self-registration for the first user. For a solo institutional examination centre where all registrants are staff, the registration form should collect only credentials (username, email, password) and default every new account to the Teacher role. No role picker should be exposed.

2. **Admin user management endpoints lack per-handler RBAC guards** -- the six user management endpoints (`list_users`, `get_user`, `create_user`, `edit_user`, `disable_user`, `enable_user`, `assign_role`) are on the `/api/admin` router but do not include `Depends(require_role([UserRole.ADMINISTRATOR]))` on each handler. While the frontend hides the admin panel from non-admin users, the API is directly accessible. Additionally, the `assign_role` endpoint has no guard preventing an admin from demoting themselves or promoting users without proper validation.

3. **NavBar and route definitions are slightly inconsistent** -- the Drafts link is missing from the nav items despite having a route, and the role-based visibility model, while functional, needs a documented canonical definition to prevent drift.

This specification defines the exact changes required across backend (FastAPI/Python) and frontend (React/TypeScript) to close these gaps.

---

## 2. Problem Statement

### 2.1 Registration Security Flaw

**Current state** (`frontend/src/pages/RegisterPage.tsx` lines 106-119 and `backend/app/api/auth.py` lines 41-46):

The registration page presents a role dropdown with three options: Student, Teacher/Tutor, and Teacher (with private access). The backend `RegisterRequest` Pydantic model accepts a `role` field defaulting to `UserRole.STUDENT`. While Administrator self-registration is blocked when users already exist (line 111), the following problems remain:

- A user can register as ElevatedTeacher, which is intended to require admin approval (documented in the endpoint docstring, line 102, but not enforced).
- The role picker exposes the internal role hierarchy to end users, creating confusion ("What is a Student vs Teacher on this platform?").
- For this institutional platform (a solo examination centre), all registrants are staff. The default role should be Teacher, not Student.
- The `role` field in the request body is trusted and forwarded to `register_user()` without server-side restriction.

**Exploit path**: An attacker or confused user can craft a `POST /api/auth/register` request with `{"role": "ElevatedTeacher"}` to gain elevated access immediately on signup.

### 2.2 Admin Endpoint RBAC Gap

**Current state** (`backend/app/api/admin.py` lines 1223-1394):

The admin router is mounted at `/api/admin` and contains user management endpoints. Some admin endpoints (crawl progress, fixture purge, system config, heatmap) correctly include `Depends(require_role([UserRole.ADMINISTRATOR]))`. However, the following seven endpoints have **no RBAC dependency**:

| Endpoint | Method | RBAC Guard |
|----------|--------|------------|
| `/api/admin/users` | GET | **MISSING** |
| `/api/admin/users/{id}` | GET | **MISSING** |
| `/api/admin/users` | POST | **MISSING** |
| `/api/admin/users/{id}` | PUT | **MISSING** |
| `/api/admin/users/{id}/disable` | PUT | **MISSING** |
| `/api/admin/users/{id}/enable` | PUT | **MISSING** |
| `/api/admin/users/{id}/role` | PUT | **MISSING** |

Any authenticated user (or potentially unauthenticated user, depending on how the router is mounted) can call these endpoints directly. This means a Student or Teacher account can:
- List all user accounts and email addresses (`GET /api/admin/users`)
- Create new accounts with any role including Administrator (`POST /api/admin/users`)
- Promote themselves to Administrator (`PUT /api/admin/users/{self_id}/role`)
- Disable other users' accounts (`PUT /api/admin/users/{id}/disable`)

**Severity**: Critical security vulnerability -- privilege escalation is trivially achievable.

### 2.3 Self-Modification Guard

The `assign_role` endpoint (`admin.py` line 1377) does not check whether the requesting admin is changing their own role. An administrator could accidentally (or intentionally) demote themselves, leaving the platform with zero administrators and no recovery path short of direct database manipulation.

### 2.4 NavBar Inconsistency

The `NAV_ITEMS` array in `App.tsx` (lines 65-82) does not include a "Drafts" link, even though the `/drafts` route exists (line 285) and is protected by `RouteGuard` for Teacher+ roles. Teachers must navigate to drafts via the Builder page or by typing the URL directly.

### 2.5 Impact

These issues collectively mean:
- The platform cannot be deployed to an institutional network without risk of privilege escalation.
- Registration creates unnecessary friction and confusion for staff members.
- Admin user management is not properly secured at the API layer.

---

## 3. Goals and Success Criteria

### 3.1 Goals

| ID | Goal | Metric |
|----|------|--------|
| G1 | Remove role selection from registration | Registration form has exactly 3 fields: username, email, password |
| G2 | Force Teacher as default role for all registrations | Backend ignores any `role` field in registration requests |
| G3 | Preserve first-user auto-promotion | First registered user is still promoted to Administrator |
| G4 | Secure all admin user management endpoints | Every `/api/admin/users*` endpoint requires Administrator role |
| G5 | Prevent admin self-demotion | `PUT /api/admin/users/{id}/role` rejects requests where `id` matches the requesting user |
| G6 | Clean up NavBar to include Drafts | All Teacher+ pages are accessible from the navigation bar |
| G7 | Document previously fixed issues | "Skip to main content" CSS fix and `is_fixture` migration documented |

### 3.2 Success Criteria

1. `POST /api/auth/register` with `{"username": "x", "email": "x@y.com", "password": "12345678", "role": "Administrator"}` creates a Teacher account (role field ignored).
2. `POST /api/auth/register` with no `role` field creates a Teacher account.
3. First user on empty platform is still promoted to Administrator regardless.
4. `GET /api/admin/users` returns 401 for unauthenticated requests.
5. `GET /api/admin/users` returns 403 for Student/Teacher/ElevatedTeacher users.
6. `PUT /api/admin/users/{self_id}/role` returns 403 with a clear error message.
7. The registration page renders with no role picker.
8. The NavBar shows "Drafts" for Teacher/ElevatedTeacher/Administrator roles.

---

## 4. Feature Specifications

### 4.1 Registration Flow Redesign

#### 4.1.1 Frontend Changes

**File**: `frontend/src/pages/RegisterPage.tsx`

Remove the role picker entirely. The form should render exactly three fields:

1. **Username** -- text input, required, minLength 3
2. **Email** -- email input, required
3. **Password** -- password input, required, minLength 8

Changes:
- Remove `import { UserRole } from "../types/enums"` (no longer needed).
- Remove `const [role, setRole] = useState<UserRole>(UserRole.STUDENT)` state variable.
- Remove the entire `<div>` block containing the "I am a..." label and `<select>` element (lines 106-119).
- In `handleSubmit`, remove `role` from the `JSON.stringify` payload: change `{ username, email, password, role }` to `{ username, email, password }`.
- In the `register()` store call, remove `role`: change `register({ username, email, password, role })` to `register({ username, email, password })`.

**File**: `frontend/src/types/user.ts`

The `RegisterRequest` interface currently has `role?: UserRole`. This field should be removed:

```typescript
export interface RegisterRequest {
  username: string;
  email: string;
  password: string;
}
```

**File**: `frontend/src/store/authStore.ts`

No changes needed. The `register` action already accepts `RegisterRequest` which will no longer include `role`.

#### 4.1.2 Backend Changes

**File**: `backend/app/api/auth.py`

1. **Remove `role` from `RegisterRequest`**:

   Current (line 41-45):
   ```python
   class RegisterRequest(BaseModel):
       username: str = Field(..., min_length=3, max_length=150)
       email: EmailStr
       password: str = Field(..., min_length=8, max_length=200)
       role: UserRole = UserRole.STUDENT
   ```

   New:
   ```python
   class RegisterRequest(BaseModel):
       username: str = Field(..., min_length=3, max_length=150)
       email: EmailStr
       password: str = Field(..., min_length=8, max_length=200)
   ```

2. **Simplify the `register` handler** (lines 93-141):

   Remove the Administrator self-registration check block (lines 109-117). Replace the `register_user` call to always pass `UserRole.TEACHER`:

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
   - The `role` parameter to `register_user` is hardcoded to `UserRole.TEACHER`.
   - The service layer's first-user auto-promotion logic (in `auth_service.py` line 78) overrides this to `UserRole.ADMINISTRATOR` when `user_count == 0`. This is already implemented and requires no changes.
   - No request body field can influence the assigned role.

3. **No changes to `auth_service.py`**: The `register_user` function already handles first-user auto-promotion correctly. The `role` parameter it receives will now always be `UserRole.TEACHER` from the registration endpoint, and `UserRole.ADMINISTRATOR` only from the setup wizard or admin user creation.

#### 4.1.3 Setup Wizard Preservation

The `POST /api/auth/setup` endpoint (`auth.py` lines 241-293) is unaffected by these changes. It does not use `RegisterRequest` and has its own `SetupRequest` schema without a role field, hardcoding `UserRole.ADMINISTRATOR`. This endpoint remains the recommended path for first-run admin creation and already has a guard preventing use after an admin exists.

---

### 4.2 Admin User Management Hardening

#### 4.2.1 Add RBAC Guards to All User Management Endpoints

**File**: `backend/app/api/admin.py`

Every user management handler must include `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` as a parameter. The following seven endpoints need this addition:

| Endpoint Function | Line | Change Required |
|-------------------|------|-----------------|
| `list_users` | 1227 | Add `current_user` parameter with `require_role` |
| `get_user` | 1254 | Add `current_user` parameter with `require_role` |
| `create_user` | 1272 | Add `current_user` parameter with `require_role` |
| `edit_user` | 1308 | Add `current_user` parameter with `require_role` |
| `disable_user` | 1333 | Add `current_user` parameter with `require_role` |
| `enable_user` | 1355 | Add `current_user` parameter with `require_role` |
| `assign_role` | 1377 | Add `current_user` parameter with `require_role` |

Example for `list_users`:

Current:
```python
def list_users(
    role: str | None = Query(default=None, description="Filter by role"),
    search: str | None = Query(default=None, description="Search username or email"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
```

New:
```python
def list_users(
    role: str | None = Query(default=None, description="Filter by role"),
    search: str | None = Query(default=None, description="Search username or email"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[dict[str, Any]]:
```

Apply the same pattern to all seven endpoints.

#### 4.2.2 Frontend Auth Headers for Admin API Calls

**File**: `frontend/src/components/admin/UserManager.tsx`

The current `fetchUsers`, `createUser`, `disableUser`, `enableUser`, and `assignRole` functions use bare `fetch()` calls without authentication headers. Once the backend enforces RBAC, these calls will fail with 401.

All admin API calls must include the Bearer token from localStorage:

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

Update each function to use `getAuthHeaders()`:

- `fetchUsers`: Add `headers: getAuthHeaders()` to the fetch options.
- `createUser`: Replace the headers object with `getAuthHeaders()`.
- `disableUser`: Add `headers: getAuthHeaders()` to the fetch options.
- `enableUser`: Add `headers: getAuthHeaders()` to the fetch options.
- `assignRole`: Replace the headers object with `getAuthHeaders()`.

---

### 4.3 Backend Admin Endpoint RBAC Enforcement

#### 4.3.1 Audit of Existing Admin Endpoints

The following admin endpoints already have correct RBAC guards and require no changes:

| Endpoint | Guard Present |
|----------|--------------|
| `GET /api/admin/crawl/{id}/progress` | `require_role([UserRole.ADMINISTRATOR])` (line 296) |
| `DELETE /api/admin/fixtures/purge` | `require_role([UserRole.ADMINISTRATOR])` (line 387) |
| `GET /api/admin/config` | `require_role([UserRole.ADMINISTRATOR])` (line 416) |
| `PUT /api/admin/config` | `require_role([UserRole.ADMINISTRATOR])` (line 431) |
| `GET /api/admin/coverage/heatmap` | `require_role([UserRole.ADMINISTRATOR])` (line 1152) |

#### 4.3.2 Endpoints Requiring RBAC Addition

The following endpoints on the admin router currently have NO authentication or authorization checks:

**User management** (7 endpoints) -- covered in Section 4.2.1.

**Other admin endpoints to audit**: A full scan of `admin.py` should be performed during implementation to verify that ALL remaining endpoints (crawl health, crawl logs, crawl trigger, resource review, question review, spec mapping review, examiner insight review, spec manager, private upload, storage monitor, dashboard) either have explicit RBAC guards or are intentionally public. For this specification, the user management endpoints are the priority.

#### 4.3.3 Recommended Approach: Router-Level Dependency

As an alternative to adding `require_role` to each individual handler, consider adding a router-level dependency that applies to all endpoints on the admin router:

```python
router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_role([UserRole.ADMINISTRATOR]))],
)
```

This approach:
- Secures all current and future admin endpoints by default.
- Eliminates the risk of forgetting to add RBAC to new endpoints.
- Can be overridden per-endpoint if needed (e.g., for a health check).

**Trade-off**: This is a broader change that affects all admin endpoints. If any admin endpoint is intentionally accessible to non-admin users, this approach would break it. A review of all admin endpoints is required before applying this.

**Recommendation**: Apply the router-level dependency as the primary approach. If specific endpoints need to be exempt, use `dependencies=[]` override on those individual routes.

---

### 4.4 Role Hierarchy and Self-Modification Guards

#### 4.4.1 Prevent Admin Self-Demotion

**File**: `backend/app/api/admin.py`, `assign_role` function (line 1377)

Add a check that prevents the requesting administrator from changing their own role:

```python
@router.put(
    "/users/{user_id}/role",
    summary="Assign role to a user",
)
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

#### 4.4.2 Prevent Admin Self-Deactivation

**File**: `backend/app/api/admin.py`, `disable_user` function (line 1333)

Add the same self-targeting guard:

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
    # ... rest of handler
```

#### 4.4.3 Frontend Self-Modification Guard

**File**: `frontend/src/components/admin/UserManager.tsx`

The `UserRow` component should disable the role dropdown and the Disable button when the user row represents the currently logged-in admin. This requires passing the current user's ID into the component.

Changes:
1. Import `useAuthStore` in `UserManager.tsx`.
2. In the `UserManager` component, get the current user: `const { user: currentUser } = useAuthStore()`.
3. Pass `currentUserId={currentUser?.id}` to each `UserRow`.
4. In `UserRow`, when `user.id === currentUserId`:
   - Disable the role `<select>` dropdown.
   - Disable the "Disable" button.
   - Show a tooltip or muted label: "Cannot modify your own account".

---

### 4.5 NavBar Role Consistency Cleanup

#### 4.5.1 Add Missing Drafts Link

**File**: `frontend/src/App.tsx`

Add a "Drafts" entry to the `NAV_ITEMS` array, positioned after "Builder" and before "Coverage":

```typescript
const NAV_ITEMS: NavItem[] = [
  { label: "Home", to: "/", roles: "all" },
  { label: "Browse Papers", to: "/catalogue", roles: "all" },
  { label: "Questions", to: "/questions", roles: "all" },
  { label: "Favourites", to: "/favourites", roles: "authenticated" },
  { label: "Collections", to: "/collections", roles: "authenticated" },
  {
    label: "Builder",
    to: "/builder",
    roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR],
  },
  {
    label: "Drafts",
    to: "/drafts",
    roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR],
  },
  {
    label: "Coverage",
    to: "/heatmap",
    roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR],
  },
  { label: "Admin Panel", to: "/admin", roles: [UserRole.ADMINISTRATOR] },
];
```

#### 4.5.2 Canonical Role-to-Navigation Mapping

For reference, the complete visibility rules:

| Nav Item | Student | Teacher | ElevatedTeacher | Administrator |
|----------|---------|---------|-----------------|---------------|
| Home | Yes | Yes | Yes | Yes |
| Browse Papers | Yes | Yes | Yes | Yes |
| Questions | Yes | Yes | Yes | Yes |
| Favourites | Yes (auth) | Yes | Yes | Yes |
| Collections | Yes (auth) | Yes | Yes | Yes |
| Builder | No | Yes | Yes | Yes |
| Drafts | No | Yes | Yes | Yes |
| Coverage | No | Yes | Yes | Yes |
| Admin Panel | No | No | No | Yes |

---

### 4.6 Previously Fixed Issues (Documentation Only)

These issues were identified and resolved prior to this specification. They are documented here for the project audit trail.

#### 4.6.1 "Skip to main content" Link Rendering Visibly

**Problem**: The WCAG skip-navigation link (`<a href="#main-content" class="skip-nav">Skip to main content</a>`) was visible on the page instead of being hidden until focused.

**Fix applied**: Added CSS rule to the application stylesheet:
```css
.skip-nav {
  position: absolute;
  left: -9999px;
  top: auto;
  width: 1px;
  height: 1px;
  overflow: hidden;
}
.skip-nav:focus {
  position: fixed;
  top: 10px;
  left: 10px;
  width: auto;
  height: auto;
  overflow: visible;
  z-index: 9999;
  background: white;
  padding: 8px 16px;
  border: 2px solid #2563eb;
  border-radius: 4px;
}
```

**Status**: Resolved. No further action needed.

#### 4.6.2 `is_fixture` Migration Not Applied

**Problem**: The Alembic migration adding the `is_fixture` column to the `resources` table had not been run against the production database, causing "no such column" errors when the fixture purge feature was used.

**Fix applied**: Ran `alembic upgrade head` to apply all pending migrations.

**Status**: Resolved. No further action needed.

---

## 5. Backend API Changes

### 5.1 Modified Endpoints

#### `POST /api/auth/register`

| Aspect | Before | After |
|--------|--------|-------|
| Request body | `{username, email, password, role}` | `{username, email, password}` |
| `role` field | Accepted, defaults to Student | Removed from schema; ignored if sent |
| Assigned role | Whatever client sends (except Administrator) | Always Teacher |
| First user | Auto-promoted to Administrator | Unchanged |
| Response | Same `AuthTokenResponse` | Unchanged |

#### `GET /api/admin/users`

| Aspect | Before | After |
|--------|--------|-------|
| Authentication | None | Bearer token required |
| Authorization | None | Administrator role required |
| Response | Unchanged | Unchanged |

#### `GET /api/admin/users/{id}`

| Aspect | Before | After |
|--------|--------|-------|
| Authentication | None | Bearer token required |
| Authorization | None | Administrator role required |

#### `POST /api/admin/users`

| Aspect | Before | After |
|--------|--------|-------|
| Authentication | None | Bearer token required |
| Authorization | None | Administrator role required |

#### `PUT /api/admin/users/{id}`

| Aspect | Before | After |
|--------|--------|-------|
| Authentication | None | Bearer token required |
| Authorization | None | Administrator role required |

#### `PUT /api/admin/users/{id}/disable`

| Aspect | Before | After |
|--------|--------|-------|
| Authentication | None | Bearer token required |
| Authorization | None | Administrator role required |
| Self-targeting | Allowed | Rejected with 400 |

#### `PUT /api/admin/users/{id}/enable`

| Aspect | Before | After |
|--------|--------|-------|
| Authentication | None | Bearer token required |
| Authorization | None | Administrator role required |

#### `PUT /api/admin/users/{id}/role`

| Aspect | Before | After |
|--------|--------|-------|
| Authentication | None | Bearer token required |
| Authorization | None | Administrator role required |
| Self-targeting | Allowed | Rejected with 400 |

### 5.2 Error Responses

New error responses introduced by these changes:

| Status | Condition | Body |
|--------|-----------|------|
| 401 | No Bearer token on admin endpoint | `{"detail": "Authentication required. Please log in."}` |
| 403 | Non-admin calling admin endpoint | `{"detail": "Your account role (Teacher) does not have permission to access this resource."}` |
| 400 | Admin changing own role | `{"detail": "You cannot change your own role. Ask another administrator to make this change."}` |
| 400 | Admin disabling own account | `{"detail": "You cannot disable your own account."}` |

---

## 6. Database Schema Changes

**No database schema changes are required.**

All changes are at the API and presentation layers. The `users` table schema, `UserRole` enum, and `UserSession` model remain unchanged.

---

## 7. Frontend Architecture Changes

### 7.1 Files Modified

| File | Change |
|------|--------|
| `frontend/src/pages/RegisterPage.tsx` | Remove role state, role picker UI, role from API payload |
| `frontend/src/types/user.ts` | Remove `role?` from `RegisterRequest` |
| `frontend/src/components/admin/UserManager.tsx` | Add auth headers to all API calls; add self-modification guard |
| `frontend/src/App.tsx` | Add "Drafts" to `NAV_ITEMS` array |

### 7.2 Files Not Modified

| File | Reason |
|------|--------|
| `frontend/src/store/authStore.ts` | `register()` already accepts `RegisterRequest`; removing `role` from the interface is sufficient |
| `frontend/src/components/shared/RouteGuard.tsx` | Already correctly enforces role-based route access |
| `frontend/src/pages/AdminPage.tsx` | Already imports and renders `UserManager` component; no changes needed |
| `frontend/src/pages/SetupWizardPage.tsx` | Uses separate `POST /api/auth/setup` endpoint; unaffected |
| `frontend/src/types/enums.ts` | `UserRole` enum values unchanged |

### 7.3 Component Interaction Flow

Registration (after changes):
```
RegisterPage
  |-- handleSubmit()
  |     |-- POST /api/auth/register {username, email, password}
  |     |-- Backend forces role=Teacher (or Administrator if first user)
  |     |-- Response: {token, user_id, username, role, was_auto_promoted}
  |     |-- authStore.register() stores token, fetches /api/auth/me
  |     \-- navigate("/")
  |
  \-- Renders: username input, email input, password input, submit button
```

Admin User Management (after changes):
```
AdminPage
  \-- UserManager
        |-- fetchUsers() [with Bearer token] --> GET /api/admin/users
        |-- UserRow (for each user)
        |     |-- handleRoleChange() [with Bearer token] --> PUT /api/admin/users/{id}/role
        |     |-- handleToggle() [with Bearer token] --> PUT /api/admin/users/{id}/disable|enable
        |     \-- [disabled if user.id === currentUser.id]
        \-- CreateUserForm
              \-- handleSubmit() [with Bearer token] --> POST /api/admin/users
```

---

## 8. Accessibility Requirements

### 8.1 Registration Form

- All form fields must have associated `<label>` elements (already present).
- Form validation errors must be announced to screen readers via `role="alert"` (already present for the error `<div>`).
- The removal of the role picker simplifies the form and reduces cognitive load.

### 8.2 Admin User Management

- Role change dropdowns must have descriptive `aria-label` attributes (already present: `aria-label={`Change role for ${user.username}`}`).
- Disabled controls for the current user's own row should include `aria-disabled="true"` and a visible explanation.
- Status change confirmations should be communicated via `aria-live="polite"` regions.

---

## 9. Security Considerations

### 9.1 Threat Model

| Threat | Mitigation |
|--------|------------|
| Privilege escalation via registration | Role field removed from registration schema; backend hardcodes Teacher |
| Privilege escalation via admin API | All admin endpoints require Administrator role via `require_role` |
| Accidental admin lockout | Self-demotion and self-deactivation blocked at API and UI layers |
| Token reuse by former admins | Existing RBAC checks role on every request; demoted users lose access immediately |
| Direct API manipulation | Backend enforces all rules; frontend guards are defense-in-depth only |

### 9.2 Defense in Depth

The security model has three layers:

1. **Backend API layer** (authoritative): `require_role` dependency on every admin endpoint. All registration requests forced to Teacher role.
2. **Frontend route layer** (defense-in-depth): `RouteGuard` component hides admin routes from non-admin users.
3. **Frontend UI layer** (usability): Role picker removed from registration; self-modification controls disabled in UserManager.

The backend layer is the only layer that matters for security. Frontend guards exist solely to improve the user experience.

---

## 10. Testing Strategy

### 10.1 Backend Unit Tests

| Test | Validates |
|------|-----------|
| `test_register_creates_teacher_by_default` | `POST /api/auth/register` without role field creates Teacher |
| `test_register_ignores_role_field` | `POST /api/auth/register` with `role=Administrator` still creates Teacher |
| `test_register_first_user_auto_promotes` | First user is promoted to Administrator regardless |
| `test_admin_users_requires_auth` | `GET /api/admin/users` without token returns 401 |
| `test_admin_users_requires_admin_role` | `GET /api/admin/users` with Teacher token returns 403 |
| `test_admin_users_accessible_by_admin` | `GET /api/admin/users` with Admin token returns 200 |
| `test_assign_role_requires_admin` | `PUT /api/admin/users/{id}/role` with Teacher token returns 403 |
| `test_assign_role_blocks_self_change` | Admin cannot change own role; returns 400 |
| `test_disable_user_blocks_self` | Admin cannot disable own account; returns 400 |
| `test_admin_create_user_requires_admin` | `POST /api/admin/users` with Teacher token returns 403 |
| `test_admin_disable_requires_admin` | `PUT /api/admin/users/{id}/disable` with Teacher token returns 403 |
| `test_admin_enable_requires_admin` | `PUT /api/admin/users/{id}/enable` with Teacher token returns 403 |

### 10.2 Frontend Tests

| Test | Validates |
|------|-----------|
| `test_register_page_no_role_picker` | RegisterPage renders without a role `<select>` element |
| `test_register_submits_without_role` | Form submission payload does not contain `role` field |
| `test_user_manager_disables_self_row` | Current admin's row has disabled role dropdown and disable button |
| `test_navbar_shows_drafts_for_teacher` | NavBar renders "Drafts" link when user role is Teacher |
| `test_navbar_hides_drafts_for_student` | NavBar does not render "Drafts" link when user role is Student |

### 10.3 Integration/E2E Tests

| Test | Validates |
|------|-----------|
| `test_full_registration_flow` | User registers, receives Teacher role, can access Teacher pages |
| `test_admin_user_management_flow` | Admin logs in, navigates to Users section, changes a user's role |
| `test_privilege_escalation_blocked` | Register as Teacher, attempt direct API call to promote self, verify 403 |

---

## 11. Assumptions Made

1. **All registrants are institutional staff**: The platform is operated by a solo institutional examination centre. The default registration role of Teacher is appropriate because all users are staff members who need full content access. Students at this institution do not self-register; they are created by teachers if needed.

2. **ElevatedTeacher role remains in the system**: While this specification removes the ability to self-register as ElevatedTeacher, the role itself remains in the `UserRole` enum and can be assigned by administrators via the admin panel. No enum changes are made.

3. **The setup wizard path is preferred for first-run**: The `POST /api/auth/setup` endpoint and `SetupWizardPage` are the recommended first-run path. The auto-promotion fallback in `register_user` is a safety net, not the primary mechanism.

4. **No other endpoints on the admin router should be public**: The recommendation to apply router-level RBAC (Section 4.3.3) assumes all `/api/admin/*` endpoints are intended for administrators only. If any are intentionally public, they should be moved to a separate router.

5. **Token storage mechanism is unchanged**: Auth tokens continue to be stored in `localStorage` under the key `exam_platform_token`. The `UserManager` component reads from this same key.

---

## 12. Risks and Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Breaking existing admin sessions after adding RBAC | Low | Medium | RBAC checks role on live user record, not token; existing admin sessions will pass |
| Frontend forgetting auth headers on new admin API calls | Medium | High | Centralize auth header logic in a shared `getAuthHeaders()` utility; consider creating an `adminApi` service module |
| Last admin demoting themselves via direct DB access | Low | High | Out of scope for API-level guards; document recovery procedure (direct DB `UPDATE users SET role='Administrator' WHERE id=1`) |
| Router-level dependency breaking an intentionally public admin endpoint | Low | Medium | Audit all admin endpoints before applying router-level dependency; document any exceptions |
| Mobile/responsive NavBar overflow with additional Drafts link | Low | Low | Test NavBar at narrow viewports; consider a hamburger menu if overflow occurs |

---

## 13. Implementation Priority

The changes should be implemented in the following order to minimize risk:

| Priority | Change | Rationale |
|----------|--------|-----------|
| P0 | Add RBAC guards to all admin user management endpoints | Critical security fix; must be deployed first |
| P0 | Add self-modification guards (role change + disable) | Prevents admin lockout scenario |
| P1 | Remove role from registration schema (backend) | Security hardening; closes privilege escalation via registration |
| P1 | Remove role picker from registration form (frontend) | Must accompany backend change |
| P1 | Add auth headers to UserManager API calls (frontend) | Required for admin API calls to work after RBAC is added |
| P2 | Add Drafts to NavBar | UX improvement; not a security issue |
| P3 | Consider router-level admin RBAC dependency | Broader architectural improvement; requires full audit |

**Estimated effort**: 2-4 hours for P0+P1 changes. P2 is a single line addition. P3 requires an audit and is optional.

---

## Appendix A: File Change Summary

| File | Action | Lines Affected (approx.) |
|------|--------|--------------------------|
| `backend/app/api/auth.py` | Modify | Remove `role` from `RegisterRequest`; simplify `register` handler |
| `backend/app/api/admin.py` | Modify | Add `require_role` to 7 user management handlers; add self-modification guards |
| `frontend/src/pages/RegisterPage.tsx` | Modify | Remove role state, role picker, role from payload |
| `frontend/src/types/user.ts` | Modify | Remove `role?` from `RegisterRequest` |
| `frontend/src/components/admin/UserManager.tsx` | Modify | Add auth headers; add self-modification guard |
| `frontend/src/App.tsx` | Modify | Add Drafts to `NAV_ITEMS` |

## Appendix B: Existing Code References

| Item | Location |
|------|----------|
| User model | `backend/app/models/user.py` |
| UserRole enum | `backend/app/models/__init__.py` (line 254) |
| Auth service (register_user) | `backend/app/services/auth/auth_service.py` (line 40) |
| RBAC middleware | `backend/app/services/auth/rbac.py` |
| Setup wizard endpoint | `backend/app/api/auth.py` (line 241) |
| Frontend RouteGuard | `frontend/src/components/shared/RouteGuard.tsx` |
| Frontend auth store | `frontend/src/store/authStore.ts` |
| Frontend UserRole enum | `frontend/src/types/enums.ts` (line 70) |
