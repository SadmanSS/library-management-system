Independent University, Bangladesh  
CSE309 Web Application & Internet  

# Final Project Submission Report

**Submitted by:**  
Name: *Sadman Sakib Shaon*  
Student ID: *2020768*  
Section: *5*    

Project Title: Library Management System (ParadiseBookHub)  
Vercel URL: *https://smart-lm-system.vercel.app/*  
GitHub Repository: *https://github.com/SadmanSS/library-management-system*  

**Submitted To:**  
Sayef Reyadh  
Adjunct Lecturer  
Department of Computer Science & Engineering  
Independent University, Bangladesh  

Semester: Autumn 2026  
Date of Submission: 2026-11-28  

## Table of Contents

- [1. Executive Summary](#1-executive-summary)
- [Part A. Product Requirements (PRD)](#part-a-product-requirements-prd)
- [Part B. Software Requirements (SRS)](#part-b-software-requirements-srs)
- [Part C. Technical Design (TDD)](#part-c-technical-design-tdd)
- [Part D. Evidence: Screenshots of the Running Application](#part-d-evidence-screenshots-of-the-running-application)
- [Part E. Project Management and Conclusion](#part-e-project-management-and-conclusion)

---

## 1. Executive Summary

### 1.1 Project overview
**ParadiseBookHub (Library Management System)** is a full-stack, multi-user web application that enables libraries to manage their book catalogue, track physical copy availability, handle member borrowing and returns, collaborate through shared Reading Groups with fine-grained member permissions, and provide administrators with user, moderation, audit, and security oversight.  
**Stack:** React 19 with TypeScript (Vite), Python FastAPI, SQLAlchemy 2.0 + Alembic on PostgreSQL (Supabase), Argon2 + PyJWT, deployed on Vercel.

### 1.2 What was built since the mid assessment
- **JWT authentication with refresh and logout:** Self-managed Argon2id password hashing with server-side `PASSWORD_PEPPER`, short-lived (15-minute) HS256 access JWTs, rotating `httpOnly` refresh cookies backed by SHA-256 hashed `user_sessions` records, individual session revocation, and authenticated password change.
- **Role-based access control (RBAC):** Centralized permission module (`backend/rbac.py`) enforcing `member`, `librarian`, and `admin` roles, borrowing ownership isolation, Reading Groups with per-member `create`/`update`/`assign` permissions and owner-only controls, plus immediate ban enforcement and admin self-protection.
- **Admin dashboard:** Overview statistics (including 7-day growth), paginated/searchable/filterable user management with detail view, ban/unban with reason, bulk ban/unban, session revocation, book & group content moderation, searchable/filterable activity audit log, security view (failed logins by IP and account), and filtered CSV exports.
- **Audit logging, brute-force protection, and Vercel deployment:** Persistent `audit_logs` table for all security/admin events, 5-attempt login lockout (`429`), restricted `CORSMiddleware`, Alembic migrations, and unified Vercel `vercel.json` configuration.

### 1.3 Live links

| Resource | Link |
|---|---|
| GitHub Repository | *https://github.com/SadmanSS/library-management-system* |
| Vercel Frontend | *https://smart-lm-system.vercel.app* |
| Vercel API | *https://smart-lm-system.vercel.app/api* |
| Live API Docs | *https://smart-lm-system.vercel.app/api/docs* |
| Video Demo | *https://drive.google.com/drive/folders/1vagXCYa16YBuHwpMASk1CzyWo3sg7D8G?usp=sharing* |

*Table 1: Project links (test account user IDs and passwords are provided in the final report submission PDF).*

---

## Part A. Product Requirements (PRD)

### A1. Problem Statement
Libraries and reading communities often rely on disconnected spreadsheets or manual logs to track which books are available, who borrowed which copy, and when items are due. Without centralized tracking, copies are double-issued, overdue items are missed, and members cannot check availability or their own loan history.

When moving a library system online for multiple concurrent users, security and governance become equally critical: members must not read or alter another member's borrowing records, staff and administrators need distinct privileges, shared reading teams need controlled collaboration, and administrators require visibility into suspicious login activity and policy violations.

### A2. Users and Roles

| Role | Who they are | Main tasks | What they must never be able to do |
|---|---|---|---|
| **Visitor** | Unauthenticated user | View landing page, browse public book catalogue, register, or log in | Borrow books, view user profiles/loans, access groups or admin routes |
| **User (`member`)** | Registered library patron | Borrow/return own books, update profile/avatar/password, manage own sessions, create/join Reading Groups | View/return other members' borrowings, create/edit/delete catalogue books, access admin dashboard |
| **Librarian (`librarian`)** | Library staff member | All `member` tasks plus create/edit/delete books with covers, view and process all borrowings/returns | Access admin user management, ban users, view audit logs, or export admin CSVs |
| **Group Member** | User invited to a Reading Group | View group items; perform `create`, `update`, or `assign` actions only if granted | Rename/delete the group, add/remove members, or change member permissions |
| **Group Owner** | Creator of a Reading Group | Full control over their group: rename, delete, add/remove members, toggle `create`/`update`/`assign` flags | Bypass system-wide catalogue or admin RBAC |
| **Admin (`admin`)** | System administrator | View overview stats, manage users/roles, ban/unban, revoke sessions, moderate books/groups, inspect audit logs & security view, export CSVs | Change their own role or ban another administrator |

*Table 2: Users and roles.*

### A3. Goals and Success Measures

| ID | Goal | Measurable Success Criteria |
|---|---|---|
| G-01 | Protect user credentials and sessions | 100% of passwords hashed with Argon2 + env pepper; access JWT lifetime ≤ 15 minutes; revoked/expired tokens return `401` immediately. |
| G-02 | Enforce strict data isolation and RBAC | 0 endpoints allow a `member` to read/modify another user's borrowings or access admin routes (`403` returned). |
| G-03 | Enable controlled team collaboration | Reading Group actions (`create`, `update`, `assign`, `owner`) enforced server-side with `403` on unauthorized attempts. |
| G-04 | Prevent brute-force attacks | Accounts lock for 5 minutes (`429`) after 5 consecutive failed login attempts. |
| G-05 | Provide full administrative oversight | Admin dashboard loads overview stats, paginated users, audit logs, security summary, and filtered CSV exports within 1–2s. |
| G-06 | Persist data across serverless restarts | 100% of records, sessions, groups, and audit logs persist in hosted PostgreSQL (Supabase) across Vercel redeploys. |

*Table 3: Goals and success measures.*

### A4. Scope and Non-Goals
- **In Scope:** Argon2+pepper authentication, short-lived JWTs + rotating `httpOnly` refresh cookies, session listing/revocation, profile & password management, centralized RBAC, book catalogue & atomic borrowing/return, collaborative Reading Groups, full Admin Control Center (stats, users, bans, bulk actions, moderation, audit logs, security view, CSV exports), CORS restriction, `pytest` suite, and Vercel deployment.
- **Out of Scope:** Online payment processing / fine collection (deferred to Future Phase to avoid handling payment card compliance before core security is complete), physical RFID/barcode scanner hardware integration, and external institutional SSO.
- **Assumptions and Constraints:** Modern evergreen browsers with cookies enabled for `httpOnly` refresh tokens; Vercel serverless execution limits require stateless JWT verification + external PostgreSQL persistence.

### A5. User Stories

| ID | User Story | Area |
|---|---|---|
| US-01 | As a Visitor, I want to register and log in with strong password validation so my account is protected. | Authentication |
| US-02 | As a User, I want my session to refresh automatically and be able to change my password or revoke device sessions so stolen tokens cannot persist. | Authentication |
| US-03 | As a Member, I want my borrowing records isolated from other members so my reading history stays private. | RBAC |
| US-04 | As a Member, I want to create Reading Groups and grant members `create`, `update`, or `assign` permissions so we can collaborate safely. | Groups / RBAC |
| US-05 | As a Group Owner, I want only myself to be able to rename, delete, or manage group members so members cannot hijack the group. | Groups / RBAC |
| US-06 | As a Librarian, I want to add, edit, and delete books with cover images and process returns so inventory stays accurate. | Domain / RBAC |
| US-07 | As an Admin, I want to see overview statistics and 7-day growth metrics so I can monitor system health. | Admin |
| US-08 | As an Admin, I want to search, filter, paginate, inspect, ban/unban, and revoke sessions for users so I can enforce policy. | Admin |
| US-09 | As an Admin, I want to moderate books and groups (including bulk delete) and export filtered CSV reports. | Admin |
| US-10 | As an Admin, I want to inspect audit logs and failed-login summaries by IP and account so I can detect attacks. | Admin / Security |

*Table 4: User stories.*

---

## Part B. Software Requirements (SRS)

### B1. Introduction
This Software Requirements Specification defines the verifiable functional, non-functional, permission, and acceptance requirements for ParadiseBookHub. Intended readers include the course instructor, developers, and testers.

| Term | Definition |
|---|---|
| **JWT** | JSON Web Token (RFC 7519) signed with HS256 containing `sub`, `role`, `sid`, `iat`, and `exp`. |
| **Access Token** | Short-lived (≤ 15 min) Bearer JWT sent in `Authorization` headers to authorize API requests. |
| **Refresh Token** | Cryptographically random token stored in an `httpOnly` cookie and SHA-256 hashed in `user_sessions`, rotated on each refresh. |
| **RBAC** | Role-Based Access Control enforced via centralized permission constants in `backend/rbac.py`. |
| **Role** | User's system-wide access tier (`member`, `librarian`, or `admin`). |
| **Permission** | Granular capability constant (e.g., `book:create`, `admin:user_ban`) or group flag (`can_create`, `can_update`, `can_assign`). |
| **Audit Log** | Immutable database record in `audit_logs` capturing security and admin events with IP, browser, and timestamp. |

*References:* RFC 7519 (JWT), OWASP ASVS v4.0 (Authentication & Session Management), FastAPI & SQLAlchemy 2.0 documentation.

### B2. Functional Requirements

#### Authentication (`FR-AUTH`)

| ID | Requirement |
|---|---|
| FR-AUTH-01 | The system shall allow new users to register with email, full name, phone, and a password of at least 8 characters containing letters and numbers. |
| FR-AUTH-02 | The system shall hash passwords using Argon2id combined with a server-side `PASSWORD_PEPPER` environment variable. |
| FR-AUTH-03 | The system shall issue signed HS256 JWT access tokens with a lifetime of 15 minutes or less containing `sub` (user ID), `role`, and `sid` (session ID). |
| FR-AUTH-04 | The system shall reject missing, invalid, tampered, expired, or session-revoked access tokens with `401 Unauthorized`. |
| FR-AUTH-05 | The system shall issue an `httpOnly` refresh cookie (`lms_refresh_token`) stored as a SHA-256 hash in `user_sessions` and rotate it on `POST /api/auth/refresh`. |
| FR-AUTH-06 | The system shall allow users to list active sessions, revoke a specific session (`DELETE /api/auth/me/sessions/{id}`), or log out (`local`, `others`, `global`). |
| FR-AUTH-07 | The system shall lock an account for 5 minutes (`429 Too Many Requests`) after 5 consecutive failed login attempts. |
| FR-AUTH-08 | The system shall allow authenticated users to update their profile (`full_name`, `phone`, `avatar_url`) and change their password after verifying the current password. |

*Table 5: Authentication requirements.*

#### RBAC & Groups (`FR-RBAC`)

| ID | Requirement |
|---|---|
| FR-RBAC-01 | The system shall store user roles (`member`, `librarian`, `admin`) in PostgreSQL and enforce all permissions via `backend/rbac.py`. |
| FR-RBAC-02 | The system shall restrict `member` users to reading and returning only their own borrowing records, returning `403 Forbidden` for other users' records. |
| FR-RBAC-03 | The system shall allow users to create Reading Groups and allow only the group owner to rename, delete, or manage group members and permissions. |
| FR-RBAC-04 | The system shall enforce per-member group permissions (`can_create`, `can_update`, `can_assign`) on group items, returning `403 Forbidden` when missing. |
| FR-RBAC-05 | The system shall prevent an admin from changing their own role (`400`) or banning another admin (`400`). |
| FR-RBAC-06 | The system shall reject any request from a banned user on the very next API call with `403 Forbidden`. |

*Table 6: RBAC and group requirements.*

#### Admin Dashboard (`FR-ADM`)

| ID | Requirement |
|---|---|
| FR-ADM-01 | The system shall provide overview statistics for total users, banned users, books, borrowings, groups, and 7-day additions. |
| FR-ADM-02 | The system shall provide a paginated user list with search (`q`), role filter, and status filter (`active`/`banned`), plus a user detail view with borrowings, groups, sessions, and recent activity. |
| FR-ADM-03 | The system shall allow admins to change user roles, ban/unban users with a reason, bulk ban/unban users, and revoke a user's active sessions. |
| FR-ADM-04 | The system shall allow admins to list and filter books and groups and delete one or many items in bulk. |
| FR-ADM-05 | The system shall record and display searchable, filterable audit logs (`login`, `failed_login`, `logout`, `password_change`, `role_change`, `ban`, `unban`, `delete`, `export`) with IP, browser, and timestamp. |
| FR-ADM-06 | The system shall provide a security summary of failed logins by IP and by account, and CSV exports for users, records, and activity respecting active filters. |

*Table 7: Admin dashboard requirements.*

#### Domain Features (`FR-DOMAIN`)

| ID | Requirement |
|---|---|
| FR-DOMAIN-01 | The system shall allow authorized staff (`librarian`, `admin`) to create, update, and delete books with cover images while enforcing unique ISBNs and valid copy counts. |
| FR-DOMAIN-02 | The system shall atomically decrement `available_copies` when borrowing a book (`409` if 0 available) and restore it when returned (`409` if already returned). |

*Table 8: Domain requirements.*

### B3. Non-Functional Requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Security | Secrets (`JWT_SECRET`, `PASSWORD_PEPPER`, `DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`) live only in environment variables; generic errors on login failures. |
| NFR-02 | Performance | User and audit log endpoints paginate results (`page_size` ≤ 100) and respond within 1s under normal load. |
| NFR-03 | Usability | Responsive React UI with loading, empty, success, and error states; no guest-content flash during session restore. |
| NFR-04 | Reliability | All data persists in hosted PostgreSQL across Vercel serverless restarts. |
| NFR-05 | Maintainability | Single centralized RBAC module (`backend/rbac.py`) and automated `pytest` security/RBAC test suite. |

*Table 9: Non-functional requirements.*

### B4. Roles and Permission Matrix

| Endpoint Group | Visitor | Member | Librarian | Group Member | Group Owner | Admin |
|---|---|---|---|---|---|---|
| Public Catalogue (`GET /api/books*`) | Yes | Yes | Yes | Yes | Yes | Yes |
| Auth & Profile (`/api/auth/me*`, `change-password`, `sessions`) | No | Own | Own | Own | Own | Own |
| Borrowings (`GET/POST /api/borrowings*`) | No | Own | Yes | Own | Own | Yes |
| Book Management (`POST/PUT/DELETE /api/books*`) | No | No | Yes | No | No | Yes |
| Reading Groups (`GET/POST /api/groups`, items) | No | Yes | Yes | Permitted | Yes | Yes |
| Group Owner Actions (rename, delete, members) | No | No | No | No | Yes | No (unless owner) |
| Admin Dashboard (`/api/admin/*`) | No | No | No | No | No | Yes |

*Table 10: Endpoint groups by roles.*

| Group Permission | Allowed Action |
|---|---|
| `can_create` | Add books to the group's shared reading list (`POST /api/groups/{id}/items`) |
| `can_update` | Update item notes/status (`PATCH /api/groups/{id}/items/{item_id}`) or delete own items |
| `can_assign` | Assign reading items to group members (`PATCH /api/groups/{id}/items/{item_id}/assign`) |
| **Owner only** | Rename/update group, delete group, add/remove members, modify member permissions |

*Table 11: Group permissions.*

| Admin Rule | Enforcement |
|---|---|
| Change own role | Rejected with `400 Bad Request` (`You cannot change your own role`) |
| Ban another admin | Rejected with `400 Bad Request` (`You cannot ban another admin`) |
| Banned user next request | Rejected with `403 Forbidden` and all active sessions revoked |
| System admin inside a group | No automatic group-member privileges unless owner/member; can moderate/delete groups via Admin Content Moderation |

*Table 12: Admin safety rules.*

### B5. Use Cases

```mermaid
flowchart LR
    Visitor((Visitor)) --> UC1[UC-01: Register & Login]
    User((User / Member)) --> UC2[UC-02: Refresh & Revoke Session]
    User --> UC3[UC-03: Change Password]
    User --> UC4[UC-04: Borrow & Return Book]
    User --> UC5[UC-05: Collaborate in Reading Group]
    Admin((Admin)) --> UC6[UC-06: Manage Users & Ban]
    Admin --> UC7[UC-07: Moderate Content & Export CSV]
    Admin --> UC8[UC-08: Inspect Audit Log & Security]
```

*Figure 1: Use case diagram.*

| ID | Use Case | Actor | Preconditions | Main Flow Summary | Error Flows & Status Codes | Postconditions |
|---|---|---|---|---|---|---|
| UC-01 | Log in & refresh | User | Registered account | 1. Submit credentials to `/api/auth/login`. 2. Verify Argon2+pepper. 3. Issue 15m JWT + `httpOnly` cookie. 4. On `401`, `/api/auth/refresh` rotates cookie and returns new JWT. | Wrong password: `401` + `failed_login` log; 5 failures: `429` lockout; Banned: `403`. | Active session in `user_sessions` + `login` audit log. |
| UC-02 | Create borrowing record | Member | Book has `available_copies > 0` | 1. Submit borrow form. 2. Backend locks book row, decrements `available_copies`, creates `active` borrowing for `auth_user_id`. | Unauthenticated: `401`; No copies: `409`; Accessing another's borrowing: `403`. | Borrowing saved; `available_copies` decremented. |
| UC-03 | Change member permissions | Group Owner | Owner of group | 1. Owner opens group on `/groups`. 2. Toggles `can_create`, `can_update`, `can_assign` for a member (`PATCH /api/groups/{id}/members/{uid}`). | Non-owner caller: `403`; Member not found: `404`. | Member permissions updated in `group_members`. |
| UC-04 | Denied RBAC action | Member | Logged in as `member` | 1. Member requests `/api/admin/stats` or another user's borrowing or unauthorized group update. 2. `rbac.py` rejects request. | Returns `403 Forbidden` with generic permission message. | No state modified. |
| UC-05 | Ban a user | Admin | Logged in as `admin` | 1. Admin clicks Ban on `/admin/users`, enters reason. 2. Backend sets `is_banned=True`, revokes all user sessions, logs `ban`. | Banning self or another admin: `400`; Target not found: `404`. | User blocked on next request (`403`). |
| UC-06 | Read audit log & export CSV | Admin | Logged in as `admin` | 1. Admin filters `/admin/users` Audit Log tab by event/search. 2. Clicks Export CSV (`/api/admin/export/activity`). | Non-admin: `403`. | Filtered CSV downloaded; `export` event logged. |

*Table 13: Use case descriptions.*

### B6. Acceptance Criteria

| ID | Requirement | Given / When / Then |
|---|---|---|
| AC-01 | FR-AUTH-04 | **Given** an expired or tampered JWT, **When** calling `/api/auth/me`, **Then** the API returns `401 Unauthorized`. |
| AC-02 | FR-AUTH-05 | **Given** a valid refresh cookie, **When** calling `/api/auth/refresh`, **Then** a new JWT and rotated cookie are returned; after logout, refresh returns `401`. |
| AC-03 | FR-RBAC-02 | **Given** Member A and Member B, **When** Member A requests Member B's borrowing, **Then** the API returns `403 Forbidden`. |
| AC-04 | FR-RBAC-04 | **Given** a group member with `can_update=False`, **When** updating a group book item, **Then** the API returns `403 Forbidden`. |
| AC-05 | FR-RBAC-06 | **Given** a banned user with an existing JWT, **When** making their next request, **Then** the API returns `403 Forbidden`. |
| AC-06 | FR-RBAC-05 | **Given** Admin 1 and Admin 2, **When** Admin 1 tries to ban Admin 2 or change Admin 1's own role, **Then** the API returns `400 Bad Request`. |

*Table 14: Acceptance criteria.*

### B7. Traceability Matrix

| Requirement ID | Endpoint / Screen | Automated Test (`pytest`) | Screenshot |
|---|---|---|---|
| FR-AUTH-01–04 | `POST /api/auth/register`, `login`, `GET /api/auth/me` | `test_register_login_jwt_and_token_rejection` | S1, S7 |
| FR-AUTH-05–06 | `POST /api/auth/refresh`, `logout`, `DELETE /api/auth/me/sessions/{id}` | `test_refresh_rotation_and_logout_revocation` | S4, S8 |
| FR-AUTH-07–08 | `POST /api/auth/change-password`, `PUT /api/auth/me` | `test_change_password_and_bruteforce_lockout` | S3 |
| FR-RBAC-01, 02, 05, 06 | `backend/rbac.py`, `/api/borrowings/*`, `/api/admin/users/*` | `test_rbac_admin_guards_and_ban_enforcement`, `test_borrowings.py` | S2, S6, S9 |
| FR-RBAC-03–04 | `/api/groups/*`, `/groups` | `test_group_fine_grained_permissions` | S5 |
| FR-ADM-01–06 | `/api/admin/*`, `/admin`, `/admin/users` | `test_rbac_admin_guards_and_ban_enforcement` | S10–S17 |
| FR-DOMAIN-01–02 | `/api/books/*`, `/api/borrowings/*` | `test_books.py`, `test_borrowings.py` | S2 |

*Table 15: Traceability matrix.*

---

## Part C. Technical Design (TDD)

### C1. Technology Stack

| Component | Technology | Version | Reason for Choosing |
|---|---|---|---|
| Frontend | React + TypeScript + Vite | React 19.3, TS 6.0, Vite 8.3 | Strong typing, fast builds, clean SPA routing |
| Backend | Python + FastAPI | Python 3.13+, FastAPI 0.143 | Automatic OpenAPI docs, Pydantic validation, dependency injection |
| Database | PostgreSQL (Supabase) | Managed Postgres | Persistent ACID relational storage for Vercel serverless |
| ORM & Migrations | SQLAlchemy + Alembic | SQLAlchemy 2.0.44, Alembic 1.17.1 | Type-safe models and repeatable schema migrations |
| Password Hashing | `argon2-cffi` | 25.1.0 | Memory-hard Argon2id hashing resistant to GPU cracking |
| JWT Library | `PyJWT` | 2.15.1 | Lightweight HS256 JWT encoding and verification |
| Testing | `pytest` + `TestClient` | pytest 8.4.2 | Fast in-memory SQLite API and RBAC integration tests |
| Hosting | Vercel | `vercel.json` | Unified frontend + FastAPI serverless deployment |

*Table 16: Technology stack.*

### C2. System Architecture

```mermaid
flowchart LR
    Browser[User Browser] -->|1. HTTPS + Authorization Bearer JWT + httpOnly Cookie| VFront[Vercel Frontend - React/Vite]
    VFront -->|2. /api/* Rewrite| VApi[Vercel API - FastAPI]
    VApi -->|3. Verify JWT, Session & Ban| Auth[auth.py & rbac.py]
    Auth -->|4. Parameterized Queries| DB[(Supabase PostgreSQL)]
    Auth -->|5. Write Security Events| Audit[(audit_logs Table)]
```

*Figure 2: System architecture.*

1. **Arrow 1:** The browser sends HTTPS requests carrying the short-lived JWT in the `Authorization: Bearer` header and the `httpOnly` `lms_refresh_token` cookie automatically.
2. **Arrow 2:** Vercel routes `/api/*` requests directly to the FastAPI backend service while serving the React SPA for all other paths.
3. **Arrow 3:** `auth.py` decodes the HS256 JWT, confirms the session is not revoked in `user_sessions`, confirms the user is not banned, and `rbac.py` checks role/group permissions.
4. **Arrow 4 & 5:** Services execute parameterized SQLAlchemy queries against PostgreSQL and persist security/admin actions into `audit_logs`.

### C3. Backend and Frontend Structure

```text
backend/
├── main.py                # FastAPI app, CORSMiddleware, routers, SPA fallback
├── auth.py                # Argon2+pepper, JWT encode/decode, get_current_profile
├── rbac.py                # Permissions constants, require_permission, ensure_group_permission
├── models.py              # SQLAlchemy ORM models
├── schemas.py             # Pydantic schemas
├── database.py            # SQLAlchemy engine & get_session
├── routers/               # auth.py, admin.py, books.py, borrowings.py, groups.py, health.py, schedule.py
├── services/              # auth_service, admin_service, audit_service, group_service, book_service, borrowing_service
├── migrations/versions/   # Alembic migration scripts
└── tests/                 # pytest test files
```

```text
frontend/src/
├── App.tsx                # Client-side router, route guards, authLoading & auth-expired listener
├── types.ts               # TypeScript domain, group, and admin types
├── services/api.ts        # Fetch client with httpOnly credentials & automatic 401 refresh
├── components/
│   ├── layout/            # Navbar (role-based links), Footer
│   ├── auth/              # AuthModal
│   ├── books/             # BookCard, BookGrid, CoverImage
│   └── ui/                # FormField, Icons, StateMessage
└── pages/
    ├── Groups.tsx         # Reading Groups & member permissions UI
    ├── Admin/             # Home.tsx (stats), Users.tsx (users, moderation, audit, security, CSV)
    └── Member/            # Home.tsx, Profile.tsx (profile, password change, sessions), BorrowBook, ReturnBook
```

### C4. Data Model

```mermaid
erDiagram
    PROFILES ||--o{ USER_SESSIONS : has
    PROFILES ||--o{ GROUPS : owns
    PROFILES ||--o{ GROUP_MEMBERS : joins
    GROUPS ||--o{ GROUP_MEMBERS : has
    GROUPS ||--o{ GROUP_BOOKS : contains
    BOOKS ||--o{ GROUP_BOOKS : referenced_in
    BOOKS ||--o{ BORROWINGS : loaned_in
    PROFILES ||--o{ AUDIT_LOGS : triggers
```

*Figure 3: Entity-Relationship diagram.*

- **`profiles`:** `auth_user_id` (PK, `varchar(128)`), `email` (unique), `full_name`, `phone`, `avatar_url`, `role` (`member`/`librarian`/`admin`), `password_hash`, `is_banned` (bool), `ban_reason`, `banned_at`, `failed_login_attempts`, `locked_until`, `created_at`, `updated_at`.
- **`user_sessions`:** `id` (PK, UUID), `user_id` (FK → `profiles`), `refresh_token_hash` (unique SHA-256), `device_name`, `device_type`, `browser`, `os`, `ip_address`, `created_at`, `last_active_at`, `expires_at`, `revoked_at`.
- **`groups`:** `id` (PK), `name`, `description`, `owner_id` (FK → `profiles`), `created_at`, `updated_at`.
- **`group_members`:** `id` (PK), `group_id` (FK → `groups`), `user_id` (FK → `profiles`), `can_create`, `can_update`, `can_assign`, `joined_at`, `UniqueConstraint(group_id, user_id)`.
- **`group_books`:** `id` (PK), `group_id` (FK), `book_id` (FK → `books`), `notes`, `status`, `created_by_id` (FK), `assigned_to_id` (FK).
- **`audit_logs`:** `id` (PK), `event_type` (indexed), `actor_id` (indexed), `actor_email`, `target_type`, `target_id`, `ip_address` (indexed), `browser`, `details`, `created_at` (indexed).
- **`books` & `borrowings`:** Core catalogue and loan tables with `CheckConstraint` invariants (`available_copies <= total_copies`, `status IN ('active', 'returned')`).

### C5. API Design
All API routes use the `/api` prefix and return JSON `{"detail": "..."}` on errors (or `text/csv` for export endpoints).

| Method & Path | Auth | Required Role / Permission | Success / Errors |
|---|---|---|---|
| `POST /api/auth/register`, `login` | No | Guest | `201`/`200`; `400`, `401`, `403`, `409`, `429` |
| `POST /api/auth/refresh`, `logout` | Cookie / Bearer | Any | `200`; `401`, `403` |
| `GET/PUT /api/auth/me`, `change-password`, `sessions` | Bearer | Authenticated | `200`; `400`, `401`, `403`, `404` |
| `GET/POST /api/books*`, `PUT/DELETE /api/books/{id}` | GET: Public; Write: Bearer | `book:create`, `book:update`, `book:delete` | `200`/`201`/`204`; `401`, `403`, `409` |
| `GET/POST /api/borrowings*`, `POST .../return` | Bearer | Own (`member`) or `librarian`/`admin` | `200`/`201`; `401`, `403`, `404`, `409` |
| `/api/groups*` | Bearer | `group:access` + owner/member flags | `200`/`201`/`204`; `401`, `403`, `404`, `409` |
| `/api/admin/*` | Bearer | `admin` (`Permissions.ADMIN_*`) | `200`/`204`; `400`, `401`, `403`, `404` |

*Table 17: API endpoints.*

### C6. JWT Authentication Design

```mermaid
sequenceDiagram
    actor U as User
    participant FE as React Frontend
    participant API as FastAPI Backend
    participant DB as PostgreSQL

    U->>FE: Login
    FE->>API: POST /api/auth/login
    API->>DB: Verify Argon2+pepper, create user_sessions row
    API-->>FE: 15m JWT + httpOnly lms_refresh_token cookie
    FE->>API: GET /api/auth/me (Authorization: Bearer JWT)
    API-->>FE: 401 (if expired)
    FE->>API: POST /api/auth/refresh (httpOnly cookie)
    API->>DB: Check not revoked & rotate refresh_token_hash
    API-->>FE: New 15m JWT + new httpOnly cookie
    FE->>API: POST /api/auth/logout
    API->>DB: Set revoked_at on session
    Note over API,DB: Reuse of old refresh token or revoked JWT returns 401
```

*Figure 4: JWT login, expiry, refresh, and logout sequence.*

| Claim | Value | Purpose |
|---|---|---|
| `sub` | `profile.auth_user_id` | Identifies the authenticated user |
| `role` | `member` / `librarian` / `admin` | Role embedded at token issuance |
| `sid` | `user_sessions.id` | Enables immediate server-side session revocation check |
| `type` | `"access"` | Prevents refresh/other tokens from being used as access tokens |
| `iat` / `exp` | Unix timestamps | 15-minute maximum lifetime (`ACCESS_TOKEN_EXPIRE_MINUTES`) |

*Table 18: JWT access token claims.*

- **Storage & XSS/CSRF:** Refresh tokens are stored in `httpOnly`, `SameSite=Lax`, `path=/api/auth` cookies (`Secure` in HTTPS/Vercel) so JavaScript cannot read them (mitigating XSS), while `SameSite=Lax` mitigates CSRF. Access tokens are short-lived (15 min) in `localStorage` and cleared on logout/401-refresh failure.

### C7. RBAC Design

```mermaid
flowchart LR
    Req[Incoming Request] --> JWT[Decode JWT]
    JWT --> User[Load Profile]
    User --> Ban{is_banned?}
    Ban -- Yes --> R403[403 Forbidden]
    Ban -- No --> Sess{Session active?}
    Sess -- No --> R401[401 Unauthorized]
    Sess -- Yes --> Perm[require_permission / Group Check]
    Perm -- Denied --> R403
    Perm -- Allowed --> Handler[Endpoint Handler]
```

*Figure 5: Request authorization flow.*

Reusable permission check in `backend/rbac.py`:
```python
def require_permission(permission: str) -> Callable:
    """FastAPI dependency enforcing that the current user's role grants `permission`."""
    def dependency(profile: Profile = Depends(get_current_profile)) -> Profile:
        if not has_permission(profile.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return profile
    return dependency
```

Ownership in `borrowing_service.list_borrowings` filters queries directly by `Borrowing.user_id == profile.auth_user_id` for `member` users, and `ensure_group_permission` enforces `owner`, `create`, `update`, and `assign` checks on every group operation.

### C8. Admin Dashboard Design
- **`/admin` (`AdminHome`):** Calls `GET /api/admin/stats` to show totals and 7-day metrics.
- **`/admin/users` (`Admin`):**
  - **Users tab:** `GET /api/admin/users` (search, role/status filters, pagination), `GET /api/admin/users/{id}` (detail drawer), `PATCH .../role`, `POST .../ban`, `unban`, `revoke-sessions`, `bulk-ban`, `bulk-unban`, and `GET /api/admin/export/users`. Bulk actions report `{updated: N}` after skipping self and admin accounts.
  - **Content Moderation tab:** `GET /api/admin/records`, single & bulk delete for books and groups, `GET /api/admin/export/records`.
  - **Audit Log & Security tabs:** `GET /api/admin/audit-logs`, `GET /api/admin/security`, and `GET /api/admin/export/activity`.

### C9. Security Design and Threats

| Threat | Defence | Module / File |
|---|---|---|
| Password DB leak | Argon2id + env `PASSWORD_PEPPER` | `backend/auth.py` |
| Stolen access token | 15-min TTL + `sid` revocation check | `backend/auth.py` |
| Stolen refresh token | `httpOnly` cookie + SHA-256 hash + rotation | `backend/services/auth_service.py` |
| Brute-force login | 5-attempt lockout (`429`) + audit logging | `backend/services/auth_service.py` |
| Privilege escalation / IDOR | Centralized `rbac.py` + ownership filtering | `backend/rbac.py`, `borrowing_service.py` |
| CORS misuse | `CORSMiddleware` restricted to `CORS_ORIGINS` | `backend/main.py` |
| Secrets in repo | `.env` gitignored; only `.env.example` committed | `backend/.env.example`, `.gitignore` |
| SQL injection | Parameterized SQLAlchemy ORM queries | `backend/services/*.py` |

*Table 19: Security threats and defences.*

### C10. Deployment on Vercel
`vercel.json` configures both `frontend` (Vite build → `dist/`) and `backend` (FastAPI), rewriting `/api/*`, `/docs`, `/redoc`, and `/openapi.json` to `backend`, and all other routes to `frontend/index.html` for SPA reload support.

| Environment Variable | Purpose |
|---|---|
| `DATABASE_URL` | Hosted Supabase PostgreSQL connection string |
| `JWT_SECRET` | Secret key for signing HS256 access JWTs |
| `PASSWORD_PEPPER` | Server-side pepper appended before Argon2 hashing |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access JWT lifetime (`15`) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh session lifetime (`7`) |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET` | Supabase Storage for cover/avatar uploads |
| `INITIAL_ADMIN_EMAIL` | Email promoted to `admin` on initial registration |

*Table 20: Environment variables (values stored only in Vercel / local `.env`).*

### C11. Testing
Run automated tests from `backend/`: `python -m pytest` (uses in-memory SQLite + FastAPI `TestClient`).

| Test File / Function | Requirement Checked | Result |
|---|---|---|
| `test_books.py` (5 tests) | Book CRUD, duplicate ISBN `409`, copy validation | Passed (5/5) |
| `test_borrowings.py` (8 tests) | Atomic borrow/return, stock exhaustion `409`, duplicate return `409` | Passed (8/8) |
| `test_schedule.py` (2 tests) | Library schedule read/update | Passed (2/2) |
| `test_register_login_jwt_and_token_rejection` | Signup/login JWT, `401` on missing/tampered/expired JWT, profile persistence | Passed |
| `test_refresh_rotation_and_logout_revocation` | Refresh rotation + logout session invalidation (`401`) | Passed |
| `test_change_password_and_bruteforce_lockout` | Current-password verification + 5-attempt `429` lockout | Passed |
| `test_rbac_admin_guards_and_ban_enforcement` | Member `403` on admin, no self-role-change, no ban-admin, immediate ban `403` | Passed |
| `test_group_fine_grained_permissions` | Owner-only rename vs. member `can_create` / `can_update` enforcement | Passed |

*Table 21: Automated test results (20 passed in 2.87s).*

---

## Part D. Evidence: Screenshots of the Running Application

### D1. User Side
- **S1 — Login page (`FR-AUTH-01`):**  
  ![S1: Login page](screenshots/S1.png)
- **S2 — Member borrowing history (`FR-RBAC-02`):**  
  ![S2: Member borrowing history](screenshots/S2.png)
- **S3 — Profile & Change Password (`FR-AUTH-08`):**  
  ![S3: Profile and Change Password](screenshots/S3.png)
- **S4 — Active sessions list (`FR-AUTH-06`):**  
  ![S4: Active sessions list](screenshots/S4.png)
- **S5 — Reading Groups (`FR-RBAC-03`, `FR-RBAC-04`):**  
  ![S5: Reading Groups](screenshots/S5.png)
- **S6 — RBAC Denied on `/admin` (`FR-RBAC-01`):**  
  ![S6: RBAC Denied](screenshots/S6.png)

### D2. Security Behaviour
- **S7 — `401 Unauthorized` on invalid/expired JWT (`FR-AUTH-04`):**  
  ![S7: 401 on invalid token](screenshots/S7.png)
- **S8 — `200 OK` token refresh (`FR-AUTH-05`):**  
  ![S8: Token refresh](screenshots/S8.png)
- **S9 — Banned user rejected on login (`FR-RBAC-06`):**  
  ![S9: Banned user rejected](screenshots/S9.png)

### D3. Admin Dashboard
- **S10 — Overview statistics (`FR-ADM-01`):**  
  ![S10: Admin overview statistics](screenshots/S10.png)
- **S11 — Users list with search, filters & pagination (`FR-ADM-02`):**  
  ![S11: Admin users list](screenshots/S11.png)
- **S12 — User detail panel (`FR-ADM-02`):**  
  ![S12: User detail panel](screenshots/S12.png)
- **S13 — Banned user state (`FR-ADM-03`):**  
  ![S13: Banned user state](screenshots/S13.png)
- **S14 — Content Moderation tab (`FR-ADM-04`):**  
  ![S14: Content moderation](screenshots/S14.png)
- **S15 — Audit Log tab (`FR-ADM-05`):**  
  ![S15: Audit log](screenshots/S15.png)
- **S16 — Security View tab (`FR-ADM-06`):**  
  ![S16: Security view](screenshots/S16.png)
- **S17 — CSV Export & Audit Log `[export]` (`FR-ADM-06`):**  
  ![S17: CSV Export](screenshots/S17.png)

### D4. Deployment
- **S18 — Vercel frontend production deployment and domain:**  
  ![S18: Vercel production deployment](screenshots/S18.png)
- **S19 — Vercel backend environment variable names (values hidden):**  
  ![S19: Vercel environment variables](screenshots/S19.png)
- **S20 — Live `/api/docs` OpenAPI documentation page:**  
  ![S20: Swagger API Docs](screenshots/S20.png)

### D5. Tests
- **S21 — Automated `pytest` output (`20 passed in 2.91s`):**  
  ![S21: pytest results](screenshots/S21.png)

---

## Part E. Project Management and Conclusion

### E1. How to Run and Test
1. **Prerequisites:** Python 3.13+, Node.js 18+, PostgreSQL database.
2. **Backend setup:**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env   # Fill in DATABASE_URL, JWT_SECRET, PASSWORD_PEPPER, CORS_ORIGINS, etc.
   alembic upgrade head
   python -m uvicorn main:app --reload --port 8000
   ```
3. **Frontend setup:**
   ```powershell
   cd frontend
   npm install
   npm run build
   npm run preview
   ```
4. **Run automated tests:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pytest
   ```
5. **Test accounts:** Log in with the `admin` and `member` demo accounts (user IDs and passwords are provided in the PDF report Appendix only, never in this repository).

### E2. GitHub Work
*(Update with your final commit/PR links before submission.)*

| Feature Area | Commit / PR | What it delivered |
|---|---|---|
| Core MVP Catalogue & Borrowings | Initial commits | Book CRUD, cover uploads, atomic borrowings/returns |
| JWT Auth & Sessions | Security upgrade | Argon2+pepper, 15m JWT, rotating `httpOnly` cookies, password change, lockout |
| Centralized RBAC & Groups | RBAC & Groups | `backend/rbac.py`, Reading Groups with `create`/`update`/`assign` & owner controls |
| Admin Control Center & Tests | Admin & Tests | Overview stats, user/ban/bulk actions, moderation, audit log, security view, CSV, `pytest` |

*Table 22: GitHub work summary.*

### E3. Limitations
- Existing legacy Supabase Auth accounts without a local `password_hash` require one successful login while `SUPABASE_URL` is configured to migrate their Argon2 hash locally.
- Account lockout is per-email (`failed_login_attempts` on `profiles`) rather than distributed IP-rate-limiting across multiple serverless instances.
- Fine calculation and online payment checkout are intentionally deferred to the Future Phase.

### E4. Future Work
1. **IP-based distributed rate limiting (Redis/Upstash):** Protect against credential stuffing across multiple accounts from a single IP.
2. **Fine calculation & hosted payment checkout:** Add configurable overdue fines and verified webhook-based payment receipts.
3. **Email notifications:** Automated due-date reminders and ban/password-change security alerts.

### E5. Sources, Libraries and Tools

| Name | Version / Link | Purpose |
|---|---|---|
| React & TypeScript | 19.3.1 / 6.0.2 | Frontend UI and static typing |
| FastAPI | 0.143.0 | Backend REST API and OpenAPI docs |
| SQLAlchemy & Alembic | 2.0.44 / 1.17.1 | ORM and PostgreSQL schema migrations |
| `PyJWT` & `argon2-cffi` | 2.15.1 / 25.1.0 | HS256 JWT tokens and Argon2id password hashing |
| `pytest` | 8.4.2 | Automated API, auth, and RBAC tests |
| Antigravity AI Assistant | — | Assisted with security architecture, RBAC/group/admin implementation, and test/doc updates; all code and tests were verified locally with `pytest` and `vite build`. |

*Table 23: Sources, libraries, and tools.*
