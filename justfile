# Hitster — Task Runner (just)

set shell := ["bash", "-cu"]

default:
    @just --list

# Pełna instalacja zależności (backend przez uv + frontend; instaluje lokalny Node, jeśli brak w systemie)
setup:
    uv sync --directory backend
    @if command -v npm >/dev/null 2>&1; then \
        npm --prefix frontend install; \
    else \
        if [ ! -x .nodeenv/bin/npm ]; then \
            uv run --directory backend nodeenv --node=22.14.0 .nodeenv; \
        fi; \
        PATH="{{justfile_directory()}}/.nodeenv/bin:$$PATH" .nodeenv/bin/npm --prefix frontend install; \
    fi

# Budowanie produkcyjnego frontendu do frontend/dist (serwowanego przez FastAPI)
build:
    @if command -v npm >/dev/null 2>&1; then \
        npm --prefix frontend run build; \
    else \
        PATH="{{justfile_directory()}}/.nodeenv/bin:$$PATH" .nodeenv/bin/npm --prefix frontend run build; \
    fi

# Uruchomienie całej aplikacji na 1 serwerze: http://127.0.0.1:8000
run:
    uv run --directory backend hitster

# Tryb developerski — backend z hot-reload (http://127.0.0.1:8000)
dev-backend:
    uv run --directory backend uvicorn hitster.main:app --reload --host 127.0.0.1 --port 8000

# Tryb developerski — frontend Vite z proxy /api (http://127.0.0.1:5173)
dev-frontend:
    @if command -v npm >/dev/null 2>&1; then \
        npm --prefix frontend run dev; \
    else \
        PATH="{{justfile_directory()}}/.nodeenv/bin:$$PATH" .nodeenv/bin/npm --prefix frontend run dev; \
    fi

# Testy i statyczna analiza kodu (ruff + mypy --strict + pytest + tsc)
check:
    uv run --directory backend ruff check src tests
    uv run --directory backend mypy src tests
    uv run --directory backend pytest -v
    @if command -v npm >/dev/null 2>&1; then \
        npm --prefix frontend run typecheck; \
    else \
        PATH="{{justfile_directory()}}/.nodeenv/bin:$$PATH" .nodeenv/bin/npm --prefix frontend run typecheck; \
    fi
