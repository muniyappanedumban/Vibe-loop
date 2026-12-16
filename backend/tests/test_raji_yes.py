"""One clear yes, with a receipt (raji_yes, switch rjiYes OFF): bound to words, place, cost and end time; once only."""
import pytest
from fastapi import HTTPException
from app import models as M, raji_yes as Y
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_rji_auto import _drain, _friend_chat, _msgs, _uid, no_model, on  # noqa: F401


@pytest.fixture()
def kind(monkeypatch):
    world = {"words": "Fresh filter coffee from 6 am", "where": "Glow, everyone", "costPaise": 0, "ran": [], "fail": None}
    def look(db, u, p):
        if world["fail"] == "gone": raise HTTPException(404, "That draft is gone")
        return {k: world[k] for k in ("words", "where", "costPaise")}
    def run(db, u, p):
        if world["fail"] == "run": raise RuntimeError("boom")
        if world["fail"] == "stop": raise SystemExit
        world["ran"].append(p); return "Posted"
    def edit(db, u, p, words): world["words"] = words; return p
    monkeypatch.setitem(Y.KINDS, "t", Y.Kind("comments", "Post to Glow", look, run, edit)); return world

def _ask(uid, hours=None):
    with SessionLocal() as db: r = Y.ask(db, db.get(M.User, uid), "t", {"d": 1}, hours); db.commit(); return r

def _ready(client, h): client.put("/rji/settings", headers=h, json={"switches": {"autoComments": True, "social": True, "autoReply": True, "messaging": True}})
def _send(client, h, it, fp="same"): return client.post(f"/rji/inbox/{it['id']}/send", headers=h, json={"fp": it["fp"] if fp == "same" else fp})
def _inbox(client, h): return client.get("/rji/inbox", headers=h).json()["items"]
def _touch(uid, **kw):
    with SessionLocal() as db:
        from app.rji_auto import _held
        row, items = _held(db, f"inbox:{uid}")
        for x in items: x.update(kw)
        row.value = {"items": items}; db.commit()


def test_off_means_no_request_and_the_old_inbox(client, riya, on, kind):
    on(); uid = _uid(client, riya); assert BASE["features"]["rjiYes"] is False
    with pytest.raises(HTTPException): _ask(uid)
    assert client.get("/rji/receipts", headers=riya).status_code == 404 and "bound" not in client.get("/rji/inbox", headers=riya).json()

def test_a_yes_is_for_exactly_what_was_seen_and_once(client, riya, on, kind):
    on("rjiYes"); _ready(client, riya); uid = _uid(client, riya); a = _ask(uid); assert _ask(uid)["id"] == a["id"]
    it = next(x for x in _inbox(client, riya) if x["id"] == a["id"]); assert (it["draft"], it["where"], it["costPaise"]) == (kind["words"], "Glow, everyone", 0) and it["endsAt"] > it["at"] and "payload" not in it
    assert _send(client, riya, it, None).status_code == 409 and _send(client, riya, it, "x" * 24).status_code == 409 and kind["ran"] == []
    for field, v in (("words", "Other words"), ("where", "Another page"), ("costPaise", 50000)):      # changed behind the request: nothing happens, the new one is shown
        kind[field] = v; assert _send(client, riya, it).status_code == 409 and kind["ran"] == []
        it = next(x for x in _inbox(client, riya) if x["id"] == a["id"]); assert it["draft" if field == "words" else field] == v
    new = client.put(f"/rji/inbox/{it['id']}", headers=riya, json={"draft": "My own words"}).json()
    assert new["draft"] == "My own words" and _send(client, riya, it).status_code == 409      # the mark from before the change is worth nothing
    r = _send(client, riya, new); assert r.status_code == 200 and r.json()["result"] == "Posted" and kind["ran"] == [{"d": 1}]
    assert _send(client, riya, new).status_code == 404 and len(kind["ran"]) == 1
    rec = client.get("/rji/receipts", headers=riya).json()["items"][0]; assert (rec["words"], rec["where"], rec["costPaise"], rec["status"], rec["result"]) == ("My own words", "Another page", 50000, "done", "Posted")
    out = client.get("/rji/export", headers=riya).json(); gone = client.delete("/rji/receipts", headers=riya).json(); assert out["receipts"] and gone["items"] == []

