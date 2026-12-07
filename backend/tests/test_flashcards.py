"""Private flashcards: spaced repetition, and one reminder a day when cards are due. Off by default."""
import pytest
from app import config_resolver as R, flashcards as F, models as M
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "flashcards", True); cache.clear(); yield; cache.clear()

def add(client, h, **k): return client.post("/me/flashcards", headers=h, json={"front": "Capital of Assam?", "back": "Dispur", **k})
def run():
    with SessionLocal() as db: return F.remind_due(db)

def test_off_by_default(client, riya): assert client.get("/me/flashcards", headers=riya).status_code == 404 and add(client, riya).status_code == 404

def test_cards_come_back_later_and_later(client, riya, on):
    c = add(client, riya, subject=" geo  graphy ").json(); assert c["subject"] == "geo graphy" and add(client, riya, back=" ").status_code == 400
    days = lambda r: round((client.post(f"/me/flashcards/{c['id']}/review", headers=riya, json={"result": r}).json()["due"] - M.now_ms()) / F.DAY, 1)      # noqa: E731
    assert [days(r) for r in ("good", "easy", "easy", "easy", "again")] == [2, 8, 32, 32, 0.0]
    assert client.get("/me/flashcards?due=true", headers=riya).json()["items"] == [] and len(client.get("/me/flashcards?subject=GEO%20graphy", headers=riya).json()["items"]) == 1
    p = client.get("/me/study-progress", headers=riya).json(); assert (p["cards"], p["due"], p["reviewsThisWeek"]) == (1, 0, 5)

def test_nobody_elses(client, riya, on):
    c = add(client, riya).json()["id"]; other = login(client, "u4@demo.vibeloop.app")
    assert client.get("/me/flashcards", headers=other).json()["items"] == [] and client.post(f"/me/flashcards/{c}/review", headers=other, json={"result": "good"}).status_code == 404
    client.delete(f"/me/flashcards/{c}", headers=other); assert len(client.get("/me/flashcards", headers=riya).json()["items"]) == 1
    client.delete(f"/me/flashcards/{c}", headers=riya); assert client.get("/me/flashcards", headers=riya).json()["items"] == []

def test_one_reminder_a_day_when_something_is_due(client, riya, on):
    put = lambda h: client.put("/me/study-reminder", headers=riya, json={"hour": h})      # noqa: E731
    assert put(19).json() == {"hour": 19} and run() == 0 and put(24).status_code == 422
    def early():
        with SessionLocal() as db: r = db.get(M.KV, (F.REM, "usr_riya")); r.value = {**r.value, "next": 1}; db.commit()
    early(); assert run() == 0                    # no card
    add(client, riya); early(); assert run() == 1 and run() == 0
    assert put(None).json() == {"hour": None} and client.get("/me/study-reminder", headers=riya).json() == {"hour": None}

def test_the_next_time_it_is_that_hour(client):
    with SessionLocal() as db:
        noon = 1_764_720_000_000 + 6 * 3_600_000 + 1_800_000; assert (F.next_at(db, "usr_riya", 13, noon) - noon, F.next_at(db, "usr_riya", 12, noon) - noon) == (3_600_000, F.DAY)      # 06:30 UTC is noon in India
