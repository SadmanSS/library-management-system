# Technical Design Document (TDD) — Library Management System

| Field | Value |
|---|---|
| Product | Library Management System — ParadiseBookHub |
| Version | MVP + Beta + Future Phase |
| Status | Implemented (MVP + Beta) |
| Related documents | `PRD.md`, `SRS.md` |

## 1. Overview

- **MVP:** Book catalogue CRUD with cover uploads, atomic borrowing/return tracking, React/TypeScript UI, and FastAPI REST API.
- **Beta:** Self-managed Argon2+pepper authentication, short-lived HS256 JWTs, rotating `httpOnly` refresh cookies backed by `user_sessions`, centralized RBAC (`rbac.py`), collaborative Reading Groups (`groups`, `group_members`, `group_books`), Admin Control Center with `audit_logs`, security view, and CSV exports, deployed on Vercel with Supabase PostgreSQL.
- **Future Phase:** Optional fine records and hosted payment-provider integration.

## 2. Technology stack

| Layer | Choice | Purpose |
|---|---|---|
| Frontend | React 19 + TypeScript + Vite | SPA UI, route guards, token auto-refresh, Reading Groups & Admin Control Center |
| Backend API | Python + FastAPI | REST endpoints, Pydantic validation, OpenAPI (`/api/docs`, `/docs`) |
| Password Hashing | `argon2-cffi` + `PASSWORD_PEPPER` | Salted Argon2id hashing with server-side pepper |
| Tokens | `PyJWT` (HS256, ≤15m TTL) + `httpOnly` cookie | Stateless access JWTs + rotating hashed refresh tokens |
| ORM & Migrations | SQLAlchemy 2.0 + Alembic | Models, atomic transactions, versioned schema migrations |
| Production Database | Hosted PostgreSQL (Supabase) | Persistent relational storage |
| Object Storage | Supabase Storage | Book covers and user avatars (server-side service role key) |
| Hosting | Vercel (`vercel.json`) | Unified frontend + FastAPI backend deployment with SPA fallback |

## 3. Architecture

```mermaid
flowchart TD
    User[Member / Librarian / Admin] --> Browser[React + TypeScript]
    Browser -->|HTTPS / JSON + httpOnly Cookie| API[FastAPI Routers]
    API --> CORS[CORSMiddleware]
    CORS --> Auth[JWT Verification & Session/Ban Check - auth.py]
    Auth --> RBAC[Centralized Permissions - rbac.py]
    RBAC --> Service[Service Layer & Audit Logging]
    Service --> DB[(PostgreSQL via SQLAlchemy)]
```

### 3.1 Authentication & Refresh Flow

```mermaid
sequenceDiagram
    actor U as User
    participant UI as React API Client
    participant API as FastAPI Auth
    participant DB as PostgreSQL

    U->>UI: Submit email + password
    UI->>API: POST /api/auth/login
    API->>DB: Verify Argon2+pepper hash & check lockout/ban
    API->>DB: Create UserSessionRecord (sha256 refresh hash)
    API-->>UI: 200 OK (15m JWT + httpOnly lms_refresh_token cookie)
    Note over UI,API: When JWT expires (401)
    UI->>API: POST /api/auth/refresh (with cookie)
    API->>DB: Validate & rotate refresh_token_hash
    API-->>UI: 200 OK (New 15m JWT + rotated cookie)
```

## 4. Repository structure

```text
library-management-system/
├── docs/
│   ├── PRD.md
│   ├── SRS.md
│   └── TDD.md
├── frontend/
│   ├── vite.config.ts            # /api proxy with VITE_API_TARGET support
│   └── src/
│       ├── pages/
│       │   ├── Groups.tsx        # Shared Reading Groups UI
│       │   ├── Admin/Home.tsx    # Admin overview stats + navigation
│       │   ├── Admin/Users.tsx   # Users, Moderation, Audit Log, Security, CSV
│       │   └── Member/Profile.tsx# Profile, Change Password, Active Sessions
│       ├── services/api.ts       # Fetch wrapper with auto-refresh on 401
│       ├── types.ts
│       └── App.tsx               # Route guards & auth-expired handling
├── backend/
│   ├── auth.py                   # Argon2+pepper, JWT encode/decode, session & ban check
│   ├── rbac.py                   # Permissions constants, require_permission, group RBAC
│   ├── models.py                 # Profile, UserSessionRecord, Book, Borrowing, Group*, AuditLog
│   ├── schemas.py                # Pydantic request/response schemas
│   ├── database.py               # SQLAlchemy engine & session dependency
│   ├── main.py                   # FastAPI app, CORSMiddleware, routers, SPA fallback
│   ├── routers/                  # auth, admin, books, borrowings, groups, health, schedule
│   ├── services/                 # auth_service, admin_service, audit_service, group_service, ...
│   ├── migrations/versions/      # Alembic migrations (including 20261128_01)
│   ├── tests/                    # pytest suite (test_books, test_borrowings, test_schedule, test_security_rbac)
│   ├── requirements.txt
│   └── .env.example
└── vercel.json
```

## 5. Data model

