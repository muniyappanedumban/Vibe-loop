"""Safe Arrival's clock: an alarm is never lost, never silently late because of somebody else, and never untrue when it goes out. Failures are planted at each step."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import main, models as M, push, routes_addons as R, safe_arrival as SA
from tests.turns import blocked

A, B, X, A2 = "ss_a", "ss_b", "ss_x", "ss_a2"
def people(S):
    with S() as db:
        for i in (A, B, X, A2): db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash="x", verified=True))
        db.flush()
        for i in (A, B, X, A2):
            db.add(M.PushToken(token="t_" + i, user_id=i, platform="android", provider="expo"))
            for j in (A, B, X, A2):
                if i != j: db.add(M.Friend(user_id=i, friend_id=j, close=False, bestie=False))
        db.commit()
def fetch(S, m, k):
    with S() as db: return db.get(m, k)
def ask_db(S, f):
    with S() as db: return f(db)
def arrival(S, sid="sa", uid=A, watchers=(B, X), status="active", late=True):
    with S() as db: db.add(M.SafeArrival(id=sid, user_id=uid, note="n", watchers=list(watchers), due_at=M.now_ms() - 1000 if late else M.now_ms() + 9_000_000, status=status)); db.commit()
class net:
    """What the push worker would do: answers by person ("sent" when not said), a callable is asked at that moment."""
    def __init__(self, S, **says): self.S, self.says, self.out = S, says, []
    def __enter__(self):
        self.keep = (push._send, push._submit); push._submit = lambda fn, *a: fn(*a)
        def send(uid, kind, title, body, data, force=False, *a, **k):
            role = (data.get("params") or {}).get("as")
            if role in ("watcher", "owner") and (data.get("params") or {}).get("gen"): assert k.get("strict") is True      # else a database error would look like "no phone"
            x = self.says.get(uid, "sent"); x = x() if callable(x) else x
            if isinstance(x, Exception): raise x
            self.out.append((uid, title, force, (data.get("params") or {}).get("as"))); return x
        push._send = send; return self
    def __exit__(self, *a): push._send, push._submit = self.keep
    def who(self, role="watcher"): return [u for u, _, _, r in self.out if r == role]
def raise_(S):
    with S() as db: return SA.raise_due(db)
def tell(S, **k):
    with S() as db: return SA.tell(db, **k)
def kv(S, ns, sid="sa"):
    with S() as db: k = db.get(M.KV, (ns, sid)); return dict(k.value) if k else None
def free(S, sid="sa"):      # the pause of a claim is over
    with S() as db: k = db.get(M.KV, ("sa_raise", sid)); k.value = {**k.value, "lease": 0}; db.commit()
def st(S, sid="sa"):
    with S() as db: return db.get(M.SafeArrival, sid).status
def change(S, sid="sa", **kw):
    with S() as db: [setattr(db.get(M.SafeArrival, sid), k, v) for k, v in kw.items()]; db.commit()
def act(S, what, uid=A, sid="sa"):
    keep, R.need = R.need, lambda *a, **k: None
    try:
        with S() as db: return R.safe_act(sid, R.SafeAct(action=what), db.get(M.User, uid), db)
    finally: R.need = keep
def notices(S):
    with S() as db: return sorted(n.user_id for n in db.scalars(select(M.Notice).where(M.Notice.kind == "safety")))

def the_ordinary_way(S):
    people(S); arrival(S); arrival(S, "later", A2, late=False)
    with net(S) as n:
        assert raise_(S) == 1 and n.out == [] and st(S) == "alerted" and st(S, "later") == "active" and kv(S, "sa_raise")["done"] == {}
        tell(S); assert n.who() == [B, X] and n.who("owner") == [] and all(f for _, _, f, _ in n.out) and kv(S, "sa_raise") is None and kv(S, "sa_told")["watchers"] == [B, X]
        raise_(S); tell(S); assert len(n.out) == 2      # once
def nobody_can_be_reached(S):
    for says, title, body in (({B: "none", X: "none"}, SA.NOBODY, SA.LATE), ({B: "stored", X: "none"}, "Nobody has been alerted yet", SA.NOT_YET)):
        people2(S); arrival(S)
        with net(S, **says) as n: raise_(S); tell(S); assert n.who("owner") == [A] and [t for _, t, _, r in n.out if r == "owner"] == [title] and kv(S, "sa_told")["owner"] is True and kv(S, "sa_raise") is None
    with net(S) as n: tell(S); raise_(S); assert n.out == []
def one_of_two_is_enough(S):
    people(S); arrival(S)
    with net(S, **{B: "none"}) as n: raise_(S); tell(S); assert n.who() == [B, X] and n.who("owner") == []
def a_row_that_raises_stops_nobody_else(S):
    """First in order; due -> alerted and telling, each."""
    people(S); arrival(S, "s1"); arrival(S, "s2", A2, (X,)); real = SA.raise_one
    def bad(db, sid, uid):
        if sid == "s1": raise RuntimeError("planted")
        return real(db, sid, uid)
    SA.raise_one = bad
    try: assert raise_(S) == 1 and st(S, "s1") == "active" and st(S, "s2") == "alerted"
    finally: SA.raise_one = real
    assert raise_(S) == 1 and st(S, "s1") == "alerted"
    with net(S, **{B: RuntimeError("planted")}) as n:
        tell(S); assert n.who() == [X] and kv(S, "sa_raise", "s1") is not None and kv(S, "sa_raise", "s2") is None
        tell(S); assert n.who() == [X]      # in its pause
    free(S, "s1")
    with net(S) as n: tell(S); assert n.who() == [B, X] and kv(S, "sa_raise", "s1") is None
def a_bad_row_goes_to_the_back(S):
    people(S)
    for i in range(101): arrival(S, f"s{i:03}", A if i == 0 else A2, (B,) if i == 0 else (X,))
    assert raise_(S) == 101
    with net(S, **{B: RuntimeError("planted")}) as n:
        tell(S, budget=600); assert 90 <= len(n.who()) < 100; tell(S, budget=600); assert len(n.who()) == 100 and kv(S, "sa_raise", "s000") is not None
def the_process_ends_between_two_steps(S):
    class Stop(BaseException): pass
    people(S); arrival(S); raise_(S)      # after "alerted" and the note
    with S() as db: assert SA.claim(db)[0] == "sa"      # after the claim
    with net(S) as n: tell(S); assert n.out == []      # somebody else has it: not yet
    free(S)
    def die(): raise Stop()
    with net(S, **{X: die}) as n:      # between the first watcher and the second
        with pytest.raises(Stop): tell(S)
        assert n.who() == [B] and kv(S, "sa_raise")["done"] == {B: "sent", X: "sending"}
    free(S); real = SA._finish
    def die_before(*a): raise Stop()
    with net(S) as n:      # after the send, before the commit
        SA._finish = die_before
        try:
            with pytest.raises(Stop): tell(S)
        finally: SA._finish = real
        assert n.who() == [X]
    free(S)
    with net(S) as n: tell(S); assert n.who() == [X] and kv(S, "sa_raise") is None and kv(S, "sa_told")["watchers"] == [B, X]      # told twice rather than never
def a_database_error_while_sending_keeps_the_note(S):
    people(S); arrival(S); raise_(S)
    with net(S, **{B: RuntimeError("db")}) as n: tell(S); assert n.out == [] and kv(S, "sa_raise")["done"] == {B: "sending"}      # not told: the next try sends
def a_claim_is_taken_by_one(S):
    people(S); arrival(S); raise_(S)
    with S() as a, S() as b: assert SA.claim(a) is not None and SA.claim(b) is None
    free(S)
    with S() as b: assert SA.claim(b) is not None
def answered_meanwhile(S):
    for what, status, good in (("arrived", "arrived", "arrived safely"), ("cancel", "cancelled", "has answered"), ("extend", "active", "has answered")):
        with S() as db:
            for x in [*db.scalars(select(M.SafeArrival)), *db.scalars(select(M.KV).where(M.KV.ns.like("sa_%"))), *db.scalars(select(M.Notice).where(M.Notice.kind == "safety"))]: db.delete(x)
            db.commit()
        if not fetch(S, M.User, A): people(S)
        arrival(S); raise_(S)      # before it was claimed
        with net(S) as n: act(S, what); n.out.clear(); tell(S); assert n.out == [] and kv(S, "sa_raise") is None, what
        change(S, status="active", due_at=M.now_ms() - 1000); raise_(S)      # before the second watcher
        with net(S) as n:
            def once(): n.says.pop(B); act(S, what); return "sent"      # in the middle of the alarm to B
            n.says[B] = once; tell(S)
            assert n.who() == [B] and [u for u, _, f, r in n.out if r == "correction" and f] == [B] and [good in t for _, t, _, r in n.out if r == "correction"] == [True], (what, n.out)      # he gets the truth after it
            assert kv(S, "sa_raise") is None and st(S) == status
def extended_and_missed_again_while_the_first_round_is_still_sending(S):
    """A late outcome of the first round counts for nothing in the second: everybody is told again."""
    people(S); arrival(S); raise_(S); first = kv(S, "sa_raise")["gen"]
    def meanwhile(): n.says.pop(B); act(S, "extend"); change(S, due_at=M.now_ms() - 1000); assert raise_(S) == 1; return "sent"
    with net(S) as n:
        n.says[B] = meanwhile; tell(S, budget=0.0001); assert n.who() == [B]      # the old round tells nobody more
        second = kv(S, "sa_raise"); assert second and second["gen"] != first and second["done"] == {} and kv(S, "sa_told") == {"user": A, "gen": second["gen"], "watchers": [], "owner": False, "noticed": False}
        n.out.clear(); tell(S); assert n.who() == [B, X] and kv(S, "sa_told")["watchers"] == [B, X]
def blocked_between_two_watchers(S):
    people(S); arrival(S); raise_(S)
    def block():
        with S() as db: db.add(M.Edge(user_id=X, kind="block", target=A)); db.commit()
        return "sent"
    with net(S, **{B: block}) as n: tell(S); assert n.who() == [B] and kv(S, "sa_raise") is None
def the_answer_goes_to_those_who_were_alarmed(S):
    for what, words in (("arrived", "arrived safely"), ("cancel", "is okay"), ("extend", "needs more time")):
        with S() as db:
            for x in [*db.scalars(select(M.SafeArrival)), *db.scalars(select(M.KV).where(M.KV.ns.like("sa_%"))), *db.scalars(select(M.Notice).where(M.Notice.kind == "safety"))]: db.delete(x)
            db.commit()
        if not fetch(S, M.User, A): people(S)
        arrival(S); raise_(S)
        with net(S, **{X: "none"}): tell(S)
        with net(S) as n:
            act(S, what); got = {u: (f, t) for u, t, f, _ in n.out}
            assert got[B][0] is True and words in got[B][1] and (X not in got if what == "extend" else got[X][0] is False) and notices(S) == [B] and kv(S, "sa_told") is None, (what, n.out)
def a_receipt_that_fails(S):
    """Expo took it, the phone never got it. When that was the only one, the owner is told, once."""
    people(S); arrival(S)
    with net(S): raise_(S); tell(S)
    gen = kv(S, "sa_told")["gen"]; d = SA.data_of("sa", "watcher", gen)
    def lost(uid, data=d):
        with S() as db: SA.not_delivered(db, uid, data)
    with net(S) as n: lost(B); assert kv(S, "sa_told")["watchers"] == [X] and kv(S, "sa_raise") is None; tell(S); assert n.out == []
    with net(S) as n: lost(X); tell(S); assert n.who("owner") == [A] and n.who() == []
    with net(S) as n: lost(X); lost(B); tell(S); assert n.out == []      # once in this round
    for data in (SA.data_of("sa", "watcher", "other"), SA.data_of("sa", "watcher"), SA.data_of("gone", "watcher", gen), {}, None, {"params": "x"}): lost(X, data)
    with net(S) as n: tell(S); assert n.out == []
    lost(A, SA.data_of("sa", "owner", gen)); assert kv(S, "sa_told")["owner"] is False; lost(X)
    with net(S) as n: tell(S); assert n.who("owner") == [A]      # the owner's own one was lost too
def each_step_asks_for_itself(S):
    """Where two checks stand behind each other: each alone."""
    people(S); arrival(S, "s1", late=False); arrival(S, "s2", A2, status="alerted")
    with S() as db: assert SA.raise_one(db, "s1", A) is False and SA.raise_one(db, "s2", A2) is False and SA.raise_one(db, "gone", A) is False
    assert st(S, "s1") == "active" and kv(S, "sa_raise", "s1") is None and kv(S, "sa_raise", "s2") is None
    with S() as db:
        db.add(M.KV(ns="sa_raise", key="s1", value={"user": A, "gen": "g", "at": 9, "lease": 0, "done": {}})); db.add(M.KV(ns="sa_raise", key="s2", value={"user": A2, "gen": "g", "at": 8, "lease": 5, "done": {}})); db.add(M.KV(ns="sa_told", key="s2", value={"gen": "g", "watchers": [], "owner": False})); db.commit()
        assert SA.claim(db)[0] == "s2" and SA.claim(db)[0] == "s1" and SA.claim(db) is None      # raised first is told first; a lease that ran out keeps its old place
        SA.came_through(db, B, SA.data_of("s2", "watcher", "old")); SA.change(db, "s2", lambda n: setattr(n, "raised", None), "old"); db.commit()
    assert kv(S, "sa_told", "s2")["watchers"] == [] and kv(S, "sa_raise", "s2") is not None
    with S() as db: assert SA._finish(db, "s2", "old", B, "sent")[0] is False and SA._finish(db, "gone", "g", B, "sent") == (False, None)
    assert kv(S, "sa_raise", "s2")["done"] == {} and kv(S, "sa_raise", "gone") is None
    with S() as db: assert not SA.still_true(db, B, SA.data_of("s2", "watcher", "old")) and SA.still_true(db, B, SA.data_of("s2", "watcher", "g"))
def the_owner_is_told_once_also_after_a_stop(S):
    people(S); arrival(S); raise_(S); real = SA._end; calls = []
    class Stop(BaseException): pass
    def die(*a):
        calls.append(1)
        if len(calls) > 1: raise Stop()
        return real(*a)
    SA._end = die
    try:
        with net(S, **{B: "none", X: "none"}) as n:
            with pytest.raises(Stop): tell(S)
            assert n.who("owner") == [A]
    finally: SA._end = real
    free(S)
    with net(S, **{B: "none", X: "none"}) as n: tell(S); assert n.out == [] and kv(S, "sa_raise") is None
def a_letter_came_through_before_the_owner_was_asked(S):
    people(S); arrival(S); raise_(S); gen = kv(S, "sa_raise")["gen"]
    def late():
        with S() as db: SA.came_through(db, B, SA.data_of("sa", "watcher", gen))
        return "none"
    with net(S, **{B: "stored", X: late}) as n: tell(S); assert n.who("owner") == [] and kv(S, "sa_told")["watchers"] == [B]
def what_is_lost_late_in_another_round_or_after_the_end(S):
    people(S); arrival(S)
    with net(S): raise_(S); tell(S)
    gen = kv(S, "sa_told")["gen"]
    with S() as db: SA.not_delivered(db, B, SA.data_of("sa", "watcher", "other"))
    assert kv(S, "sa_told")["watchers"] == [B, X]
    change(S, status="arrived")
    for w in (B, X):
        with S() as db: SA.not_delivered(db, w, SA.data_of("sa", "watcher", gen))
    assert kv(S, "sa_told")["watchers"] == [] and kv(S, "sa_raise") is None
def a_receipt_after_the_answer_says_nothing(S):
    people(S); arrival(S)
    with net(S): raise_(S); tell(S); gen = kv(S, "sa_told")["gen"]; act(S, "arrived")
    with S() as db: SA.not_delivered(db, B, SA.data_of("sa", "watcher", gen)); SA.not_delivered(db, X, SA.data_of("sa", "watcher", gen))
    assert kv(S, "sa_raise") is None and kv(S, "sa_told") is None
def a_letter_that_is_given_up(S):
    from app import db as DB, deadletter as D
    people(S); arrival(S); keep, DB.SessionLocal = DB.SessionLocal, S; send = push.send_now
    try:
        with net(S, **{B: "stored", X: "stored", A: "stored"}): raise_(S); tell(S)
        gen = kv(S, "sa_told")["gen"]; push.send_now = lambda *a, **k: False
        with S() as db:
            db.add(D.DeadLetter(source="push", ref="r", payload={"uid": A, "kind": "addon", "title": "t", "body": "b", "data": SA.data_of("sa", "owner", gen), "force": True}, attempts=len(D.BACKOFF_MIN) - 1, next_at=0))
            db.add(D.DeadLetter(source="push", ref="r", payload={"uid": B, "kind": "addon", "title": "t", "body": "b", "data": SA.data_of("sa", "watcher", gen), "force": True}, attempts=len(D.BACKOFF_MIN) - 1, next_at=0)); db.commit()
        with S() as db: D.run_once(db); assert {d.status for d in db.scalars(select(D.DeadLetter))} == {"dropped"}
        with net(S) as n: tell(S); assert n.who("owner") == [A] and n.who() == []
    finally: DB.SessionLocal = keep; push.send_now = send
def a_letter_that_comes_through(S):
    from app import db as DB, deadletter as D
    people(S); arrival(S); keep, DB.SessionLocal = DB.SessionLocal, S; send = push.send_now; push.send_now = lambda *a, **k: True
    try:
        with net(S, **{B: "stored", X: "none"}): raise_(S); tell(S)
        gen = kv(S, "sa_told")["gen"]
        letter = lambda uid, role, g=gen: D._retry_push({"uid": uid, "kind": "addon", "title": "t", "body": "b", "data": SA.data_of("sa", role, g), "force": True})
        assert letter(B, "watcher", "old") is True and kv(S, "sa_told")["watchers"] == []      # a letter of another round
        assert letter(B, "watcher") is True and kv(S, "sa_told")["watchers"] == [B]
        with S() as db: assert not SA.still_true(db, A, SA.data_of("sa", "owner", gen))      # somebody was told: the owner's letter is void
    finally: DB.SessionLocal = keep; push.send_now = send
def the_owners_letter_stays_true_until_somebody_was_told(S):
    people(S); arrival(S)
    with S() as db: [db.delete(db.get(M.PushToken, "t_" + i)) for i in (B, X)]; db.commit()
    with net(S, **{B: "none", X: "none", A: "stored"}): raise_(S); tell(S)
    gen = kv(S, "sa_told")["gen"]; ask = lambda: ask_db(S, lambda db: SA.still_true(db, A, SA.data_of("sa", "owner", gen)))
    assert ask()
    with S() as db: db.add(M.PushToken(token="new", user_id=B, platform="android", provider="expo")); db.commit()
    assert ask()      # a watcher has a phone now and still wasn't told
    change(S, status="arrived"); assert not ask()
def what_a_later_try_may_say(S):
    people(S); arrival(S, late=False); ask = lambda uid, role, gen=None, sid="sa": ask_db(S, lambda db: SA.still_true(db, uid, SA.data_of(sid, role, gen)))
    assert ask(B, "replaced") and ask(B, "answer") and ask(B, "correction") and not ask(B, "answer", sid="gone")
    with S() as db: db.add(M.Edge(user_id=B, kind="block", target=A)); db.commit()
    assert not ask(B, "replaced") and not ask(B, "answer") and not ask(B, "correction") and ask(X, "replaced")
    change(S, status="arrived"); assert not ask(X, "replaced") and ask(X, "answer")
def a_request_raises_nothing_and_says_whether_the_clock_runs(S):
    people(S); arrival(S); keep, R.need = R.need, lambda *a, **k: None
    get = lambda who=A: ask_db(S, lambda db: R.safe_get(db.get(M.User, who), db))
    try:
        with net(S) as n:
            assert get()["mine"]["status"] == "active" and st(S) == "active" and n.out == [] and get()["mine"]["clockOk"] is False
            raise_(S); assert get()["mine"]["clockOk"] is False; tell(S); assert get()["mine"]["clockOk"] is True
            for step in ("raise", "tell"):
                with S() as db: old = db.get(M.KV, ("sa_clock", step)).value; db.get(M.KV, ("sa_clock", step)).value = {"at": M.now_ms() - SA.OLD_MS - 1}; db.commit()
                assert get()["mine"]["clockOk"] is False
                with S() as db: db.get(M.KV, ("sa_clock", step)).value = {"at": M.now_ms()}; db.commit()
            for v in ({}, {"at": None}):
                with S() as db: db.get(M.KV, ("sa_clock", "raise")).value = v; db.commit()
                assert get()["mine"]["clockOk"] is False
    finally: R.need = keep
def a_failing_heartbeat_stops_nothing(S):
    people(S); arrival(S); real = SA.M.KV; keep = SA.beat
    with S() as db:
        db.merge(M.KV(ns="sa_clock", key="raise", value={"at": 1})); db.commit()
    def bad(db, step):
        try: raise RuntimeError("planted")
        except Exception: db.rollback()
    SA.beat = bad
    try:
        with net(S) as n: assert raise_(S) == 1; tell(S); assert n.who() == [B, X]
    finally: SA.beat = keep
def the_budget_ends_a_round(S):
    people(S); arrival(S, "s1"); arrival(S, "s2", A2, (X,)); raise_(S)
    with net(S) as n: tell(S, budget=0); assert n.out == []; tell(S); assert len(n.who()) == 3
def the_loops_are_two_and_red_after_three_minutes(S):
    import inspect
    from app import jobs
    src = inspect.getsource(main.start_loops); assert '("safe_raise", sa_raise_loop)' in src and '("safe_tell", sa_tell_loop)' in src and 3 * SA.EVERY_SEC + 60 <= 180
    jobs.beat("ss_test", SA.EVERY_SEC); jobs._beats["ss_test"]["at"] -= 181; assert jobs.beats()["ss_test"]["stale"] is True
def what_the_push_worker_answers(S):
    import httpx
    people(S); keep = (push.SessionLocal, push.httpx); mode = ["ok"]
    class Net:
        HTTPError = httpx.HTTPError
        @staticmethod
        def post(url, json=None, **k):
            if mode[0] == "down": raise httpx.ConnectError("x")
            class R: status_code = 200; json = staticmethod(lambda: {"data": [{"status": "ok"} if mode[0] == "ok" else {"status": "error", "message": "busy"} if mode[0] == "busy" else {"status": "error", "details": {"error": "DeviceNotRegistered"}}]})
            return R
    push.SessionLocal, push.httpx = S, Net; go = lambda uid, **k: push._send(uid, "addon", "t", "b", {}, True, **k)
    try:
        assert go(B) == "sent"; mode[0] = "busy"; assert go(B) == "stored"; mode[0] = "down"; assert go(B) == "stored"; mode[0] = "gone"; assert go(B) == "none" and go(B) == "none" and go("nobody") == "none"
        with S() as db: assert db.get(M.PushToken, "t_" + B) is None
        def broken(): raise RuntimeError("no database")
        class Broken:
            def scalars(self, *a): raise RuntimeError("x")
            scalar = get = execute = scalars
            def rollback(self): pass
            def close(self): pass
        push.SessionLocal = Broken; assert go(X) == "none"
        with pytest.raises(RuntimeError): go(X, strict=True)
    finally: push.SessionLocal, push.httpx = keep

def let(S, what, uid, sid="sa", gen=None):
    with S() as db: getattr(SA, what)(db, uid, SA.data_of(sid, "owner" if uid == A else "watcher", gen or kv(S, "sa_told", sid)["gen"]))
def J_a_receipt_that_fails_while_a_later_watcher_is_being_told(S):
    people(S); arrival(S); raise_(S)
    def late(): let(S, "not_delivered", B); return "none"
    with net(S, **{X: late}) as n: tell(S); assert n.who() == [B, X] and n.who("owner") == [A] and kv(S, "sa_raise") is None and kv(S, "sa_told")["watchers"] == []
    people2(S); arrival(S); raise_(S)      # beside it: X was told, the owner isn't alarmed
    def late2(): let(S, "not_delivered", B); return "sent"
    with net(S, **{X: late2}) as n: tell(S); assert n.who("owner") == [] and kv(S, "sa_told")["watchers"] == [X]
def J_the_receipt_is_there_before_the_outcome(S):
    people(S); arrival(S, watchers=(B,)); raise_(S)
    def early(): let(S, "not_delivered", B); return "sent"
    with net(S, **{B: early}) as n: tell(S); assert n.who("owner") == [A] and kv(S, "sa_told")["watchers"] == []
def K_the_owners_alarm_has_its_notice(S):
    for says in ("none", "stored"):
        people2(S); arrival(S)
        with net(S, **{B: says, X: says, A: "none"}): raise_(S); assert notices(S) == []; tell(S); assert notices(S) == [A], says
    people2(S); arrival(S); raise_(S)      # in the same commit as the claim: nothing was sent yet
    def boom(): assert notices(S) == [A] and kv(S, "sa_raise")["done"]["owner"] == "sending"; raise RuntimeError("planted")
    with net(S, **{B: "none", X: "none", A: boom}): tell(S)
    assert notices(S) == [A]; free(S)
    with net(S, **{B: "none", X: "none"}) as n: tell(S); assert n.who("owner") == [A] and notices(S) == [A]      # tried again, one notice in a round
    people2(S); arrival(S)
    with S() as db: [db.delete(db.get(M.PushToken, "t_" + i)) for i in (B, X)]; db.commit()
    with net(S, **{B: "none", X: "none"}): raise_(S); assert notices(S) == [A]; tell(S); assert notices(S) == [A]
    people2(S); arrival(S)      # beside it: somebody was told
    with net(S): raise_(S); tell(S); assert notices(S) == []
def N_alarmed_while_the_answer_is_being_written(S):
    """The send is on its way (the intent is written), the answer comes: he hears it, by a Notice too."""
    for what in ("extend", "arrived", "cancel"):
        people2(S); arrival(S); raise_(S)
        def mid(): n.says.pop(B); act(S, what); return "sent"
        with net(S, **{B: mid}) as n: tell(S); assert notices(S) == [B] and [u for u, _, f, r in n.out if r == "answer" and f] == [B] and n.who() == [B], (what, n.out)
def N_marking_fails_and_then_the_person_answers(S):
    people(S); arrival(S); raise_(S); real = SA._finish
    def broken(*a): raise RuntimeError("planted")
    SA._finish = broken
    try:
        with net(S) as n: tell(S); assert n.who() == [B] and kv(S, "sa_told")["watchers"] == []
    finally: SA._finish = real
    with net(S) as n: act(S, "extend"); assert [u for u, _, f, r in n.out if r == "answer" and f] == [B] and notices(S) == [B] and kv(S, "sa_raise") is None
def N_who_is_alarmed_comes_from_the_locked_row(S):
    """Between the request's look and its lock somebody was told."""
    people(S); arrival(S); raise_(S); real = SA.change; gen = kv(S, "sa_raise")["gen"]
    def late(db, sid, f, *a, **k):
        if SA.change is late: SA.change = real; db.commit(); let(S, "came_through", X)
        return real(db, sid, f, *a, **k)
    SA.change = late
    try:
        with net(S) as n: act(S, "extend"); assert notices(S) == [X]
    finally: SA.change = real
