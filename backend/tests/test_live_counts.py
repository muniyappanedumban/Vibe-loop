"""L1606: the author's live reaction counter. OFF sends nothing; ON sends the counts to the author only, at most once per window."""
from app import live_counts as LC, realtime as RT
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_v5 import set_features


def test_counts_go_to_the_author_only_and_at_most_once_per_window(client, riya, admin, monkeypatch):
    sent = []; monkeypatch.setattr(RT, "publish", lambda uids, evt: sent.append((list(uids), evt)))
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Live counts"}).json()["id"]
    u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    client.post(f"/posts/{pid}/react", headers=u1, json={"key": "heart"})
    assert not [e for _, e in sent if e.get("type") == "post.counts"]      # OFF: nothing
    set_features(client, admin, liveReactionCounts=True)
    try:
        from app.ratelimit import limiter
        limiter.reset() if hasattr(limiter, "reset") else None
        client.post(f"/posts/{pid}/react", headers=u2, json={"key": "heart"})
        got = [(w, e) for w, e in sent if e.get("type") == "post.counts"]
        assert len(got) == 1 and got[0][0] == ["usr_riya"] and got[0][1]["reactions"].get("heart") == 2
        client.post(f"/posts/{pid}/react", headers=u1, json={"key": "heart", "on": False})      # inside the window: no second event
        assert len([e for _, e in sent if e.get("type") == "post.counts"]) == 1
        with SessionLocal() as db: assert LC.counts(db, pid) == {"heart": 1}      # the next event or opening the Drop shows this
    finally:
        set_features(client, admin, liveReactionCounts=False)


def test_writes_are_also_counted_per_phone_when_switched_on(client, admin):
    """L64 (in this file to keep one new file): ratelimit.enforce_write counts a device across accounts, 3 accounts' worth, only with features.deviceRateLimit."""
    from fastapi import HTTPException
    from app import ratelimit as R
    import pytest
    with SessionLocal() as db:
        u = db.get(M.User, "u1"); per = R.WRITE_LIMITS["react"][0]
        for i in range(per * 3 + 1): R.enforce_write("react", f"acct{i % 9}", "", db, u, "phone-x")      # 9 accounts, one phone: OFF, never refused
    set_features(client, admin, deviceRateLimit=True)
    try:
        with SessionLocal() as db:
            u = db.get(M.User, "u1")
            with pytest.raises(HTTPException):
                for i in range(per * 3 + 1): R.enforce_write("react", f"accb{i % 9}", "", db, u, "phone-y")
    finally: set_features(client, admin, deviceRateLimit=False)
