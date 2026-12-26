"""Next phase, vibeloop6: festivals, state language, exam weeks (state_season) and family check-ins (family_circle); all OFF."""
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M, realtime, state_season as S


def _on(monkeypatch, *keys):
    monkeypatch.setattr(realtime, "feature", lambda db, u, k, side=None: k in keys)


def _riya(state="TN"):
    db = SessionLocal(); u = db.scalar(select(M.User).where(M.User.email == "riya@vibeloop.app")); u.state = state; db.commit(); uid = u.id; db.close(); return uid


def test_off_says_nothing(client, riya):
    _riya(); assert client.get("/me/season", headers=riya).json() == {"state": "TN"}


def test_season_parts(client, riya, admin, monkeypatch):
    _riya(); _on(monkeypatch, "festivalCalendar", "motherTongue", "examMode"); today = S._today()
    assert client.put("/admin/season", headers=riya, json={"langs": {"TN": "en"}}).status_code == 403
    r = client.put("/admin/season", headers=admin, json={"festival_dates": {"tn": {"Pongal": today, "Made up": today, "Puthandu": "2000-04-14"}},
                                                       "exam_weeks": {"TN": [{"from": today, "to": today, "label": "Class 12"}]}})
    assert r.status_code == 200 and r.json()["festival_dates"] == {"TN": {"Pongal": today, "Puthandu": "2000-04-14"}}
    s = client.get("/me/season", headers=riya).json()
    assert s["festivals"] == [{"name": "Pongal", "date": today, "today": True}] and s["language"] == "ta" and s["exam"] == {"label": "Class 12", "until": today}
    assert client.put("/me/season", headers=riya, json={"noExam": True}).status_code == 200 and "exam" not in client.get("/me/season", headers=riya).json()
    assert client.put("/admin/season", headers=admin, json={"exam_weeks": {"TN": [{"from": "2027-02-02", "to": "2027-02-01"}]}}).status_code == 422
    assert client.put("/admin/season", headers=admin, json={"festival_dates": {"TN": {"Pongal": "soon"}}}).status_code == 422


def test_family_checkins(client, riya, admin, monkeypatch):
    uid = _riya(); db = SessionLocal(); c = M.Conv(title="Home", group=True, members=[uid, "someone"]); d = M.Conv(title="Other", group=True, members=["x"]); db.add_all([c, d]); db.commit(); cid, did = c.id, d.id; db.close()
    assert client.get(f"/conv/{cid}/family", headers=riya).status_code == 404                 # switch off
    _on(monkeypatch, "familyCircle")
    r = client.get(f"/conv/{did}/family", headers=riya); assert (r.status_code, r.json()["detail"]) == (404, "Conversation not found")      # not a member (a closed switch says "Not found")
    r = client.post(f"/conv/{cid}/family/checkin", headers=riya, json={"kind": "home"}); assert r.status_code == 409, r.text      # was 404 once on GitHub, 26 Dec 20:10: the text says which one
    assert client.put(f"/conv/{cid}/family", headers=riya, json={"on": True}).json() == {"on": True}
    assert client.post(f"/conv/{cid}/family/checkin", headers=riya, json={"kind": "moon"}).status_code == 422
    assert client.post(f"/conv/{cid}/family/checkin", headers=riya, json={"kind": "home", "note": " back "}).json()["note"] == "back"
    b = client.get(f"/conv/{cid}/family", headers=riya).json(); assert b["on"] and [p["id"] for p in b["people"]] == [uid] and b["people"][0]["kind"] == "home"