def L_erasing_a_watcher_keeps_what_the_clock_wrote(S):
    """The notes are read again under the lock: an old picture in the session isn't written back."""
    people(S); arrival(S); raise_(S); gen = kv(S, "sa_raise")["gen"]
    with S() as o: SA._begin(o, "sa", gen, X); SA._finish(o, "sa", gen, X, "sent")      # whoever is erased has a mark: the note is really written by the erasure
    with S() as db:
        kept = [*db.scalars(select(M.KV).where(M.KV.ns.like("sa_%"))), db.get(M.SafeArrival, "sa")]; _ = [getattr(x, "value", None) or x.watchers for x in kept]; db.commit()      # kept: a session forgets what nobody holds
        with S() as o: SA._begin(o, "sa", gen, B); SA._finish(o, "sa", gen, B, "sent"); kept2 = o.get(M.KV, ("sa_raise", "sa")); _ = kept2.value; SA.claim(o)
        was = kv(S, "sa_raise"); SA.forget(db, X); db.commit()
    assert was["lease"] > 0 and was["done"] == {X: "sent", B: "sent"} and kv(S, "sa_raise") == {**was, "done": {B: "sent"}} and kv(S, "sa_told")["watchers"] == [B] and fetch(S, M.SafeArrival, "sa").watchers == [B]
    with S() as db: SA.forget(db, B); db.commit()
    assert kv(S, "sa_raise")["done"] == {} and kv(S, "sa_told")["watchers"] == [] and kv(S, "sa_raise")["gen"] == gen and fetch(S, M.SafeArrival, "sa").watchers == []
