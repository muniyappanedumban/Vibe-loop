"""Nobody is a member of a Loop without having joined it, and everybody reacts only for themselves: the score of those reactions opens the public release."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import main, models as M, routes_loop_extras as X
from tests.turns import blocked

pytestmark = pytest.mark.usefixtures("dated")      # only known adults come into a Loop
OWNER, FAN = "usr_riya", "m1"
def do(S, who, f):
    with S() as db:
        try: return f(db.get(M.User, who), db)
        except HTTPException as e: db.rollback(); return e.status_code
def new(S, lid="lc1"): return do(S, OWNER, lambda u, db: main.create_loop(main.LoopIn(id=lid, title="A loop", template="t", draft={}), u, db))
def members(S, lid="lc1"):
    with S() as db: return [m["id"] for m in db.get(M.Loop, lid).members]
def join(S, *ids, lid="lc1"):
    with S() as db: db.get(M.Loop, lid).members = [{"id": i, "name": i, "hue": 1, "joinedAt": 1} for i in ids]; db.commit()
def react(S, who, lid="lc1", **kw): return do(S, who, lambda u, db: main.react(lid, main.ReactIn(**{"version": "A", "kind": "share", "text": "good one", **kw}), u, db))
def rows(S, lid="lc1"):
    with S() as db: return sorted(r.member_id for r in db.scalars(select(M.Reaction).where(M.Reaction.loop_id == lid)))
def a_new_one_has_nobody(S): assert new(S)["members"] == [] and members(S) == []
def a_copy_has_nobody(S): new(S); join(S, "m1", "m2"); c = do(S, OWNER, lambda u, db: main.clone("lc1", {"id": "lc2"}, u, db)); assert c["members"] == [] and members(S, "lc2") == [] and members(S) == ["m1", "m2"]
def a_member_reacts_for_oneself(S): new(S); join(S, "m1", "m2"); assert isinstance(react(S, "m1"), dict) and isinstance(react(S, "m2", memberId="m2"), dict) and rows(S) == ["m1", "m2"] and react(S, "m1") == 409
def nobody_reacts_for_another(S):
    new(S); join(S, "m1", "m2")
    for who in (OWNER, "m1", "m3", "u4"):
        for t in ("m1", "m2", "stranger", OWNER, ""):
            if who != t: assert react(S, who, memberId=t) == 403, (who, t)
    assert react(S, OWNER) == 403 and react(S, "m3") == 403 and rows(S) == []
def the_owner_doesnt_count_even_as_a_member(S): new(S); join(S, OWNER, "m1"); assert react(S, OWNER) == 403 and react(S, OWNER, memberId=OWNER) == 403 and rows(S) == []
def an_old_loop_takes_nothing_more_for_its_members(S):
    n = rows(S, "l1"); assert "m9" in members(S, "l1") and react(S, OWNER, "l1", memberId="m9", version="B") == 403 and rows(S, "l1") == n and isinstance(react(S, "m9", "l1", version="B"), dict)
def the_release_needs_real_reactions(S):
    new(S); join(S, "m1", "m2", "m3")
    for m in ("m1", "m2", "m3"): react(S, OWNER, memberId=m)
    pub = lambda: do(S, OWNER, lambda u, db: main.publish("lc1", main.PublishIn(visibility="public", approvalToken="x", rights={}), u, db))
    assert pub() == 409
    for m in ("m1", "m2", "m3"): assert isinstance(react(S, m, text="really good, I would share it with my friends"), dict)
    with S() as db: assert main.loop_score(db.get(M.Loop, "lc1"), list(db.scalars(select(M.Reaction).where(M.Reaction.loop_id == "lc1")))) == 100
    assert pub() == 400      # the score is there now: the checklist is what's missing
def one_who_was_blocked_since_isnt_let_in(S):
    keep = X._gate; X._gate = lambda *a: None; new(S)
    ask = lambda: do(S, "m1", lambda u, db: X.request_join("lc1", {}, u, db)); decide = lambda ok=True: do(S, OWNER, lambda u, db: X.decide("lc1", "m1", {"approve": ok}, u, db))
    try:
        do(S, OWNER, lambda u, db: X.set_join("lc1", {"open": True}, u, db)); assert ask() == {"status": "pending"}
        for a, b in ((OWNER, "m1"), ("m1", OWNER)):
            with S() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
            assert decide() == 404 and members(S) == []
            with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
        assert decide() == {"status": "approved"} and members(S) == ["m1"]
    finally: X._gate = keep
def _x(S, who, f, lid="lc1"):
    keep, X._gate = X._gate, lambda *a: None
    try: return do(S, who, f)
    finally: X._gate = keep
def gift(S, to=FAN, who=OWNER, hours=24):
    with S() as db: h = db.get(M.User, to).handle
    return _x(S, who, lambda u, db: X.gift("lc1", {"handle": h, "hours": hours}, u, db))
def answer(S, a, who=FAN): return _x(S, who, lambda u, db: X.gift_answer("lc1", a, u, db))
def offers(S):
    with S() as db: return [o["uid"] for o in X._offers(db, "lc1") if not o.get("no")]
def a_gift_is_an_offer(S):
    """Nobody is put into a Loop. Saying yes makes the membership, and from then on the hours count."""
    new(S); r = gift(S); assert r == {"offered": True, "hours": 24} and members(S) == [] and offers(S) == [FAN] and react(S, FAN) == 403
    notes = lambda: do(S, FAN, lambda u, db: len(list(db.scalars(select(M.Notice).where(M.Notice.user_id == FAN, M.Notice.title.like("%offers you access%"))))))
    assert gift(S) == r and offers(S) == [FAN] and notes() == 1 and answer(S, "accept", "u4") == 404 and answer(S, "maybe") == 404
    assert answer(S, "accept") == {"joined": True} and members(S) == [FAN] and offers(S) == [] and answer(S, "accept") == 404
    with S() as db: until = db.get(M.Loop, "lc1").members[0]["giftUntil"]; assert abs(until - M.now_ms() - 24 * 3_600_000) < 60_000
    assert gift(S) == 409 and gift(S, hours=5) == 400 and gift(S, who="u4", to="m2") == 404 and isinstance(react(S, FAN), dict)
def no_is_an_answer(S): new(S); gift(S); assert answer(S, "decline") == {"joined": False} and members(S) == [] and offers(S) == [] and answer(S, "accept") == 404
def an_offer_ends(S):
    new(S); gift(S)
    with S() as db: k = db.get(M.KV, ("loopx", "gifts:lc1")); k.value = {"items": [{**o, "at": M.now_ms() - X.OFFER_MS - 1} for o in k.value["items"]]}; db.commit()
    assert answer(S, "accept") == 404 and members(S) == [] and gift(S)["offered"] and answer(S, "accept") == 404      # not offered again for a while
    with S() as db: k = db.get(M.KV, ("loopx", "gifts:lc1")); k.value = {"items": [{**o, "at": M.now_ms() - X.QUIET_MS - 1} for o in k.value["items"]]}; db.commit()
    assert gift(S)["offered"] and answer(S, "accept") == {"joined": True}
WAYS = (("suspended", lambda u: setattr(u, "suspended", True)), ("erased", lambda u: setattr(u, "settings", {"deletedAt": 1})), ("teen", lambda u: setattr(u, "profile", {"teen": True})), ("young", lambda u: setattr(u, "profile", {"birthDate": "2012-01-01"})))
def one_rule_for_every_way_in(S):
    """The gift (offering and accepting) and the request ask the same as the code."""
    new(S)
    def ask(): return _x(S, OWNER, lambda u, db: X.decide("lc1", FAN, {"approve": True}, u, db))
    def request():
        with S() as db: db.merge(M.KV(ns="loopx", key="join:lc1", value={"open": True, "theme": "", "requests": [{"uid": FAN, "note": "", "status": "pending", "at": 1}]})); db.commit()
    for name, how in WAYS:
        with S() as db: u = db.get(M.User, FAN); keep = (u.suspended, u.settings, u.profile); db.commit()
        gift(S); request()
        with S() as db: how(db.get(M.User, FAN)); db.commit()
        assert gift(S) == 404 and answer(S, "accept") == 404 and ask() == 404 and members(S) == [], name
        with S() as db: u = db.get(M.User, FAN); u.suspended, u.settings, u.profile = keep; db.commit()
    for a, b in ((OWNER, FAN), (FAN, OWNER)):
        with S() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
        assert gift(S) == 404 and answer(S, "accept") == 404 and ask() == 404 and members(S) == []
        with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
    with S() as db: db.get(M.Loop, "lc1").status = "locked"; db.commit()
    assert gift(S) == 409 and answer(S, "accept") == 404 and ask() == 409
    with S() as db: db.get(M.Loop, "lc1").status = "testing"; db.commit()
    join(S, *(f"f{i}" for i in range(50))); assert gift(S) == 409 and answer(S, "accept") == 409 and ask() == 409      # full: the offer stays, a place may come free
    join(S); assert answer(S, "accept") == {"joined": True} and members(S) == [FAN]
    join(S); request(); assert ask() == {"status": "approved"} and members(S) == [FAN]; request(); assert ask() == {"status": "approved"} and members(S) == [FAN]      # in already: approved, once
def a_change_made_meanwhile_stays(S):
    """What the request read is old: every writer reads the members again under the lock."""
    new(S)
    def late(f, who=OWNER):
        keep, X._gate = X._gate, lambda *a: None
        try:
            with S() as db:
                kept = db.get(M.Loop, "lc1"); _ = kept.members; u = db.get(M.User, who); _ = u.handle; db.commit()
                with S() as o: l = o.get(M.Loop, "lc1"); l.members = [*l.members, {"id": "late", "name": "l", "hue": 1, "joinedAt": 1}]; o.commit()
                f(u, db)
        finally: X._gate = keep
    gift(S); late(lambda u, db: X.gift_answer("lc1", "accept", u, db), FAN); assert sorted(members(S)) == ["late", FAN]
    join(S, FAN); late(lambda u, db: X.leave("lc1", {}, u, db), FAN); assert members(S) == ["late"]
    join(S)
    with S() as db: db.merge(M.KV(ns="loopx", key="join:lc1", value={"open": True, "theme": "", "requests": [{"uid": FAN, "note": "", "status": "pending", "at": 1}]})); db.commit()
    late(lambda u, db: X.decide("lc1", FAN, {"approve": True}, u, db)); assert sorted(members(S)) == ["late", FAN]
    with S() as db: db.get(M.Loop, "lc1").members = [{"id": "old", "name": "o", "hue": 1, "giftUntil": 1}]; db.commit()
    late(lambda u, db: (X.lock_loop(db, db.get(M.Loop, "lc1")), db.commit())); assert members(S) == ["late"]      # the next writer cleans what ran out
NOT_LOOPS = {"c", "conv", "g", "t", "x", "s", "ch", "town", "chat"}      # chats, Hoods, sprints
def only_one_place_writes_members(S):
    """Every file: a Loop's members are written by these four and nobody else (forget_member: an erasure)."""
    import ast, pathlib
    out = set()
    for p in pathlib.Path(main.__file__).parent.rglob("*.py"):
        src = p.read_text()
        for f in ast.walk(ast.parse(src)):
            if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
            for n in ast.walk(f):
                for t in (n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AugAssign, ast.AnnAssign)) else []):
                    if isinstance(t, ast.Attribute) and t.attr == "members" and isinstance(t.value, ast.Name) and ("Loop" in ast.unparse(f) or t.value.id in ("l", "lp", "loop")) and t.value.id not in NOT_LOOPS: out.add((p.name, f.name))
    locks = {p.name for p in pathlib.Path(main.__file__).parent.rglob("*.py") if any(isinstance(n, ast.Call) and "M.Loop" in ast.unparse(n) and "with_for_update" in ast.unparse(n) and len(ast.unparse(n)) < 200 for n in ast.walk(ast.parse(p.read_text())))}
    assert locks == set(), locks      # the Loop's row is taken in lock_loop only, which takes the people first
    assert out == {("routes_loop_extras.py", "lock_loop"), ("routes_loop_extras.py", "add_member"), ("routes_loop_extras.py", "leave"), ("routes_loop_extras.py", "forget_member")}, out
