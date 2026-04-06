# =============================================================
# exam-platform — Makefile
# Common developer commands for solo workflow.
# Run from the exam-platform/ directory.
# =============================================================

BACKEND_DIR   := backend
FRONTEND_DIR  := frontend
PYTHON        := $(BACKEND_DIR)/.venv/bin/python
PIP           := $(BACKEND_DIR)/.venv/bin/pip
PYTEST        := $(BACKEND_DIR)/.venv/bin/pytest
UVICORN       := $(BACKEND_DIR)/.venv/bin/uvicorn
ALEMBIC       := $(BACKEND_DIR)/.venv/bin/alembic
NODE_BIN      := $(FRONTEND_DIR)/node_modules/.bin

.PHONY: setup dev-backend dev-frontend test-backend test-frontend lint migrate crawl docker-up docker-down help

# Default target
help:
	@echo ""
	@echo "  exam-platform Makefile targets"
	@echo "  ================================"
	@echo "  make setup          — Create venv, install all deps (backend + frontend)"
	@echo "  make dev-backend    — Start FastAPI dev server (uvicorn --reload)"
	@echo "  make dev-frontend   — Start Vite dev server"
	@echo "  make test-backend   — Run pytest (all backend tests)"
	@echo "  make test-frontend  — Run vitest (all frontend tests)"
	@echo "  make lint           — Run ruff (backend) + eslint (frontend)"
	@echo "  make migrate        — Run alembic upgrade head"
	@echo "  make crawl          — Trigger manual crawl via Celery task"
	@echo "  make docker-up      — docker compose up -d"
	@echo "  make docker-down    — docker compose down"
	@echo ""

# ----------------------------------------------------------------
# setup: install all dependencies
# ----------------------------------------------------------------
setup:
	@echo "[setup] Creating Python virtual environment..."
	python3 -m venv $(BACKEND_DIR)/.venv
	@echo "[setup] Installing backend dependencies..."
	$(PIP) install --quiet -r $(BACKEND_DIR)/requirements.txt
	$(PIP) install --quiet -r $(BACKEND_DIR)/requirements-dev.txt
	@echo "[setup] Installing frontend dependencies..."
	cd $(FRONTEND_DIR) && npm install --silent
	@echo "[setup] Done. Run 'make dev-backend' and 'make dev-frontend' to start."

# ----------------------------------------------------------------
# dev-backend: start FastAPI with live reload
# ----------------------------------------------------------------
dev-backend:
	@echo "[dev-backend] Starting uvicorn on http://localhost:8000 ..."
	cd $(BACKEND_DIR) && $(UVICORN) app.main:app --reload --host 0.0.0.0 --port 8000

# ----------------------------------------------------------------
# dev-frontend: start Vite dev server
# ----------------------------------------------------------------
dev-frontend:
	@echo "[dev-frontend] Starting Vite on http://localhost:5173 ..."
	cd $(FRONTEND_DIR) && $(NODE_BIN)/vite

# ----------------------------------------------------------------
# test-backend: run pytest
# ----------------------------------------------------------------
test-backend:
	@echo "[test-backend] Running pytest..."
	cd $(BACKEND_DIR) && $(PYTEST) tests/ -v --tb=short

# ----------------------------------------------------------------
# test-frontend: run vitest
# ----------------------------------------------------------------
test-frontend:
	@echo "[test-frontend] Running vitest..."
	cd $(FRONTEND_DIR) && $(NODE_BIN)/vitest run

# ----------------------------------------------------------------
# lint: ruff (backend) + eslint (frontend)
# ----------------------------------------------------------------
lint:
	@echo "[lint] Running ruff on backend..."
	$(BACKEND_DIR)/.venv/bin/ruff check $(BACKEND_DIR)/app $(BACKEND_DIR)/tests
	@echo "[lint] Running eslint on frontend..."
	cd $(FRONTEND_DIR) && $(NODE_BIN)/eslint src --ext .ts,.tsx --max-warnings 0

# ----------------------------------------------------------------
# migrate: apply all pending Alembic migrations
# ----------------------------------------------------------------
migrate:
	@echo "[migrate] Running alembic upgrade head..."
	cd $(BACKEND_DIR) && $(ALEMBIC) upgrade head

# ----------------------------------------------------------------
# crawl: trigger a manual crawl (requires Redis + Celery running)
# ----------------------------------------------------------------
crawl:
	@echo "[crawl] Triggering crawl task via Celery..."
	cd $(BACKEND_DIR) && $(PYTHON) -c "from app.tasks.crawl import trigger_full_crawl; trigger_full_crawl.delay()"

# ----------------------------------------------------------------
# docker-up / docker-down
# ----------------------------------------------------------------
docker-up:
	@echo "[docker-up] Starting services..."
	docker compose up -d

docker-down:
	@echo "[docker-down] Stopping services..."
	docker compose down
