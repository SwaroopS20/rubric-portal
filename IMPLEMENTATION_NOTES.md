# Implementation Notes - Rubric Review Portal

## Approach
Narrow end-to-end slice: **log in -> list submissions -> score against rubric -> write notes -> persist -> reload**.
Chose an equivalent stack to the suggested one (allowed by the brief): **FastAPI + SQLite (local) / Supabase PostgreSQL (deployed) + vanilla JS**, served by one process. `DATABASE_URL` switches the database; SQL is written once and works on both.

## Tools
Python 3.12, FastAPI, Pydantic v2, SQLite (`sqlite3`), vanilla HTML/CSS/JS, pytest + httpx, Git/GitHub.

## Data model
`users`, `sessions`, `criteria` (key, max_score, weight), `submissions`, `reviews` (one row per submission/reviewer/criterion), `review_notes` (notes + weighted total). Unique keys make re-saving an **update**, not a duplicate.

## API
| Method | Path | Access |
|---|---|---|
| POST | /api/login | public |
| GET | /api/me, /api/rubric, /api/submissions, /api/submissions/{id} | any logged-in user |
| POST | /api/submissions/{id}/review | reviewer only |

## Key features
- Weighted score: sum(score / max * weight) out of 100 (Functionality 40, Code quality 30, Documentation 15, Testing 15); live preview in UI.
- Validation on both sides; friendly error messages.
- PBKDF2-hashed demo passwords, random bearer tokens, role check on write.
- Search + filter, empty states, dark-mode friendly CSS, escaped output (XSS-safe).

## Three-day plan (as executed)
1. Journey, data fields, API actions, seed records.
2. UI + API + persistence; main path connected.
3. Invalid-input tests, reload persistence, defect fixes, docs + demo.

## Limitations / next steps
Session tokens do not expire; no admin UI for rubric/submissions; single-process SQLite; add pagination and audit log for production.
