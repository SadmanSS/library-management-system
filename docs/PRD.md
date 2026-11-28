# Product Requirements Document (PRD) — Library Management System

| Field | Value |
|---|---|
| Product | Library Management System (LMS) — ParadiseBookHub |
| Version | MVP + Beta + Future Phase |
| Releases | MVP — Midterm; Beta — Final; Payment Features — Future Development |
| Status | Implemented (MVP + Beta) |
| Related documents | `SRS.md`, `TDD.md` |

This document defines what the product does and why. Features are assigned to a release so the core catalogue/circulation system stays reliable while Beta adds secure multi-user authentication, RBAC, collaborative reading groups, and an admin control center.

## Documents in this set

| Document | Purpose |
|---|---|
| `PRD.md` | What the system does and why |
| `SRS.md` | Detailed requirements, use cases, permissions, and acceptance criteria |
| `TDD.md` | Architecture, data model, APIs, and technical decisions |

## 0. Release plan

| Release | Target | Focus |
|---|---|---|
| **MVP** | Midterm release | Core catalogue and circulation: books, copies, borrowings, issue, return, and due dates |
| **Beta** | Final release | JWT authentication (Argon2 + pepper, httpOnly refresh cookies), centralized RBAC, collaborative Reading Groups, full Admin dashboard with audit logs & CSV exports, and Vercel deployment |
| **Future Phase** | After Beta | Optional fines and payment-provider integration for approved library charges |

> **Payment scope:** No online payment processing is included in MVP or Beta. Book borrowing and return work without online payments.

## 1. Purpose

The Library Management System helps a library maintain its book catalogue and inventory, manage user accounts and sessions securely, issue and receive borrowed books, collaborate via shared reading groups, and provide administrators with moderation, audit, and security oversight.

## 2. Problem statement

Manual or disconnected records make it difficult to know which copies are available, who borrowed a book, when it is due, and whether it has been returned. Furthermore, a multi-user library platform requires strict access boundaries, session security, brute-force protection, and administrative auditability so personal records and catalogue integrity remain protected.

## 3. Goals

| ID | Goal | Release |
|---|---|---|
| G-01 | Create, view, update, and delete book catalogue records with cover images | MVP / Beta |
| G-02 | Track book copy counts (`total_copies`, `available_copies`) atomically | MVP |
| G-03 | Record book borrowing, due date, return, and loan status | MVP |
| G-04 | Identify active and returned loans with clear API errors | MVP |
| G-05 | Provide a responsive React + TypeScript interface connected to the FastAPI REST API | MVP |
| G-06 | Authenticate users with Argon2+pepper passwords, short-lived JWTs, and rotating httpOnly refresh cookies | Beta |
| G-07 | Enforce centralized RBAC (`member`, `librarian`, `admin`) and ownership rules on every endpoint | Beta |
| G-08 | Enable collaborative Reading Groups with fine-grained permissions (`create`, `update`, `assign`) and owner controls | Beta |
| G-09 | Provide an Admin Control Center with overview stats, user management/banning, content moderation, audit logs, security view, and CSV exports | Beta |
| G-10 | Deploy frontend and FastAPI backend on Vercel with persistent PostgreSQL storage and restricted CORS | Beta |
| G-11 | Optionally record fines and integrate a payment provider without storing payment-card data | Future Phase |

## 4. Target users and roles

| User | Main need | Release |
|---|---|---|
| Member (`member`) | Browse catalogue, borrow/return own books, manage profile/password/sessions, collaborate in Reading Groups | MVP / Beta |
| Librarian (`librarian`) | Manage book catalogue (create/edit/delete with covers), process returns, view all borrowings, collaborate in Reading Groups | MVP / Beta |
| Admin (`admin`) | Full system administration: user roles, ban/unban, session revocation, content moderation, audit logs, security monitoring, and CSV exports | Beta |

## 5. Scope

### 5.1 In scope — MVP (midterm)

- Book catalogue CRUD with cover image support and inventory counts.
- Borrowing and returning books with atomic availability updates.
- React pages/forms for catalogue, borrowing, and returns connected to FastAPI REST endpoints.
- Input validation, consistent JSON errors, health check, and interactive OpenAPI docs.

### 5.2 In scope — Beta (final)

- **Authentication & Sessions:**
  - User registration, login, profile updates, avatar uploads, and authenticated password change (current password required, new password validated).
  - Passwords hashed with Argon2 + server-side `PASSWORD_PEPPER` environment variable.
  - Short-lived signed JWT access tokens (≤ 15 minutes) containing user ID, role, and session ID.
  - Rotating `httpOnly` refresh cookies backed by hashed server-side `user_sessions` records.
  - Session listing and individual/scoped revocation (`local`, `others`, `global`).
  - Brute-force protection (5 failed attempts trigger temporary account lockout).
