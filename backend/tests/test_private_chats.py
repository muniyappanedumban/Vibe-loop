from app import models as M
from app.db import SessionLocal

def test_private_chats(client, riya, admin):
    db = SessionLocal(); db.add(M.Conv(id="cv_pc", group=False, members=["usr_riya", "u1"], state={"usr_riya": {}, "u1": {}})); db.commit(); db.close()
    client.patch("/conv/cv_pc", json={"locked": True}, headers=riya)
    assert client.get("/conv/cv_pc/messages", headers=riya).status_code == 200  # opt-in: no PIN yet → unchanged behaviour
    r = client.put("/me/private", json={"pin": "4821", "hideEntry": True, "timeoutMin": 5}, headers=riya).json()
    code = r["recoveryCode"]; assert r["enabled"]
    assert client.get("/conv/cv_pc/messages", headers=riya).status_code == 423
    assert "cv_pc" not in [c["id"] for c in client.get("/conv", headers=riya).json()]
    assert client.post("/me/private/unlock", json={"pin": "0000"}, headers=riya).status_code == 403
    tok = client.post("/me/private/unlock", json={"pin": "4821"}, headers=riya).json()["token"]
    h = {**riya, "X-Private-Unlock": tok}
    assert client.get("/conv/cv_pc/messages", headers=h).status_code == 200
    assert "cv_pc" in [c["id"] for c in client.get("/conv", headers=h).json()]
    client.post("/me/private/lock", headers=riya)
    assert client.get("/conv/cv_pc/messages", headers=h).status_code == 423
    assert client.post("/me/private/unlock", json={"recoveryCode": code}, headers=riya).json()["pinCleared"] is True
    assert client.get("/conv/cv_pc/messages", headers=riya).status_code == 200  # PIN cleared by recovery → lock inactive
    assert any(a["action"] == "recovered" for a in client.get("/me/private", headers=riya).json()["audit"])

def test_whatever_shows_the_words_or_files_asks_too(client, riya):
    """The export, the media list, a group's files and whatever the chat's add-ons keep ask as reading does. Without a PIN: as before."""
    cid = "cv_pcgrp"
    with SessionLocal() as db: db.add(M.Conv(id=cid, title="Pin", group=True, members=["usr_riya", "u1"], created_by="usr_riya", state={"usr_riya": {"locked": True}})); db.commit()
    paths = [f"/conv/{cid}/messages", f"/conv/{cid}/export.pdf", f"/conv/{cid}/media", f"/conv/{cid}/group/files", f"/addons/b8/convs/{cid}/jar", f"/addons/b8/convs/{cid}/jar/candidates", f"/addons/b14/convs/{cid}/voice-notes", f"/addons/b7/convs/{cid}/chores", f"/addons/b8/convs/{cid}/notes", f"/conv/{cid}/group/extras", f"/conv/{cid}/planned", "/me/hush-export"]
    ask = lambda h: {p: client.get(p, headers=h).status_code for p in paths}   # noqa: E731
    before = ask(riya); assert 423 not in before.values() and list(before.values()).count(200) >= 11, before
    code = client.put("/me/private", json={"pin": "4821"}, headers=riya).json()["recoveryCode"]
    try:
        assert set(ask(riya).values()) == {423}, ask(riya)
        tok = client.post("/me/private/unlock", json={"pin": "4821"}, headers=riya).json()["token"]; assert ask({**riya, "X-Private-Unlock": tok}) == before
        other = __import__("tests.conftest", fromlist=["login"]).login(client, "u1@demo.vibeloop.app"); assert client.get(paths[2], headers=other).status_code == 200      # the lock is one person's own
    finally: client.post("/me/private/unlock", json={"recoveryCode": code}, headers=riya)
    assert ask(riya) == before