def L_how_many_were_really_told(S):
    """The app may say "we alerted n" only from this number: none without an alarm, 0 before anybody was, then each one; taken back when a phone never got it; odd or missing notes say nothing."""
    people(S); arrival(S, watchers=(B, X)); n = lambda: told_of(S)
    assert n() is None
    raise_(S); gen = kv(S, "sa_raise")["gen"]; assert n() == 0
    for k, who in enumerate((B, X), 1):
        with S() as o: SA._begin(o, "sa", gen, who)
        assert n() == k - 1      # being sent isn't told
        with S() as o: SA._finish(o, "sa", gen, who, "sent")
        assert n() == k
    with S() as db: s = db.get(M.SafeArrival, "sa"); assert R.sa_mine(db, s)["told"] == 2 and "told" not in R.sa_json(db, s)      # a watcher doesn't see it
    for odd in (None, [], "x", {}, {"watchers": None}, {"watchers": "ab"}, {"watchers": [1]}, {"watchers": [B, B]}):
        with S() as db:
            k = db.get(M.KV, ("sa_told", "sa"))
            if odd is None: db.delete(k)
            elif k: k.value = odd
            else: db.add(M.KV(ns="sa_told", key="sa", value=odd))
            db.commit()
        assert n() == (1 if odd == {"watchers": [B, B]} else None), odd
    for st in ("active", "arrived", "cancelled"):      # a note left over from an alarm that is over says nothing
        with S() as db: db.get(M.SafeArrival, "sa").status = st; db.commit()
        assert n() is None, st
    with S() as db: db.get(M.SafeArrival, "sa").status = "alerted"; db.commit()
    act(S, "arrived"); assert n() is None
