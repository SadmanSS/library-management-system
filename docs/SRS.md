# Software Requirements Specification (SRS) — Library Management System

| Field | Value |
|---|---|
| Product | Library Management System — ParadiseBookHub |
| Version | MVP + Beta + Future Phase |
| Status | Implemented (MVP + Beta) |
| Related documents | `PRD.md`, `TDD.md` |

This document specifies observable system behavior, functional and non-functional requirements, use cases, permission matrices, and acceptance criteria.

## 1. Introduction

### 1.1 Purpose

Specify the requirements for the Library Management System covering catalogue and borrowing workflows, JWT authentication and session management, centralized RBAC, collaborative Reading Groups, and the Admin Control Center.

### 1.2 Scope by release

| Release | Scope |
|---|---|
| MVP | Books, copy counts, borrowing/return, REST API, and React UI. |
| Beta | Argon2+pepper auth, short-lived JWTs, httpOnly refresh cookies, password change, brute-force lockout, centralized RBAC, Reading Groups with fine-grained permissions, Admin dashboard (stats, users, bans, moderation, audit logs, security view, CSV exports), and Vercel deployment. |
| Future Phase | Optional fine records and hosted online payments. |

### 1.3 Definitions

| Term | Meaning |
|---|---|
| Book | A catalogue record with title, author, ISBN, category, description, cover image, `total_copies`, and `available_copies`. |
| Borrowing | A loan record linking a book and user with `borrowed_at`, `due_date`, `return_date`, and `status` (`active` or `returned`). |
| Reading Group | A collaborative group owned by a user, containing shared book items and members with `can_create`, `can_update`, and `can_assign` permissions. |
| RBAC | Role-Based Access Control enforced via centralized permission constants and dependencies. |
| Audit Log | Server-side record of security and administrative events with actor, IP, browser, and timestamp. |

## 2. Overall description

### 2.1 System context

```mermaid
flowchart LR
    Browser[User Browser] --> UI[React + TypeScript Frontend]
    UI -->|HTTPS / JSON + httpOnly Cookie| API[FastAPI REST API]
    API --> Auth[JWT & Centralized RBAC]
    Auth --> Service[Business & Audit Services]
    Service --> DB[(PostgreSQL Database)]
    Service --> Storage[(Supabase Object Storage)]
```

The backend is the sole security boundary. All authentication, permission checks, ownership validation, and audit logging are enforced server-side.

### 2.2 User classes and roles

| Role | Main permissions |
|---|---|
| `member` | Browse catalogue, borrow/return own books, manage own profile/password/sessions, create and participate in Reading Groups |
| `librarian` | All `member` capabilities plus create/update/delete books (with covers) and view/return all borrowings |
| `admin` | Full access: all `librarian` capabilities plus Admin Control Center (stats, user management, roles, bans, moderation, audit logs, security view, CSV exports) |

## 3. Functional requirements

### 3.1 Catalogue and borrowing — MVP

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | The system shall create, list, view, update, and delete book records with unique ISBN validation and optional cover image uploads. | Must |
| FR-02 | The system shall ensure `0 <= available_copies <= total_copies` via database constraints and atomic transactions. | Must |
| FR-03 | The system shall create a borrowing record for an available book, decrementing `available_copies` atomically, and return `409 Conflict` if no copies are available. | Must |
| FR-04 | The system shall record book returns atomically, setting `return_date`, changing `status` to `returned`, and incrementing `available_copies`. | Must |
| FR-05 | The API shall expose `/api/health/database` and interactive OpenAPI documentation (`/api/docs`, `/docs`). | Should |

### 3.2 Authentication, JWT, and sessions — Beta

| ID | Requirement | Priority |
|---|---|---|
| FR-06 | The system shall hash user passwords using Argon2 with a server-side `PASSWORD_PEPPER` environment variable. | Must |
| FR-07 | The system shall issue signed HS256 JWT access tokens with a lifetime of ≤ 15 minutes containing `sub` (user ID), `role`, and `sid` (session ID). | Must |
| FR-08 | The system shall reject missing, invalid, tampered, expired, or revoked tokens with `401 Unauthorized`. | Must |
| FR-09 | The system shall issue an `httpOnly` refresh cookie backed by a SHA-256 hashed server-side `user_sessions` record and rotate it on `/api/auth/refresh`. | Must |
| FR-10 | Users shall be able to list active sessions, revoke an individual session (`DELETE /api/auth/me/sessions/{id}`), or log out (`local`, `others`, `global`). | Must |
| FR-11 | The frontend shall automatically attempt token refresh on `401` and log out cleanly if refresh fails, without flashing guest content while restoring the session. | Must |
| FR-12 | Users shall be able to update their profile (`full_name`, `phone`, `avatar_url`) and change their password (requiring current password, validating strength, revoking other sessions, and logging failed attempts). | Must |
| FR-13 | The system shall lock an account temporarily (`429 Too Many Requests`) after 5 consecutive failed login attempts. | Should |

