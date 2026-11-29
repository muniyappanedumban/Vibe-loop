"""Safe Arrival's clock: an alarm is never lost, never silently late because of somebody else, and never untrue when it goes out. Failures are planted at each step."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import main, models as M, push, routes_addons as R, safe_arrival as SA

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
        with S() as db:
            for m in (M.SafeArrival, M.KV, M.Friend, M.PushToken): [db.delete(x) for x in db.scalars(select(m)) if m is not M.KV or x.ns.startswith("sa_")]
            for i in (A, B, X, A2):
                if u := db.get(M.User, i): db.delete(u)
            db.commit()
        people(S); arrival(S)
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
        assert n.who() == [B] and kv(S, "sa_raise")["done"] == {B: "sent"}
    free(S); real = SA._mark
    def die_before(*a): raise Stop()
    with net(S) as n:      # after the send, before the commit
        SA._mark = die_before
        try:
            with pytest.raises(Stop): tell(S)
        finally: SA._mark = real
        assert n.who() == [X]
    free(S)
    with net(S) as n: tell(S); assert n.who() == [X] and kv(S, "sa_raise") is None and kv(S, "sa_told")["watchers"] == [B, X]      # told twice rather than never
def a_database_error_while_sending_keeps_the_note(S):
    people(S); arrival(S); raise_(S)
    with net(S, **{B: RuntimeError("db")}) as n: tell(S); assert n.out == [] and kv(S, "sa_raise")["done"] == {}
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
        if not S().get(M.User, A): people(S)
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
        second = kv(S, "sa_raise"); assert second and second["gen"] != first and second["done"] == {} and kv(S, "sa_told") == {"user": A, "gen": second["gen"], "watchers": [], "owner": False}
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
        if not S().get(M.User, A): people(S)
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
        db.add(M.KV(ns="sa_raise", key="s1", value={"user": A, "gen": "g", "lease": 5, "done": {}})); db.add(M.KV(ns="sa_raise", key="s2", value={"user": A2, "gen": "g", "lease": 0, "done": {}})); db.add(M.KV(ns="sa_told", key="s2", value={"gen": "g", "watchers": [], "owner": False})); db.commit()
        assert SA.claim(db)[0] == "s2" and SA.claim(db)[0] == "s1" and SA.claim(db) is None      # the longest waiting first
        SA._add_told(db, "s2", "old", B); db.commit(); SA._drop_note(db, "s2", "old")
    assert kv(S, "sa_told", "s2")["watchers"] == [] and kv(S, "sa_raise", "s2") is not None
    with S() as db: assert SA._mark(db, "s2", "old", B, "sent") is False and SA._mark(db, "gone", "g", B, "sent") is False
    assert kv(S, "sa_raise", "s2")["done"] == {} and kv(S, "sa_raise", "gone") is None
    with S() as db: assert not SA.still_true(db, B, SA.data_of("s2", "watcher", "old")) and SA.still_true(db, B, SA.data_of("s2", "watcher", "g"))
def the_owner_is_told_once_also_after_a_stop(S):
    people(S); arrival(S); raise_(S); real = SA._drop_note
    class Stop(BaseException): pass
    def die(*a): raise Stop()
    SA._drop_note = die
    try:
        with net(S, **{B: "none", X: "none"}) as n:
            with pytest.raises(Stop): tell(S)
            assert n.who("owner") == [A]
    finally: SA._drop_note = real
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
    gen = kv(S, "sa_told")["gen"]; ask = lambda: SA.still_true(S(), A, SA.data_of("sa", "owner", gen))
    assert ask()
    with S() as db: db.add(M.PushToken(token="new", user_id=B, platform="android", provider="expo")); db.commit()
    assert ask()      # a watcher has a phone now and still wasn't told
    change(S, status="arrived"); assert not ask()
def what_a_later_try_may_say(S):
    people(S); arrival(S, late=False); ask = lambda uid, role, gen=None, sid="sa": SA.still_true(S(), uid, SA.data_of(sid, role, gen))
    assert ask(B, "replaced") and ask(B, "answer") and ask(B, "correction") and not ask(B, "answer", sid="gone")
    with S() as db: db.add(M.Edge(user_id=B, kind="block", target=A)); db.commit()
    assert not ask(B, "replaced") and not ask(B, "answer") and not ask(B, "correction") and ask(X, "replaced")
    change(S, status="arrived"); assert not ask(X, "replaced") and ask(X, "answer")
def a_request_raises_nothing_and_says_whether_the_clock_runs(S):
    people(S); arrival(S); keep, R.need = R.need, lambda *a, **k: None
    get = lambda who=A: (lambda db: R.safe_get(db.get(M.User, who), db))(S())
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

CASES = [each_step_asks_for_itself, the_owner_is_told_once_also_after_a_stop, a_letter_came_through_before_the_owner_was_asked, what_is_lost_late_in_another_round_or_after_the_end, the_ordinary_way, nobody_can_be_reached, one_of_two_is_enough, a_row_that_raises_stops_nobody_else, a_bad_row_goes_to_the_back, the_process_ends_between_two_steps, a_database_error_while_sending_keeps_the_note, a_claim_is_taken_by_one,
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
