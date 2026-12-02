"""Asking for a Drop to be taken down: nothing of it is lost, and a Drop that isn't out yet isn't confirmed."""
import threading
import pytest
from fastapi import HTTPException
from app import models as M, routes_creator_tools as T

A, P, Q = "rb_author", "rb_p", "rb_q"
def world(S, **how):
    with S() as db:
        for i in (A, P, Q):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"))
        db.flush(); db.get(M.User, A).settings = {}; p = db.get(M.Post, "rb_drop") or M.Post(id="rb_drop", author_id=A, kind="photo", text="t"); db.add(p)
        for k, v in {"hidden": False, "publish_at": None, "audience": "public", **how}.items(): setattr(p, k, v)
        if x := db.get(M.KV, ("ctool", f"rr:{A}")): db.delete(x)
        db.commit()
def run(S, who, f):
    keep, T._gate = T._gate, lambda *a: None
    try:
        with S() as db:
            try: return f(db.get(M.User, who), db)
            except HTTPException as e: db.rollback(); return e.status_code
    finally: T._gate = keep
ask = lambda S, who=P: run(S, who, lambda u, db: T.removal_request("rb_drop", {"reason": sorted(T.REASONS)[0]}, u, db))
def box(S):
    with S() as db: k = db.get(M.KV, ("ctool", f"rr:{A}")); return k.value["items"] if k else []
def what_is_not_out_is_not_there(S):
    for how, want in (({}, {"status": "open"}), ({"audience": "circle"}, {"status": "open"}), ({"publish_at": M.now_ms() + 10 ** 8}, 404), ({"hidden": True}, 404)): world(S, **how); assert ask(S) == want, how
def once_for_each(S): world(S); assert ask(S) == {"status": "open"} and ask(S) == 409 and ask(S, Q) == {"status": "open"} and [x["from"] for x in box(S)] == [P, Q]
def what_was_read_before_puts_nothing_back(S):
    for act in ("ask", "decide"):
        world(S); ask(S); rid = box(S)[0]["id"]; other = {"id": "rr_m", "postId": "x", "from": Q, "reason": "r", "note": "", "status": "open", "at": 1}
        def go(u, db):
            had = db.get(M.KV, ("ctool", f"rr:{A}")); assert len(had.value["items"]) == 1; db.commit()
            with S() as o: r = o.get(M.KV, ("ctool", f"rr:{A}")); r.value = {"items": [*r.value["items"], other]}; o.commit()
            return T.removal_request("rb_drop", {"reason": sorted(T.REASONS)[0]}, u, db) if act == "ask" else T.decide_removal(rid, {"status": "kept"}, u, db)
        run(S, Q if act == "ask" else A, go); ids = [x["id"] for x in box(S)]; assert "rr_m" in ids and rid in ids and len(ids) == (3 if act == "ask" else 2), act
        if act == "decide": assert [x["status"] for x in box(S)] == ["kept", "open"]
def a_damaged_box_is_begun_anew(S):
    for bad in ({}, {"items": None}, {"items": "x"}):
        world(S)
        with S() as db: db.merge(M.KV(ns="ctool", key=f"rr:{A}", value=bad)); db.commit()
        assert ask(S) == {"status": "open"}, bad
def an_erased_author_gets_no_box(S):
    world(S)
    with S() as db: db.get(M.User, A).settings = {"deletedAt": 1}; db.commit()
    assert ask(S) == 404 and box(S) == []
def deciding_twice(S): world(S); ask(S); rid = box(S)[0]["id"]; d = lambda: run(S, A, lambda u, db: T.decide_removal(rid, {"status": "removed"}, u, db)); assert d() == {"status": "removed"} and d() == 404
CASES = [what_is_not_out_is_not_there, once_for_each, what_was_read_before_puts_nothing_back, a_damaged_box_is_begun_anew, an_erased_author_gets_no_box, deciding_twice]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
def test_two_at_once(client):
    from app.db import SessionLocal as S
    # run() swaps T._gate per call; four threads doing that at once can put the real (switched-off) gate back while another thread
    # is about to call it, which answers 404 'Not available'. Switch the gate off once, around all four.
    keep, T._gate = T._gate, lambda *a: None
    try:
        world(S); out = []; ts = [threading.Thread(target=lambda w=w: out.append(ask(S, w))) for w in (P, Q, P, Q)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    finally: T._gate = keep
    assert sorted(x["from"] for x in box(S)) == [P, Q] and sorted(map(str, out)) == sorted(["409", "409", "{'status': 'open'}", "{'status': 'open'}"]), out