def L_was_there_an_alarm(S):
    """Closing it says whether an alarm had been raised, from the state under the lock: the app's clock isn't asked. The one who starts or reads it isn't told "alarmed"."""
    people(S)
    for action in ("arrived", "cancel", "extend"):
        for raised in (False, True):
            with S() as db: [db.delete(x) for x in db.scalars(select(M.SafeArrival))]; [db.delete(k) for k in db.scalars(select(M.KV).where(M.KV.ns.in_(("sa_raise", "sa_told"))))]; db.commit()
            arrival(S, late=raised)
            if raised: raise_(S)
            with net(S): r = act(S, action)
            assert r["alarmed"] is raised, (action, raised)
    with S() as db: s = db.get(M.SafeArrival, "sa"); assert "alarmed" not in R.sa_mine(db, s) and "alarmed" not in R.sa_json(db, s)
def told_of(S):
    with S() as db: return SA.told(db, db.get(M.SafeArrival, "sa"))
def L_the_running_ones_are_read_again(S):
    """locked(): the session still holds the arrival as it was; what another one wrote since is what comes back."""
    people(S); arrival(S)
    with S() as db:
        kept = db.get(M.SafeArrival, "sa"); _ = (kept.due_at, kept.watchers); db.commit()
        with S() as o: x = o.get(M.SafeArrival, "sa"); x.due_at, x.watchers = 77, [X]; o.commit()
        got = SA.locked(db, A); assert [s.id for s in got] == ["sa"] and (got[0].due_at, got[0].watchers) == (77, [X]); db.rollback()
