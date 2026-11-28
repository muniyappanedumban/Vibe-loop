from app import realtime, models as M
from app.db import SessionLocal

def test_privacy_exceptions(client, riya, admin, monkeypatch):
    got = []
    monkeypatch.setattr(realtime.hub, "publish", lambda uids, evt: got.append((list(uids), evt)))
    monkeypatch.setattr(realtime, "presence_targets", lambda uid: ["u1", "u2"])
    db = SessionLocal(); db.add(M.Conv(id="cv_pr1", group=False, members=["usr_riya", "u1"])); db.commit(); db.close()
    assert client.put("/me/privacy/exceptions", json={"hideOnlineFrom": ["u1"], "hideLastSeenFrom": ["u2"], "typingOffChats": ["cv_pr1"], "receiptsOffChats": ["cv_pr1"]}, headers=riya).status_code == 200
    realtime._presence("usr_riya", False)
    assert [g[0] for g in got] == [["u2"]] and got[0][1]["lastSeen"] is None
    db = SessionLocal()
    try:
        from app import privacy_rules as PR
        u = db.get(M.User, "usr_riya"); assert PR.typing_off(db, u, "cv_pr1") and PR.receipts_off(db, u, "cv_pr1")
    finally: db.close()
    assert client.put("/me/privacy/exceptions", json={"typingOffChats": ["cv_nope"]}, headers=riya).status_code == 400
    client.put("/admin/catalog10k/switch", json={"changes": [{"key": "M026.A01", "app": "global", "on": False}]}, headers=admin)
    got.clear(); realtime._presence("usr_riya", True); assert sorted(g[0][0] for g in got) == ["u1", "u2"]  # exception no longer applies
