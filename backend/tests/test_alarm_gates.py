"""Two pushes nobody's settings may hold: "hasn't checked in" and "needs help". One case per gate between queue() and the phone, through the real _send, each with an ordinary push beside it
that the same gate does hold (else the case proves nothing)."""
import pytest
from app import models as M, push, safe_arrival as SA, notif_rules as NR, focus_modes as FM, realtime
from app.addons import routes_addons_b17 as b17

U, A = "ag_watcher", "ag_person"
ALARMS = {"late": ("X hasn't checked in", SA.ALARM_WORDS, SA.data_of("sa", "watcher", "g")), "nobody": ("Nobody will be alerted", SA.LATE, SA.data_of("sa", "owner", "g")),
          "help": ("X needs help", "They asked for help in Silent Check.", {"route": "SilentCheck", "params": {"help": "c1"}})}
ORDINARY = ("Started", "b", {"route": "SafeArrival", "params": {}})
def world(S, **settings):
    with S() as db:
        for i in (U, A):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"))
        db.flush()
        if not db.get(M.PushToken, "ag_t"): db.add(M.PushToken(token="ag_t", user_id=U, platform="android", provider="expo"))
        u = db.get(M.User, U); u.settings, u.suspended = settings, False; u.profile = {}
        for k in (("b", U, "block", A), ("b", A, "block", U)):
            if e := db.get(M.Edge, k[1:]): db.delete(e)
        db.commit()
class net:
    """The push service, and what it was given."""
    def __init__(self, S): self.S, self.got = S, []
    def __enter__(self):
        self.keep = (push.SessionLocal, push.httpx.post, push._submit, realtime.feature); push.SessionLocal = self.S; push._submit = lambda fn, *a: fn(*a)
        class R: status_code = 200; json = staticmethod(lambda: {"data": [{"status": "ok"}]})
        push.httpx.post = lambda url, **k: (self.got.extend(k["json"]), R)[1]; realtime.feature = lambda db, u, f: True; return self
    def __exit__(self, *a): push.SessionLocal, push.httpx.post, push._submit, realtime.feature = self.keep
def through(S, closed=True):
    for name, (t, b, d) in ALARMS.items():
        with net(S) as n: push.queue(U, "addon", t, b, dict(d), force=True); assert [(m["title"], m["body"], m["priority"], m["channelId"]) for m in n.got] == [(t, b, "high", "account")], name
    with net(S) as n: push.queue(U, "addon", *ORDINARY); assert bool(n.got) is not closed, "the gate isn't closed"

def nothing_is_set(S): world(S); through(S, closed=False)
def quiet_hours(S): world(S, quietHours={"on": True, "from": 0, "to": 24, "tzOffsetMin": 0}); hours(S)
def hours(S):
    real = push.in_quiet_hours; push.in_quiet_hours = lambda *a: True
    try: through(S)
    finally: push.in_quiet_hours = real
def focus(S):
    world(S); real = FM.gate; FM.gate = lambda *a: False
    try: through(S)
    finally: FM.gate = real
def the_category(S): world(S, push={"account": False}); through(S)
def the_rules(S):
    world(S); real = NR.allow; NR.allow = lambda *a: False
    try: through(S)
    finally: NR.allow = real
def the_digest(S):
    world(S); real = NR.hold_for_digest; NR.hold_for_digest = lambda *a: True
    try: through(S)
    finally: NR.hold_for_digest = real
def the_hush_switches(S):
    world(S); real = push.hush_gate; push.hush_gate = lambda *a: False
    try: through(S)
    finally: push.hush_gate = real
def hidden_previews(S):
    """Their words stay; an ordinary one loses them."""
    world(S); real = push.hush_gate; push.hush_gate = lambda *a: "nopreview"
    try:
        for t, b, d in ALARMS.values():
            with net(S) as n: push.queue(U, "addon", t, b, dict(d), force=True); assert (n.got[0]["title"], n.got[0]["body"]) == (t, b)
        with net(S) as n: push.queue(U, "addon", *ORDINARY); assert n.got[0]["title"] == "LoopVib"
    finally: push.hush_gate = real
def the_switch_for_pushes(S):
    world(S)
    for (t, b, d) in ALARMS.values():
        with net(S) as n: realtime.feature = lambda db, u, f: f != "push"; push.queue(U, "addon", t, b, dict(d), force=True); assert len(n.got) == 1
    with net(S) as n: realtime.feature = lambda db, u, f: f != "push"; push.queue(U, "addon", *ORDINARY); assert n.got == []
def a_chosen_sound_of_none(S):
    world(S); real = NR.style; NR.style = lambda *a: ("none", "off")
    try:
        for t, b, d in ALARMS.values():
            with net(S) as n: push.queue(U, "addon", t, b, dict(d), force=True); assert n.got[0]["sound"] == "default"
        with net(S) as n: push.queue(U, "addon", *ORDINARY); assert n.got[0]["sound"] is None
    finally: NR.style = real
def a_later_try(S):
    """The letter of an alarm goes out past the same gates."""
    world(S, push={"account": False})
    for t, b, d in ALARMS.values():
        with net(S) as n: assert push.send_now(U, "addon", t, b, dict(d), force=True) is True and n.got[0]["priority"] == "high"
