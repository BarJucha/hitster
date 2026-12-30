# Hitster

Muzyczna gra towarzyska (2–6 graczy) polegająca na chronologicznym układaniu utworów na osi czasu oraz przechwytywaniu kart przeciwników za pomocą kolorowych żetonów.

## Dokumentacja projektu

* [ZASADY_GRY.md](./ZASADY_GRY.md) — pełna, nietechniczna instrukcja rozgrywki dla graczy.
* [ARCHITEKTURA.md](./ARCHITEKTURA.md) — architektura systemu, OAuth 2.0 + Spotify Web Playback SDK, model SQLite i historia niepowtarzających się utworów (LRU).
* [UI_I_MECHANIKI.md](./UI_I_MECHANIKI.md) — 3-strefowy układ stołu gry, kolory graczy, Drag & Drop, maszyna stanów tury i kontrakt REST API.

---

## Szybkie uruchomienie na dowolnym urządzeniu

### 1. Wymagania
* Zainstalowane **[uv](https://docs.astral.sh/uv/)** (automatycznie zarządza Pythonem 3.12+ i zależnościami).
* **Node.js (LTS)** — opcjonalnie (jeśli na urządzeniu nie ma Node.js, można go zainstalować lokalnie w katalogu projektu jedną komendą przez `uv` / `nodeenv`).
* Konto **Spotify Premium** u hosta oraz aplikacja utworzona w [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) z ustawionym Redirect URI:
  ```text
  http://127.0.0.1:8000/api/auth/callback
  ```

### 2. Konfiguracja `.env`

Skopiuj szablon `.env.example` do `.env` i wpisz klucze ze Spotify Developer Dashboard:

```bash
cp .env.example .env
```

> **Ważne:** Spotify wymaga otwierania aplikacji pod jawnym adresem **`http://127.0.0.1:8000`** (nie `http://localhost:8000`).

### 3. Instalacja i start (jednym serwerem)

Jeśli masz zainstalowane narzędzie `just`:

```bash
just setup
just build
just run
```

Lub bezpośrednio przez `uv` i `npm`:

```bash
# 1. Backend
uv sync --directory backend

# 2. Frontend (jeśli nie masz globalnego Node.js: uv run --directory backend nodeenv --node=22.14.0 .nodeenv)
cd frontend && npm install && npm run build && cd ..

# 3. Start aplikacji (FastAPI serwuje API + zbudowany frontend)
uv run --directory backend hitster
```

Otwórz w przeglądarce: **`http://127.0.0.1:8000`**

---

## Tryb developerski (Hot Reload)

* **Backend (port 8000):**
  ```bash
  uv run --directory backend uvicorn hitster.main:app --reload --host 127.0.0.1 --port 8000
  ```
* **Frontend Vite (port 5173, proxy `/api` → `127.0.0.1:8000`):**
  ```bash
  cd frontend && npm run dev
  ```
  *(W trybie developerskim ustaw `FRONTEND_BASE_URL=http://127.0.0.1:5173` w pliku `.env`).*

---

## Testy i jakość kodu

```bash
uv run --directory backend ruff check src tests
uv run --directory backend mypy src tests
uv run --directory backend pytest -v
cd frontend && npm run typecheck
```