def test_it_ends_and_permission_is_asked_again_at_the_yes(client, riya, on, kind):
    on("rjiYes"); _ready(client, riya); uid = _uid(client, riya); it = _ask(uid, 1)
    client.post("/rji/pause", headers=riya, json={"on": True}); assert _send(client, riya, it).status_code == 403 and kind["ran"] == []
    client.post("/rji/pause", headers=riya, json={"on": False}); client.put("/rji/settings", headers=riya, json={"switches": {"autoComments": False}}); assert _send(client, riya, it).status_code == 403
    _ready(client, riya); kind["fail"] = "gone"; assert _send(client, riya, it).status_code == 404; kind["fail"] = None
    _touch(uid, endsAt=M.now_ms() - 1); late = {**it, "fp": None}
    assert _send(client, riya, late).status_code == 410 and kind["ran"] == [] and _inbox(client, riya) == []
    assert client.get("/rji/receipts", headers=riya).json()["items"][0]["status"] == "ended"

def test_a_failure_and_a_server_that_stops_are_never_done_twice(client, riya, on, kind):
    on("rjiYes"); _ready(client, riya); uid = _uid(client, riya); kind["fail"] = "run"; it = _ask(uid)
    r = _send(client, riya, it); assert r.status_code == 200 and r.json()["status"] == "failed" and client.get("/rji/receipts", headers=riya).json()["items"][0]["status"] == "failed"
    kind["fail"] = "stop"; it = _ask(uid)
    with SessionLocal() as db, pytest.raises(SystemExit): Y.do(db, db.get(M.User, uid), it["id"], it["fp"])
    kind["fail"] = None; assert _send(client, riya, it).status_code == 404 and kind["ran"] == []
    r = client.delete(f"/rji/inbox/{it['id']}", headers=riya); assert r.status_code == 404      # still working, for all we know
    _touch(uid, doingAt=1); assert next(x for x in _inbox(client, riya) if x["id"] == it["id"])["status"] == "unsure"
    r = client.delete(f"/rji/inbox/{it['id']}", headers=riya); assert r.status_code == 200 and client.get("/rji/receipts", headers=riya).json()["items"][0]["status"] == "unsure"

def test_replies_from_rules_are_bound_too(client, riya, on, no_model):  # noqa: F811
    on("rjiYes"); _ready(client, riya); client.put("/rji/rules", headers=riya, json={"kind": "dm", "mode": "approve", "when": "always", "text": "Thanks! Back soon."})
    cid, dev = _friend_chat(client, riya); n = len(_msgs(client, cid, dev)); client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "Is it open?"}); _drain()
    it = _inbox(client, riya)[0]; assert it["where"].startswith("Your chat with @") and client.post(f"/rji/inbox/{it['id']}/send", headers=riya).status_code == 409
    new = client.put(f"/rji/inbox/{it['id']}", headers=riya, json={"draft": "Yes, till 9."}).json(); assert _send(client, riya, it).status_code == 409 and len(_msgs(client, cid, dev)) == n + 1
    assert _send(client, riya, new).status_code == 200 and _msgs(client, cid, dev)[-1]["text"].endswith("Yes, till 9.")
    assert client.get("/rji/receipts", headers=riya).json()["items"][0]["words"] == "Yes, till 9."
    other = login(client, "u3@demo.vibeloop.app"); assert client.get("/rji/receipts", headers=other).json()["items"] == []

def test_the_longest_time_is_the_admins(client, riya, admin, on, kind):
    on("rjiYes"); _ready(client, riya); assert client.put("/admin/rji/yes", headers=riya, json={"hours": 5}).status_code in (401, 403)
    assert client.put("/admin/rji/yes", headers=admin, json={"hours": 5}).json()["hours"] == 5
    assert client.put("/rji/yes/time", headers=riya, json={"hours": 48}).json()["hours"] == 5 and client.put("/rji/yes/time", headers=riya, json={"hours": 2}).json()["hours"] == 2
    it = _ask(_uid(client, riya)); assert it["endsAt"] - it["at"] == 2 * 3_600_000
    client.put("/admin/rji/yes", headers=admin, json={"hours": 24}); client.delete(f"/rji/inbox/{it['id']}", headers=riya)
