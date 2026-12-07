"""Hush message pushes say how many messages wait in that chat (features.pushCounts, OFF by default): a number, never the words."""
from tests.test_trust_safety import cfg
from tests.test_v6 import u, expo  # noqa: F401


def _cfg(client, admin, on): cfg(client, admin, {"features": {"pushCounts": on}})


def _bodies(expo, n): return [m["body"] for call in expo[n:] for m in call["json"]]


def _say(client, riya, *texts):
    for t in texts: r = client.post("/conv/cv_u1/messages", headers=riya, json={"text": t}); assert r.status_code == 200, r.text
    return r.json()["id"]


def _read(client, a1, mid): r = client.post("/conv/cv_u1/read", headers=a1, json={"upTo": mid}); assert r.status_code == 200, r.text


def test_off_says_new_message_and_on_counts(client, admin, riya, expo):
    a1 = u(client, "u1"); client.post("/push/token", headers=a1, json={"token": "ExponentPushToken[pc1]", "platform": "ios"})
    n = len(expo); last = _say(client, riya, "CANARY one", "CANARY two")
    assert _bodies(expo, n) == ["New message", "New message"]      # off: as before
    _cfg(client, admin, True)
    try:
        _read(client, a1, last)
        n = len(expo); last = _say(client, riya, "CANARY a", "CANARY b", "CANARY c")
        assert _bodies(expo, n) == ["New message", "2 new messages", "3 new messages"] and "CANARY" not in str(expo[n:])
        _read(client, a1, last)      # read: the count starts again
        n = len(expo); _say(client, riya, "d"); assert _bodies(expo, n) == ["New message"]
    finally: _cfg(client, admin, False)


def test_a_locked_chat_a_stranger_and_a_missing_chat_get_no_count(client, admin, riya, monkeypatch):
    from app import models as M, private_chats as PCx, push as P
    from app.db import SessionLocal
    _cfg(client, admin, True)
    try:
        for t in ("x", "y"): client.post("/conv/cv_u1/messages", headers=riya, json={"text": t})
        with SessionLocal() as db:
            c = db.get(M.Conv, "cv_u1"); me = db.get(M.User, "u1"); d = {"params": {"id": "cv_u1"}}
            assert P.waiting_words(db, me, d).endswith("new messages")
            assert P.waiting_words(db, me, {}) is None and P.waiting_words(db, me, {"params": {"id": "cv_nope"}}) is None
            out = next(x for x in db.query(M.User).all() if x.id not in c.members); assert P.waiting_words(db, out, d) is None
            for off in ("previews", "senders"):
                me.settings = {**(me.settings or {}), "hush": {"notif": {off: False}}}; assert P.waiting_words(db, me, d) is None
            me.settings = {**me.settings, "hush": {}}; assert P.waiting_words(db, me, d)
            monkeypatch.setattr(PCx, "no_preview", lambda *a: True); assert P.waiting_words(db, me, d) is None
            db.rollback()
    finally: _cfg(client, admin, False)


def test_the_count_stops_at_100_and_a_failed_count_still_sends(client, admin, riya, expo, monkeypatch):
    from app import models as M, push as P
    from app.db import SessionLocal
    from app.routes_chat import unread_count
    _cfg(client, admin, True)
    try:
        a1 = u(client, "u1"); client.post("/push/token", headers=a1, json={"token": "ExponentPushToken[pc2]", "platform": "ios"})
        with SessionLocal() as db:
            c = db.get(M.Conv, "cv_u1"); me = db.get(M.User, "u1"); now = M.now_ms()
            db.add_all([M.ChatMsg(id=M.nid("m"), conv_id=c.id, sender="usr_riya", kind="text", text="x", at=now - 200 + i) for i in range(130)]); db.flush()
            assert unread_count(db, c, me) >= 130 and P.waiting_words(db, me, {"params": {"id": c.id}}) == "99+ new messages"
            db.rollback()
        def boom(*a): raise RuntimeError("count failed")
        monkeypatch.setattr(P, "waiting_words", boom)
        n = len(expo); _say(client, riya, "hi"); assert _bodies(expo, n)[-1:] == ["New message"]
    finally: _cfg(client, admin, False)