def L_the_only_watcher_is_erased(S):
    people(S); arrival(S, "s1", watchers=(B,), late=False); arrival(S, "s2", A2, (B, X), late=False); arrival(S, "s3", X, (B,), status="arrived"); arrival(S, "s4", B, (X,), status="alerted")
    with S() as db: SA.change(db, "s4", lambda n: setattr(n, "raised", {"user": B, "gen": "g"})); db.commit()
    with net(S) as n:
        with S() as db: SA.forget(db, B); db.commit()
        assert notices(S) == [A] and [(u, t, f) for u, t, f, _ in n.out] == [(A, SA.NOBODY, True)] and kv(S, "sa_raise", "s4") is None and fetch(S, M.SafeArrival, "s4").watchers == [X]
        with S() as db: SA.forget(db, B); SA.forget(db, "nobody"); db.commit()
        assert notices(S) == [A] and len(n.out) == 1
    assert [fetch(S, M.SafeArrival, i).watchers for i in ("s1", "s2", "s3")] == [[], [X], []]
def M_order_and_notes_nobody_can_read(S):
    people(S); now = M.now_ms()
    for i, at, lease in (("z_first", 10, now - 1), ("a_new", 20, 0), ("m_odd", 5, "x"), ("n_odd", 1, 0), ("o_odd", 2, 0), ("b_running", 3, now + 99999)):
        arrival(S, i, status="alerted")
        with S() as db: db.add(M.KV(ns="sa_raise", key=i, value=[] if i == "n_odd" else {"user": A, "gen": "g", "at": at, "lease": lease, "done": "x" if i == "o_odd" else {}})); db.commit()
    with S() as db: assert [SA.claim(db)[0] for _ in range(2)] == ["z_first", "a_new"] and SA.claim(db) is None
    arrival(S, "later", A2, (X,)); raise_(S)
    with S() as db: assert SA.claim(db)[0] == "later"
def M_one_time_out_and_the_rest_is_stored_at_once(S):
    import httpx
    people(S); arrival(S); arrival(S, "s2", A2, (B, X)); raise_(S); keep = (push.SessionLocal, push.httpx); asked = []
    class Net:
        HTTPError = httpx.HTTPError
        @staticmethod
        def post(*a, **k): asked.append(1); raise httpx.ReadTimeout("x")
    push.SessionLocal, push.httpx = S, Net
    try:
        tell(S); assert len(asked) == 1 and kv(S, "sa_raise") is None and kv(S, "sa_raise", "s2") is None and notices(S) == [A, A2]
        with S() as db:
            from app.deadletter import DeadLetter as D
            assert sorted(d.payload["uid"] for d in db.scalars(select(D))) == sorted([B, X, A, B, X, A2])
        arrival(S, "s3", A2, (X,)); raise_(S); tell(S); assert len(asked) == 2      # the next round asks again
    finally: push.SessionLocal, push.httpx = keep
def no_beat_when_every_row_failed(S):
    people(S); arrival(S, "s1"); arrival(S, "s2", A2, (X,)); real = SA.raise_one; at = lambda step: (kv(S, "sa_clock", step) or {}).get("at")
    def bad(db, sid, uid):
        if sid in fails: raise RuntimeError("planted")
        return real(db, sid, uid)
    fails = {"s1", "s2"}; SA.raise_one = bad
    try: raise_(S); assert at("raise") is None; fails = {"s1"}; raise_(S); assert at("raise") is not None
    finally: SA.raise_one = real
    raise_(S)
    with net(S, **{B: RuntimeError("x"), X: RuntimeError("x")}): tell(S); assert at("tell") is None
    free(S, "s1"); free(S, "s2")
    with net(S, **{B: RuntimeError("x")}): tell(S); assert at("tell") is not None
    with S() as db: [db.delete(k) for k in db.scalars(select(M.KV).where(M.KV.ns.like("sa_%")))]; db.commit()
    tell(S); assert at("tell") is not None      # nothing to do: it runs
    with S() as db: db.delete(db.get(M.KV, ("sa_clock", "tell"))); db.commit()
    keep = SA.claim
    def broken(db): raise RuntimeError("no database")
    SA.claim = broken
    try: assert tell(S) == 0 and at("tell") is None
    finally: SA.claim = keep
