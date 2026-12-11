# Rubric Review Portal (FS-034)

Standalone prototype for a fictional client: reviewers **score submissions** against a weighted rubric and write **reviewer notes**. All data is synthetic; no real credentials or personal data.

## Run (easiest: double-click `run.bat` on Windows, or `./run.sh`)

Do NOT open frontend/index.html directly - it needs the server.
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload
# open http://127.0.0.1:8000
```
Demo logins (synthetic): `riya` / `arjun` = reviewer, `meera` = viewer (read-only). Password `demo123`.

Start with an empty database to see the empty state: `RUBRIC_SEED=0 RUBRIC_DB=empty.db uvicorn backend.main:app`

## Test
```bash
python -m pytest -q tests     # 14 tests
```

## Acceptance checks -> where they are met
| Check | Evidence |
|---|---|
| Workflow UI -> storage | Login -> pick submission -> enter scores + notes -> Save -> row in SQLite (`rubric.db`) |
| Refresh preserves records | Reviews are in SQLite; session token in localStorage; form reloads your saved review |
| Invalid input rejected | Client checks + server (Pydantic + range checks): scores 0-5 integers, all criteria required, notes 10-1000 chars. See `tests/test_api.py` |
| Empty state works | "No submissions yet", "No submissions match", "No reviews yet" messages |
| Roles restricted | Only `reviewer` can POST a review (403 for viewer); every endpoint needs a token (401) |
| No real data | Fictional teams/users, demo passwords only |

## Deploy online (Render, free)
1. Push this folder to a GitHub repo (the repo root must contain `backend/`, `frontend/`, `requirements.txt`, `render.yaml`).
2. On render.com: New + -> Web Service -> connect the repo.
3. Build command: `pip install -r requirements.txt`  |  Start command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`  |  Plan: Free.
4. Open the `https://....onrender.com` link. Note: free instances sleep after ~15 min idle (first load takes ~1 min) and the SQLite file resets on redeploy; demo data is re-seeded automatically.

## Deploy on Vercel + Supabase
The app uses **SQLite locally** and **Supabase PostgreSQL** when the `DATABASE_URL` environment variable is set.
1. Supabase: create a project -> Project Settings -> Database -> Connection string -> **Transaction pooler** (port 6543). Copy it and put your DB password in (URL-encode special characters).
2. (Optional) run `supabase_schema.sql` in the Supabase SQL Editor. The app also creates the tables and demo data itself on the first request.
3. Vercel: Add New -> Project -> import the GitHub repo (branch `main`). Framework preset: Other.
4. Vercel -> Settings -> Environment Variables: add `DATABASE_URL` = the pooler string. Deploy.
5. Open the `.vercel.app` link. Reviews are stored in Supabase and survive refreshes and redeploys.

Run the same tests on Postgres: `TEST_DATABASE_URL=postgresql://... python -m pytest -q tests`