### 3.3 RBAC, ownership, and Reading Groups — Beta

| ID | Requirement | Priority |
|---|---|---|
| FR-14 | Roles (`member`, `librarian`, `admin`) shall be stored in PostgreSQL and enforced via one reusable RBAC module (`backend/rbac.py`) with permission constants. | Must |
| FR-15 | Members shall only read and return their own borrowing records; accessing another user's record shall return `403 Forbidden`. | Must |
| FR-16 | An admin shall not be allowed to change their own role (`400`) or ban another admin (`400`). | Must |
| FR-17 | A banned user shall be rejected on their very next API request (`403 Forbidden`) and all active sessions revoked upon ban. | Must |
| FR-18 | Users shall be able to create Reading Groups, and group owners shall be able to rename, delete, and add/update/remove members with per-member `can_create`, `can_update`, and `can_assign` flags. | Must |
| FR-19 | Non-owner group members shall only perform actions (`create`, `update`, `assign`) explicitly granted to them; owner-only actions shall return `403 Forbidden`. | Must |

### 3.4 Admin dashboard, audit log, and exports — Beta

| ID | Requirement | Priority |
|---|---|---|
| FR-20 | Admins shall view overview statistics: total users, banned users, total books, total borrowings, total groups, and 7-day counts. | Must |
| FR-21 | Admins shall search, filter (by role and active/banned status), and paginate users, and inspect a user's detail view (records, groups, active sessions, recent activity). | Must |
| FR-22 | Admins shall change roles, ban/unban users with a reason, bulk ban/unban users, and revoke a user's active sessions. | Must |
| FR-23 | Admins shall list books and groups with search filters and delete one or many records/groups. | Must |
| FR-24 | The system shall record audit events (`login`, `failed_login`, `logout`, `password_change`, `role_change`, `ban`, `unban`, `delete`, `export`) with actor, IP, browser, details, and timestamp, searchable and filterable by admins. | Must |
| FR-25 | Admins shall view a Security Summary of failed logins grouped by IP address and by account, and export filtered CSVs for users, records, and activity. | Must |

## 4. Use cases

### UC-01 — User Registration & Login
- **Actor:** Guest / Registered User
- **Preconditions:** Valid email and password (≥ 8 chars, letters + numbers).
- **Main Flow:**
  1. User submits credentials on `/login` or `/register`.
  2. Backend validates input, checks lockout status, verifies or hashes password with Argon2 + `PASSWORD_PEPPER`.
  3. Backend creates a `UserSessionRecord`, sets the `httpOnly` `lms_refresh_token` cookie, returns a short-lived JWT access token, and records a `login` (or `register`) audit event.
  4. Frontend stores the access token and loads `/api/auth/me`.
- **Alternative / Error Flows:**
  - Wrong password: increments `failed_login_attempts`, logs `failed_login`, returns `401`. After 5 failures, locks account for 5 minutes and returns `429`.
  - Banned account: logs `failed_login` and returns `403` with ban reason.

### UC-02 — Automatic Token Refresh & Session Revocation
- **Actor:** Authenticated User
- **Preconditions:** User holds an active session with an `httpOnly` refresh cookie.
- **Main Flow:**
  1. When an API call receives `401`, the frontend calls `POST /api/auth/refresh` with credentials.
  2. Backend validates the hashed refresh token, rotates it, updates `last_active_at`, sets a new cookie, and returns a new 15-minute access token.
  3. Frontend retries the original request transparently.
  4. On `/profile`, the user views active sessions and can revoke any individual device (`DELETE /api/auth/me/sessions/{id}`) or log out (`local`, `others`, `global`).
- **Alternative / Error Flows:**
  - Revoked or expired refresh token: returns `401`; frontend clears local token and redirects to `/login`.

### UC-03 — Authenticated Password Change
- **Actor:** Authenticated User
- **Preconditions:** User is logged in on `/profile`.
- **Main Flow:**
  1. User enters current password, new password, and confirmation.
  2. Backend verifies current password with Argon2 + pepper, validates new password strength, updates `password_hash`, revokes all *other* active sessions, and logs `password_change`.
- **Alternative / Error Flows:**
  - Incorrect current password: logs `failed_login` event and returns `400`.

### UC-04 — Borrow and Return a Book
- **Actor:** Member (borrow/return own) / Librarian or Admin (manage returns)
- **Preconditions:** Authenticated user; book exists with `available_copies > 0`.
- **Main Flow:**
  1. Member submits a borrow request on `/borrow`.
  2. Backend locks the book row, decrements `available_copies`, and creates an `active` borrowing tied to `profile.auth_user_id`.
  3. When returned via `POST /api/borrowings/{id}/return`, backend verifies ownership (or librarian/admin role), sets `return_date`, marks `returned`, and increments `available_copies`.
