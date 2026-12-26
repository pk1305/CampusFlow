# CampusFlow — Your Campus, Simplified.

CampusFlow is a full-stack university document request, approval, and tracking platform. It digitizes bonafide certificates, No Objection Certificates, On Duty permissions, internship approvals, and institutional clearances while preserving authentic multi-stage approval hierarchies.

Designed with a calm, light glassmorphism aesthetic inspired by sunlit university architecture (`#F7F8F4` warm ivory, `#DCE8DF` soft sage green, `#416354` deep forest green, `#E1E9F4` mist blue, `#EBDDC9` warm sand, `#26332E` charcoal), paired with `Playfair Display` headings and `Plus Jakarta Sans` UI typography.

> **Note:** Development seed data uses the fictional **Alderwood University** and fictional accounts. Never enable `SEED_DEMO_DATA=true` in production.

## Repository Structure

```
campusflow/
├── backend/              # FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, ReportLab + QR PDF
├── frontend/             # React 18, Vite, TypeScript, Tailwind CSS, TanStack Query, Framer Motion
├── docs/                 # Architecture, ER diagram, state machine & permissions matrix
├── tests/                # End-to-end backend API, workflow, security & edge-case pytest suite
├── docker-compose.yml    # PostgreSQL + backend + frontend services
└── .env.example          # Environment configuration reference
```

## Quick Start (Local Development — zero Docker required)

### 1. Backend (FastAPI + SQLite fallback + Alembic)

```bash
cd campusflow/backend
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

Interactive Swagger docs: `http://localhost:8000/api/docs`

### 2. Frontend (React + Vite)

```bash
cd campusflow/frontend
npm install
npm run dev
```

Open: `http://localhost:5173`

## Production / PostgreSQL via Docker Compose

```bash
cd campusflow
cp .env.example .env
docker compose up --build
```

## Fictional Development Demo Accounts

Password for all seeded demo accounts: **`CampusFlow@2026`**

| Role | Name | Email | Demo Scenario |
| --- | --- | --- | --- |
| Student | Pooja Sharma | `pooja.sharma@alderwood.edu` | Issued bonafide PDF (`CFV-AWU6-2026-DEMO`), NOC in HOD review, correction needed, escalated hackathon, delegated IV, draft, approved fee cert |
| Student | Aarav Mehta | `aarav.mehta@alderwood.edu` | Rejected retest, advisor unavailable with no alternate (cross-student auth check) |
| Faculty (Advisor) | Dr. Meera Nair | `meera.nair@alderwood.edu` | Academic advisor & department coordinator |
| Faculty (Coordinator) | Dr. Arjun Menon | `arjun.menon@alderwood.edu` | Internship coordinator & active alternate for Prof. Rohan Kulkarni |
| Department Authority | Dr. Kavita Rao | `hod.cse@alderwood.edu` | HOD (CSE), escalations & departmental oversight |
| Admin Officer | Priya Kapoor | `admin@alderwood.edu` | Document services, workflow versioning, issuance, holidays, audit logs |

## Environment Variables

See [`.env.example`](.env.example) for full documentation:
- `DATABASE_URL`: PostgreSQL URL (`postgresql+psycopg://...`) or SQLite fallback for local dev.
- `STORAGE_BACKEND`: `local` (protected private directory, served strictly via authenticated endpoints) or `s3` (S3-compatible private bucket).
- `EMAIL_BACKEND`: `dev_log` (honestly records locally without claiming SMTP sent) or `smtp` (real SMTP provider credentials).
- `SEED_DEMO_DATA`: `true` in development only.

## Running Automated Tests

```bash
cd campusflow
pytest tests/test_campusflow.py -v
```

## Architecture & Security

See [`docs/architecture.md`](docs/architecture.md) for the Mermaid ER diagram, request state machine, workflow delegation logic, and role permissions matrix.
