"""Audit A/MO7 Ghost Mood: OFF by default; a friend sees it only while its author is shown to them as online; a stranger never."""
from app import models as M
from app.db import SessionLocal
from app.realtime import hub
from tests.conftest import login


def test_ghost_mood(client, admin, riya, monkeypatch):
    here = set(); monkeypatch.setattr(hub, "online", lambda uid: uid in here)
    with SessionLocal() as db:
        friend = next(f.friend_id for f in db.query(M.Friend).filter(M.Friend.user_id == "usr_riya") if f.friend_id.startswith("u") and f.friend_id != "usr_admin"); mail = db.get(M.User, friend).email
        theirs = {f.friend_id for f in db.query(M.Friend).filter(M.Friend.user_id == "usr_riya")}
        stranger = next(x.email for x in db.query(M.User).filter(M.User.email.like("u%@demo.vibeloop.app")) if x.id not in theirs)
    other, far = login(client, mail), login(client, stranger)
    post = lambda: client.post("/status", headers=riya, json={"kind": "text", "text": "boo", "audience": "ghost", "id": "st_ghost"})  # noqa: E731
    sees = lambda h: "st_ghost" in [s["id"] for s in client.get("/status", headers=h).json()]  # noqa: E731
    opens = lambda h: client.post("/status/st_ghost/view", headers=h).status_code  # noqa: E731
    assert post().status_code == 403
    assert client.put("/admin/config/base", headers=admin, json={"features": {"ghostMood": True}}).status_code == 200
    assert post().status_code == 200 and sees(riya)                             # her own, always
    assert not sees(other) and opens(other) == 404
    here.add("usr_riya"); assert sees(other) and opens(other) == 200 and not sees(far) and opens(far) == 404
    monkeypatch.setattr("app.privacy_rules.hidden_presence", lambda db, u: ({friend}, set()))
    assert not sees(other) and opens(other) == 404                              # her "online" is hidden from them: so is this
    client.put("/admin/config/base", headers=admin, json={"features": {"ghostMood": False}})