def a_letter_dropped_by_staff_is_not_silence(S):
    from app import db as DB, deadletter as D
    people(S); arrival(S); keep, DB.SessionLocal = DB.SessionLocal, S
    try:
        with net(S): raise_(S); tell(S)
        for w in (B, X):
            with S() as db: d = D.DeadLetter(source="push", ref="r", payload={"uid": w, "kind": "addon", "data": SA.data_of("sa", "watcher", kv(S, "sa_told")["gen"])}); db.add(d); db.commit(); D.act(d.id, "drop", db.get(M.User, "usr_admin"), db)
        with net(S) as n: tell(S); assert n.who("owner") == [A]
    finally: DB.SessionLocal = keep
def only_change_writes_a_note(S):
    """Everything that writes sa_raise or sa_told goes through change(). The erasure's list of KV spaces is the one other place that names them (what is left without an arrival)."""
    import ast, pathlib
    root = pathlib.Path(SA.__file__).parent; named = set()
    for f in root.rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Constant) and node.value in ("sa_raise", "sa_told"): named.add(f.name)
    assert named == {"safe_arrival.py", "erase_extra.py"}
    src = (root / "erase_extra.py").read_text(); assert src.count('"sa_raise"') == 1 and src.count('"sa_told"') == 1
    writers = set()
    for fn in ast.parse((root / "safe_arrival.py").read_text()).body:
        for node in ast.walk(fn):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and (node.func.attr in ("merge", "delete") or node.func.attr == "KV") or isinstance(node, ast.Attribute) and node.attr == "value" and isinstance(node.ctx, ast.Store): writers.add(getattr(fn, "name", "?"))
    assert writers == {"change", "beat"}, writers
def a_new_start_speaks_of_an_alert_only_to_those_who_had_one(S):
    people(S); arrival(S); keep = R.need, R.on; R.need, R.on = (lambda *a, **k: None), (lambda *a: 24)
    try:
        with net(S, **{X: "none"}): raise_(S); tell(S)
        with net(S) as n:
            with S() as db: R.safe_start(R.SafeIn(minutes=30, watchers=[A2]), db.get(M.User, A), db)
            assert notices(S) == [B] and [u for u, _, f, r in n.out if r == "replaced" and f] == [B] and [f for u, _, f, _ in n.out if u == X] == [False] and kv(S, "sa_told") is None
    finally: R.need, R.on = keep
def small_steps(S):
    people(S); arrival(S); raise_(S); g = kv(S, "sa_raise")["gen"]
    with S() as db:
        assert SA._begin(db, "sa", "old", B) == "other" and SA._begin(db, "sa", g, B) == "send" and SA._finish(db, "sa", g, B, "stored") == (True, "alerted") and SA._begin(db, "sa", g, B) == "done"
        SA.came_through(db, B, SA.data_of("sa", "watcher", g))
    assert kv(S, "sa_raise")["done"] == {B: "sent"} and kv(S, "sa_told")["watchers"] == [B]
    with S() as db: db.delete(db.get(M.KV, ("sa_clock", "raise"))); db.commit()
    raise_(S); assert kv(S, "sa_clock", "raise")["at"]      # nothing due: the clock runs
    change(S, status="arrived")
    with S() as db: assert SA._begin(db, "sa", g, X) == "over"
    assert kv(S, "sa_raise") is None
def P_the_owners_row_is_held_for_a_moment(S):
    """The alarm goes out at once, the Notice comes later, and only then is the note done. Nobody waits while an arrival is held."""
    people(S); arrival(S); raise_(S); real = SA._free; SA._free = lambda db, u: False
    try:
        with net(S, **{B: "none", X: "none"}) as n: tell(S); assert n.who("owner") == [A] and notices(S) == [] and kv(S, "sa_raise")["done"]["owner"] == "sent"
        free(S)
        with net(S) as n: tell(S); assert n.out == [] and notices(S) == [] and kv(S, "sa_raise") is not None
        SA._free = real; free(S)
        with net(S) as n: tell(S); tell(S); assert n.out == [] and notices(S) == [A] and kv(S, "sa_raise") is None
        people2(S); arrival(S); raise_(S)
        aside = []; keep, SA._aside = SA._aside, aside.append; nap, SA.time.sleep = SA.time.sleep, lambda x: naps.append(x); naps = []
        try:
            with net(S) as n:
                tell(S); SA._free = lambda db, u: u != B; n.out.clear(); act(S, "extend")
                assert notices(S) == [X] and [u for u, _, f, r in n.out if r == "answer" and f] == [B, X] and len(aside) == 1      # everybody's push is out, only the Notice of the held one is missing
            SA._free = lambda db, u: len(naps) > 2; aside[0](); assert notices(S) == [B, X] and naps == [1, 1, 1]
            naps.clear(); SA._free = lambda db, u: False
            with S() as db: SA.later(db, [(A2, "t", "b")]); assert notices(S) == [B, X] and naps == [0.2] * 5      # left out, with a line in the log
            SA._free = real
            with S() as db: SA.later(db, [("nobody", "t", "b")]); u = db.get(M.User, X); u.settings = {"deletedAt": 1}; db.commit(); SA.later(db, [(X, "t", "b"), (A2, "t", "b")])
            assert notices(S) == [A2, B, X]; aside.clear()
            with S() as db: SA.later_aside(db, []); assert aside == []
        finally: SA._aside, SA.time.sleep = keep, nap
    finally: SA._free = real
def reachable_is_what_the_sending_reaches(S):
    """P2: a watcher whose phone is signed out, whose sign-in is over, or who is suspended can't be reached, and nobody is told that they watch."""
    from app.config import ACCESS_TTL_MIN
    from app.session_end import live
    def ask():
        with S() as db: return SA.reachable(db, db.get(M.SafeArrival, "sa"))
    def phone(w, *rows):
        with S() as db:
            [db.delete(t) for t in db.scalars(select(M.PushToken).where(M.PushToken.user_id == w))]; [db.delete(x) for x in db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == w))]; db.flush()
            for n, (sid, revoked, made) in enumerate(rows): db.add(M.AuthSession(id=f"{w}{sid}", user_id=w, revoked_at=revoked, created_at=made)); db.flush(); db.add(M.PushToken(token=f"t_{w}{n}", user_id=w, platform="android", provider="expo", session_id=f"{w}{sid}"))
            db.commit()
    people(S); arrival(S, late=False); assert ask() == [B, X]; now = M.now_ms(); old = now - ACCESS_TTL_MIN * 60_000 - 1
    phone(B, ("s1", now, now)); assert ask() == [X]      # ended
    phone(B, ("s1", None, old)); assert ask() == [X]      # over by itself
    phone(B, ("s1", now, now), ("s2", None, now)); assert ask() == [B, X]      # one of two is enough
    with S() as db: db.get(M.User, X).suspended = True; db.commit()
    assert ask() == [B]
    phone(B); assert ask() == [] and ask_db(S, lambda db: live(db, db.get(M.User, B))) == []