def reading_locks_and_writes_nothing(S):
    """A gift whose time is up is out wherever it is read, and nobody's row is taken for it."""
    import inspect
    new(S)
    with S() as db: db.get(M.Loop, "lc1").members = [{"id": FAN, "name": "f", "hue": 1, "giftUntil": 1}, {"id": "u4", "name": "g", "hue": 1, "giftUntil": M.now_ms() + 99_999}]; db.commit()
    assert do(S, FAN, lambda u, db: main.get_loop("lc1", u, db)) == 404 and isinstance(do(S, "u4", lambda u, db: main.get_loop("lc1", u, db)), dict) and react(S, FAN) == 403 and isinstance(react(S, "u4"), dict)
    assert [m["id"] for m in do(S, OWNER, lambda u, db: main.get_loop("lc1", u, db))["members"]] == ["u4"] and members(S) == [FAN, "u4"] and "with_for_update" not in inspect.getsource(X.live_members) + inspect.getsource(X._loop)
    assert gift(S) == {"offered": True, "hours": 24}      # its place is free again
def a_no_stays_a_no(S):
    new(S); gift(S); answer(S, "decline"); n = lambda: do(S, FAN, lambda u, db: len(list(db.scalars(select(M.Notice).where(M.Notice.user_id == FAN, M.Notice.title.like("%offers you access%"))))))
    assert n() == 1 and gift(S) == {"offered": True, "hours": 24} and n() == 1 and answer(S, "accept") == 404 and members(S) == []
    with S() as db: k = db.get(M.KV, ("loopx", "gifts:lc1")); k.value = {"items": [{**o, "at": M.now_ms() - X.QUIET_MS - 1} for o in k.value["items"]]}; db.commit()
    gift(S); assert n() == 2 and answer(S, "accept") == {"joined": True}