- **RBAC & Ownership:**
  - Centralized `rbac.py` module with permission constants and FastAPI dependencies.
  - Ownership checks on borrowings and user sessions.
  - Safety rules: admins cannot change their own role or ban another admin; banned users are rejected on the very next request.
- **Shared Reading Groups:**
  - Users can create groups, invite members by email, and assign per-member `create`, `update`, and `assign` permissions.
  - Only the group owner can rename, delete, or manage members and their permissions.
- **Admin Dashboard:**
  - Overview statistics (users, banned users, books, borrowings, groups, 7-day growth).
  - Paginated, searchable, filterable user list with detail drawer, role change, ban/unban with reason, bulk ban/unban, and session revocation.
  - Content moderation for books and groups (filter, single/bulk delete).
  - Audit log (`login`, `failed_login`, `logout`, `password_change`, `role_change`, `ban`, `unban`, `delete`, `export`) with IP, browser, timestamp, search, and filters.
  - Security view (failed logins by IP and by account) and filtered CSV exports (users, records, activity).

### 5.3 Future Phase — payments

- Configure fine rules for overdue, lost, or damaged items.
- Integrate a hosted checkout/payment provider with server-side webhook verification and receipts, without storing raw card data.

## 6. Features and priority (MoSCoW)

| ID | Feature | Release | Priority |
|---|---|---|---|
| F-01 | Create/list/view/update/delete books with cover images | MVP / Beta | Must |
| F-02 | Atomic copy availability tracking on borrow and return | MVP | Must |
| F-03 | Validate input and return consistent JSON API errors | MVP | Must |
| F-04 | Health endpoint and interactive OpenAPI documentation | MVP | Should |
| F-05 | Argon2+pepper auth, short-lived JWTs, and rotating httpOnly refresh cookies | Beta | Must |
| F-06 | Session management (list, revoke individual/other/all sessions) | Beta | Must |
| F-07 | Authenticated password change and brute-force lockout | Beta | Must |
| F-08 | Centralized RBAC (`member`, `librarian`, `admin`) and ownership enforcement | Beta | Must |
| F-09 | Shared Reading Groups with `create`/`update`/`assign` member permissions and owner controls | Beta | Must |
| F-10 | Admin dashboard (stats, users, bans, moderation, audit log, security view, CSV exports) | Beta | Must |
| F-11 | Persistent PostgreSQL + Alembic migrations + Vercel deployment with CORS | Beta | Must |
| F-12 | Fine rules and hosted payment provider integration | Future Phase | Could |

## 7. User stories

### MVP & Core Circulation

| ID | User story | Feature |
|---|---|---|
| US-01 | As a Librarian, I want to add, edit, and delete books with cover images so the catalogue stays accurate. | F-01 |
| US-02 | As a Member, I want to borrow an available book and return it later so availability updates automatically. | F-02 |
| US-03 | As a maintainer, I want a database health endpoint and OpenAPI docs so I can verify the service. | F-03, F-04 |

### Beta — Security, Groups & Admin

| ID | User story | Feature |
|---|---|---|
| US-04 | As a User, I want to register, log in, update my profile, and change my password securely so my account is protected. | F-05, F-07 |
| US-05 | As a User, I want to view and revoke my active login sessions across devices. | F-06 |
| US-06 | As a Member, I want my borrowing records isolated from other members so my history stays private. | F-08 |
| US-07 | As a Member, I want to create Reading Groups and grant members specific create, update, or assign permissions. | F-09 |
| US-08 | As an Admin, I want overview stats, searchable/filterable user management, ban/unban, and session revocation. | F-10 |
| US-09 | As an Admin, I want to moderate books and groups, inspect audit logs and failed-login security views, and export filtered CSVs. | F-10 |
| US-10 | As a maintainer, I want CORS restriction, automated pytest security/RBAC tests, and Vercel deployment with persistent PostgreSQL. | F-11 |

### Future Phase

| ID | User story | Feature |
|---|---|---|
| US-11 | As a Member, I want to view and pay approved overdue fines through a trusted hosted payment provider. | F-12 |

## 8. Success criteria

| Release | Success criteria |
|---|---|
| MVP | Books can be created, listed, updated, and deleted; borrowing decrements `available_copies` and returning restores it atomically. |
| Beta | Invalid/expired/revoked JWTs return `401`; banned users are blocked immediately with `403`; members only see their own borrowings; group permissions (`owner`, `create`, `update`, `assign`) are enforced server-side; all admin dashboard features and CSV exports work on Vercel with persistent PostgreSQL. |
| Future Phase | Payments are confirmed via verified provider callbacks only, with idempotent handling and no raw card storage. |
