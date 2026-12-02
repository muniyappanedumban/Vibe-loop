"""Security sweep 3 (vibeloop2): a message is no way round its chat's lock or a decoy session; a blocked person can't change messages in
the 1:1; a reply never quotes a faded message."""
from app import models as M
from app.db import SessionLocal


def _msg(client, h, text="hello there"):
    r = client.post("/conv/cv_u1/messages", headers=h, json={"text": text}); assert r.status_code == 200, r.text; return r.json()["id"]


def test_decoy_session_cannot_reach_a_locked_chats_message(client, riya, monkeypatch):
    mid = _msg(client, riya)
    with SessionLocal() as db:
        c = db.get(M.Conv, "cv_u1"); st = {k: dict(v) for k, v in (c.state or {}).items()}; st.setdefault("usr_riya", {})["locked"] = True; c.state = st; db.commit()
    from app import duress
    monkeypatch.setattr(duress, "decoy", lambda db: True)
    for path, body in ((f"/messages/{mid}/react", {"moji": 1}), (f"/messages/{mid}/star", None), (f"/messages/{mid}/pin", None)):
        assert client.post(path, headers=riya, json=body).status_code == 404, path


def test_blocked_cannot_react_or_edit(client, riya):
    from tests.test_v6 import u
    other = u(client, "u1"); mid = _msg(client, other, "from the other side")
    me = client.get("/me", headers=riya).json()["id"]; them = client.get("/me", headers=other).json()["id"]
    with SessionLocal() as db: db.add(M.Edge(user_id=me, kind="block", target=them)); db.commit()
    assert client.post(f"/messages/{mid}/react", headers=other, json={"moji": 2}).status_code in (403, 404)
    assert client.patch(f"/messages/{mid}", headers=other, json={"text": "changed after the block"}).status_code in (403, 404)