def the_supporters_invite_asks_the_same(S):
    from app import routes_creator_money as CM
    new(S)
    def invite():
        with S() as db: CM._put(db, "loopinv:lc1", {FAN: M.now_ms() + 99_999}); db.commit()
    accept = lambda who=FAN: do(S, who, lambda u, db: CM.accept_invite("lc1", u, db))
    for name, how in WAYS:
        invite()
        with S() as db: u = db.get(M.User, FAN); keep = (u.suspended, u.settings, u.profile); how(u); db.commit()
        assert accept() == 404 and members(S) == [], name
        with S() as db: u = db.get(M.User, FAN); u.suspended, u.settings, u.profile = keep; db.commit()
    for a, b in ((OWNER, FAN), (FAN, OWNER)):
        with S() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
        assert accept() == 404 and members(S) == []
        with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
    with S() as db: db.get(M.Loop, "lc1").status = "locked"; db.commit()
    assert accept() == 404
    with S() as db: db.get(M.Loop, "lc1").status = "testing"; db.commit()
    assert accept("u4") == 404 and accept()["joined"] and members(S) == [FAN]; invite(); assert accept()["joined"] and members(S) == [FAN]
    join(S); keep, CM.fans = CM.fans, lambda u, db: [{"userId": FAN}, {"userId": "u4"}]
    try:
        with S() as db: CM._put(db, "loopinv:lc1", {}); db.add(M.Edge(user_id=FAN, kind="block", target=OWNER)); db.commit()
        r = do(S, OWNER, lambda u, db: CM.invite_top("lc1", CM.TopIn(top=5), u, db)); assert r["invited"] == 1
        with S() as db: assert set(CM._get(db, "loopinv:lc1")) == {"u4"}; db.delete(db.get(M.Edge, (FAN, "block", OWNER))); db.commit()
    finally: CM.fans = keep