def only_these_two(S):
    assert all(push.is_alarm(SA.data_of("sa", r), True) for r in ("watcher", "owner", "answer", "correction"))
    for role in ("started", "replaced", None): assert not push.is_alarm(SA.data_of("sa", role), True), role
    assert not push.is_alarm(ALARMS["late"][2], False) and not push.is_alarm({"route": "SilentCheck", "params": {}}, True) and not push.is_alarm({"route": "Notices", "params": {"as": "watcher", "help": "x"}}, True) and not push.is_alarm(None, True)
def who_is_suspended_gets_nothing(S):
    world(S)
    with S() as db: db.get(M.User, U).suspended = True; db.commit()
    for t, b, d in ALARMS.values():
        with net(S) as n: push.queue(U, "addon", t, b, dict(d), force=True); assert n.got == []

B, G = "ag_blocked", "ag_gone"      # helpers: U is one · B is blocked · G is no friend any more. ASK asks.
ASK = "ag_asker"
def check(S, answer=None, alerted=(), cid="ag_c", helpers=(U, B, G), at=None):
    from app.deadletter import DeadLetter
    with S() as db:
        for i in (B, G, ASK):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"))
        db.flush()
        if not db.get(M.PushToken, "ag_ask"): db.add(M.PushToken(token="ag_ask", user_id=ASK, platform="android", provider="expo"))
        for i in (B, G):
            if not db.get(M.PushToken, i): db.add(M.PushToken(token=i, user_id=i, platform="android", provider="expo"))
        for d in db.query(DeadLetter).filter(DeadLetter.ref.like("help:%")): db.delete(d)
        for n in db.query(M.Notice).filter(M.Notice.route == "SilentCheck"): db.delete(n)
        for x in db.query(b17.B17SilentCheck).filter(b17.B17SilentCheck.target_id == A): db.delete(x)
        for x in db.query(b17.B17HelpContacts).filter(b17.B17HelpContacts.user_id == A): db.delete(x)
        db.flush(); db.add(b17.B17SilentCheck(id=cid, asker_id=ASK, target_id=A, alerted=list(alerted), answer=answer, answered_at=at or (M.now_ms() if answer else None))); db.add(b17.B17HelpContacts(user_id=A, contacts=list(helpers)))
        for i in (U, B, ASK):
            for a, b in ((i, A), (A, i)):
                if not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
        if not db.get(M.Edge, (B, "block", A)): db.add(M.Edge(user_id=B, kind="block", target=A))
        db.commit()
class doors:
    def __enter__(self):
        self.keep = b17.need, b17.later_aside; b17.need, b17.later_aside = (lambda *a, **k: None), (lambda *a: None)
    def __exit__(self, *a): b17.need, b17.later_aside = self.keep
def reply(S, answer, note="Stuck at the station", cid="ag_c", had=None):
    with doors(), S() as db:
        u = db.get(M.User, A)
        if had is not None: had.append(db.get(b17.B17SilentCheck, cid))      # what the request has read before, and keeps
        from app.v2common import VIEWER
        t = VIEWER.set({"id": A, "shares": True})      # as a request of theirs
        try: return b17.silent_reply(cid, b17.ReplyIn(answer=answer, note=note), u, db)
        finally: VIEWER.reset(t)
def letters(S):
    from app.deadletter import DeadLetter
    with S() as db: return {d.payload["uid"]: (d.status, d.payload["force"], d.payload["title"]) for d in db.query(DeadLetter).filter(DeadLetter.ref.like("help:%"))}
def told_in_app(S):
    with S() as db: return sorted(n.user_id for n in db.query(M.Notice).filter(M.Notice.route == "SilentCheck", M.Notice.kind == "safety"))
class workers:
    """deadletter's and push's sessions come from the case."""
    def __init__(self, S): self.S = S
    def __enter__(self):
        from app import db as DB
        self.keep = DB.SessionLocal; DB.SessionLocal = self.S
    def __exit__(self, *a):
        from app import db as DB
        DB.SessionLocal = self.keep
def to(n): return sorted(m["to"] for m in n.got)
def asking_for_help(S):
    from fastapi import HTTPException
    world(S, push={"account": False}); check(S)
    with net(S) as n, workers(S):
        r = reply(S, "need_help"); assert r["alerted"] == 2 and to(n) == ["ag_ask", "ag_t"] and "station" not in str(n.got) and all(m["priority"] == "high" and m["title"] == f"{A} needs help" for m in n.got)
        assert told_in_app(S) == sorted([ASK, U]) and {u: x[0] for u, x in letters(S).items()} == {U: "done", ASK: "done"}
        with pytest.raises(HTTPException): reply(S, "need_help")      # once for each check
        assert len(n.got) == 2
    with S() as db: assert b17.sent(db, db.get(b17.B17SilentCheck, "ag_c")) == 2
