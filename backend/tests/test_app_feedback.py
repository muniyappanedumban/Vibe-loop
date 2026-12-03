"""The "How is VibeLoop for you?" question: rarely asked, and nobody can be found from an answer."""
import pytest
from sqlalchemy import select
from app import config_resolver as R, models as M, routes_app_feedback as F
from app.cache import cache
from app.db import SessionLocal

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "appFeedback", True); cache.clear()
    with SessionLocal() as db: db.get(M.User, "usr_riya").created_at = M.now_ms() - 30 * 86_400_000; db.commit()
    yield
    cache.clear()

def test_off(client, riya):
    assert client.get("/feedback/due", headers=riya).json() == {"due": False} and client.post("/feedback", json={"score": 5}, headers=riya).status_code == 404

def test_asked_once(client, riya, admin, on, monkeypatch):
    due = lambda: client.get("/feedback/due", headers=riya).json()["due"]  # noqa: E731
    give = lambda **k: client.post("/feedback", json=k, headers=riya).status_code  # noqa: E731
    assert due() and give(score=6) == 422 and give() == 200 and not due()                    # "not now": not asked again, but may still answer
    assert give(score=4, note=" good ") == 200 and give(score=1) == 409
    r = client.get("/admin/feedback", headers=admin); b = r.json()
    assert client.get("/admin/feedback", headers=riya).status_code == 403 and (b["count"], b["average"], b["notes"][0]["note"]) == (1, 4.0, "good")
    with SessionLocal() as db:
        row = db.scalars(select(M.KV).where(M.KV.ns == F.NS)).one(); assert "riya" not in row.key + str(row.value) and set(row.value) == {"app", "score", "note"}
        assert db.get(M.KV, (F.LAST, "usr_riya")).value == {"week": F.week(), "gave": True}
    w = F.week(); monkeypatch.setattr(F, "week", lambda: w + F.EVERY); assert due()
    monkeypatch.setattr(F, "week", lambda: w + F.KEEP + 1); assert give(score=2) == 200
    with SessionLocal() as db: assert [x.value["score"] for x in db.scalars(select(M.KV).where(M.KV.ns == F.NS))] == [2]      # the old answer is gone

def test_not_in_the_first_two_weeks(client, riya, on):
    with SessionLocal() as db: db.get(M.User, "usr_riya").created_at = M.now_ms(); db.commit()
    assert client.get("/feedback/due", headers=riya).json() == {"due": False}