def an_erasure_takes_the_person_out_of_offers(S):
    from app import erase_extra as E
    new(S); gift(S); gift(S, "u4")
    with S() as db: assert [(o["loop"], o["hours"], o["declined"]) for o in X.my_offers(db, FAN)] == [("lc1", 24, False)] and X.my_offers(db, "m3") == []
    with S() as db: db.merge(M.KV(ns="loopx", key="join:lc1", value={"open": True, "theme": "t", "requests": [{"uid": FAN, "status": "pending"}, {"uid": "u4", "status": "pending"}]})); db.commit(); E._loop_offers(db, FAN); db.commit()
    with S() as db: v = db.get(M.KV, ("loopx", "join:lc1")).value; assert offers(S) == ["u4"] and [r["uid"] for r in v["requests"]] == ["u4"] and v["theme"] == "t"
def nobodys_id_is_written_back(S):
    """The list was read; then the erasure takes the person out; then the writer goes on: it reads again under the row's lock, and finds the person gone."""
    from app import erase_extra as E, routes_creator_money as CM
    keep, X._gate = X._gate, lambda *a: None
    def beside(f, who, seed):
        new(S, "lc1") if fetch_loop(S) is None else None; join(S)
        with S() as db: [db.delete(k) for k in db.scalars(select(M.KV).where(M.KV.ns.in_(("loopx", "creator")), M.KV.key.like("%lc1")))]; db.flush(); seed(db); db.commit()
        with S() as db:
            kept = [*db.scalars(select(M.KV).where(M.KV.key.like("%lc1"))), db.get(M.User, FAN), db.get(M.Loop, "lc1")]      # kept: a session forgets what nobody holds, and "read again" would prove nothing
            u = db.get(M.User, who); _ = (u.settings, [(getattr(x, "value", 0), getattr(x, "members", 0), getattr(x, "settings", 0)) for x in kept]); db.commit()
            with S() as o: E._loop_offers(o, FAN); o.get(M.User, FAN).settings = {"deletedAt": 1}; o.commit()
            try: f(u, db); code = 200
            except HTTPException as e: db.rollback(); code = e.status_code
        with S() as db: db.get(M.User, FAN).settings = {}; db.commit(); left = [k.key for k in db.scalars(select(M.KV).where(M.KV.ns.in_(("loopx", "creator")))) if FAN in str(k.value)]
        return code, left, members(S)
    put = lambda kind, v: (lambda db: db.add(M.KV(ns="loopx", key=f"{kind}:lc1", value=v)))
    offer = put("gifts", {"items": [{"uid": FAN, "hours": 24, "at": M.now_ms()}, {"uid": "m3", "hours": 24, "at": M.now_ms()}]}); req = put("join", {"open": True, "theme": "", "requests": [{"uid": FAN, "note": "", "status": "pending", "at": 1}]})
    try:
        with S() as db: h, fan = db.get(M.User, "u4").handle, db.get(M.User, FAN).handle
        assert beside(lambda u, db: X.gift("lc1", {"handle": h, "hours": 24}, u, db), OWNER, offer) == (200, [], []) and beside(lambda u, db: X.gift("lc1", {"handle": fan, "hours": 24}, u, db), OWNER, offer) == (404, [], [])
        assert beside(lambda u, db: X.gift_answer("lc1", "accept", u, db), FAN, offer) == (404, [], []) and beside(lambda u, db: X.gift_answer("lc1", "decline", u, db), FAN, offer) == (404, [], [])
        assert beside(lambda u, db: X.decide("lc1", FAN, {"approve": True}, u, db), OWNER, req) == (404, [], []) and beside(lambda u, db: X.set_join("lc1", {"open": False}, u, db), OWNER, req) == (200, [], [])
        assert beside(lambda u, db: X.request_join("lc1", {}, u, db), FAN, put("join", {"open": True, "theme": "", "requests": []})) == (401, [], [])
        inv = lambda db: db.add(M.KV(ns="creator", key="loopinv:lc1", value={FAN: M.now_ms() + 99_999, "m3": M.now_ms() + 99_999}))
        assert beside(lambda u, db: CM.accept_invite("lc1", u, db), FAN, inv) == (404, [], [])
        fans, CM.fans = CM.fans, lambda u, db: [{"userId": FAN}, {"userId": "u4"}]
        try: assert beside(lambda u, db: CM.invite_top("lc1", CM.TopIn(top=5), u, db), OWNER, inv) == (200, [], [])
        finally: CM.fans = fans
    finally: X._gate = keep
