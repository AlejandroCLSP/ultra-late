# Deployment Guide: UK Exam Paper Platform

## Overview

This is a local-first platform for collecting, organising, and building UK
exam papers. It runs entirely on your machine — no external services required
except optionally Redis (for Celery task queue) and Playwright (for E2E tests).

The platform has two main processes:
- **Backend**: FastAPI (Python 3.12) — `http://localhost:8000`
- **Frontend**: Vite + React (Node.js) — `http://localhost:5173`

---

## Path-with-Spaces Issue

macOS and Linux shells can have issues with paths that contain spaces. The
working directory for this project is:

```
/Users/<you>/Business model/11pm - PDF tool/exam-platform/
```

The space in `Business model` and `11pm - PDF tool` can cause problems with
`make` commands.

**Recommended: Always quote the path or `cd` first:**

```bash
# Option A: cd into the directory (avoids the space issue entirely)
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform"

# Option B: Use the full quoted path in commands
"/Users/<you>/Business model/11pm - PDF tool/exam-platform/backend/.venv/bin/pytest"
```

**If `make` fails due to the path, use direct venv commands instead:**

```bash
# Instead of: make dev-backend
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform"
backend/.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 \
  --app-dir backend

# Instead of: make test-backend
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform"
backend/.venv/bin/pytest backend/tests/ -v

# Instead of: make dev-frontend
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform"
cd frontend && npm run dev
```

---

## Environment Requirements

| Tool | Minimum Version |
|------|----------------|
| Python | 3.12 |
| Node.js | 18+ |
| npm | 9+ |
| SQLite | 3.35+ (bundled with Python) |
| Redis | 7+ (optional, for async crawls) |

---

## First-Run Setup

### 1. Clone / open the project

```bash
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform"
```

### 2. Set up the Python backend

```bash
# Create virtual environment
python3.12 -m venv backend/.venv

# Activate (macOS/Linux)
source backend/.venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt
```

### 3. Set up the frontend

```bash
cd frontend
npm install
cd ..
```

### 4. Environment variables

Create `backend/.env`:

```env
# Core settings
DATABASE_URL=sqlite:///./exam-platform.db
DATA_ROOT=/exam-platform-data/
ENVIRONMENT=development

# CORS (frontend dev server)
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]

# Crawl settings (optional overrides)
CRAWL_RATE_LIMIT_PER_SECOND=1
METADATA_CONFIDENCE_THRESHOLD=0.7
EXTRACTION_CONFIDENCE_THRESHOLD=0.7

# Redis (optional — only required for Celery async crawls)
REDIS_URL=redis://localhost:6379/0
```

### 5. Initialise the database

```bash
cd backend
.venv/bin/alembic upgrade head
cd ..
```

### 6. Create the data storage directories

```bash
mkdir -p /exam-platform-data/{public,private,questions/images,questions/equations,mark_schemes/extracted,examiner_insights,exports,logs,logos}
```

If you prefer a different location, set `DATA_ROOT` in `.env` accordingly.

---

## Running the Platform

### Start both servers (two terminals)

**Terminal 1 — Backend (FastAPI):**

```bash
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform"
backend/.venv/bin/uvicorn app.main:app \
  --reload \
  --host 127.0.0.1 \
  --port 8000 \
  --app-dir backend
```

**Terminal 2 — Frontend (Vite):**

```bash
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform/frontend"
npm run dev
```

Open `http://localhost:5173` in your browser.

### Admin panel

Navigate to `http://localhost:5173/admin` — no login required for local use.

### API documentation

FastAPI auto-docs: `http://localhost:8000/api/docs`

---

## Running Crawls

Crawls can be triggered:

1. **Via the admin UI** — go to `/admin`, click "Crawl Health", then use the
   "Incremental" or "Full crawl" buttons.

2. **Via the API** (curl):

```bash
# Trigger incremental AQA crawl
curl -X POST http://localhost:8000/api/admin/crawl/trigger \
  -H "Content-Type: application/json" \
  -d '{"board": "aqa", "crawl_type": "incremental"}'
```

3. **Via Makefile** (if make works in your shell):

```bash
make crawl
```

### Async crawls with Celery + Redis

For background crawls (recommended):

```bash
# Start Redis (if not running)
redis-server &

# Start Celery worker
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform"
backend/.venv/bin/celery -A app.tasks worker --loglevel=info --app-dir backend
```

Without Redis, crawls run synchronously in the request thread.

---

## Running Tests

### Backend tests