def the_process_ends_after_the_commit(S):
    """Nothing is sent from memory alone: the pool dies, the loop does it, once."""
    from app import deadletter as D
    world(S); check(S)
    with net(S) as n, workers(S):
        push._submit = lambda *a: None; assert (lambda x: x["sent"] == 0 and x["reached"] == 0)(reply(S, "need_help")) and n.got == [] and told_in_app(S) == sorted([ASK, U])
        with S() as db: D.run_once(db)
        assert to(n) == ["ag_ask", "ag_t"]
        with S() as db: D.run_once(db)
        assert len(n.got) == 2
        with S() as db: assert b17.sent(db, db.get(b17.B17SilentCheck, "ag_c")) == 2
def only_what_was_taken_counts(S):
    world(S); check(S)
    with net(S) as n, workers(S):
        def down(url, **k): raise push.httpx.ConnectError("x")
        push.httpx.post = down; assert (lambda x: x["sent"] == 0 and x["reached"] == 0)(reply(S, "need_help")) and {x[0] for x in letters(S).values()} == {"open"}
def a_later_try_that_has_nothing_to_say_is_no_success(S):
    from app import deadletter as D
    world(S); check(S)
    with net(S) as n, workers(S):
        push._submit = lambda *a: None; reply(S, "need_help")
        with S() as db: db.add(M.Edge(user_id=U, kind="block", target=A)); db.commit()
        with S() as db: D.run_once(db)
        assert to(n) == ["ag_ask"] and letters(S)[U][0] == "dropped"
def the_sixth_in_an_hour_is_ordinary_and_not_dropped(S):
    world(S, push={"account": False}); check(S)
    with S() as db:
        for i in range(5): db.add(b17.B17SilentCheck(id=f"ag_{i}", asker_id=ASK, target_id=A, alerted=[U], answer="need_help", answered_at=M.now_ms()))
        db.commit()
    with net(S) as n, workers(S):
        push._submit = lambda *a: None; reply(S, "need_help"); l = letters(S); assert l[U][1] is False and l[ASK][1] is True and told_in_app(S) == sorted([ASK, U])
    with S() as db: db.get(b17.B17SilentCheck, "ag_0").answered_at = M.now_ms() - 3_700_000; db.add(b17.B17SilentCheck(id="ag_n", asker_id=ASK, target_id=A, alerted=[])); db.commit()
    with S() as db: db.get(b17.B17SilentCheck, "ag_c").alerted = []; db.commit()
    with net(S) as n, workers(S):      # four within the hour now: the fifth is loud
        push._submit = lambda *a: None; check_letters(S); reply(S, "need_help", cid="ag_n"); assert letters(S)[U][1] is True
def check_letters(S):
    from app.deadletter import DeadLetter
    with S() as db: db.query(DeadLetter).filter(DeadLetter.ref.like("help:%")).delete(synchronize_session=False); db.commit()
def an_ordinary_answer_asks_the_switches(S):
    for a in ("ok", "not_now"):
        world(S); check(S)
        with S() as db: db.get(M.User, ASK).settings = {"push": {"account": False}}; db.commit()
        with net(S) as n: reply(S, a); assert n.got == [], a
        check(S)
        with S() as db: db.get(M.User, ASK).settings = {}; db.commit()
        with net(S) as n: reply(S, a); assert len(n.got) == 1 and n.got[0]["priority"] == "default", a
        with net(S) as n: reply(S, "ok" if a == "not_now" else "not_now"); assert n.got == []      # changed at once: no second push
def it_goes_out_after_the_commit(S):
    """Whoever opens it finds it: at the moment of the sending another session reads the answer."""
    for a in ("need_help", "ok"):
        world(S); check(S); seen = []
        with net(S), workers(S):
            push._submit = lambda *x: seen.append(fetch(S, "ag_c").answer); reply(S, a)
        assert seen == [a]
def fetch(S, i):
    with S() as db: return db.get(b17.B17SilentCheck, i)
def what_was_read_before_decides_nothing(S):
    """The request has the check in its session from before; somebody else's answer is committed; then it goes on."""
    from fastapi import HTTPException
    for act, want in (("reply", 409), ("cancel", 409)):
        world(S); check(S)
        with doors(), S() as db:
            u = db.get(M.User, A if act == "reply" else ASK); had = db.get(b17.B17SilentCheck, "ag_c"); assert had.answer is None; db.commit()
            with S() as o: x = o.get(b17.B17SilentCheck, "ag_c"); x.answer, x.answered_at = "need_help", M.now_ms(); o.commit()
            with pytest.raises(HTTPException) as e: (b17.silent_reply("ag_c", b17.ReplyIn(answer="need_help"), u, db) if act == "reply" else b17.silent_cancel("ag_c", u, db))
            assert e.value.status_code == want, act; db.rollback()
        assert fetch(S, "ag_c").answer == "need_help", act
def a_long_name_keeps_the_words(S):
    world(S); check(S)
    with S() as db: db.get(M.User, A).name = "N" * 118; db.commit()
    try:
        with net(S) as n, workers(S): reply(S, "need_help"); assert n.got and all(m["title"].endswith(" needs help") for m in n.got)
    finally:
        with S() as db: db.get(M.User, A).name = A; db.commit()