def fetch_loop(S):
    with S() as db: return db.get(M.Loop, "lc1")
CASES = [nobodys_id_is_written_back, reading_locks_and_writes_nothing, a_no_stays_a_no, the_supporters_invite_asks_the_same, an_erasure_takes_the_person_out_of_offers, a_gift_is_an_offer, no_is_an_answer, an_offer_ends, one_rule_for_every_way_in, a_change_made_meanwhile_stays, only_one_place_writes_members, a_new_one_has_nobody, a_copy_has_nobody, a_member_reacts_for_oneself, nobody_reacts_for_another, the_owner_doesnt_count_even_as_a_member, an_old_loop_takes_nothing_more_for_its_members, the_release_needs_real_reactions, one_who_was_blocked_since_isnt_let_in]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

@pytest.mark.parametrize("way", ["code", "gift"])
def test_the_last_place_goes_to_one(client, way):
    """One place, two people at the same moment: one is in, the other hears it, nobody is lost."""
    import threading
    from app import loop_invites as L
    from app.db import SessionLocal as S
    new(S); keep, X._gate = X._gate, lambda *a: None; out, gate = [], threading.Barrier(2)
    with S() as db: db.get(M.Loop, "lc1").size_limit = 1; db.commit()
    try:
        for i in (FAN, "u4"): gift(S, i); X._gate = lambda *a: None
        code = do(S, OWNER, lambda u, db: main.invite("lc1", u, db))["code"]
        def go(who):
            gate.wait(10); out.append(do(S, who, (lambda u, db: L.join(L.CodeIn(code=code), u, db)) if way == "code" and who == FAN else (lambda u, db: X.gift_answer("lc1", "accept", u, db))))
        ts = [threading.Thread(target=go, args=(i,)) for i in (FAN, "u4")]; [t.start() for t in ts]; [t.join(30) for t in ts]
    finally: X._gate = keep
    assert len(members(S)) == 1 and len([x for x in out if isinstance(x, dict)]) == 1, out

