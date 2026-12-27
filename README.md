# Student learn AI — Learning & Performance Analytics Platform

Full-stack web application for AI-powered assessments, student learning tracking, and performance analytics.

Enables **Admins**, **Instructors**, and **Students** to manage courses and learning materials, generate AI-powered MCQ assessments grounded in uploaded course content, enforce **mandatory instructor review & approval before publication**, deliver tamper-proof timed assessments, compute real PostgreSQL-backed analytics, and automatically generate **personalized learning recommendations** whenever a student scores below **50%** in a topic.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| Frontend | React 18, Vite, Tailwind CSS, React Router v6, Recharts, Axios, Lucide Icons |
| Backend | Python 3.11+, Django 5.1, Django REST Framework, SimpleJWT (rotation + blacklist) |
| Database | PostgreSQL (via `psycopg` + `dj-database-url`; optional local SQLite dev override) |
| AI Engine | Swappable `LLMProvider` adapter — Google Gemini (`gemini-3.5-flash-lite`) or Groq (`llama-3.3-70b-versatile`) with Pydantic JSON validation |
| Material Parsing | `pypdf` (PDF), `python-docx` (DOCX), UTF-8 (TXT) |
| Testing | `pytest` + `pytest-django` |

---

## Demo Test Login Credentials (Seeded)

| Role | Email | Password | Notes |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@learnai.edu` | `Admin@12345` | Manage users, courses, enrollments, platform analytics & CSV export |
| **Instructor** | `instructor@learnai.edu` | `Instructor@12345` | Assigned to `CS301` & `CS204` (includes pending AI draft review & manual-release quiz) |
| **Instructor 2** | `priya.instructor@learnai.edu` | `Instructor@12345` | Assigned to `DS401` |
| **Student** | `student@learnai.edu` | `Student@12345` | Enrolled in `CS301` & `CS204` (NOT `DS401`), has `<50%` recommendation & hidden manual-release result |

Additional seeded students (password: `Student@12345`): `meera@learnai.edu`, `arjun@learnai.edu`, `sneha@learnai.edu`.

---

## Local Setup Instructions

### 1. Backend (Django + PostgreSQL)

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env`:
- Set `DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/student_analytics` (ensure database `student_analytics` exists in PostgreSQL).
- For quick local testing without Postgres credentials yet, you may temporarily set `USE_SQLITE_FOR_DEV=True` (do **not** use in production).
- Set `LLM_PROVIDER=gemini` with `GEMINI_API_KEY=...` (or `LLM_PROVIDER=groq` with `GROQ_API_KEY=...`).

Run migrations, seed demo data, and start the server:

```bash
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

Backend API runs at `http://localhost:8000/api/v1/` (Health check: `GET /api/v1/health/`).

### 2. Frontend (React + Vite)

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Frontend runs at `http://localhost:5173`.

### 3. Run Automated Backend Tests

```bash
cd backend
pytest
```

The test suite verifies all core business rules:
1. Enrollment-only course isolation.
2. RBAC blocking students from Admin/Instructor endpoints.
3. Student AI test request -> `DRAFT` review queue -> publish gate blocked while drafts exist -> approve -> publish.
4. Hidden correct answers during active attempt & unreleased `MANUAL` assessments + hidden recommendations for unreleased scores.
5. Refresh-proof server `expires_at` timer & automatic submission after expiry.
6. Duplicate submission prevention (`409 Conflict` via DB unique constraint + `SELECT FOR UPDATE`).
7. Automatic `< 50%` topic recommendation generation linked to course materials.

---

## Key Workflows & Business Rules