def a_block_stays_a_block(S):
    for a, b in ((U, A), (A, U)):
        world(S); check(S)
        with S() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
        with net(S) as n, workers(S): reply(S, "need_help"); assert to(n) == ["ag_ask"] and told_in_app(S) == [ASK]
        with S() as db: assert SA.still_true(db, U, {"route": "SilentCheck", "params": {"help": "ag_c"}}) is False
    world(S); d = lambda i: {"route": "SilentCheck", "params": {"help": i}}
    for at, want in ((M.now_ms(), True), (M.now_ms() - 3_700_000, False)):      # an hour late it isn't said as if it were now
        check(S, "need_help", [U], at=at)
        with S() as db: assert SA.still_true(db, U, d("ag_c")) is want and SA.still_true(db, U, d("gone")) is False and SA.still_true(db, "other", d("ag_c")) is False
def a_letter(S, uid, i, source="push", route="SilentCheck", by=A, status="open", at=0):
    from app.deadletter import DeadLetter
    with S() as db: db.add(DeadLetter(source=source, ref=f"help:{i}:{uid}", status=status, next_at=at, payload={"uid": uid, "by": by, "kind": "addon", "title": f"{by} needs help", "body": "b", "data": {"route": route, "params": {}}, "module": None, "force": True})); db.commit()
def every(S):
    from app.deadletter import DeadLetter
    with S() as db: return db.query(DeadLetter).filter(DeadLetter.ref.like("help:%")).order_by(DeadLetter.id).all()
def who_is_erased_is_named_nowhere(S):
    from app import erase_extra as E
    world(S); check(S); a_letter(S, U, "x", status="done"); a_letter(S, U, "y"); a_letter(S, U, "z", by=ASK)
    with net(S), workers(S): push._submit = lambda *a: None; reply(S, "need_help")
    with S() as db: db.add(SA.notice(U, f"{ASK} needs help", "b", "SilentCheck", ASK)); db.commit()
    with S() as db: E._dead_letters(db, A); E._safety_notices(db, A); db.commit()
    assert [(d.payload["uid"], d.payload["by"]) for d in every(S)] == [(U, ASK)]
    with S() as db: assert [(n.user_id, n.title) for n in db.query(M.Notice).filter(M.Notice.route == "SilentCheck")] == [(U, f"{ASK} needs help")]
def down(url, **k): raise push.httpx.ConnectError("x")
def after_the_first_try_the_next_is_soon(S):
    from app import deadletter as D
    world(S); check(S); waits = []
    with net(S) as n, workers(S):
        push.httpx.post = down; reply(S, "need_help"); assert all(d.attempts == 1 and 0 < d.next_at - M.now_ms() <= 60_000 for d in every(S))
        for _ in range(6):
            with S() as db:
                for d in db.query(D.DeadLetter).filter(D.DeadLetter.ref.like("help:%")): d.next_at = 0
                db.commit()
            with S() as db: D.run_once(db)
            waits.append(round((every(S)[0].next_at - M.now_ms()) / 60_000))
        assert waits == [1, 2, 5, 10, 15, 20] and {d.status for d in every(S)} == {"open"}
        with S() as db:
            for d in db.query(D.DeadLetter).filter(D.DeadLetter.ref.like("help:%")): d.next_at = 0
            db.commit()
        class R: status_code = 200; json = staticmethod(lambda: {"data": [{"status": "ok"}]})
        push.httpx.post = lambda url, **k: R
        with S() as db: D.run_once(db)
    assert {d.status for d in every(S)} == {"done"}
def who_is_killed_at_the_second_has_finished_the_first(S):
    from app import deadletter as D
    world(S); check(S); a_letter(S, U, "a", source="ag"); a_letter(S, U, "b", source="ag"); seen = []
    def h(p):
        seen.append(1)
        if len(seen) == 2: raise SystemExit()
        return True
    D.HANDLERS["ag"] = h
    try:
        with S() as db:
            with pytest.raises(SystemExit): D.run_once(db)
            db.rollback()
        assert [d.status for d in every(S)] == ["done", "open"]
    finally: del D.HANDLERS["ag"]
def alarms_go_first(S):
    from app import deadletter as D
    world(S); check(S); got = []
    for i, r in (("a", "Notices"), ("b", "SafeArrival"), ("c", "SilentCheck"), ("d", None)): a_letter(S, U, i, source="ag", route=r, at=1)
    D.HANDLERS["ag"] = lambda p: (got.append(p["data"]["route"]), True)[1]
    try:
        with S() as db: D.run_once(db, limit=3)
    finally: del D.HANDLERS["ag"]
    assert got == ["SafeArrival", "SilentCheck", "Notices"]
def a_safe_arrivals_own_letter_names_whose_it_is(S):
    from app import deadletter as D, erase_extra as E
    world(S); check(S)
    with S() as db: db.merge(M.SafeArrival(id="ag_l", user_id=A, note="n", watchers=[U], due_at=1, status="alerted")); db.commit()
    with net(S), workers(S): push.httpx.post = down; push._send(U, "addon", f"{A} hasn't checked in", SA.ALARM_WORDS, SA.data_of("ag_l", "watcher", "g"), True)
    mine = lambda: ask_db(S, lambda db: [d.payload.get("by") for d in db.query(D.DeadLetter) if "hasn't checked in" in d.payload["title"]])
    assert mine() and set(mine()) == {A}
    with S() as db: E._dead_letters(db, A); db.commit()
    assert mine() == []
