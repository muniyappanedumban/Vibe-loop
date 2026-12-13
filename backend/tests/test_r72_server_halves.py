"""R72 server halves (vibeloop8): creator heart on comments, quiet-hours pushes held then delivered, handle check (already there). All OFF."""
from datetime import datetime, timedelta, timezone
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app.config_resolver import BASE
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # posting and commenting are for known adults


def u(c, i): return login(c, f"{i}@demo.vibeloop.app")


def _post_and_comment(c, author, commenter):
    pid = c.post("/posts", headers=author, json={"kind": "thought", "text": "heart me"}).json()["id"]
    r = c.post(f"/posts/{pid}/comments", headers=commenter, json={"text": "a lovely little note"}); assert r.status_code == 200, r.text
    cid = r.json()["comment"]["id"]          # the answer is {post, held, comment: {id}}
    return pid, cid


def _heart(c, h, pid, cid):
    return next(x for x in c.get(f"/posts/{pid}/comments", headers=h).json()["items"] if x["id"] == cid)["creatorHeart"]


def test_creator_heart_off_when_switched_off(client, riya, monkeypatch):
    import app.config_resolver as _CR; [monkeypatch.setitem(_CR.BASE["features"], _k, False) for _k in ("creatorHeart",)]   # R112 put these ON in BASE; this test checks the switch when OFF
    other = u(client, "u2"); pid, cid = _post_and_comment(client, riya, other)
    client.post(f"/comments/{cid}/like", headers=riya)
    assert _heart(client, other, pid, cid) is False


def test_creator_heart_only_from_the_author_and_seen_by_all(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorHeart", True)
    two, three = u(client, "u2"), u(client, "u3"); pid, cid = _post_and_comment(client, riya, two)
    client.post(f"/comments/{cid}/like", headers=three)
    assert _heart(client, three, pid, cid) is False                     # somebody else's like is not the heart
    client.post(f"/comments/{cid}/like", headers=riya)
    assert _heart(client, three, pid, cid) is True and _heart(client, two, pid, cid) is True
    client.post(f"/comments/{cid}/like", headers=riya)                  # unlike: the heart goes
    assert _heart(client, three, pid, cid) is False


def test_quiet_hours_hold_then_deliver(client, monkeypatch):
    from app import push, notif_rules as NR
    monkeypatch.setitem(BASE["features"], "quietHoldDeliver", True)
    sent = []; monkeypatch.setattr(push, "queue", lambda uid, kind, title, body, data, **k: sent.append((uid, kind, title, body)))
    with SessionLocal() as db:
        me = db.get(M.User, "usr_riya")
        NR.hold_for_quiet(db, me, "comment", "Asha commented"); NR.hold_for_quiet(db, me, "like", "Ravi liked your Drop")
        assert len(db.get(M.KV, (NR.QUIET_NS, me.id)).value["items"]) == 2
        monkeypatch.setattr(push, "in_quiet_hours", lambda s, now=None: True)
        assert NR.quiet_due(db) == 0 and not sent                          # still quiet: kept
        monkeypatch.setattr(push, "in_quiet_hours", lambda s, now=None: False)
        assert NR.quiet_due(db) == 1 and db.get(M.KV, (NR.QUIET_NS, me.id)) is None
    assert sent and "2 notifications" in sent[0][2] and "Asha commented" in sent[0][3]


def test_quiet_hold_off_keeps_old_behaviour():
    from app import notif_rules as NR
    with SessionLocal() as db:
        me = db.get(M.User, "usr_riya"); NR.hold_for_quiet(db, me, "comment", "x")
        assert db.get(M.KV, (NR.QUIET_NS, me.id)) is None


def test_handle_check_exists_and_is_yes_no(client):
    r = client.get("/handles/check?h=riya.makes").json()
    assert set(r) == {"handle", "available", "reason", "suggestions"} and r["available"] is False
    assert client.get("/handles/check?h=zz_free_handle_9431").json()["available"] is True


def test_quiet_summary_uses_the_normal_path_and_skips_the_gone(monkeypatch):
    from app import push, notif_rules as NR
    monkeypatch.setitem(BASE["features"], "quietHoldDeliver", True)
    calls = []; monkeypatch.setattr(push, "queue", lambda uid, kind, title, body, data, **k: calls.append((uid, k)))
    monkeypatch.setattr(push, "in_quiet_hours", lambda s, now=None: False)
    with SessionLocal() as db:
        db.merge(M.User(id="usr_qgone", email="qg@t.example", handle="@qgone", name="q", role="user", password_hash="!x", suspended=True)); db.commit()
        db.add(M.KV(ns=NR.QUIET_NS, key="usr_qgone", value={"items": [{"kind": "like", "title": "t"}]}))
        db.add(M.KV(ns=NR.QUIET_NS, key="usr_riya", value={"items": [{"kind": "like", "title": "t"}]})); db.commit()
        NR.quiet_due(db)
        assert db.get(M.KV, (NR.QUIET_NS, "usr_qgone")) is None
    assert [c[0] for c in calls] == ["usr_riya"] and not calls[0][1].get("force")    # not force: pause / push off / focus still apply