- **AI Question Generation (`apps/ai_engine`):** Student requests an assessment (or instructor triggers directly). Uploaded PDF/DOCX/TXT text is injected inside `<REFERENCE_MATERIAL>` delimiters to mitigate prompt injection. Responses are strictly validated with Pydantic JSON schemas (4 distinct options, valid `A/B/C/D` answer), retried once on transient failure, logged to `ai_generation_logs`, and saved exclusively as `DRAFT` questions.
- **Publication Gate:** `POST /api/v1/instructor/assessments/{id}/publish/` refuses to publish unless `approved_count >= 1` and `draft_count == 0`.
- **Refresh-Proof Timer:** `started_at` and `expires_at` (UTC) live in PostgreSQL. Every load/refresh fetches `server_time` so the frontend computes clock offset and never resets the timer.
- **Duplicate Submission Lock:** `UniqueConstraint(assessment, student)` + `transaction.atomic()` + `select_for_update()` guarantees idempotent grading and blocks duplicate submissions with `409 Conflict`.
- **Zero Answer Leakage:** Active exam payloads use `QuestionStudentExamSerializer` (omitting `correct_option` and `explanation`). Unreleased `MANUAL` assessments hide scores, answers, AND triggered recommendations until the instructor clicks **Release Results**.
- **< 50% Recommendations:** Upon backend grading, any topic scoring `< 50%` automatically generates/updates a `LearningRecommendation` (`HIGH` if `< 30%`, `MEDIUM` for `30–49.9%`) linked to matching course material. Scoring `>= 50%` later automatically marks prior open recommendations `RESOLVED`.

---

## Deployment Checklist (Production)

- **PostgreSQL:** Provision Neon / Supabase / Render Postgres and set `DATABASE_URL`.
- **Backend (Render / Railway):**
  - Root directory: `backend`
  - Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput`
  - Start command: `python manage.py migrate && python manage.py seed_demo_data && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
  - Env vars: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `DATABASE_URL`, `LLM_PROVIDER`, `GEMINI_API_KEY` (or `GROQ_API_KEY`), `LLM_ALLOW_FALLBACK=False` (once live key is configured).
- **Frontend (Vercel / Netlify):**
  - Root directory: `frontend`
  - Build command: `npm run build` | Output: `dist`
  - Env var: `VITE_API_BASE_URL=https://<your-backend-domain>/api/v1`

---

## Requirement Completion Checklist

- [x] Role-based authentication (JWT access + refresh rotation + logout blacklist) for Admin, Instructor, Student
- [x] Admin: manage students, instructors, courses, enrollments, platform analytics & CSV export
- [x] Instructor: upload materials (PDF/DOCX/TXT/Link with text extraction), AI question generation, review/edit/approve/reject, publish gate, release results toggle, student analytics
- [x] Student: enrolled courses & materials only, request AI test workflow, persistent-timer MCQ exam with autosave, duplicate-submission prevention, hidden answers until release, scorecards & `<50%` recommendations
- [x] All statistics calculated live from database records via Recharts
- [x] Search, filtering, and CSV reporting
- [x] Rich idempotent seed data (`seed_demo_data`)
- [x] Automated tests verifying mandatory business rules

## AI Usage Declaration

- **Runtime AI:** The platform integrates Google Gemini / Groq REST APIs server-side to draft MCQ questions from course topics and uploaded reference material. Users never need to supply personal API keys.
- **Development Assistance:** AI coding assistance was used during architecture planning and scaffolding; all code, schemas, security constraints, and business rules are structured for clarity and full team comprehension.

## Known Limitations & Assumptions

- **Single attempt per published assessment:** `UNIQUE(assessment_id, student_id)` enforces one submission per student per assessment to strictly prevent duplicate submissions.
- **Synchronous AI call:** LLM calls run synchronously with a 25s timeout and 1 automatic retry rather than a separate Celery/Redis worker queue (keeps free-tier deployment simple and reliable).
- **File storage:** Production deployments on ephemeral disks (e.g., Render free tier) should attach Cloudinary/S3 storage for uploaded PDFs; extracted text is already cached in PostgreSQL so AI grounding persists regardless.
- **Cold starts:** Free hosting backends may take ~20–30s to wake on the first request after inactivity.
- **Fallback generator:** When no `GEMINI_API_KEY` / `GROQ_API_KEY` is present locally and `LLM_ALLOW_FALLBACK=True`, a deterministic template generator runs so offline tests pass; every call is transparently recorded in `ai_generation_logs` as `provider='fallback'`. Set a real API key and `LLM_ALLOW_FALLBACK=False` for live production use.