def a_long_round_ends_for_the_alarms(S):
    from app import deadletter as D
    world(S); check(S); a_letter(S, U, "a", source="ag"); a_letter(S, U, "b", source="ag"); keep, D.ROUND_SEC = D.ROUND_SEC, 0.05; D.HANDLERS["ag"] = lambda p: (__import__("time").sleep(0.1), True)[1]
    try:
        for want in (["done", "open"], ["done", "done"]):
            with S() as db: D.run_once(db)
            assert [d.status for d in every(S)] == want
    finally: D.ROUND_SEC = keep; del D.HANDLERS["ag"]
def a_phone_that_registers_meanwhile_keeps_its_channel(S):
    """sweep_caps lists the channel rows with no phone, commits, then deletes them, asking again in the delete. A phone that registers in
    between (here: at that first commit) keeps its channel; the row of a phone that is really gone still goes."""
    world(S); tok = "ExponentPushToken[late]"; keep = push._cap; done = []
    with S() as db:
        db.add(M.KV(ns=push.CAPS, key="old", value={"channels": ["x"]}))
        db.add(M.KV(ns=push.CAPS, key=keep(tok), value={"channels": [push.SAFETY_CHANNEL]})); db.commit()      # listed as "no phone" at first
    with S() as db:
        first = db.commit
        def commit():
            first()
            if not done:      # between the two looks a phone registers
                done.append(1)
                with S() as o: o.add(M.PushToken(token=tok, user_id=U, platform="android", provider="expo")); o.commit()
        db.commit = commit
        push.sweep_caps(db)
    assert done and ask_db(S, lambda db: [k.key for k in db.query(M.KV).filter(M.KV.ns == push.CAPS)]) == [keep(tok)]
    with S() as db: push._drop(db, tok); db.commit()
def a_held_notice_is_not_written_after_the_erasure(S):
    """later() comes up to two minutes after the commit: the one who is named is asked as well as the one who gets it."""
    for by, gets, want in ((None, None, 1), ("deleted", None, 0), (None, "deleted", 0)):
        world(S); check(S)
        with S() as db:
            for w, gone in ((A, by), (U, gets)): db.get(M.User, w).settings = {"deletedAt": 1} if gone else {}
            db.commit()
        with S() as db: SA.later(db, [(U, f"{A} needs help", "b", "SilentCheck", A)], tries=1, pause=0)
        assert len(told_in_app(S)) == want, (by, gets)
    world(S); check(S); keep = SA._free; asked = []
    SA._free = lambda db, w: (asked.append(w), w != A)[1]      # the one who is named is held: an erasure is running
    try:
        with S() as db: SA.later(db, [(U, "t", "b", "SilentCheck", A)], tries=1, pause=0)
    finally: SA._free = keep
    assert told_in_app(S) == [] and A in asked
    with S() as db: SA.later(db, [(U, "t", "b")], tries=1, pause=0)      # without a name
    with S() as db: assert db.query(M.Notice).filter(M.Notice.user_id == U, M.Notice.title == "t").count() == 1; db.query(M.Notice).filter(M.Notice.title == "t").delete(); db.commit()
def the_sweep_may_delete_under_a_registration(S):
    """The row was read by this session, the sweep deletes it, the registration writes."""
    world(S); tok = "ExponentPushToken[row]"
    with S() as db: push._keep_caps(db, tok, ["messages"]); db.commit()
    with S() as db:
        had = db.get(M.KV, (push.CAPS, push._cap(tok))); assert had; db.commit()
        with S() as o: push._drop_caps(o, [tok]); o.commit()
        push._keep_caps(db, tok, [push.SAFETY_CHANNEL]); db.commit()
    assert ask_db(S, lambda db: push.with_safety(db, [tok])) == {tok}
    with S() as db: push._drop_caps(db, [tok]); db.commit()
def a_receipt_that_failed_takes_it_back(S):
    world(S); check(S)
    with net(S) as n, workers(S):
        reply(S, "need_help"); count = lambda: ask_db(S, lambda db: b17.sent(db, db.get(b17.B17SilentCheck, "ag_c"))); assert count() == 2
        with S() as db: SA.not_delivered(db, U, {"route": "SilentCheck", "params": {"help": "ag_c"}})
        assert count() == 1 and letters(S)[U][0] == "open" and 0 < [d for d in every(S) if d.payload["uid"] == U][0].next_at - M.now_ms() <= 60_000
        with S() as db: SA.not_delivered(db, "other", {"route": "SilentCheck", "params": {"help": "ag_c"}}); SA.not_delivered(db, ASK, {"route": "SilentCheck", "params": {"help": "nope"}})
        assert count() == 1