def test_an_expired_gift_and_an_erasure_make_no_circle(client):
    """The erasure holds a person and wants the Loop; a decision on a Loop with a gift that ran out takes the person first and waits, holding nothing."""
    import threading, time
    from app.db import SessionLocal as S
    new(S); keep, X._gate = X._gate, lambda *a: None; err, held = [], threading.Event()
    with S() as db: db.get(M.Loop, "lc1").members = [{"id": "m2", "name": "m", "hue": 1, "giftUntil": 1}]; db.merge(M.KV(ns="loopx", key="join:lc1", value={"open": True, "theme": "", "requests": [{"uid": FAN, "note": "", "status": "pending", "at": 1}]})); db.commit()
    def erase():
        try:
            with S() as db: db.get(M.User, FAN, with_for_update=True); held.set(); blocked(b); db.get(M.Loop, "lc1", with_for_update=True); db.commit()
        except Exception as e: err.append(repr(e)); held.set()
    def decide():
        try:
            with S() as db: X.decide("lc1", FAN, {"approve": True}, db.get(M.User, OWNER), db)
        except Exception as e: err.append(repr(e))
    try: a, b = threading.Thread(target=erase), threading.Thread(target=decide); a.start(); assert held.wait(10); b.start(); a.join(30); b.join(30)
    finally: X._gate = keep
    assert err == [] and members(S) == [FAN]
