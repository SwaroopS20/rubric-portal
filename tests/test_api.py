import os, tempfile, importlib
import pytest
from fastapi.testclient import TestClient


def _setup_db(monkeypatch, tmp_path, name, seed):
    """SQLite temp file by default; set TEST_DATABASE_URL to run the same tests on PostgreSQL."""
    monkeypatch.setenv("RUBRIC_SEED", seed)
    pg = os.environ.get("TEST_DATABASE_URL")
    if pg:
        import psycopg
        with psycopg.connect(pg, autocommit=True) as conn:
            conn.execute("DROP SCHEMA public CASCADE")
            conn.execute("CREATE SCHEMA public")
        monkeypatch.setenv("DATABASE_URL", pg)
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setenv("RUBRIC_DB", str(tmp_path / name))
    from backend import db, main
    importlib.reload(db); importlib.reload(main)
    return main


@pytest.fixture()
def client(tmp_path, monkeypatch):
    main = _setup_db(monkeypatch, tmp_path, "t.db", "1")
    with TestClient(main.app) as c:
        yield c


def login(c, user="riya", pw="demo123"):
    r = c.post("/api/login", json={"username": user, "password": pw})
    return {"Authorization": "Bearer " + r.json()["token"]} if r.status_code == 200 else r


GOOD = {"scores": {"functionality": 4, "code_quality": 5, "documentation": 3, "testing": 4}, "notes": "Solid work, add more tests."}


def test_login_fail(client):
    assert client.post("/api/login", json={"username": "riya", "password": "bad"}).status_code == 401


def test_requires_auth(client):
    assert client.get("/api/submissions").status_code == 401


def test_save_review_and_persist(client):
    h = login(client)
    r = client.post("/api/submissions/1/review", json=GOOD, headers=h)
    assert r.status_code == 200 and r.json()["total"] == 83.0
    d = client.get("/api/submissions/1", headers=h).json()
    assert d["reviews"][0]["notes"] == GOOD["notes"] and d["reviews"][0]["mine"]


def test_update_replaces_not_duplicates(client):
    h = login(client)
    client.post("/api/submissions/1/review", json=GOOD, headers=h)
    new = {**GOOD, "notes": "Updated notes after re-check."}
    client.post("/api/submissions/1/review", json=new, headers=h)
    d = client.get("/api/submissions/1", headers=h).json()
    assert len(d["reviews"]) == 1 and d["reviews"][0]["notes"] == new["notes"]


@pytest.mark.parametrize("bad", [
    {"scores": {"functionality": 9, "code_quality": 5, "documentation": 3, "testing": 4}, "notes": "long enough note"},
    {"scores": {"functionality": -1, "code_quality": 5, "documentation": 3, "testing": 4}, "notes": "long enough note"},
    {"scores": {"functionality": 4}, "notes": "long enough note"},
    {"scores": {"functionality": "x", "code_quality": 5, "documentation": 3, "testing": 4}, "notes": "long enough note"},
    {"scores": GOOD["scores"], "notes": "short"},
    {"scores": GOOD["scores"], "notes": "         "},
    {"scores": GOOD["scores"], "notes": "a" * 1001},
])
def test_invalid_rejected(client, bad):
    h = login(client)
    assert client.post("/api/submissions/1/review", json=bad, headers=h).status_code == 422


def test_viewer_forbidden(client):
    h = login(client, "meera")
    assert client.post("/api/submissions/1/review", json=GOOD, headers=h).status_code == 403
    assert client.get("/api/submissions", headers=h).status_code == 200


def test_missing_submission(client):
    h = login(client)
    assert client.post("/api/submissions/999/review", json=GOOD, headers=h).status_code == 404


def test_empty_state(tmp_path, monkeypatch):
    main = _setup_db(monkeypatch, tmp_path, "e.db", "0")
    with TestClient(main.app) as c:
        h = login(c)
        assert c.get("/api/submissions", headers=h).json() == []