def ones_own_call_for_help_stays_after_a_block(S):
    world(S); keep, b17.on = b17.on, lambda *a: 5
    try:
        for ans, at, want in (("need_help", M.now_ms(), 1), ("need_help", M.now_ms() - 2 * 86_400_000, 0), ("ok", M.now_ms(), 0)):
            check(S, ans, [U], at=at)
            with S() as db: db.merge(M.Edge(user_id=A, kind="block", target=ASK)); db.commit()
            with doors(), S() as db: got = b17.silent_home(db.get(M.User, A), db)["incoming"]
            assert len(got) == want and all(x["asker"]["id"] == "" and ASK not in str(x) for x in got), (ans, want)
            with doors(), S() as db: assert b17.silent_home(db.get(M.User, ASK), db)["sent"] == []
            with S() as db: db.delete(db.get(M.Edge, (A, "block", ASK))); db.commit()
    finally: b17.on = keep
def stored(S, **kw):
    """A push that Expo didn't take: what is kept of it."""
    from app import deadletter as D
    with S() as db: db.query(D.DeadLetter).delete(synchronize_session=False); db.commit()
    with net(S), workers(S): push.httpx.post = down; push._send(U, kw.get("kind", "reminder"), kw.get("title", f"{A} liked it"), "b", kw.get("data", {}), kw.get("force", False), by=kw.get("by", A))
    with S() as db: return [(d.payload["title"], d.payload.get("by")) for d in db.query(D.DeadLetter)]
def every_kind_of_letter_names_whose_words_they_are(S):
    from app import erase_extra as E
    world(S); check(S); assert stored(S) == [(f"{A} liked it", A)] and stored(S, by=None) == [(f"{A} liked it", None)] and stored(S, by=U)[0][1] == U
    stored(S)
    with S() as db: E._dead_letters(db, "someone_else"); db.commit()
    from app import deadletter as D
    n = lambda: ask_db(S, lambda db: db.query(D.DeadLetter).count())
    assert n() == 1
    with S() as db: E._dead_letters(db, A); db.commit()
    assert n() == 0
def of_the_erased_nothing_is_kept(S):
    world(S); check(S)
    with S() as db: db.get(M.User, A).settings = {"deletedAt": 1}; db.commit()
    assert stored(S) == [] and stored(S, kind="addon", data=SA.data_of("no_such", "watcher", "g"), force=True) == []
    with S() as db: db.merge(M.SafeArrival(id="ag_e", user_id=A, note="n", watchers=[U], due_at=1, status="alerted")); db.commit()
    assert stored(S, kind="addon", data=SA.data_of("ag_e", "watcher", "g"), force=True) == []
    with S() as db: db.get(M.User, A).settings = {}; db.commit()
    assert stored(S, kind="addon", data=SA.data_of("ag_e", "watcher", "g"), force=True)[0][1] == A
def whose_request_it_is_goes_with_the_push(S):
    """Notices, add-ons and the rest: from a request the one who acts; by the clock, or to oneself, nobody."""
    from app.v2common import VIEWER, by_itself
    world(S); check(S); got = []; keep = push._send; push._send = lambda uid, *a, **k: got.append((uid, k.get("by")))
    try:
        with net(S):
            for me, want in ((A, A), (None, None), (U, None)):
                t = VIEWER.set({"id": me} if me else None)
                try:
                    got.clear(); push.queue(U, "addon", "t", "b", {}); push.queue(U, "reminder", "t", "b", {}); push.queue_notice(U, {"kind": "comment", "title": "t"}); assert got == [(U, want)] * 3, me
                    got.clear(); by_itself(lambda: push.queue(U, "addon", "t", "b", {}))(); assert got == [(U, None)]
                finally: VIEWER.reset(t)
    finally: push._send = keep
def whose_name_it_is_does_not_go_out(S):
    from app import routes_social2, v2common
    n = SA.notice(U, "t", "b", "SilentCheck", A); n.params["x"] = 1; assert v2common.shown_params(n) == {"x": 1} and n.params["by"] == A and "by" not in routes_social2._notice_json(n)["params"]
    assert v2common.shown_params(M.Notice(kind="like", params={"by": "x"})) == {"by": "x"} and v2common.shown_params(M.Notice(kind="safety", params=None)) is None
    import pathlib, re
    root = pathlib.Path(push.__file__).parent; assert not [p.name for p in root.rglob("*.py") if re.search(r'"params": (n|obj)\.params', p.read_text())]
def a_receipt_while_the_letter_is_held_is_tried_again(S):
    from app import deadletter as D
    world(S); check(S); a_letter(S, U, "ag_c", status="done"); keep, D.HELD_PAUSE_SEC = D.HELD_PAUSE_SEC, 0; n = []
    class Busy:
        """The first look finds the row held by somebody."""
        def __init__(self, db): self.db = db
        def __getattr__(self, x): return getattr(self.db, x)
        def scalar(self, q, *a, **k):
            if q._for_update_arg is not None and not n: n.append(1); return None
            return self.db.scalar(q, *a, **k)
    try:
        with S() as db: D.help_not_delivered(Busy(db), U, "ag_c")
    finally: D.HELD_PAUSE_SEC = keep
    assert n == [1] and [d.status for d in every(S)] == ["open"]