def a_retry_goes_by_its_own_outcome(S):
    """P4: another push to the same person in between doesn't make a failed retry look delivered."""
    from app import db as DB
    people(S); keep, send, keepdb = push._send, push.send_now, DB.SessionLocal; DB.SessionLocal = S
    try:
        for said, want in (("none", False), ("stored", False), ("sent", True), (None, False)):
            def one(*a, **k):
                with S() as db: db.add(M.PushSend(user_id=B, kind="chat", provider="expo", status="sent")); db.commit()
                return said
            push._send = one; assert push.send_now(B, "addon", "t", "b", {}) is want, said
    finally: push._send, push.send_now, DB.SessionLocal = keep, send, keepdb
def the_sending_always_says_what_became_of_it(S):
    import ast, inspect
    f = ast.parse(inspect.getsource(push._send)).body[0]; assert all(isinstance(n, ast.Return) and n.value is not None for n in ast.walk(f) if isinstance(n, ast.Return))
    people(S); keep = push.SessionLocal; push.SessionLocal = S
    try:
        assert push._send("nobody", "addon", "t", "b", {}, True) == "none"
        with S() as db: db.get(M.User, B).suspended = True; db.commit()
        assert push._send(B, "addon", "t", "b", {}, True) == "none"
    finally: push.SessionLocal = keep
def people2(S):
    with S() as db:
        for m in (M.SafeArrival, M.Notice, M.Friend, M.PushToken): [db.delete(x) for x in db.scalars(select(m)) if m is not M.Notice or x.kind == "safety"]
        for k in db.scalars(select(M.KV).where(M.KV.ns.in_(("sa_raise", "sa_told", "sa_clock")))): db.delete(k)
        db.flush(); [db.delete(u) for i in (A, B, X, A2) if (u := db.get(M.User, i))]; db.commit()
    people(S)

CASES = [L_was_there_an_alarm, L_how_many_were_really_told, L_the_running_ones_are_read_again, reachable_is_what_the_sending_reaches, a_retry_goes_by_its_own_outcome, the_sending_always_says_what_became_of_it, P_the_owners_row_is_held_for_a_moment, a_new_start_speaks_of_an_alert_only_to_those_who_had_one, small_steps, J_a_receipt_that_fails_while_a_later_watcher_is_being_told, J_the_receipt_is_there_before_the_outcome, K_the_owners_alarm_has_its_notice, N_alarmed_while_the_answer_is_being_written, N_marking_fails_and_then_the_person_answers, N_who_is_alarmed_comes_from_the_locked_row, L_erasing_a_watcher_keeps_what_the_clock_wrote, L_the_only_watcher_is_erased, M_order_and_notes_nobody_can_read, M_one_time_out_and_the_rest_is_stored_at_once, no_beat_when_every_row_failed, a_letter_dropped_by_staff_is_not_silence, only_change_writes_a_note,
         each_step_asks_for_itself, the_owner_is_told_once_also_after_a_stop, a_letter_came_through_before_the_owner_was_asked, what_is_lost_late_in_another_round_or_after_the_end, the_ordinary_way, nobody_can_be_reached, one_of_two_is_enough, a_row_that_raises_stops_nobody_else, a_bad_row_goes_to_the_back, the_process_ends_between_two_steps, a_database_error_while_sending_keeps_the_note, a_claim_is_taken_by_one,
         answered_meanwhile, extended_and_missed_again_while_the_first_round_is_still_sending, blocked_between_two_watchers, the_answer_goes_to_those_who_were_alarmed, a_receipt_that_fails, a_receipt_after_the_answer_says_nothing, a_letter_that_is_given_up,
         a_letter_that_comes_through, the_owners_letter_stays_true_until_somebody_was_told, what_a_later_try_may_say, a_request_raises_nothing_and_says_whether_the_clock_runs, a_failing_heartbeat_stops_nothing, the_budget_ends_a_round,
         the_loops_are_two_and_red_after_three_minutes, what_the_push_worker_answers]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

def test_a_held_person_is_skipped_and_delays_nobody(client):
    from app.db import SessionLocal as S
    import time
    people(S); arrival(S, "s1"); arrival(S, "s2", A2, (X,))
    with S() as db:
        db.scalar(select(M.User.id).where(M.User.id == A).with_for_update(key_share=True)); t0 = time.monotonic()
        assert raise_(S) == 1 and time.monotonic() - t0 < 2 and st(S, "s1") == "active" and st(S, "s2") == "alerted"
        db.rollback()
    assert raise_(S) == 1 and st(S, "s1") == "alerted"
def test_two_workers_one_note(client):
    import threading
    from app.db import SessionLocal as S
    people(S); arrival(S); raise_(S); gate = threading.Barrier(2)
    def go(): gate.wait(); tell(S)
    with net(S) as n: ts = [threading.Thread(target=go) for _ in range(2)]; [t.start() for t in ts]; [t.join(30) for t in ts]; assert n.who() == [B, X]
def test_nobody_is_locked_while_sending(client):
    from app.db import SessionLocal as S
    people(S); arrival(S); raise_(S)
    def other():
        with S() as db:
            db.scalar(select(M.User.id).where(M.User.id == A).with_for_update(nowait=True)); db.scalar(select(M.SafeArrival.id).where(M.SafeArrival.id == "sa").with_for_update(nowait=True)); db.scalar(select(M.KV.key).where(M.KV.ns == "sa_raise").with_for_update(nowait=True)); db.rollback()
        return "sent"
    with net(S, **{B: other, X: other}) as n: tell(S); assert n.who() == [B, X]

def two_connections(S, first, second):
    """first holds its locks (its commit is kept back) while second begins; what second leaves counts for both. Errors of either fail the test."""
    import threading, time
    err, inside = [], threading.Event()
    def one():
        try:
            with S() as db: first(db); inside.set(); blocked(b); db.commit()
        except Exception as e: err.append(repr(e)); inside.set()
    def two():
        try:
            with S() as db: second(db); db.commit()
        except Exception as e: err.append(repr(e))
    a, b = threading.Thread(target=one), threading.Thread(target=two); a.start(); assert inside.wait(10); b.start(); a.join(30); b.join(30); assert not a.is_alive() and not b.is_alive() and err == [], err
