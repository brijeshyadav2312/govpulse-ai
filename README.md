# Indian Gov & PSU Job Discovery & WhatsApp Channel Engine

Automated pipeline using **Gemini API (`google-genai` + Google Search Grounding)**, **RSS feeds**, and **SQLite deduplication** to discover, structure, and format active Indian Government, Semi-Gov, PSU, Engineering, Corporate (HR/Manager/Lead/Dev), and Competitive Exam notifications without duplicates.

## Setup

1. Activate the virtual environment (already created at `.venv/`):
   ```powershell
   .venv\Scripts\activate
   ```
2. Copy `.env.example` to `.env` and set your `GEMINI_API_KEY`:
   ```powershell
   Copy-Item .env.example .env
   ```

## Usage

* **Discover latest jobs across all tracks (RSS + Gemini Search Grounding):**
  ```powershell
  .venv\Scripts\python.exe main.py discover
  ```
* **Discover a single track** (`engineering_tech`, `corporate_psu_management`, `banking_insurance`, `upsc_ssc_state_pcs`, `police_defence_railway`):
  ```powershell
  .venv\Scripts\python.exe main.py discover --track engineering_tech --skip-rss
  ```
* **Preview formatted WhatsApp Channel posts:**
  ```powershell
  .venv\Scripts\python.exe main.py preview --limit 10
  ```
* **Export ready-to-forward WhatsApp posts to `output/` (marks them as posted in SQLite):**
  ```powershell
  .venv\Scripts\python.exe main.py publish --mode export --limit 5
  ```
* **Publish directly to a WhatsApp Channel via Whapi.Cloud** (requires `WHAPI_TOKEN` & `WHAPI_CHANNEL_ID` in `.env`):
  ```powershell
  .venv\Scripts\python.exe main.py publish --mode whapi --limit 5
  ```
* **Check database stats:**
  ```powershell
  .venv\Scripts\python.exe main.py stats
  ```
