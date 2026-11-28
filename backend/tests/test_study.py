"""CAT10K M084: flashcards (Leitner), from a visible Study Note, progress, daily revision reminder."""
from app import models as M
from app.db import SessionLocal
from app.routes_study import remind_due, DAY

def test_cards_review_progress_reminder(client, riya):
    c = client.post("/me/flashcards", headers=riya, json={"front": "Capital of TN?", "back": "Chennai", "subject": "geography"}).json()
    assert c["subject"] == "Geography" and c["box"] == 0
    assert client.post("/me/flashcards", headers=riya, json={"front": "x"}).status_code == 400
    assert len(client.get("/me/flashcards?due=true", headers=riya).json()["items"]) == 1
    r = client.post(f"/me/flashcards/{c['id']}/review", headers=riya, json={"result": "easy"}).json()
    assert r["box"] == 2 and r["due"] > c["due"] + 3 * DAY
    assert client.get("/me/flashcards?due=true", headers=riya).json()["items"] == []
    assert client.post(f"/me/flashcards/{c['id']}/review", headers=riya, json={"result": "again"}).json()["box"] == 0
    p = client.get("/me/study-progress", headers=riya).json(); assert p["cards"] == 1 and p["reviewedThisWeek"] == 2
    uid = client.get("/me", headers=riya).json()["id"]
    client.put("/me/wellbeing", headers=riya, json={"tzOffset": 0})
    client.put("/me/study-reminder", headers=riya, json={"on": True, "hourLocal": 7})
    import datetime as dt
    at7 = int(dt.datetime(2030, 1, 1, 7, 5, tzinfo=dt.timezone.utc).timestamp() * 1000)
    with SessionLocal() as db:
        assert remind_due(db, at7) == 1 and remind_due(db, at7 + 60_000) == 0           # once a day
        assert remind_due(db, at7 - 3_600_000) == 0                                      # not the chosen hour
        assert db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.title.like("%flashcard%")).count() == 1