def data_that_cannot_be_read_stops_nothing(S):
    world(S)
    for d in (None, {}, "x", [], {"params": "x"}, {"route": "SafeArrival", "params": "x"}, {"route": "SilentCheck", "params": ["x"]}, {"route": "SilentCheck", "params": None}):
        assert push.is_alarm(d, True) is False and SA._help(d) is None
        with S() as db: assert push._about(db, d) is None and SA.still_true(db, U, d) is True; SA.not_delivered(db, U, d)
        from app import deadletter as D      # its own line, with the same data in a letter
        with net(S) as n: assert D._retry_push({"uid": U, "kind": "reminder", "title": "t", "body": "b", "data": d, "module": None, "force": True}) is (d != "x") and len(n.got) == (0 if d == "x" else 1), d      # "x" can't be sent: no success, no exception
def only_named_places_force(S):
    """force=True is for the few that see to blocks and to how often."""
    import pathlib, re
    root = pathlib.Path(push.__file__).parent; got = {}
    for p in sorted(root.rglob("*.py")):
        if k := len(re.findall(r"(?<!def )\bforce=True", p.read_text())): got[p.name] = k
    assert got == FORCED, got
def a_locked_screen_names_no_place(S):
    import inspect
    assert "note" not in inspect.getsource(SA.tell_one).replace("notes", "") and "c.note" not in inspect.getsource(b17.call_for_help)
    with S() as db:
        for i in (U, A):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"))
        db.flush(); db.merge(M.SafeArrival(id="ag_sa", user_id=A, note="to 14 Lake Road", watchers=[U], due_at=1, status="alerted")); db.merge(M.KV(ns="sa_raise", key="ag_sa", value={"user": A, "gen": "g", "at": 1, "lease": 0, "done": {}})); db.commit()
    world(S, push={"account": False})
    with net(S) as n:
        with S() as db: SA.tell_one(db, "ag_sa", {"user": A, "gen": "g"})
        mine = [m for m in n.got if m["title"] == f"{A} hasn't checked in"]; assert len(mine) == 1 and mine[0]["body"] == SA.ALARM_WORDS and mine[0]["priority"] == "high" and "Lake" not in str(n.got)

def taking_it_back_names_no_place(S):
    """Arrived after the alarm: loud, and without the note."""
    from app import routes_addons as R
    world(S, push={"account": False}); keep = R.need, R.later_aside; R.need, R.later_aside = (lambda *a, **k: None), (lambda *a: None)
    with S() as db:
        db.merge(M.SafeArrival(id="ag_back", user_id=A, note="to 14 Lake Road", watchers=[U], due_at=1, status="alerted")); v = {"user": A, "gen": "g", "watchers": [U], "owner": False}
        db.merge(M.KV(ns="sa_told", key="ag_back", value=v)); db.commit()
    try:
        with net(S) as n:
            with S() as db: R.safe_act("ag_back", R.SafeAct(action="arrived"), db.get(M.User, A), db)
            mine = [m for m in n.got if "arrived" in m["title"]]; assert len(mine) == 1 and mine[0]["priority"] == "high" and "Lake" not in str(n.got)
    finally: R.need, R.later_aside = keep

def a_phone_gets_the_safety_channel_only_if_it_made_it(S):
    world(S); t, b, d = ALARMS["late"]; tok = "ExponentPushToken[ag]"
    def register(ch):
        with S() as db: push.add_token(push.TokenIn(token=tok, platform="android", channels=ch), db.get(M.User, U), None, db)
    def channels(force=True, data=d):
        with net(S) as n: push.queue(U, "addon", t, b, dict(data), force=force); return {m["to"]: m["channelId"] for m in n.got}
    keep, realtime.feature = realtime.feature, lambda db, u, f: True
    try:
        register([push.SAFETY_CHANNEL, "messages"]); assert channels() == {tok: "safety_alarms", "ag_t": "account"}      # each phone for itself
        assert channels(False, ORDINARY[2]) == {tok: "account", "ag_t": "account"}      # an ordinary push never
        for ch in (["messages"], None, []): register([push.SAFETY_CHANNEL]); register(ch); assert channels()[tok] == "account", ch
        for bad in (["safety_alarms"], {"channels": "safety_alarms"}, {"channels": None}):
            with S() as db: db.merge(M.KV(ns=push.CAPS, key=push._cap(tok), value=bad)); db.commit()
            assert channels()[tok] == "account", bad
        caps = lambda: ask_db(S, lambda db: [k.key for k in db.query(M.KV).filter(M.KV.ns == push.CAPS)])
        register([push.SAFETY_CHANNEL]); assert caps() == [push._cap(tok)] and tok not in str(caps())
        with S() as db: push.del_token(push.TokenDel(token=tok), db.get(M.User, A), db)
        assert caps() == [push._cap(tok)]      # somebody else's phone stays
        with S() as db: push.del_token(push.TokenDel(token=tok), db.get(M.User, U), db)
        assert caps() == []
        register([push.SAFETY_CHANNEL])
        with S() as db: push._drop(db, tok); db.commit()
        assert caps() == []
        register([push.SAFETY_CHANNEL])
        with S() as db: db.query(M.PushToken).filter(M.PushToken.token == tok).delete(); db.commit()      # any other way
        with S() as db: assert push.sweep_caps(db) == 1
        assert caps() == []
        for bad in (["x" * 31], ["A"], ["a"] * 17):
            with pytest.raises(ValueError): push.TokenIn(token=tok, platform="android", channels=bad)
    finally: realtime.feature = keep
