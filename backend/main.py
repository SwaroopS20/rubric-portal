"""Rubric Review Portal - FastAPI backend (fictional client, synthetic data)."""
import secrets
from pathlib import Path
from typing import Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import db

app = FastAPI(title="Rubric Review Portal")
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


# ---------- schemas (server-side validation) ----------
class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=100)


class ReviewIn(BaseModel):
    scores: Dict[str, int]
    notes: str = Field(min_length=10, max_length=1000)

    @field_validator("notes")
    @classmethod
    def notes_not_blank(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 10:
            raise ValueError("Reviewer notes must be at least 10 characters")
        return v


# ---------- auth ----------
def current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing or invalid token")
    token = authorization[7:]
    with db.get_conn() as c:
        row = c.execute(
            "SELECT u.id, u.username, u.full_name, u.role FROM sessions s "
            "JOIN users u ON u.id = s.user_id WHERE s.token = ?",
            (token,),
        ).fetchone()
    if not row:
        raise HTTPException(401, "Session expired, please log in again")
    return dict(row)


def require_reviewer(user=Depends(current_user)):
    if user["role"] != "reviewer":
        raise HTTPException(403, "Only reviewers can score submissions")
    return user


@app.post("/api/login")
def login(body: LoginIn):
    with db.get_conn() as c:
        u = c.execute("SELECT * FROM users WHERE username = ?", (body.username.strip().lower(),)).fetchone()
        if not u or not secrets.compare_digest(u["pw_hash"], db.hash_pw(body.password, u["salt"])):
            raise HTTPException(401, "Invalid username or password")
        token = secrets.token_urlsafe(32)
        c.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?,?,?)", (token, u["id"], db.now()))
    return {"token": token, "user": {"username": u["username"], "full_name": u["full_name"], "role": u["role"]}}


@app.get("/api/me")
def me(user=Depends(current_user)):
    return user


# ---------- rubric + submissions ----------
@app.get("/api/rubric")
def rubric(user=Depends(current_user)):
    with db.get_conn() as c:
        return [dict(r) for r in c.execute("SELECT key,label,description,max_score,weight FROM criteria ORDER BY id")]


def _total(scores: Dict[str, int], criteria) -> float:
    return round(sum(scores[c["key"]] / c["max_score"] * c["weight"] for c in criteria), 1)


@app.get("/api/submissions")
def list_submissions(user=Depends(current_user)):
    with db.get_conn() as c:
        rows = c.execute(
            """SELECT s.id, s.title, s.author, s.summary, s.submitted_at,
                      COUNT(n.reviewer_id) AS review_count,
                      ROUND(CAST(AVG(n.total) AS NUMERIC),1) AS avg_total,
                      MAX(CASE WHEN n.reviewer_id = ? THEN 1 ELSE 0 END) AS reviewed_by_me
               FROM submissions s LEFT JOIN review_notes n ON n.submission_id = s.id
               GROUP BY s.id ORDER BY s.id""",
            (user["id"],),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["avg_total"] = float(d["avg_total"]) if d["avg_total"] is not None else None
        out.append(d)
    return out


@app.get("/api/submissions/{sid}")
def get_submission(sid: int, user=Depends(current_user)):
    with db.get_conn() as c:
        s = c.execute("SELECT * FROM submissions WHERE id = ?", (sid,)).fetchone()
        if not s:
            raise HTTPException(404, "Submission not found")
        reviews = []
        for n in c.execute(
            "SELECT n.*, u.full_name FROM review_notes n JOIN users u ON u.id = n.reviewer_id "
            "WHERE n.submission_id = ? ORDER BY n.updated_at DESC",
            (sid,),
        ).fetchall():
            scores = {
                r["key"]: r["score"]
                for r in c.execute(
                    "SELECT cr.key, r.score FROM reviews r JOIN criteria cr ON cr.id = r.criterion_id "
                    "WHERE r.submission_id = ? AND r.reviewer_id = ?",
                    (sid, n["reviewer_id"]),
                )
            }
            reviews.append(
                {
                    "reviewer": n["full_name"],
                    "mine": n["reviewer_id"] == user["id"],
                    "scores": scores,
                    "total": n["total"],
                    "notes": n["notes"],
                    "updated_at": n["updated_at"],
                }
            )
    return {**dict(s), "reviews": reviews}


@app.post("/api/submissions/{sid}/review")
def save_review(sid: int, body: ReviewIn, user=Depends(require_reviewer)):
    with db.get_conn() as c:
        if not c.execute("SELECT 1 FROM submissions WHERE id = ?", (sid,)).fetchone():
            raise HTTPException(404, "Submission not found")
        criteria = [dict(r) for r in c.execute("SELECT * FROM criteria ORDER BY id")]
        keys = {cr["key"] for cr in criteria}
        if set(body.scores) != keys:
            raise HTTPException(422, f"Scores must be provided for exactly: {', '.join(sorted(keys))}")
        for cr in criteria:
            v = body.scores[cr["key"]]
            if not 0 <= v <= cr["max_score"]:
                raise HTTPException(422, f"{cr['label']} must be between 0 and {cr['max_score']}")
        total = _total(body.scores, criteria)
        for cr in criteria:
            c.execute(
                "INSERT INTO reviews (submission_id,reviewer_id,criterion_id,score) VALUES (?,?,?,?) "
                "ON CONFLICT(submission_id,reviewer_id,criterion_id) DO UPDATE SET score=excluded.score",
                (sid, user["id"], cr["id"], body.scores[cr["key"]]),
            )
        c.execute(
            "INSERT INTO review_notes (submission_id,reviewer_id,notes,total,updated_at) VALUES (?,?,?,?,?) "
            "ON CONFLICT(submission_id,reviewer_id) DO UPDATE SET notes=excluded.notes, "
            "total=excluded.total, updated_at=excluded.updated_at",
            (sid, user["id"], body.notes, total, db.now()),
        )
    return {"ok": True, "total": total}


# ---------- frontend ----------
@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND), name="static")
