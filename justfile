# Hitster — Task Runner (just)

set shell := ["bash", "-cu"]

# Stawia lokalne środowisko .nodeenv na pierwszym miejscu w PATH
# (chroni na WSL przed przypadkowym wywołaniem windowsowego npm z /mnt/c/...)
export PATH := justfile_directory() + "/.nodeenv/bin:" + env("PATH")

default:
    @just --list

# Wewnętrzny helper: upewnia się, że mamy natywny (nie-windowsowy na WSL) Node.js + npm
_ensure-node:
    @NPM_BIN="$(command -v npm 2>/dev/null || true)"; \
    if [ -z "$NPM_BIN" ] || [[ "$NPM_BIN" == /mnt/* ]]; then \
        echo "Brak natywnego Node.js w Linux/WSL — instaluję lokalnie w .nodeenv przez uv..."; \
        uv run --directory backend nodeenv --force --node=22.14.0 .nodeenv; \
    fi

# Pełna instalacja zależności (backend przez uv + frontend przez natywny npm)
setup:
    uv sync --directory backend
    @just _ensure-node
    npm --prefix frontend install

# Budowanie produkcyjnego frontendu do frontend/dist (serwowanego przez FastAPI)
build: _ensure-node
    npm --prefix frontend run build

# Uruchomienie całej aplikacji na 1 serwerze: http://127.0.0.1:8000
run:
    uv run --directory backend hitster

# Tryb developerski — backend z hot-reload (http://127.0.0.1:8000)
dev-backend:
    uv run --directory backend uvicorn hitster.main:app --reload --host 127.0.0.1 --port 8000

# Tryb developerski — frontend Vite z proxy /api (http://127.0.0.1:5173)
dev-frontend: _ensure-node
    npm --prefix frontend run dev

# Testy i statyczna analiza kodu (ruff + mypy --strict + pytest + tsc)
check: _ensure-node
    uv run --directory backend ruff check src tests
    uv run --directory backend mypy src tests
    uv run --directory backend pytest -v
    npm --prefix frontend run typecheck