def ask_db(S, f):
    with S() as db: return f(db)

FORCED = {'ato.py': 1, 'enterprise_budgets.py': 1, 'enterprise_money.py': 1, 'family_shield.py': 1, 'google_signin.py': 1, 'notif_rules.py': 1, 'push.py': 1, 'routes_device_login.py': 1, 'routes_hush_settings.py': 1, 'routes_recon.py': 1, 'routes_risk.py': 1, 'routes_security.py': 2, 'routes_trust.py': 1, 'safe_arrival.py': 1, 'security_push.py': 1, 'shop_drivers.py': 1, 'staff_security.py': 1}      # a new one is looked at by a reader before it is counted here. enterprise_*: "always ask a second person" (enterprise.ask), no push. family_shield: the one who said yes, a few times a day (TELLS_A_DAY); shop_drivers: staff only, one open call for each driver

CASES = [data_that_cannot_be_read_stops_nothing, a_phone_gets_the_safety_channel_only_if_it_made_it, taking_it_back_names_no_place, nothing_is_set, quiet_hours, focus, the_category, the_rules, the_digest, the_hush_switches, hidden_previews, the_switch_for_pushes, a_chosen_sound_of_none, a_later_try, only_these_two,
         who_is_suspended_gets_nothing, asking_for_help, the_process_ends_after_the_commit, only_what_was_taken_counts, a_later_try_that_has_nothing_to_say_is_no_success,
         the_sixth_in_an_hour_is_ordinary_and_not_dropped, an_ordinary_answer_asks_the_switches, it_goes_out_after_the_commit, what_was_read_before_decides_nothing, a_long_name_keeps_the_words, only_named_places_force,
         who_is_erased_is_named_nowhere, after_the_first_try_the_next_is_soon, who_is_killed_at_the_second_has_finished_the_first, alarms_go_first,
         a_safe_arrivals_own_letter_names_whose_it_is, every_kind_of_letter_names_whose_words_they_are, of_the_erased_nothing_is_kept, whose_request_it_is_goes_with_the_push, whose_name_it_is_does_not_go_out,
         a_receipt_while_the_letter_is_held_is_tried_again, a_receipt_that_failed_takes_it_back, ones_own_call_for_help_stays_after_a_block,
         a_held_notice_is_not_written_after_the_erasure, the_sweep_may_delete_under_a_registration, a_long_round_ends_for_the_alarms, a_phone_that_registers_meanwhile_keeps_its_channel, a_block_stays_a_block, a_locked_screen_names_no_place]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

@pytest.mark.parametrize("act", ["reply", "cancel"])
def test_it_waits_for_the_one_who_holds_the_row(client, act):
    """Two connections: an answer is in the middle of its transaction; the second tap and the withdrawal wait for it, and then refuse."""
    import threading
    from fastapi import HTTPException
    from app.db import SessionLocal as S
    world(S); check(S); out, go = [], threading.Event()
    def other():
        with doors(), S() as db:
            u = db.get(M.User, A if act == "reply" else ASK); had = db.get(b17.B17SilentCheck, "ag_c"); assert had.answer is None; db.commit(); go.set()
            try: b17.silent_reply("ag_c", b17.ReplyIn(answer="need_help"), u, db) if act == "reply" else b17.silent_cancel("ag_c", u, db); out.append(200)
            except HTTPException as e: db.rollback(); out.append(e.status_code)
    with S() as o:
        x = o.get(b17.B17SilentCheck, "ag_c", with_for_update=True); t = threading.Thread(target=other); t.start(); assert go.wait(10); t.join(0.7); assert t.is_alive() and out == []
        x.answer, x.answered_at = "need_help", M.now_ms(); o.commit()
    t.join(20); assert out == [409] and fetch(S, "ag_c") is not None

def test_an_erasure_holds_the_one_who_is_named(client):
    """Two connections: the person is held FOR UPDATE. Nobody waits; an alarm is kept without the name, anything else isn't kept."""
    from app.db import SessionLocal as S
    world(S); check(S)
    with S() as db: db.merge(M.SafeArrival(id="ag_h", user_id=A, note="n", watchers=[U], due_at=1, status="alerted")); db.commit()
    with S() as o:
        o.get(M.User, A, with_for_update=True); assert stored(S) == []
        assert stored(S, kind="addon", title=f"{A} hasn't checked in", data=SA.data_of("ag_h", "watcher", "g"), force=True) == [("A friend needs you", None)]; o.rollback()

def test_an_alarm_is_loud_and_says_no_more_than_its_words(client):
    """R125: whose arrival it is, and which call for help, stay on our server; the push is still an alarm."""
    from app.db import SessionLocal as S
    for t, b, d in ALARMS.values():
        world(S)
        with net(S) as n: push.queue(U, "addon", t, b, dict(d), force=True)
        assert [m["priority"] for m in n.got] == ["high"]
        assert not {"arrivalId", "as", "gen", "help"} & set((n.got[0]["data"].get("params") or {}))