@pytest.mark.parametrize("swap", [False, True])
@pytest.mark.parametrize("a,b", [("receipt_b", "receipt_x"), ("receipt_b", "finish_x"), ("finish_x", "extend"), ("receipt_b", "extend"), ("forget_x", "finish_b"), ("forget_x", "receipt_b"), ("forget_x", "extend"), ("end", "receipt_x")])
def test_the_note_has_one_writer_at_a_time(client, a, b, swap):
    """Two real connections at one note, both orders: nothing of either is lost, nobody fails, no circle of locks."""
    from app.db import SessionLocal as S
    people(S); arrival(S); raise_(S); g = kv(S, "sa_raise")["gen"]; need, R.need = R.need, lambda *x, **k: None
    with S() as db: SA._begin(db, "sa", g, B); SA._begin(db, "sa", g, X)
    if a != "forget_x" and b != "finish_b":
        with S() as db: SA._finish(db, "sa", g, B, "sent")
    if a == "end" or b == "receipt_x":
        with S() as db: SA._finish(db, "sa", g, X, "sent")
    def lost(w, db): SA.change(db, "sa", lambda n: None); SA.not_delivered(db, w, SA.data_of("sa", "watcher", g))
    ops = {"receipt_b": lambda db: lost(B, db), "receipt_x": lambda db: lost(X, db), "finish_x": lambda db: SA._finish(db, "sa", g, X, "sent"), "finish_b": lambda db: SA._finish(db, "sa", g, B, "sent"),
           "extend": lambda db: R.safe_act("sa", R.SafeAct(action="extend"), db.get(M.User, A), db), "forget_x": lambda db: SA.forget(db, X), "end": lambda db: SA._end(db, "sa", g)}
    f, s = (b, a) if swap else (a, b)
    def held(db):      # the commit inside an op is kept back by the test
        commit, db.commit = db.commit, db.flush
        try: ops[f](db)
        finally: db.commit = commit
    try:
        with net(S): two_connections(S, held, ops[s])
    finally: R.need = need
    r, t, both = kv(S, "sa_raise"), kv(S, "sa_told"), {a, b}
    if "extend" in both: assert r is None and t is None and st(S) == "active"
    elif both == {"receipt_b", "receipt_x"}: assert t["watchers"] == [] and r["done"] == {B: "failed", X: "failed"}
    elif both == {"receipt_b", "finish_x"}: assert t["watchers"] == [X] and r["done"] == {B: "failed", X: "sent"}
    elif both == {"forget_x", "finish_b"}: assert t["watchers"] == [B] and r["done"] == {B: "sent"}
    elif both == {"forget_x", "receipt_b"}: assert t["watchers"] == [] and X not in r["done"]
    elif both == {"end", "receipt_x"}: assert t["watchers"] == [B] and r is None or r["done"][X] == "failed"
def test_two_lost_receipts_after_the_end_make_one_note(client):
    from app.db import SessionLocal as S
    people(S); arrival(S)
    with net(S): raise_(S); tell(S)
    g = kv(S, "sa_told")["gen"]
    def held(db):
        commit, db.commit = db.commit, db.flush
        try: SA.not_delivered(db, B, SA.data_of("sa", "watcher", g))
        finally: db.commit = commit
    two_connections(S, held, lambda db: SA.not_delivered(db, X, SA.data_of("sa", "watcher", g)))
    assert kv(S, "sa_told")["watchers"] == [] and kv(S, "sa_raise") is not None
    with net(S) as n: tell(S); assert n.who("owner") == [A]

@pytest.mark.parametrize("what", ["arrived", "cancel", "extend", "start"])
def test_an_answer_and_the_erasure_of_a_watcher_make_no_circle(client, what):
    """The erasure holds the watcher and wants the arrival; the answer holds the arrival and has a Notice for the watcher. Both end, nobody fails, the Notice comes."""
    import threading, time
    from app.db import SessionLocal as S
    people(S); arrival(S); raise_(S); keep = R.need, R.on; R.need, R.on = (lambda *a, **k: None), (lambda *a: 24); held, err = threading.Event(), []
    def erase():
        try:
            with S() as db: db.get(M.User, B, with_for_update=True); held.set(); blocked(b); assert SA.forget_first(db, B); db.commit()
        except Exception as e: err.append(repr(e)); held.set()
    def answer():
        try:
            with S() as db: R.safe_start(R.SafeIn(minutes=30, watchers=[X]), db.get(M.User, A), db) if what == "start" else R.safe_act("sa", R.SafeAct(action=what), db.get(M.User, A), db)
        except Exception as e: err.append(repr(e))
    try:
        with net(S): tell(S); a, b = threading.Thread(target=erase), threading.Thread(target=answer); a.start(); assert held.wait(10); b.start(); a.join(30); b.join(30)
    finally: R.need, R.on = keep
    for _ in range(60):
        if notices(S) == [B, X]: break
        time.sleep(0.1)
    assert err == [] and not a.is_alive() and not b.is_alive() and notices(S) == [B, X] and fetch(S, M.SafeArrival, "sa").watchers == [X]
def test_the_owners_alarm_waits_for_nobody(client):
    import time
    from app.db import SessionLocal as S
    people(S); arrival(S); raise_(S)
    with S() as db:
        db.get(M.User, A, with_for_update=True); t0 = time.monotonic()
        with net(S, **{B: "none", X: "none"}) as n: tell(S); assert time.monotonic() - t0 < 3 and n.who("owner") == [A] and notices(S) == [] and kv(S, "sa_raise")
        db.rollback()
    free(S)
    with net(S) as n: tell(S); assert n.out == [] and notices(S) == [A] and kv(S, "sa_raise") is None

@pytest.mark.parametrize("what", ["arrived", "start"])
def test_a_held_watcher_delays_nobodys_push(client, what):
    """B is held by a second connection (an erasure deleting files): the answer returns, X's and B's pushes are out, before B is let go."""
    import time
    from app.db import SessionLocal as S
    people(S); arrival(S); raise_(S); keep = R.need, R.on; R.need, R.on = (lambda *a, **k: None), (lambda *a: 24)
    try:
        with net(S) as n:
            tell(S); n.out.clear()
            with S() as hold:
                hold.get(M.User, B, with_for_update=True); t0 = time.monotonic()
                with S() as db: R.safe_start(R.SafeIn(minutes=30, watchers=[X]), db.get(M.User, A), db) if what == "start" else R.safe_act("sa", R.SafeAct(action=what), db.get(M.User, A), db)
                assert time.monotonic() - t0 < 3 and [u for u, _, f, r in n.out if r in ("answer", "replaced") and f] == [B, X] and notices(S) == [X]
                hold.rollback()
            for _ in range(60):
                if notices(S) == [B, X]: break
                time.sleep(0.1)
            assert notices(S) == [B, X]
    finally: R.need, R.on = keep

def test_a_push_worker_waits_for_no_row(client):
    """A phone's row and the limit's row are held by an erasure: the worker goes on."""
    import time
    from app.db import SessionLocal as S
    people(S); keep = push.SessionLocal; push.SessionLocal = S
    try:
        push._security_slot(B, "T")
        with S() as hold, S() as db:
            hold.scalars(select(M.PushToken).where(M.PushToken.user_id == B).with_for_update()).all(); hold.scalars(select(M.KV).where(M.KV.ns == "sec_push").with_for_update()).all()
            t0 = time.monotonic(); push._drop(db, "t_" + B); db.commit(); assert time.monotonic() - t0 < 1
            t0 = time.monotonic(); sent = []; real, push._send = push._send, lambda *a, **k: sent.append(a)
            try: push._security(B, "security", "T", "b", {})
            finally: push._send = real
            assert time.monotonic() - t0 < 4 and len(sent) == 1; hold.rollback()
        with S() as db: push._drop(db, "t_" + B); db.commit(); assert db.get(M.PushToken, "t_" + B) is None
    finally: push.SessionLocal = keep