```bash
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform"
backend/.venv/bin/pytest backend/tests/ -v
```

Run only unit tests:

```bash
backend/.venv/bin/pytest backend/tests/unit/ -v
```

Run only integration tests:

```bash
backend/.venv/bin/pytest backend/tests/integration/ -v
```

### Frontend tests

```bash
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform/frontend"
npm test -- --run
```

Watch mode (development):

```bash
npm test
```

### End-to-end tests (Playwright)

First, ensure both servers are running (see above).

```bash
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform/frontend"

# Install Playwright browsers (first time only)
npx playwright install chromium

# Run E2E tests
npx playwright test
```

---

## Docker Compose (alternative)

For a fully containerised setup:

```bash
cd "/Users/<you>/Business model/11pm - PDF tool/exam-platform"
docker compose up --build
```

Services started:
- `backend` — FastAPI on port 8000
- `frontend` is served as a static build via the backend in production mode

Stop everything:

```bash
docker compose down
```

---

## Configuration Reference

All settings are in `backend/app/config.py` (Pydantic BaseSettings).

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./exam-platform.db` | Database connection string |
| `DATA_ROOT` | `/exam-platform-data/` | Root directory for all stored files |
| `ENVIRONMENT` | `development` | `development` or `production` |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | Allowed frontend origins |
| `CRAWL_RATE_LIMIT_PER_SECOND` | `1` | HTTP requests per second per board |
| `METADATA_CONFIDENCE_THRESHOLD` | `0.7` | Below this, resources go to review queue |
| `EXTRACTION_CONFIDENCE_THRESHOLD` | `0.7` | Below this, questions go to review queue |
| `SPEC_MAPPING_AUTO_APPROVE_THRESHOLD` | `0.85` | Auto-approve spec mappings above this |
| `REDIS_URL` | `redis://localhost:6379/0` | Celery broker (optional) |

---

## Troubleshooting

### "OSError: [Errno 2] No such file or directory: '/exam-platform-data'"

The data directory hasn't been created. Run:

```bash
mkdir -p /exam-platform-data
```

Or set `DATA_ROOT` to a writable path in `.env`.

### "No module named app"

Make sure you run uvicorn with `--app-dir backend` or from inside the
`backend/` directory.

### make: command not found or make fails on spaces

Use direct venv commands — see the "Path-with-Spaces Issue" section above.

### Port 8000 already in use

```bash
lsof -i :8000
kill -9 <PID>
```

Or use a different port: `--port 8001`

### Celery won't connect to Redis

Check Redis is running: `redis-cli ping` should return `PONG`.

If you don't need async crawls, Celery is optional — crawls will run
synchronously when triggered via the API.

### Database locked (SQLite concurrency error)

SQLite doesn't support true concurrent writes. If you run multiple uvicorn
workers, switch to PostgreSQL or use `--workers 1`.

---

## Platform Architecture (Brief)

```
exam-platform/
  backend/           # FastAPI + SQLAlchemy + Celery
    app/
      api/           # REST endpoints (admin, questions, catalogue, etc.)
      models/        # SQLAlchemy ORM models
      schemas/       # Pydantic schemas
      services/      # Business logic (crawler, extraction, export, etc.)
      tasks/         # Celery background tasks
    tests/           # pytest (unit + integration)

  frontend/          # Vite + React + TypeScript + Tailwind
    src/
      pages/         # Top-level page components
      components/    # Reusable UI components
      hooks/         # Custom React hooks
      services/      # API client functions
      store/         # Zustand state
      types/         # TypeScript type definitions
    src/__tests__/   # vitest unit tests + Playwright E2E specs

  templates/         # HTML/CSS export templates
```

### API routes summary

| Prefix | Purpose |
|--------|---------|
| `GET /api/health` | Health check |
| `GET/POST /api/catalogue` | Resource catalogue |
| `GET/POST /api/questions` | Question browser |
| `GET/POST /api/builder/papers` | Paper builder |
| `GET /api/export/paper/{id}` | PDF/HTML export |
| `GET/POST /api/admin/*` | Admin panel (crawl, review, storage, users) |
| `GET/POST /api/auth/*` | Authentication |
| `GET/POST /api/collections/*` | Collections |

---

## Development Workflow

1. Make code changes
2. Backend auto-reloads (uvicorn --reload)
3. Frontend hot-reloads (Vite HMR)
4. Run tests: `backend/.venv/bin/pytest` and `npm test -- --run`
5. Commit via `git commit` or the `/buddy:commit` slash command
