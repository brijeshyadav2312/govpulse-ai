# GovPulse AI — Personalized Gov & PSU Job Search

An Indian government/PSU job discovery and matching app. It collects notices from
RSS feeds and Gemini-powered search, verifies official links, stores them in SQLite,
and matches them against a job seeker's age, category, qualification, branch, and
experience.

- **FastAPI backend** (`app.py`) with a single-file, mobile-first web UI (`web/index.html`).
- **Discovery pipeline**: RSS + Gemini structured extraction (`src/rss_fetcher.py`,
  `src/gemini_engine.py`), domain/URL verification (`src/verifier.py`), and SQLite
  persistence with exact + fuzzy deduplication (`src/db.py`).
- **Personalized matching** (`src/matcher.py`): age, category relaxation, degree,
  branch, experience, GATE, sector, and competitive-exam filters, with a relevance
  score and a reason when a notice is ruled out.
- **Seed data**: `data/seed_jobs.json` backs a fresh database until discovery runs.

## Setup

1. Activate the virtual environment (already created at `.venv/`):
   ```powershell
   .venv\Scripts\activate
   ```
2. Copy `.env.example` to `.env` and set your `GEMINI_API_KEY`:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Install dependencies (if needed):
   ```powershell
   pip install -r requirements.txt
   ```

## Run the web app

```powershell
.venv\Scripts\python.exe -m uvicorn app:app --host 0.0.0.0 --port 8000
```

Open <http://localhost:8000>. The UI handles onboarding, the matched/blocked
shortlist, saved notices with deadline countdowns, and profile editing.

## CLI discovery

* **Discover latest jobs across all tracks (RSS + Gemini Search Grounding):**
  ```powershell
  .venv\Scripts\python.exe main.py discover
  ```
* **Discover a single track** (`engineering_tech`, `corporate_psu_management`,
  `banking_insurance`, `upsc_ssc_state_pcs`, `police_defence_railway`):
  ```powershell
  .venv\Scripts\python.exe main.py discover --track engineering_tech --skip-rss
  ```
* **RSS-only extraction (faster, no Google Search tracks):**
  ```powershell
  .venv\Scripts\python.exe main.py discover --rss-only
  ```
* **Check database stats:**
  ```powershell
  .venv\Scripts\python.exe main.py stats
  ```

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/stats` | Job counts and active-job total. |
| `POST` | `/api/profile` | Create/update a profile. |
| `GET` | `/api/profile/{id}` | Load a profile. |
| `GET` | `/api/jobs/matched?profile_id=…` | Eligible + blocked notices for a profile. |
| `POST` | `/api/discover` | Trigger RSS discovery (cooldown-limited). |
| `GET` | `/api/logo?domain=…` | Cached favicon redirect for a validated public domain. |
| `GET` | `/api/logo/image?domain=…` | Same-origin logo bytes from a cached provider, with browser caching. |

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

End-to-end UI tests (Playwright, desktop + mobile, includes axe accessibility scans):

```powershell
npm install
npm run e2e:install   # first run only: downloads Chromium
npm run e2e
```

## Deploy on Render (Free Tier)

1. On [render.com](https://render.com/), create a **Blueprint** or **Web Service**
   from this repository.
2. Render reads `render.yaml` (`pip install -r requirements.txt` and
   `uvicorn app:app --host 0.0.0.0 --port $PORT`).
3. Add your **`GEMINI_API_KEY`** (or comma-separated `GEMINI_API_KEYS`) under
   **Environment Variables**.
4. *(Optional auto-refresh)* In the GitHub repo under
   **Settings → Secrets and variables → Actions → Variables**, add
   `RENDER_APP_URL` = `https://your-app.onrender.com` so
   `.github/workflows/keep_fresh.yml` refreshes jobs every 6 hours.

> **Storage note:** Render's free filesystem is ephemeral, so a local SQLite database
> is rebuilt from `data/seed_jobs.json` (plus a fresh discovery run) after each
> restart. For durable history, create a free [Turso](https://turso.tech) database
> and set `TURSO_DATABASE_URL` (`libsql://…`) and `TURSO_AUTH_TOKEN` in Render's
> environment; the app switches to Turso automatically when those are present.
> Otherwise it keeps using `JOBSEARCH_DB_PATH` (a persistent volume also works).

## Notes on correctness

- Discovery and AI calls are rate-limited by `DISCOVER_COOLDOWN_SECONDS` (default 300).
- Every notice carries a trust level (`VERIFIED`, `PARTIAL`, `UNVERIFIED`) based on
  its official domain and live URL check; the UI shows it on cards and in details.
- Deadlines that cannot be parsed are flagged as unknown rather than silently
  treated as still open.
