"""Loop invite codes, and the warning to the old address of an email change (off by default)."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import main, models as M, loop_invites as L, routes_recovery as RC
pytestmark = pytest.mark.usefixtures("dated")   # new members of a Loop are known adults
OWNER, FAN, X = "usr_riya", "m1", "u4"
def fetch(S, m, k):
    with S() as db: return db.get(m, k)
def ask_db(S, f):
    with S() as db: return f(db)
def do(S, who, f):
    with S() as db:
        try: return f(db.get(M.User, who), db)
        except HTTPException as e: db.rollback(); return e.status_code
def loop(S, lid="li1", size=8): 
    with S() as db: db.add(M.Loop(id=lid, owner_id=OWNER, title="T", template="t", size_limit=size, members=[], drafts=[{"version": "A"}], status="testing")); db.commit()
def code(S, lid="li1"): r = do(S, OWNER, lambda u, db: main.invite(lid, u, db)); return r["code"] if isinstance(r, dict) else r
def join(S, c, who=FAN): return do(S, who, lambda u, db: L.join(L.CodeIn(code=c[:60]), u, db))
def look(S, c, who=FAN): return do(S, who, lambda u, db: L.preview(L.CodeIn(code=c[:60]), u, db))
def members(S, lid="li1"):
    with S() as db: return [m["id"] for m in db.get(M.Loop, lid).members]
def change(S, lid="li1", **kw):
    with S() as db: [setattr(db.get(M.Loop, lid), k, v) for k, v in kw.items()]; db.commit()
OK = {"loopId": "li1", "joined": True}
def made_shown_redeemed_once(S):
    loop(S); c = code(S); assert len(c) == L.LENGTH and set(c) <= set(L.ALPHABET) and members(S) == []
    p = look(S, c); assert p["title"] == "T" and p["by"]["id"] == OWNER and p["joined"] is False and "drafts" not in p and members(S) == []      # looking joins nobody
    assert join(S, c) == OK and members(S) == [FAN] and join(S, c) == OK and members(S) == [FAN]      # a lost answer: the same again
    assert join(S, c, X) == 404 and members(S) == [FAN]
    with S() as db: assert len([n for n in db.scalars(select(M.Notice).where(M.Notice.title == "Someone joined your Loop"))]) == 1
    assert join(S, code(S), X) == OK and members(S) == [FAN, X]
def typed_by_hand(S): loop(S); c = code(S); assert join(S, f" {c[:5].lower()}-{c[5:].lower()} ") == OK
def a_new_one_ends_the_old_one(S):
    loop(S); a, b = code(S), code(S); assert a != b
    with S() as db: assert len(list(db.scalars(select(M.KV).where(M.KV.ns == L.NS)))) == 1      # nothing of the old one stays
    assert join(S, a) == 404
    with S() as db: db.add(M.KV(ns=L.NS, key=L._key(a), value={"loop": "li1"})); db.commit()      # and a key that is left over opens nothing
    assert join(S, a) == 404 and join(S, b) == OK
def removed_content(S):
    loop(S); c = code(S); assert do(S, X, lambda u, db: L.cancel("li1", u, db)) == 404 and look(S, c) != 404
    assert do(S, OWNER, lambda u, db: L.cancel("li1", u, db)) == {"ok": True} and join(S, c) == 404 and do(S, OWNER, lambda u, db: L.cancel("li1", u, db)) == {"ok": True}
    with S() as db: assert db.scalar(select(M.KV).where(M.KV.ns == L.NS)) is None
def over_time(S): loop(S); c = code(S); change(S, invite={**fetch(S, M.Loop, "li1").invite, "expiresAt": M.now_ms() - 1}); assert join(S, c) == 404 and look(S, c) == 404
def a_closed_or_full_loop(S):
    loop(S, size=1); c = code(S); change(S, status="locked"); assert join(S, c) == 404 and code(S) == 409
    change(S, status="testing", members=[{"id": "m2", "name": "n", "hue": 1}]); assert join(S, c) == 404
    change(S, members=[{"id": "m2", "name": "n", "hue": 1, "giftUntil": 1}]); assert join(S, c) == OK      # the place of a gift that ran out is free
def blocked_either_way(S):
    loop(S); c = code(S)
    for a, b in ((OWNER, FAN), (FAN, OWNER)):
        with S() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
        assert join(S, c) == 404 and look(S, c) == 404 and members(S) == []
        with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
    assert join(S, c) == OK
def not_the_owner_not_a_teen_not_a_removed_owner(S):
    loop(S); c = code(S); assert join(S, c, OWNER) == 404
    with S() as db: u = db.get(M.User, FAN); keep = u.profile; u.profile = {"teen": True}; db.commit()
    assert join(S, c) == 404
    with S() as db: db.get(M.User, FAN).profile = keep; db.get(M.User, OWNER).suspended = True; db.commit()
    assert join(S, c) == 404
    with S() as db: db.get(M.User, OWNER).suspended = False; db.commit()
    assert join(S, c) == OK
def what_is_no_code(S):
    loop(S); code(S)
    for c in ("", "x", "0" * 10, "A" * 10, "A" * 400, "../..", "'; drop", "IIIIIIIIII"): assert join(S, c) == 404 and look(S, c) == 404, c
def the_code_is_the_creators(S):
    loop(S); c = code(S); join(S, c); c2 = code(S)
    with S() as db: assert main.get_loop("li1", db.get(M.User, FAN), db)["invite"] is None and main.get_loop("li1", db.get(M.User, OWNER), db)["invite"]["code"] == c2
    r = do(S, FAN, lambda u, db: main.react("li1", main.ReactIn(version="A", kind="share", text="good"), u, db)); assert r["invite"] is None
    with S() as db: assert all(c2 not in k.key and c2 not in str(k.value) for k in db.scalars(select(M.KV).where(M.KV.ns == L.NS))) and all(c2 not in (a.detail or "") for a in db.scalars(select(M.Audit)))      # kept as a hash, and in no log
def the_old_address(S):
    from app import push, realtime
    from app.providers import smtp
    sent = []; on = [False]; cfg = [{"host": "h", "fromEmail": "f@x"}]; keep = (push._submit, realtime.feature, smtp.config, smtp.send_note)
    push._submit = lambda f, *a: f(*a); realtime.feature = lambda db, u, f: on[0] if f == "emailOldAddress" else keep[1](db, u, f); smtp.config = lambda db: cfg[0]; smtp.send_note = lambda c, **k: sent.append(k) or {"ok": True}
    go = lambda old: ask_db(S, lambda db: RC.warn_old_address(db, db.get(M.User, X), old))
    try:
        assert go("old@example.com") is False and sent == []      # off by default
        on[0] = True; assert go("old@example.com") is True and sent[0]["to"] == "old@example.com"
        with S() as db: u = db.get(M.User, X); assert all(w not in sent[0]["body"] + sent[0]["subject"] for w in (u.email, u.name, u.handle, "http")); same = u.email
        for old in ("", "x", same, same.upper()): assert go(old) is False
        cfg[0] = None; assert go("old@example.com") is False and len(sent) == 1
        def broken(*x): raise RuntimeError("no database")
        for m, n in ((smtp, "config"), (realtime, "feature"), (push, "_submit")):      # whatever fails: no exception, the app gets its answer
            was = getattr(m, n); cfg[0] = {"host": "h"}; setattr(m, n, broken)
            try: assert go("old@example.com") is False
            finally: setattr(m, n, was)
        assert len(sent) == 1
        def boom(c, **k): raise RuntimeError("x")
        cfg[0] = {"host": "h"}; smtp.send_note = boom; assert go("old@example.com") is True      # a mail that fails changes nothing
    finally: push._submit, realtime.feature, smtp.config, smtp.send_note = keep
    from app.config_resolver import BASE
    assert BASE["features"]["emailOldAddress"] is False
    import inspect
    assert all("warn_old_address(db, u, old)" in inspect.getsource(f) for f in (RC.change_confirm, RC.staff_recover))
def the_code_stands_in_no_address(S):
    """An address is written into the access log beside who asked."""
    paths = [p for p in main.app.openapi()["paths"] if "loop-invites" in p]; assert sorted(paths) == ["/loop-invites/join", "/loop-invites/look"]
    from app.routes_loop_extras import gift_answer      # noqa: F401  the other two ways have no code at all
def nobody_can_be_gone(S):
    loop(S); c = code(S)
    for who, how in ((FAN, {"suspended": True}), (FAN, {"settings": {"deletedAt": 1}}), (OWNER, {"settings": {"deletedAt": 1}}), (FAN, {"profile": {"birthDate": "2012-01-01"}})):
        with S() as db: u = db.get(M.User, who); keep = {k: getattr(u, k) for k in how}; [setattr(u, k, v) for k, v in how.items()]; db.commit()
        assert join(S, c) == 404 and members(S) == [], how
        with S() as db: u = db.get(M.User, who); [setattr(u, k, v) for k, v in keep.items()]; db.commit()
    assert join(S, c) == OK
def without_a_date_of_birth_one_is_asked_for_it_and_members_stay(S):
    def born(v):
        with S() as db: u = db.get(M.User, FAN); u.profile = {**(u.profile or {}), "birthDate": v}; db.commit()
    loop(S); c = code(S); born(None)
    assert join(S, c) == 403 and look(S, c) == 403 and members(S) == [] and join(S, "AAAA") == 404      # a wrong code says nothing about ages
    born("1990-01-01"); assert join(S, c) == OK
    born(None); assert join(S, c) == OK and members(S) == [FAN]
CASES = [without_a_date_of_birth_one_is_asked_for_it_and_members_stay, the_code_stands_in_no_address, nobody_can_be_gone, made_shown_redeemed_once, typed_by_hand, a_new_one_ends_the_old_one, removed_content, over_time, a_closed_or_full_loop, blocked_either_way, not_the_owner_not_a_teen_not_a_removed_owner, what_is_no_code, the_code_is_the_creators, the_old_address]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
def test_two_redeem_at_once(client):
    import threading
    from app.db import SessionLocal as S
    loop(S); c = code(S); out = []; gate = threading.Barrier(2)
    def go(w): gate.wait(); out.append(join(S, c, w))
    ts = [threading.Thread(target=go, args=(w,)) for w in (FAN, X)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert sorted(out, key=str) == sorted([OK, 404], key=str) and len(members(S)) == 1