- **Alternative / Error Flows:**
  - Member tries to view or return another member's borrowing: returns `403 Forbidden`.
  - No copies available or already returned: returns `409 Conflict`.

### UC-05 — Shared Reading Group Collaboration
- **Actor:** Group Owner & Group Members
- **Preconditions:** Users are authenticated.
- **Main Flow:**
  1. Owner creates a group (`POST /api/groups`) and adds members by email with `can_create`, `can_update`, and `can_assign` permissions.
  2. Members with `can_create` add books to the group's shared reading list.
  3. Members with `can_update` update notes or reading status (`to_read`, `reading`, `completed`).
  4. Members with `can_assign` assign a book item to a group member.
  5. Only the owner can rename, delete the group, or modify/remove members.
- **Alternative / Error Flows:**
  - Member without the required permission (or non-member) attempts an action: returns `403 Forbidden`.

### UC-06 — Admin User Management & Banning
- **Actor:** Admin
- **Preconditions:** Authenticated user with `admin` role.
- **Main Flow:**
  1. Admin opens `/admin/users`, searches by name/email, filters by role/status, and paginates results.
  2. Admin inspects a user's detail view (borrowings, groups, sessions, recent activity).
  3. Admin changes a user's role, revokes their sessions, or bans/unbans (single or bulk) with a reason.
  4. All actions are recorded in `audit_logs`; banning immediately revokes active sessions and blocks future requests.
- **Alternative / Error Flows:**
  - Admin tries to change own role or ban another admin: returns `400 Bad Request`.

### UC-07 — Admin Content Moderation & CSV Export
- **Actor:** Admin
- **Preconditions:** Authenticated user with `admin` role.
- **Main Flow:**
  1. Admin switches to the **Content Moderation** tab, filters books/groups, and deletes single or bulk items.
  2. Admin clicks **Export CSV** on Users, Content Moderation, or Audit Log tabs; backend streams a filtered CSV and logs an `export` audit event.

### UC-08 — Audit Log & Security Monitoring
- **Actor:** Admin
- **Preconditions:** Authenticated user with `admin` role.
- **Main Flow:**
  1. Admin opens the **Audit Log** tab to search/filter events by type, email, IP, or details.
  2. Admin opens the **Security View** tab to inspect failed login counts grouped by IP address and by account.

## 5. Permission matrix

| Action | Member | Librarian | Admin |
|---|---:|---:|---:|
| Browse catalogue | Yes | Yes | Yes |
| Borrow book & view/return own borrowings | Yes | Yes | Yes |
| View/return all borrowings | No | Yes | Yes |
| Create/update/delete books | No | Yes | Yes |
| Manage own profile, password & sessions | Yes | Yes | Yes |
| Create/join Reading Groups (owner/member permissions) | Yes | Yes | Yes |
| Access Admin Dashboard, ban/unban, moderate, audit, export CSV | No | No | Yes |

## 6. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Security | All protected endpoints verify JWT signature, expiry, session revocation, and non-banned status server-side. |
| NFR-02 | Credential safety | Passwords use Argon2 + `PASSWORD_PEPPER`; refresh tokens are SHA-256 hashed in DB and stored in `httpOnly` cookies. |
| NFR-03 | CORS | `CORSMiddleware` restricts origins to `CORS_ORIGINS` env var with `allow_credentials=True`. |
| NFR-04 | Error handling | Consistent JSON error responses; no stack traces or secrets exposed to clients. |
| NFR-05 | Auditability | Security and admin actions are persisted in `audit_logs` with IP, browser, and timestamp. |
| NFR-06 | Persistence | Hosted PostgreSQL with Alembic migrations; survives Vercel serverless restarts. |

## 7. Acceptance criteria

- **AC-01 (Auth & JWT):** Register/login returns ≤15-min JWT + `httpOnly` refresh cookie; missing, tampered, or expired tokens return `401`.
- **AC-02 (Refresh & Logout):** Refresh rotates token; logout revokes session so subsequent requests with that token or refresh cookie return `401`.
- **AC-03 (Password & Lockout):** Password change requires current password; 5 failed logins trigger `429` lockout.
- **AC-04 (RBAC & Safety):** Members receive `403` on admin/librarian routes and other members' borrowings; admins cannot change own role or ban another admin; banned users receive `403` on next request.
- **AC-05 (Groups):** Group permissions (`create`, `update`, `assign`) and owner-only actions (rename/delete/manage members) are enforced server-side.
- **AC-06 (Admin & Exports):** Overview stats, user search/filter/detail, ban/unban, moderation, audit log, security view, and filtered CSV exports all function end-to-end.