| Entity | Table | Key fields |
|---|---|---|
| `Profile` | `profiles` | `auth_user_id` (PK), `email` (unique), `full_name`, `phone`, `avatar_url`, `role`, `password_hash`, `is_banned`, `ban_reason`, `banned_at`, `failed_login_attempts`, `locked_until` |
| `UserSessionRecord` | `user_sessions` | `id` (PK), `user_id` (FK), `refresh_token_hash` (unique), `device_name`, `device_type`, `browser`, `os`, `ip_address`, `last_active_at`, `expires_at`, `revoked_at` |
| `Book` | `books` | `id` (PK), `title`, `author`, `isbn` (unique), `category`, `description`, `cover_image_url`, `total_copies`, `available_copies` |
| `Borrowing` | `borrowings` | `id` (PK), `book_id` (FK), `user_id`, `borrower_name`, `borrower_contact`, `borrowed_at`, `due_date`, `return_date`, `status` |
| `Group` | `groups` | `id` (PK), `name`, `description`, `owner_id` (FK) |
| `GroupMember` | `group_members` | `id` (PK), `group_id` (FK), `user_id` (FK), `can_create`, `can_update`, `can_assign`, `joined_at` |
| `GroupBook` | `group_books` | `id` (PK), `group_id` (FK), `book_id` (FK), `notes`, `status`, `created_by_id` (FK), `assigned_to_id` (FK) |
| `AuditLog` | `audit_logs` | `id` (PK), `event_type`, `actor_id`, `actor_email`, `target_type`, `target_id`, `ip_address`, `browser`, `details`, `created_at` |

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

## 6. REST API design

### 6.1 Auth & Sessions (`/api/auth`)
- `POST /api/auth/register` — Register user, hash password (Argon2+pepper), issue JWT + refresh cookie.
- `POST /api/auth/login` — Authenticate, enforce lockout & ban checks, issue JWT + refresh cookie, log audit event.
- `POST /api/auth/refresh` — Rotate `httpOnly` refresh cookie and issue new access JWT.
- `POST /api/auth/logout?scope=local|others|global` — Revoke session(s) and clear cookie.
- `POST /api/auth/change-password` — Verify current password, update hash, revoke other sessions.
- `GET /api/auth/me`, `PUT /api/auth/me`, `POST /api/auth/me/avatar`, `DELETE /api/auth/me/avatar`
- `GET /api/auth/me/sessions`, `DELETE /api/auth/me/sessions/{session_id}`

### 6.2 Catalogue & Borrowings (`/api/books`, `/api/borrowings`)
- `GET/POST /api/books`, `POST /api/books/with-cover`, `GET/PUT/DELETE /api/books/{id}`, `PUT /api/books/{id}/with-cover`
- `GET/POST /api/borrowings`, `GET /api/borrowings/{id}`, `POST /api/borrowings/{id}/return`

### 6.3 Reading Groups (`/api/groups`)
- `GET/POST /api/groups`, `GET/PATCH/DELETE /api/groups/{group_id}`
- `POST /api/groups/{group_id}/members`, `PATCH/DELETE /api/groups/{group_id}/members/{user_id}`
- `POST /api/groups/{group_id}/items`, `PATCH/DELETE /api/groups/{group_id}/items/{item_id}`, `PATCH /api/groups/{group_id}/items/{item_id}/assign`

### 6.4 Admin Control Center (`/api/admin`)
- `GET /api/admin/stats` — Overview & 7-day counts.
- `GET /api/admin/users`, `GET /api/admin/users/{id}`, `PATCH /api/admin/users/{id}/role`
- `POST /api/admin/users/{id}/ban`, `POST /api/admin/users/{id}/unban`, `POST /api/admin/users/{id}/revoke-sessions`
- `POST /api/admin/users/bulk-ban`, `POST /api/admin/users/bulk-unban`
- `GET /api/admin/records`, `DELETE /api/admin/books/{id}`, `POST /api/admin/books/bulk-delete`, `DELETE /api/admin/groups/{id}`, `POST /api/admin/groups/bulk-delete`
- `GET /api/admin/audit-logs`, `GET /api/admin/security`
- `GET /api/admin/export/users`, `GET /api/admin/export/records`, `GET /api/admin/export/activity`

## 7. Security & configuration

| Area | Implementation |
|---|---|
| Password Hashing | Argon2id (`argon2-cffi`) with `PASSWORD_PEPPER` env var |
| Access Tokens | HS256 JWT (`JWT_SECRET`), 15-minute max TTL, verified on every protected request |
| Refresh Tokens | `httpOnly`, `SameSite=Lax`, `Secure` on HTTPS/Vercel, SHA-256 hashed in `user_sessions`, rotated on use |
| Brute-Force | 5 consecutive failed logins lock account for 5 minutes (`429`) |
| CORS | `CORSMiddleware` restricted to `CORS_ORIGINS` env var |
| RBAC | Centralized in `backend/rbac.py` (`Permissions`, `require_permission`, `ensure_group_permission`) |

## 8. Testing strategy

Backend `pytest` suite (`backend/tests/`):
- `test_books.py` — Book CRUD, duplicate ISBN `409`, validation.
- `test_borrowings.py` — Atomic borrow/return, stock exhaustion `409`, duplicate return `409`, ownership checks.
- `test_schedule.py` — Library schedule read/update.
- `test_security_rbac.py` — Registration/login JWTs, `401` on missing/tampered/expired tokens, refresh rotation & logout revocation, password change, profile persistence, 5-attempt brute-force `429` lockout, member `403` on admin routes, admin self-role/ban-admin `400` guards, immediate ban `403` enforcement, and fine-grained Reading Group permissions.
