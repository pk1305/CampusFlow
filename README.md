# CampusFlow

**Your campus, simplified.**

A full-stack university document request, multi-level approval, and tracking platform designed to digitize institutional paperwork while preserving authentic academic approval hierarchies.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Key Features](#2-key-features)
3. [Technology Stack](#3-technology-stack)
4. [System Architecture](#4-system-architecture)
5. [Application Workflow](#5-application-workflow)
6. [Project Directory Structure](#6-project-directory-structure)
7. [Prerequisites](#7-prerequisites)
8. [Installation and Environment Configuration](#8-installation-and-environment-configuration)
9. [Running the Application](#9-running-the-application)
10. [Test Accounts and User Roles](#10-test-accounts-and-user-roles)
11. [Document Approval Hierarchy](#11-document-approval-hierarchy)
12. [Database Design](#12-database-design)
13. [API Documentation](#13-api-documentation)
14. [Security and Privacy](#14-security-and-privacy)
15. [Testing](#15-testing)
16. [Troubleshooting](#16-troubleshooting)
17. [Future Scope](#17-future-scope)

---

## 1. Project Overview

**Project Name:** CampusFlow  
**Tagline:** Your campus, simplified.

CampusFlow is a responsive web application built for universities and educational institutions to manage student document requests such as bonafide certificates, No Objection Certificates (NOCs), internship permissions, On Duty approvals, retest permissions, and academic transcripts.

### Problem Statement

Students frequently rely on paper forms and in-person visits to academic advisors, department offices, Heads of Department (HODs), and administrative wings to obtain routine institutional documents. Applications lack transparent status tracking, get stalled when an approver is unavailable, and require restarting when minor information or attachments are missing.

### Proposed Solution

CampusFlow digitizes the complete request-to-issuance lifecycle through a configurable, versioned workflow engine. Students submit structured applications with supporting files once, monitor every approval stage in real time, respond to correction requests without restarting, and download issued PDF certificates containing embedded QR verification identifiers. Authorized faculty, department authorities, and administrators review strictly the stages assigned to them — backed by server-side authorization, delegation routing, working-day SLA tracking, and audit logging.

### Project Objectives

- Replace ad-hoc paper routing with transparent, auditable digital workflows aligned with real institutional hierarchies.
- Enforce strict role-based and assignee-level authorization on every approval stage.
- Handle real-world exceptions including approver unavailability, delegation, correction requests, and overdue escalations.
- Provide a calm, accessible, light glassmorphism interface suited to an academic environment.

---

## 2. Key Features

### Student Portal
- Personalized dashboard summarizing active requests, requests awaiting student action, issued documents, and completed requests.
- Searchable, categorized 14-service document catalogue with estimated working-day durations and eligibility notes.
- Multi-step request wizard (service selection, dynamic form details pre-populated from student profile, supporting document uploads, review with expected approval journey, and confirmation with reference ID).
- Draft saving and later submission.
- Dedicated request tracking page featuring a vertical approval timeline showing separate **Assigned to**, **Approved by**, **Role**, and **Status** fields alongside student-visible remarks and revision tracking.
- Eligible application withdrawal and student-initiated assistance/escalation requests.
- Dedicated **My Documents** page for downloading issued PDF certificates.

### Faculty and Department Authority Portal
- Review dashboard showing pending reviews, items due soon, completed reviews, and requests requiring attention.
- Clearly separated inbox tabs:
  - **My pending:** Only requests whose active stage is assigned to (or validly delegated to) the logged-in user.
  - **Completed:** Requests where the logged-in user has previously recorded a decision.
  - **Dept (monitor):** Read-only department oversight for department authorities.
- Two-column application review page with student profile details, dynamic fields, authenticated supporting-file downloads, approval history, and four confirmed actions: **Approve**, **Request changes**, **Reject**, and **Forward / reassign** (action buttons render only when backend-computed `can_act` / `can_reassign` allows it).
- Separation between student-visible remarks and confidential internal notes (never returned to students).
- Self-service temporary unavailability and alternate approver delegation scheduling.

### Administrative Portal
- Overview analytics (pending requests, overdue requests, average processing days, completed/ready count, most requested services, and current office workload).
- Dynamic document service management (create new document types with custom fields and default workflows without modifying source code; pause/reactivate services).
- Versioned approval workflow editor (publish immutable new workflow versions without disrupting active requests locked to earlier versions).
- User and department listing with account activation/deactivation toggles.
- Escalation queue (overdue SLA, missing-alternate, and student-raised escalations) with resolution controls and manual SLA sweep trigger.
- Final PDF document issuance console with signatory metadata, honest signature status labeling (`system_generated` vs. `institutionally_signed`), and embedded QR codes.
- Institutional holiday calendar management (used for working-day SLA calculations) and PDF template viewer.
- Chronological audit log viewer.

### Platform-Wide Capabilities
- Public QR document verification page (`/verify` and `/verify/:code`) returning only minimal non-sensitive metadata.
- Unified in-app notification centre with read/unread states, mark-all-as-read, deduplication keys, and configurable preferences.
- Optional SMTP email notification adapter with an explicit local development logger (`dev_log`) that never claims external delivery when unconfigured.
- Public landing page, split-screen sign-in and student registration, email verification, forgot/reset password flows, and help centre.
- Responsive layouts with desktop sidebar navigation, mobile bottom navigation bar, keyboard focus states, and `prefers-reduced-motion` support.

---

## 3. Technology Stack

| Layer | Technologies & Libraries |
| --- | --- |
| **Frontend** | React 18, Vite 6, TypeScript 5, Tailwind CSS 3, React Router 6, TanStack Query 5, Framer Motion 11, Lucide React, Recharts 2 (admin overview charts only), React Hook Form, Zod |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, SQLAlchemy 2.0, Pydantic v2, pydantic-settings, Alembic, python-multipart |
| **Database** | PostgreSQL 16 (production / Docker Compose) with SQLite local development fallback via `DATABASE_URL` |
| **Authentication & Security** | JWT (`PyJWT`, HS256) via HTTP-only cookie and Bearer header, `bcrypt` password hashing, `email-validator`, sliding-window in-memory rate limiting |
| **API Communication** | RESTful JSON API (`/api/v1`) with typed `fetch` client (`credentials: "include"`), Vite dev proxy, and FastAPI Swagger/ReDoc OpenAPI documentation |
| **Document & File Services** | ReportLab (PDF certificate generation), `qrcode` + Pillow (QR verification codes), private local filesystem storage adapter, `boto3` S3-compatible storage adapter |
| **Containerization & Testing** | Docker, Docker Compose, `pytest`, `pytest-asyncio`, `httpx` |

---

## 4. System Architecture

CampusFlow uses a modular monolith architecture with clear separation between presentation, HTTP routing, domain services, the workflow engine, storage adapters, and persistence.

```mermaid
flowchart LR
    subgraph Client["Frontend (React + Vite + TypeScript)"]
        UI["Public, Student, Faculty & Admin Portals"]
        TQ["TanStack Query Cache & AuthContext"]
        API_C["Typed REST API Client (/api/v1)"]
        UI --> TQ --> API_C
    end

    subgraph Server["Backend (FastAPI + Python)"]
        ROUTERS["API Routers (auth, catalog, requests, operations, admin)"]
        DEPS["Auth, RBAC & Rate-Limit Dependencies"]
        WF["Dynamic Approval Workflow Engine"]
        CAL["Working-Day SLA Calendar Service"]
        AUDIT["Audit & Notification Services"]
        PDF["ReportLab + QR PDF Service"]
        STORE["Storage Adapter (Local Private / S3)"]
        MAIL["Email Adapter (dev_log / SMTP)"]
    end

    subgraph Data["Persistence Layer"]
        DB[("PostgreSQL / SQLite via SQLAlchemy + Alembic")]
        FS[("Private Upload & Issued PDF Storage")]
    end

    API_C -->|"HTTPS / JSON + Cookie or Bearer JWT"| ROUTERS
    ROUTERS --> DEPS --> WF
    WF --> CAL
    WF --> AUDIT
    ROUTERS --> PDF
    PDF --> STORE
    ROUTERS --> STORE
    AUDIT --> MAIL
    ROUTERS --> DB
    WF --> DB
    CAL --> DB
    AUDIT --> DB
    STORE --> FS
```

---

## 5. Application Workflow

1. **Draft & Submission:** A student selects a document service, fills in dynamic fields (profile details auto-populate from `student_profiles`), optionally saves a draft, and submits.
2. **Supporting Document Upload:** Files (`PDF`, `JPG`, `JPEG`, `PNG`) are validated by extension, size limit, and magic-byte signature, stored under UUID keys in private storage, and recorded with SHA-256 checksums.
3. **Workflow Version Lock & Approver Assignment:** On submission, the engine locks `workflow_version_id` to the service's latest published version, evaluates conditional stages (e.g., `duration_days >= 3`), snapshots `ApplicationRevision` 1, calculates working-day SLA deadlines skipping weekends and `institutional_holidays`, and resolves each stage's assignee dynamically from the student's profile, department, and faculty responsibilities.
4. **Delegation Check:** When a stage activates for an unavailable approver, the engine checks active `delegation_records`:
   - If a valid active alternate exists, the request routes to the alternate with `delegation_id` recorded and both parties notified.
   - If no alternate exists, an `escalation_records` entry is opened and the department authority is notified. Requests are **never** auto-approved.
5. **Sequential Stage Reviews:** Only the assigned approver (or legitimately authorized delegate) can approve, reject (mandatory reason), or request corrections (mandatory reason + optional targeted fields). Optimistic concurrency (`expected_version`) blocks stale or duplicate actions.
6. **Correction & Resubmission:** On `request_changes`, status moves to `awaiting_student_action`. The student updates requested details without restarting; a new `ApplicationRevision` snapshot is stored, and affected approvals are re-opened if critical fields (`affects_approval`) change.
7. **Final Issuance & Verification:** Once all mandatory stages are approved, an administrative officer generates the PDF certificate containing a unique `verification_code` and embedded QR code linking to `/verify/:code`.

### Bonafide Certificate Approval Flow

```mermaid
flowchart TD
    S["Student Submits Bonafide Request<br/>(Uploads University ID Copy)"] --> LOCK["Lock Workflow Version v1<br/>& Save Initial Revision"]
    LOCK --> A1["Stage 1: Academic Advisor Review<br/>(SLA: 1 Working Day)"]
    A1 --> D1{"Advisor Decision"}
    D1 -->|"Changes Requested"| C1["Awaiting Student Action<br/>Student Updates & Resubmits"]
    C1 --> A1
    D1 -->|"Rejected (Reason Mandatory)"| R["Request Rejected"]
    D1 -->|"Approved"| A2["Stage 2: Department Office Check<br/>(SLA: 1 Working Day)"]
    A2 --> D2{"Department Decision"}
    D2 -->|"Changes Requested"| C1
    D2 -->|"Rejected (Reason Mandatory)"| R
    D2 -->|"Approved"| A3["Stage 3: Administrative Issuance<br/>(SLA: 1 Working Day)"]
    A3 --> D3{"Admin Decision"}
    D3 -->|"Rejected (Reason Mandatory)"| R
    D3 -->|"Approved"| ISS["Status: Approved<br/>Admin Generates PDF + QR Code"]
    ISS --> READY["Status: Document Ready<br/>Student Downloads & Public Can Verify"]
```

---

## 6. Project Directory Structure

```text
campusflow/
├── .env.example                          # Safe environment variable template
├── .gitignore                            # Excludes secrets, node_modules, DBs, private uploads
├── docker-compose.yml                    # PostgreSQL 16 + backend + frontend services
├── README.md                             # Project documentation
├── docs/
│   └── architecture.md                   # ER diagram, state machine, routing & permissions matrix
├── backend/
│   ├── Dockerfile                        # Python 3.11 backend container image
│   ├── alembic.ini                       # Alembic migration configuration
│   ├── requirements.txt                  # Python dependencies
│   ├── alembic/
│   │   ├── env.py                        # SQLAlchemy metadata binding for migrations
│   │   ├── script.py.mako                # Migration template
│   │   └── versions/
│   │       ├── 7ca0a60d905e_initial_campusflow_schema.py
│   │       └── 9c4b2f8a1e3d_add_approval_identity_columns.py
│   └── app/
│       ├── main.py                       # FastAPI app setup, CORS, security headers, lifespan seed
│       ├── seed.py                       # Development-only fictional Alderwood University seed data
│       ├── api/
│       │   └── deps.py                   # JWT extraction, user loader, RBAC & rate limiter
│       ├── core/
│       │   ├── config.py                 # Pydantic environment settings
│       │   ├── database.py               # SQLAlchemy engine (PostgreSQL/SQLite) & session
│       │   └── security.py               # bcrypt hashing, JWT helpers, verification codes
│       ├── models/
│       │   └── __init__.py               # Normalized SQLAlchemy 2.0 ORM models
│       ├── schemas/
│       │   └── __init__.py               # Pydantic v2 request/response schemas
│       ├── routers/
│       │   ├── auth.py                   # Login, student registration, verify, reset, profile
│       │   ├── catalog.py                # Departments, document types & versioned workflows
│       │   ├── requests.py               # Requests, uploads, tracking, approvals, downloads
│       │   ├── operations.py             # Notifications, delegations, escalations, PDF & QR verify
│       │   └── admin.py                  # Analytics, users, departments, holidays, templates, audits
│       └── services/
│           ├── workflow_engine.py        # State machine, strict authorization, delegation, SLA sweep
│           ├── calendar_service.py       # Working-day calculation excluding weekends/holidays
│           ├── pdf_service.py            # ReportLab certificate rendering with QR code
│           ├── storage_service.py        # Private local storage & S3-compatible adapter
│           ├── audit_service.py          # Audit logs & deduplicated notifications
│           └── email_service.py          # dev_log adapter & optional SMTP sender
├── frontend/
│   ├── Dockerfile                        # Node 20 frontend container image
│   ├── index.html                        # Fonts (Playfair Display, Plus Jakarta Sans) & root mount
│   ├── package.json                      # Frontend dependencies & scripts
│   ├── postcss.config.js                 # PostCSS configuration
│   ├── tailwind.config.js                # CampusFlow glassmorphism theme & palette tokens
│   ├── tsconfig.json                     # TypeScript strict configuration
│   ├── vite.config.ts                    # Vite dev server & /api proxy to port 8000
│   └── src/
│       ├── App.tsx                       # Route definitions & role-protected routes
│       ├── main.tsx                      # React Query, Router, Toast & Auth providers
│       ├── index.css                     # Global glass utility classes & accessible base styles
│       ├── components/
│       │   ├── layout/Layouts.tsx        # PublicLayout & AppShell (sidebar + mobile bottom nav)
│       │   ├── ui/Primitives.tsx         # StatusBadge, Modal, SkeletonCard, BrandLogo
│       │   ├── ui/CampusIllustrations.tsx# Inline sunlit campus architectural SVG artwork
│       │   └── workflow/ApprovalTimeline.tsx # Vertical approval timeline with identity fields
│       ├── contexts/
│       │   ├── AuthContext.tsx           # Session state & TanStack Query cache reset on switch
│       │   └── ToastContext.tsx          # Accessible toast notifications
│       ├── pages/
│       │   ├── public/                   # Landing, Login, Register, Verify, Reset, Help
│       │   ├── student/                  # Dashboard, NewRequestWizard, MyRequests, Details, Docs
│       │   ├── faculty/                  # Dashboard, ReviewInbox, ApplicationReview, Availability
│       │   ├── admin/                    # Overview, Issuance, Services, Workflows, Users, Audits
│       │   └── shared/SharedPages.tsx    # Notifications & Profile preferences
│       ├── services/api.ts               # Typed API client & authorized file download helper
│       ├── types/index.ts                # Shared TypeScript interfaces
│       └── utils/helpers.tsx             # Service icons, date formatting & greeting helper
└── tests/
    └── test_campusflow.py                # Backend API, workflow, auth & edge-case pytest suite
```

---

## 7. Prerequisites

- **Python:** 3.11 or higher (with `pip`)
- **Node.js:** 18 or higher (tested with Node 24) and **npm** 9+
- **Git:** 2.x
- **PostgreSQL 16** *(optional for local development)* — the backend automatically supports zero-setup SQLite for local development. Use PostgreSQL directly or via **Docker & Docker Compose** for production-like setups.

---

## 8. Installation and Environment Configuration

### Step 1 — Clone the repository

```bash
git clone https://github.com/pk1305/CampusFlow.git
cd CampusFlow
```

### Step 2 — Configure environment variables

Copy the safe template `.env.example` to `backend/.env`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example backend\.env
```

**macOS / Linux:**
```bash
cp .env.example backend/.env
```

Review `backend/.env` and replace `SECRET_KEY` with a strong random value for any non-local deployment.

### Step 3 — Set up backend virtual environment and install dependencies

**Windows (PowerShell):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 4 — Set up the database, run migrations, and seed demo data

With the default SQLite fallback (`DATABASE_URL=sqlite:///./campusflow.db`), no database installation is needed. To use **PostgreSQL**, start PostgreSQL (or run `docker compose up -d db` from the repo root) and uncomment the PostgreSQL `DATABASE_URL` in `backend/.env`.

Run migrations and seed the fictional development dataset (inside `backend/` with the virtual environment activated):

```bash
alembic upgrade head
python -m app.seed
```

Note: `python -m app.seed` is idempotent and skips seeding if roles already exist in the database.

### Step 5 — Install frontend dependencies

Open a new terminal at the project root:

```bash
cd frontend
npm install
```

### Environment Variable Reference

| Variable | Example / Default | Purpose |
| --- | --- | --- |
| `APP_NAME` | `CampusFlow` | Application display name in API metadata |
| `APP_ENV` | `development` | Environment mode (`development`, `testing`, `production`) |
| `SECRET_KEY` | Placeholder string in `.env.example` | Secret key used to sign HS256 JWT tokens; must be changed in production |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `720` | JWT session lifetime in minutes |
| `FRONTEND_URL` | `http://localhost:5173` | Base URL embedded in QR verification, email verification, and password reset links |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed browser origins |
| `DATABASE_URL` | `sqlite:///./campusflow.db` | SQLAlchemy connection string (SQLite for local dev, `postgresql+psycopg://...` for PostgreSQL) |
| `STORAGE_BACKEND` | `local` | File storage driver (`local` private directory or `s3` compatible bucket) |
| `LOCAL_STORAGE_PATH` | `./storage/private_uploads` | Protected filesystem folder for uploads and generated PDFs when using `local` |
| `MAX_UPLOAD_SIZE_MB` | `10` | Global upper limit for uploaded supporting documents (in MB) |
| `S3_ENDPOINT_URL` | *(empty)* | Optional custom endpoint for S3-compatible providers (used when `STORAGE_BACKEND=s3`) |
| `S3_BUCKET_NAME` | *(empty)* | Target private S3 bucket name |
| `S3_ACCESS_KEY_ID` | *(empty)* | S3 access key (never commit real values) |
| `S3_SECRET_ACCESS_KEY` | *(empty)* | S3 secret key (never commit real values) |
| `S3_REGION` | `us-east-1` | S3 bucket region |
| `EMAIL_BACKEND` | `dev_log` | `dev_log` logs emails locally without claiming external delivery; `smtp` sends via SMTP |
| `SMTP_HOST` | *(empty)* | SMTP server hostname (required when `EMAIL_BACKEND=smtp`) |
| `SMTP_PORT` | `587` | SMTP server port |
| `SMTP_USERNAME` | *(empty)* | SMTP authentication username |
| `SMTP_PASSWORD` | *(empty)* | SMTP authentication password |
| `SMTP_FROM_EMAIL` | `noreply@alderwood.edu` | Sender address for outgoing emails |
| `SMTP_USE_TLS` | `true` | Enable STARTTLS for SMTP connections |
| `SEED_DEMO_DATA` | `true` | Seeds fictional Alderwood University demo data on startup (set `false` in production) |
| `DEMO_INSTITUTION_NAME` | `Alderwood University` | Fallback institution name used on PDFs and verification pages |
| `VITE_API_URL` | `/api/v1` (via Vite proxy) | Optional frontend override pointing to an external backend API base URL |

---

## 9. Running the Application

Run each component in its **own separate terminal**.

### Option A — Local Development (SQLite, no Docker required)

**Terminal 1 — Backend API Server:**

Windows (PowerShell):
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

macOS / Linux:
```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — Frontend Development Server:**
```bash
cd frontend
npm run dev
```

*(No separate database terminal is needed when using the default SQLite fallback.)*

### Option B — Full Stack with PostgreSQL via Docker Compose

From the project root:
```bash
cp .env.example .env
docker compose up --build
```
Docker Compose starts PostgreSQL 16 (`campusflow-db`), runs Alembic migrations and seeding inside `campusflow-backend`, and starts the Vite server inside `campusflow-frontend`.

### Accessing the Application

| Service | URL |
| --- | --- |
| **Frontend Application** | `http://localhost:5173` |
| **Backend API Base** | `http://localhost:8000/api/v1` |
| **Interactive Swagger Docs** | `http://localhost:8000/api/docs` |
| **ReDoc API Docs** | `http://localhost:8000/api/redoc` |
| **Health Check** | `http://localhost:8000/api/v1/health` |
| **Public Demo Certificate Verify** | `http://localhost:5173/verify/CFV-AWU6-2026-DEMO` |

When running locally, open `http://localhost:5173`, click **Sign in**, and either enter a demo account below or click one of the quick-fill development buttons on the sign-in screen.

---

## 10. Test Accounts and User Roles

All seeded accounts belong to the fictional **Alderwood University** development environment.

**Shared password for all seeded demo accounts:** `CampusFlow@2026`

| Name | Email | Role Code(s) | Department | Configured Responsibilities / Seeded Scenarios |
| --- | --- | --- | --- | --- |
| **Pooja Sharma** | `pooja.sharma@alderwood.edu` | `student` | CSE | Advisor: Dr. Meera Nair. Seeded with issued bonafide PDF (`CFV-AWU6-2026-DEMO`), NOC awaiting HOD approval, On Duty awaiting corrections, escalated hackathon, delegated industrial visit, draft recommendation letter, and approved fee certificate awaiting issuance. |
| **Aarav Mehta** | `aarav.mehta@alderwood.edu` | `student` | ECE | Advisor: Prof. Siddharth Iyer (unavailable with no alternate). Seeded with a rejected retest permission. |
| **Dr. Meera Nair** | `meera.nair@alderwood.edu` | `faculty` | CSE | `academic_advisor`, `department_coordinator`, `hostel_warden`. Reviews advisor, coordinator, and hostel stages assigned to her. |
| **Dr. Arjun Menon** | `arjun.menon@alderwood.edu` | `faculty` | CSE | `internship_coordinator`, `department_office`. Also serves as active alternate delegate for Prof. Rohan Kulkarni. |
| **Prof. Rohan Kulkarni** | `rohan.kulkarni@alderwood.edu` | `faculty` | CSE | `subject_faculty`. Seeded as temporarily unavailable with active delegation to Dr. Arjun Menon. |
| **Prof. Siddharth Iyer** | `siddharth.iyer@alderwood.edu` | `faculty` | ECE | `subject_faculty`, `academic_advisor`. Seeded as temporarily unavailable with no alternate assigned (triggers escalation to HOD). |
| **Dr. Kavita Rao** | `hod.cse@alderwood.edu` | `department_authority`, `faculty` | CSE | `hod`. Head of Department for CSE (and configured fallback HOD on ECE in seed data). Handles HOD stages, department monitoring, and escalations. |
| **Priya Kapoor** | `admin@alderwood.edu` | `admin` | CSE | `admin_office`, `examination_office`. Manages services, workflows, users, holidays, audit logs, final PDF issuance, and stages explicitly assigned to her. |

### Role Permissions Summary

- **Student:** Creates drafts, uploads files, submits/withdraws eligible requests, responds to corrections, requests escalation/assistance, tracks own requests, and downloads own issued PDFs. Self-registration is strictly limited to `student`.
- **Faculty Member:** Views and acts only on active stages assigned directly to them (or validly delegated to them), adds confidential internal notes, views own completed decisions, and manages personal unavailability/delegation.
- **Department Authority:** Holds faculty capabilities for assigned stages plus read-only monitoring of department requests, escalation resolution, and reassignment of escalated stages within their department. Cannot bypass authorization to approve another person's stage.
- **Administrative Officer:** Configures document services, versioned workflows, users, departments, holidays, and templates; views analytics, audit logs, and all requests in read-only monitoring; issues final PDF documents once approved. Cannot bypass authorization to approve another person's active stage.

---

## 11. Document Approval Hierarchy

Every document type in `backend/app/seed.py` has its own form fields, supporting document requirements, estimated processing duration, and versioned multi-stage approval workflow:

| Document Type | Category | Est. Days | Configured Approval Hierarchy (SLA per Stage) |
| --- | --- | :---: | --- |
| **Bonafide Certificate** | Certificates | 3 | Academic Advisor (1d) -> Department Office (1d) -> Administrative Office (1d) |
| **Internship NOC** | Career & Internships | 5 | Academic Advisor (1d) -> Internship Coordinator (2d) -> Head of Department (1d) -> Administrative Office (1d) |
| **On Duty Permission** | Academic Permissions | 3 | Academic Advisor (1d) -> Department Coordinator (1d) -> Head of Department (1d) |
| **No Objection Certificate** | Certificates | 4 | Academic Advisor (1d) -> Head of Department (2d) -> Administrative Office (1d) |
| **Hackathon Participation** | Events & Visits | 3 | Academic Advisor (1d) -> Department Coordinator (1d) -> Head of Department (1d) |
| **Industrial Visit Permission** | Events & Visits | 4 | Coordinating Faculty (2d) -> Head of Department (2d) |
| **Retest Permission** | Examinations | 5 | Subject Faculty (2d) -> Academic Advisor (1d) -> Head of Department (1d) -> Examination Office (2d) |
| **Leave Application** | Academic Permissions | 2 | Academic Advisor (1d) -> Head of Department (1d) *(conditional: `duration_days >= 3`)* |
| **Recommendation Letter** | Career & Internships | 7 | Faculty Member (4d) -> Department Office (2d) |
| **Fee-Related Certificate** | Certificates | 3 | Department Office (1d) -> Administrative Office (2d) |
| **Academic Transcript** | Examinations | 6 | Department Office (2d) -> Examination Office (2d) -> Administrative Office (2d) |
| **Hostel Permission** | Campus Life | 2 | Hostel Office (1d) -> Academic Advisor (1d) |
| **General Academic Permission** | Academic Permissions | 4 | Academic Advisor (2d) -> Head of Department (2d) |
| **Other Institutional Request** | Campus Life | 5 | Academic Advisor (2d) -> Administrative Office (3d) |

### Routing & Unauthorized Approval Prevention

- When a request is submitted, `resolve_stage_assignee()` resolves each stage dynamically using the student's assigned `academic_advisor_id`, department `hod_user_id`, or faculty `responsibilities` (preferring the student's own department before cross-department offices).
- When a stage completes, only the next stage activates and enters that assignee's **My pending** inbox. Future, completed, or skipped stages cannot be acted upon (`409 Conflict`).
- On `POST /api/v1/requests/{request_id}/assignments/{assignment_id}/decide`, the backend strictly checks `assignment.assigned_user_id == current_user.id` or an active, date-valid, document-type-scoped `DelegationRecord`. Even admins and HODs receive `403 Forbidden` if they attempt to approve another user's assigned stage.
- Each recorded `ApprovalDecision` independently stores the `assigned_user_id`, `required_role_type`, `decided_by_user_id`, verified `decided_by_role` (derived from the user's database role/responsibilities, never from the stage label), `delegation_id`, and `is_delegated`.

---

## 12. Database Design

CampusFlow uses a normalized relational schema managed with SQLAlchemy 2.0 and Alembic migrations (compatible with both PostgreSQL and SQLite). Core entities cover identity and academic profiles (`users`, `roles`, `user_roles`, `departments`, `student_profiles`, `faculty_profiles`), configurable service definitions (`document_types`, `form_field_definitions`, `supporting_doc_requirements`, `document_templates`), versioned workflows (`approval_workflows`, `workflow_versions`, `workflow_stages`), request execution (`document_requests`, `application_field_values`, `application_revisions`, `uploaded_documents`, `approval_assignments`, `approval_decisions`), operational records (`delegation_records`, `escalation_records`, `notifications`, `issued_documents`), and governance (`institutional_holidays`, `institution_settings`, `audit_logs`).

Additional design documentation, including the request state machine diagram, is available in [docs/architecture.md](docs/architecture.md).

```mermaid
erDiagram
    DEPARTMENTS ||--o{ STUDENT_PROFILES : "enrolls"
    DEPARTMENTS ||--o{ FACULTY_PROFILES : "employs"
    USERS ||--o| STUDENT_PROFILES : "has"
    USERS ||--o| FACULTY_PROFILES : "has"
    USERS ||--o{ USER_ROLES : "assigned"
    ROLES ||--o{ USER_ROLES : "grants"

    DOCUMENT_TYPES ||--o{ FORM_FIELD_DEFINITIONS : "defines"
    DOCUMENT_TYPES ||--o{ SUPPORTING_DOC_REQUIREMENTS : "requires"
    DOCUMENT_TYPES ||--o{ APPROVAL_WORKFLOWS : "governed by"
    DOCUMENT_TYPES ||--o{ DOCUMENT_TEMPLATES : "renders via"

    APPROVAL_WORKFLOWS ||--o{ WORKFLOW_VERSIONS : "versions"
    WORKFLOW_VERSIONS ||--o{ WORKFLOW_STAGES : "contains"

    DOCUMENT_REQUESTS }o--|| USERS : "submitted by"
    DOCUMENT_REQUESTS }o--|| DOCUMENT_TYPES : "requests"
    DOCUMENT_REQUESTS }o--|| WORKFLOW_VERSIONS : "locked to"
    DOCUMENT_REQUESTS ||--o{ APPLICATION_FIELD_VALUES : "stores"
    DOCUMENT_REQUESTS ||--o{ APPLICATION_REVISIONS : "snapshots"
    DOCUMENT_REQUESTS ||--o{ UPLOADED_DOCUMENTS : "attaches"
    DOCUMENT_REQUESTS ||--o{ APPROVAL_ASSIGNMENTS : "routes through"
    APPROVAL_ASSIGNMENTS ||--o{ APPROVAL_DECISIONS : "records"
    APPROVAL_ASSIGNMENTS ||--o{ ESCALATION_RECORDS : "tracks"
    APPROVAL_ASSIGNMENTS }o--o| DELEGATION_RECORDS : "delegated via"
    APPROVAL_DECISIONS }o--o| DELEGATION_RECORDS : "executed under"
    DOCUMENT_REQUESTS ||--o| ISSUED_DOCUMENTS : "issues"

    USERS ||--o{ DELEGATION_RECORDS : "delegates from/to"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ AUDIT_LOGS : "performs"
```

---

## 13. API Documentation

All API routes are mounted under `/api/v1`. Full interactive OpenAPI documentation is available at `http://localhost:8000/api/docs`.

### Health & Authentication

| Method | Endpoint | Auth Required | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Public | Service health and active adapter status |
| `POST` | `/api/v1/auth/login` | Public (rate-limited) | Authenticate with email/password; sets HTTP-only cookie and returns Bearer JWT |
| `POST` | `/api/v1/auth/register` | Public (rate-limited) | Register a new `student` account only (privileged roles rejected) |
| `POST` | `/api/v1/auth/verify-email` | Public | Verify institutional email token |
| `POST` | `/api/v1/auth/forgot-password` | Public (rate-limited) | Generate expiring password reset token |
| `POST` | `/api/v1/auth/reset-password` | Public | Reset password with valid single-use token |
| `POST` | `/api/v1/auth/logout` | Public | Clear authentication cookie |
| `GET` | `/api/v1/auth/me` | Authenticated | Return current user and academic/faculty profile |
| `PATCH` | `/api/v1/auth/me` | Authenticated | Update name, phone, hostel, or notification preferences |

### Catalogue & Workflows

| Method | Endpoint | Auth Required | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/departments` | Public | List active departments |
| `GET` | `/api/v1/document-types` | Public | List/search configurable document services and workflow previews |
| `GET` | `/api/v1/document-types/{doc_type_id}` | Public | Get form fields, supporting docs, and stages for a service |
| `POST` | `/api/v1/document-types` | `admin` | Create a new document service and initial workflow |
| `PATCH` | `/api/v1/document-types/{doc_type_id}/toggle-active` | `admin` | Pause or activate a document service |
| `GET` | `/api/v1/workflows` | `admin`, `department_authority` | List approval workflows and recent versions |
| `POST` | `/api/v1/workflows/{workflow_id}/versions` | `admin` | Publish a new immutable workflow version |

### Requests, Files & Approvals

| Method | Endpoint | Auth Required | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/requests` | Authenticated | List requests by `scope` (`mine`, `inbox`, `completed_reviews`, `department`, `all`) with filters |
| `POST` | `/api/v1/requests` | `student` | Create a draft request (optionally submit immediately) |
| `GET` | `/api/v1/requests/{request_id}` | Authorized viewer | Fetch request details, timeline, and role-filtered notes (`internal_notes` stripped for students) |
| `PATCH` | `/api/v1/requests/{request_id}` | Applicant (`student`) | Update draft or correction-requested application fields |
| `POST` | `/api/v1/requests/{request_id}/submit` | Applicant (`student`) | Validate required fields/docs, lock workflow version, and start routing |
| `POST` | `/api/v1/requests/{request_id}/resubmit` | Applicant (`student`) | Save corrections, snapshot revision, and return to review |
| `POST` | `/api/v1/requests/{request_id}/withdraw` | Applicant (`student`) | Withdraw eligible pre-finalization requests |
| `POST` | `/api/v1/requests/{request_id}/escalate` | Applicant (`student`) | Request assistance/escalation with explanation |
| `POST` | `/api/v1/requests/{request_id}/documents` | Applicant (`student`) | Upload validated PDF/JPG/PNG supporting file |
| `GET` | `/api/v1/requests/{request_id}/documents/{doc_id}/download` | Authorized viewer | Download private supporting document |
| `DELETE` | `/api/v1/requests/{request_id}/documents/{doc_id}` | Applicant (`student`) | Remove uploaded file from draft/correction request |
| `POST` | `/api/v1/requests/{request_id}/assignments/{assignment_id}/decide` | Assigned approver / delegate | Record `approve`, `request_changes`, `reject`, or `forward` (reassign escalated stage for HOD/admin) |
| `GET` | `/api/v1/requests/{request_id}/issued-document/download` | Authorized viewer | Download final issued PDF certificate |

### Operations, Notifications & Public Verification

| Method | Endpoint | Auth Required | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/notifications` | Authenticated | List user's notifications |
| `PATCH` | `/api/v1/notifications/{notification_id}/read` | Owner | Mark a notification read |
| `POST` | `/api/v1/notifications/read-all` | Authenticated | Mark all notifications read |
| `GET` | `/api/v1/delegations` | `faculty`, `department_authority`, `admin` | List unavailability/delegation records |
| `POST` | `/api/v1/delegations` | `faculty`, `department_authority`, `admin` | Create unavailability window and optional alternate |
| `DELETE` | `/api/v1/delegations/{delegation_id}` | Owner, `department_authority`, `admin` | Deactivate a delegation |
| `GET` | `/api/v1/escalations` | `department_authority`, `admin` | List escalated requests |
| `PATCH` | `/api/v1/escalations/{escalation_id}/resolve` | `department_authority`, `admin` | Resolve an escalation |
| `GET` | `/api/v1/issued-documents/mine` | Authenticated | List issued certificates belonging to the current student |
| `POST` | `/api/v1/requests/{request_id}/issue-document` | `admin` | Generate final PDF certificate with QR verification code |
| `GET` | `/api/v1/reviewers` | `faculty`, `department_authority`, `admin` | List active authorized faculty/officers for delegation or reassignment |
| `GET` | `/api/v1/verify/{verification_code}` | Public | Verify issued document using minimal non-sensitive metadata |

### Administration

| Method | Endpoint | Auth Required | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/admin/analytics` | `admin`, `department_authority` | Processing summary, bottlenecks, and department statistics |
| `GET` | `/api/v1/admin/users` | `admin`, `department_authority` | List users (department-scoped for HOD) |
| `POST` | `/api/v1/admin/users` | `admin` | Provision student, faculty, department authority, or admin accounts |
| `PATCH` | `/api/v1/admin/users/{user_id}/toggle-active` | `admin` | Activate or deactivate user accounts |
| `POST` | `/api/v1/admin/departments` | `admin` | Create a new department |
| `GET` | `/api/v1/admin/holidays` | Public | List institutional holidays |
| `POST` | `/api/v1/admin/holidays` | `admin` | Add a holiday to the SLA calendar |
| `DELETE` | `/api/v1/admin/holidays/{holiday_id}` | `admin` | Remove a holiday |
| `GET` | `/api/v1/admin/templates` | `admin`, `department_authority` | List certificate PDF templates |
| `POST` | `/api/v1/admin/templates` | `admin` | Create a new certificate PDF template |
| `GET` | `/api/v1/admin/audit-logs` | `admin`, `department_authority` | Retrieve chronological audit trail |
| `POST` | `/api/v1/admin/run-escalation-sweep` | `admin`, `department_authority` | Trigger idempotent SLA deadline reminder and escalation check |
| `GET` | `/api/v1/admin/settings` | Public | Read institution contact details and working days |

---

## 14. Security and Privacy

- **Authentication:** HS256 JWT tokens with expiration issued via HTTP-only `SameSite=Lax` cookie (`secure=True` in production) and Bearer token header. Frontend stores any Bearer token in `sessionStorage` and clears the TanStack Query cache (`queryClient.clear()`) on login, logout, and auth failures to prevent cross-account data bleed.
- **Password Hashing:** `bcrypt` (12 rounds) with SHA-256 pre-hashing for passwords exceeding bcrypt's 72-byte limit.
- **Role-Based Access Control (RBAC):** Server-side dependency checks enforce allowed roles on protected endpoints. Self-registration is locked to `student` only; privileged roles can only be provisioned by an administrator.
- **Strict Approval Authorization:** Decisions validate the authenticated user's ID, active reviewer role, active workflow stage order, direct assignee match, or valid date- and scope-matched delegation. Administrators and department authorities do not bypass stage assignment checks (`403 Forbidden`). Optimistic concurrency (`expected_version`) blocks duplicate or conflicting simultaneous decisions (`409 Conflict`).
- **Input & File Validation:** Pydantic v2 schemas validate API inputs; file uploads check allowed extensions (`pdf`, `jpg`, `jpeg`, `png`), size caps, and binary magic-byte headers (`%PDF-`, JPEG, PNG).
- **Secure Document Access:** Uploaded files and generated PDFs are never mounted as public static directories. They are stored under UUID keys with path-traversal protection and served strictly via authorized download endpoints with `X-Content-Type-Options: nosniff`.
- **Privacy Controls:** Confidential faculty `internal_notes` are stripped from student API responses. Cross-student request/file access returns `403 Forbidden`. Public QR verification returns only institution name, document type, reference number, student initials, department, issue date, and signature status — never email addresses or registration numbers.
- **HTTP Security & Rate Limiting:** Middleware sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`. Sliding-window rate limiting guards login, registration, and password-reset endpoints.
- **Audit Logging:** Submissions, logins, password resets, delegations, workflow versions, reassignments, decisions, escalations, file uploads, and PDF issuances are recorded in `audit_logs`.

---

## 15. Testing

### Backend Automated Test Suite

From the project root (with the backend virtual environment active):

```bash
pytest tests/test_campusflow.py -v
```

The test suite runs against an isolated temporary SQLite database and upload directory and verifies:
- Health endpoint and 14-service document catalogue.
- Invalid login rejection, student registration, and email verification token flow.
- Complete bonafide certificate lifecycle (draft creation, spoofed PDF magic-byte rejection, valid PDF upload, submission, multi-stage approval, PDF issuance with QR code, download, withdrawal lockout after issuance, and minimal public verification response).
- Cross-student access denial and internal note redaction for students.
- Stale optimistic concurrency conflicts and duplicate approval rejections.
- Incomplete application correction request and resubmission revisioning.
- Approver unavailability with no alternate triggering escalation (never auto-approval).
- Dynamic document service creation by admins and idempotent SLA escalation sweeps.
- Strict approval authorization and inbox isolation across roles (including admin/HOD `403 Forbidden` attempts, future-stage `409 Conflict`, verified `decided_by_role` attribution, and global enforcement on Internship NOC).

### Frontend Type Check & Production Build

```bash
cd frontend
npm run build
```

This runs `tsc -b` (strict TypeScript type checking) followed by `vite build`. Note: standalone frontend unit/component and browser E2E test suites (e.g., Vitest / Playwright) are not yet configured in this repository.

### Manual End-to-End Verification Checklist

1. Sign in as **Pooja Sharma** (`pooja.sharma@alderwood.edu`) and submit a new Bonafide Certificate request with a valid PDF/JPG/PNG ID copy.
2. Confirm the request appears in **Dr. Meera Nair**'s **My pending** inbox and **not** in Dr. Arjun Menon's or Priya Kapoor's pending inbox.
3. Confirm Priya Kapoor and Dr. Kavita Rao see a read-only monitoring view with no approval buttons, and direct API approval attempts return `403 Forbidden`.
4. Approve sequentially as Dr. Meera Nair -> Dr. Arjun Menon -> Priya Kapoor, verifying each stage transitions cleanly and removes the request from the completed reviewer's pending inbox.
5. In the admin portal under **Issue documents**, generate the final PDF, download it from the student's **My Documents** page, and open `/verify/<verification-code>` to confirm minimal public metadata.

---

## 16. Troubleshooting

| Issue | Likely Cause & Solution |
| --- | --- |
| **`ModuleNotFoundError` when running `uvicorn` or `alembic`** | Ensure you activated `backend/.venv` and ran `pip install -r requirements.txt` inside it, and execute commands from inside the `backend/` directory. |
| **PowerShell blocks `Activate.ps1`** | Run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once, or execute `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000` directly. |
| **Database connection error (PostgreSQL)** | Confirm PostgreSQL is running (`docker compose ps` or local service), verify credentials/host/port in `DATABASE_URL`, or switch back to `DATABASE_URL=sqlite:///./campusflow.db` for local dev. |
| **Alembic migration failure or out-of-date schema** | Run `alembic current` and `alembic upgrade head` inside `backend/`. If you switched from an older local SQLite dev database created manually, delete `backend/campusflow.db` and re-run `alembic upgrade head && python -m app.seed`. |
| **Frontend cannot reach backend API / CORS errors** | Confirm the backend is running on `http://localhost:8000`, frontend is on `http://localhost:5173`, and `CORS_ORIGINS` in `backend/.env` includes your frontend URL. Vite proxies `/api` to `http://127.0.0.1:8000` by default. |
| **Port `8000` or `5173` already in use** | Stop the existing process or pass `--port 8001` to Uvicorn / `--port 5174` to Vite (and update `vite.config.ts` proxy / `CORS_ORIGINS` accordingly). |
| **File upload rejected with 400 error** | Only genuine `PDF`, `JPG`/`JPEG`, and `PNG` files matching their binary magic-byte signatures and within the size limit (`MAX_UPLOAD_SIZE_MB`) are accepted. Renamed text files will be rejected. |
| **Emails are not arriving in an inbox** | By default `EMAIL_BACKEND=dev_log` logs emails locally without sending externally. To send real emails, set `EMAIL_BACKEND=smtp` and configure valid `SMTP_*` credentials in `backend/.env`. |
| **Old account data appears after switching users** | Refresh the browser or sign out cleanly using the sidebar **Sign out** button; `AuthContext` clears session storage and the React Query cache on login and logout. |

---

## 17. Future Scope

The following enhancements are planned outside the current implementation:

- **Institutional SSO Integration:** SAML 2.0 / OAuth 2.0 / OpenID Connect login with campus identity providers.
- **Background Job Scheduler:** Automated periodic SLA escalation sweeps and asynchronous email dispatch via a task queue (e.g., Celery/Redis or APScheduler) instead of manual triggers.
- **Digital Signatures & PKI:** Integration with institution-issued cryptographic PDF signing certificates for legally signed digital documents.
- **Distributed Rate Limiting:** Redis-backed rate limiting and token revocation for multi-instance production deployments.
- **Automated Frontend & Browser E2E Testing:** Component tests with Vitest/React Testing Library and end-to-end Playwright workflow suites.
- **Dedicated Department HOD & Multi-Campus Support:** Complete departmental leadership directories across all schools and multi-tenant campus configuration.
- **Real-Time Push Updates:** WebSocket or Server-Sent Events notifications in addition to the existing polling interval.
