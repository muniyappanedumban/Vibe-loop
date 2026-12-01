"""What a Drop says in a chat, closed Hoods in the search, quiet time, the status page, call links, the dial's switch."""
import datetime as dt
import threading
import pytest
from fastapi import HTTPException
from app import models as M, call_links as CL, notif_rules as NR, push, ranking as RK, realtime, routes_chat as C, routes_search2 as S2, routes_wellbeing as W, search_v3 as S3, service_status as SS

A, F, X = "la_author", "la_close", "la_other"      # the author · their Inner Circle · somebody else in the same chat

class switch:
    """One switch as given; every other as it is."""
    def __init__(self, **on): self.on = on
    def __enter__(self):
        self.keep = realtime.feature; realtime.feature = lambda db, u, f: self.on.get(f) if f in self.on else self.keep(db, u, f)
    def __exit__(self, *a): realtime.feature = self.keep

def world(S):
    with S() as db:
        for i in (A, F, X):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"))
        db.flush()
        if not db.get(M.Friend, (A, F)): db.add_all([M.Friend(user_id=A, friend_id=F, close=True), M.Friend(user_id=F, friend_id=A)])
        if not db.get(M.Conv, "la_conv"): db.add(M.Conv(id="la_conv", group=True, title="g", members=[A, F, X], state={}, created_by=A))
        for i, how in (("la_public", {}), ("la_circle", {"audience": "circle"}), ("la_hidden", {"hidden": True}), ("la_later", {"publish_at": M.now_ms() + 10 ** 8})):
            p = db.get(M.Post, i)
            if not p: db.add(M.Post(id=i, author_id=A, kind="thought", text="words of " + i, **how))
            else:
                for k, v in {"audience": "public", "hidden": False, "publish_at": None, **how}.items(): setattr(p, k, v)
        db.commit()

def share(S, who, pid):
    with S() as db:
        try: return C.bridge(C.BridgeIn(convId="la_conv", type="post", id=pid), db.get(M.User, who), db)
        except HTTPException as e: db.rollback(); return e.status_code

def reads(S, mid, who):
    with S() as db: return C.msg_json(db, db.get(M.ChatMsg, mid), db.get(M.User, who))["ref"]

def who_may_not_see_a_drop_cannot_share_it(S):
    world(S)
    with switch(post2chat=True):
        assert [share(S, X, i) for i in ("la_circle", "la_hidden", "la_later", "la_nothing")] == [404] * 4
        assert share(S, X, "la_public")["ref"]["title"] == "words of la_public" and share(S, F, "la_circle")["ref"]["title"] == "words of la_circle"
        with S() as db: db.add(M.Edge(user_id=A, kind="block", target=X)); db.commit()
        try: assert share(S, X, "la_public") in (403, 404)
        finally:
            with S() as db: db.delete(db.get(M.Edge, (A, "block", X))); db.commit()

def the_words_are_asked_for_each_reader(S):
    world(S)
    with switch(post2chat=True): mid = share(S, A, "la_circle")["id"]
    assert reads(S, mid, A)["title"] == reads(S, mid, F)["title"] == "words of la_circle"
    assert reads(S, mid, X) == {"type": "post", "id": "la_circle", "title": C.NO_DROP, "hue": reads(S, mid, A)["hue"]}

def an_old_message_says_nothing_any_more_once_the_drop_is_closed(S):
    world(S)
    with switch(post2chat=True): mid = share(S, F, "la_public")["id"]
    assert reads(S, mid, X)["title"] == "words of la_public"
    for how in ({"audience": "circle"}, {"hidden": True}):
        with S() as db:
            p = db.get(M.Post, "la_public")
            for k, v in how.items(): setattr(p, k, v)
            db.commit()
        assert reads(S, mid, X)["title"] == C.NO_DROP, how
        world(S)
    with S() as db:      # forwarded or stored long ago, and the Drop is gone altogether
        m = C.add_message(db, db.get(M.Conv, "la_conv"), db.get(M.User, A), "post", "", ref={"type": "post", "id": "la_gone", "title": "secret", "hue": 1}); db.commit(); gone = m.id
    assert reads(S, gone, F)["title"] == C.NO_DROP

def other_references_stay_as_they_are(S):
    world(S)
    for ref in ({"type": "loop", "id": "l1", "title": "T", "hue": 3}, {"type": "lifereel", "id": "lr"}, {"type": "peek", "views": 2}, None):
        with S() as db: m = C.add_message(db, db.get(M.Conv, "la_conv"), db.get(M.User, A), "text", "x", ref=ref); db.commit(); mid = m.id
        assert reads(S, mid, X) == ref

def what_a_function_is_given_it_does_not_overwrite(S):
    """msg_json once overwrote its own parameter before it used it: every message with a shared Drop answered 500. Read from the code, and as a page."""
    import ast, inspect, textwrap
    for f in (C.msg_json, C.ref_for, C.shared_posts):
        t = ast.parse(textwrap.dedent(inspect.getsource(f))).body[0]; given = {a.arg for a in t.args.args} - {"status"}      # status is filled in on purpose when it wasn't given
        set_ = {n.id for n in ast.walk(t) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}; assert not given & set_, (f.__name__, given & set_)
    world(S)
    with switch(post2chat=True): mid = share(S, A, "la_circle")["id"]
    for who, words in ((A, "words of la_circle"), (X, C.NO_DROP)):
        with S() as db:
            u, m = db.get(M.User, who), db.get(M.ChatMsg, mid); r = C.msg_json(db, m, u, "", C.shared_posts(db, [m], u)); assert r["ref"]["title"] == words, who

def fifty_cost_as_much_as_one(S):
    """A page of shared Drops, of different authors: the same number of questions for 1 and for 50. And the same answers as one by one."""
    from sqlalchemy import event
    from app.routes_feed import viewable_post, viewable_posts
    world(S)
    with S() as db:
        for i in range(50):
            if not db.get(M.User, f"la_w{i}"): db.add(M.User(id=f"la_w{i}", handle=f"@la_w{i}", name="w", email=f"la_w{i}@t.test", password_hash="x")); db.flush(); db.add(M.Post(id=f"la_p{i}", author_id=f"la_w{i}", kind="thought", text="t"))
        db.get(M.User, "la_w7").profile = {"privateAccount": True}; db.get(M.Post, "la_p8").audience = "circle"
        if not db.get(M.Edge, ("la_w9", "block", X)): db.add(M.Edge(user_id="la_w9", kind="block", target=X))
        db.commit()
    def cost(n):
        with S() as db:
            u = db.get(M.User, X); asked = []; e = db.get_bind(); f = lambda *a: asked.append(1); event.listen(e, "before_cursor_execute", f)
            msgs = [M.ChatMsg(id=f"m{i}", conv_id="la_conv", sender=A, text="", kind="post", deleted=False, ref={"type": "post", "id": f"la_p{i}", "title": "t"}) for i in range(n)]
            try: C.shared_posts(db, msgs, u)
            finally: event.remove(e, "before_cursor_execute", f)
            return len(asked)
    assert cost(50) == cost(1) <= 8    # integ's blocked_ids also reads the pending-deletion list, and viewable_posts the circles: fixed, not per Drop
    ids = [f"la_p{i}" for i in range(50)] + ["la_public", "la_circle", "la_hidden", "la_later", "la_nothing"]
    for who in (A, F, X, "la_w7"):
        one = set()
        for i in ids:
            with S() as db:
                try: viewable_post(db, i, db.get(M.User, who)); one.add(i)
                except HTTPException: pass
        with S() as db: many = viewable_posts(db, ids, db.get(M.User, who))
        assert one == many, (who, one ^ many)
    assert "la_p9" not in viewable(S, ids, X) and "la_p8" not in viewable(S, ids, X)
def viewable(S, ids, who):
    from app.routes_feed import viewable_posts
    with S() as db: return viewable_posts(db, ids, db.get(M.User, who))

def ones_own_export_gives_no_words_of_a_drop(S):
    import json
    from app import routes_hush_settings as HS
    world(S)
    with switch(post2chat=True): share(S, A, "la_circle")
    for own in (False, True):
        with S() as db: assert "words of la_circle" not in json.dumps(HS.collect_chats(db.get(M.User, X), db, own))

def what_comes_in_the_quiet_time_stands_in_the_digest(S):
    """The order in the sending itself: first the digest, then the quiet time."""
    world(S); prefs(S, quietMode=True); seen = []; from app import session_end
    keep = (push.SessionLocal, session_end.live, NR.hold_for_digest, NR.allow); push.SessionLocal, session_end.live = S, lambda db, u: [object()]
    NR.hold_for_digest, NR.allow = lambda *a: (seen.append("digest"), True)[1], lambda *a: True
    try:
        with switch(wellbeing=True, push=True): push._send(X, "like", "t", "b", {}, False, "social")
    finally: push.SessionLocal, session_end.live, NR.hold_for_digest, NR.allow = keep
    assert seen == ["digest"]

class plain_search:
    """Without the database's word similarity and without tags: who is found is the question, not how."""
    def __enter__(self): self.keep = S2.has_trgm, S2.tags; S2.has_trgm, S2.tags = (lambda db: False), (lambda *a: [])
    def __exit__(self, *a): S2.has_trgm, S2.tags = self.keep
def a_closed_hood_is_found_by_its_members_only(S):
    world(S)
    with S() as db:
        for i, o in (("la_shut", False), ("la_open", True)):
            if not db.get(M.Town, i): db.add(M.Town(id=i, name=f"zorkhood {i}", about="zorkhood", open=o, owner_id=A, invite_code=None if o else "LACODE"))
        db.flush()
        if not db.get(M.TownMember, ("la_shut", F)): db.add(M.TownMember(town_id="la_shut", user_id=F))
        db.commit()
    for who, want in ((X, {"la_open"}), (F, {"la_open", "la_shut"})):
        with S() as db, plain_search():
            u = db.get(M.User, who)
            assert {t.id for t in S2.hoods(db, "zorkhood", 10, who)} == want
            assert {r[0] for r in S3._hoods(db, u, "zorkhood", 10)} == want
            assert {h["id"] for h in S2.search_v2(q="zorkhood", type="hoods", save=False, limit=10, module="hush", u=u, db=db)["hoods"]} == want
            assert {h["id"] for h in S2.suggest(q="zorkhood", module="hush", u=u, db=db) if h["kind"] == "hood"} <= want

def prefs(S, **p):
    with S() as db: db.merge(W.WellbeingPrefs(user_id=X, prefs=p)); db.commit()

def asks(S, data=None, **sw):
    with switch(**{"wellbeing": True, **sw}), S() as db: return W.quiet_now(db, db.get(M.User, X), data)

def quiet_mode_and_bedtime_hold_a_push(S):
    world(S); now = dt.datetime.now(dt.timezone.utc); m = now.hour * 60 + now.minute
    around, far = {"startMin": (m - 60) % 1440, "endMin": (m + 60) % 1440}, {"startMin": (m + 300) % 1440, "endMin": (m + 360) % 1440}
    for p, want in (({}, False), ({"quietMode": True}, True), ({"bedtime": around, "tzOffset": 0}, True), ({"bedtime": far, "tzOffset": 0}, False), ({"bedtime": around, "tzOffset": 720}, False),
                    ({"bedtime": "x"}, False), ({"bedtime": {"startMin": 1}}, False), ({"bedtime": {"startMin": 0, "endMin": 1440}, "tzOffset": "x"}, False), ({"quietMode": "yes"}, False)):
        prefs(S, **p); assert asks(S) is want, p
    prefs(S, quietMode=True); assert asks(S, wellbeing=False) is False and asks(S, {"route": "SafeArrival"}) is False and asks(S, {"route": "Notices"}) is True

def the_push_itself_asks(S):
    world(S); sent = []; from app import session_end
    prefs(S, quietMode=True); keep = (push.SessionLocal, session_end.live, push.httpx.post)
    class Tok: provider, token = "expo", "t"
    class R: status_code = 200; json = staticmethod(lambda: {"data": [{"status": "ok", "id": "i"}]})
    push.SessionLocal, session_end.live = S, lambda db, u: [Tok()]
    push.httpx.post = lambda url, **k: (sent.append([m["title"] for m in k["json"]]), R)[1]
    submit = push._submit; push._submit = lambda *a: None
    try:
        with switch(wellbeing=True, push=True):
            push._send(X, "reminder", "quiet", "b", {}); assert sent == []
            push._send(X, "reminder", "arrival", "b", {"route": "SafeArrival"}); push._send(X, "security", "alert", "b", {}, True); assert sent == [["arrival"], ["alert"]]
            prefs(S, quietMode=False); push._send(X, "reminder", "awake", "b", {}); assert sent[-1] == ["awake"] and len(sent) == 3
    finally: push.SessionLocal, session_end.live, push.httpx.post = keep; push._submit = submit

def the_daily_digest_is_one_a_day(S):
    world(S); prefs(S, digest="daily")
    with S() as db:
        u = db.get(M.User, X)
        with switch(wellbeing=True): assert NR.digest_of(db, u) == {"on": True, "everyMin": 1440}
        with switch(wellbeing=False): assert not NR.digest_of(db, u)["on"]
        u.settings = {"notifRules": {"digest": {"on": True, "everyMin": 60}}}
        with switch(wellbeing=True): assert NR.digest_of(db, u)["everyMin"] == 60      # one's own rule goes first
        db.rollback()

def a_digest_waits_for_the_morning(S):
    world(S); out = []; keep = push.queue; push.queue = lambda *a, **k: out.append(a[0])
    try:
        with switch(wellbeing=True):
            for quiet, want in ((True, []), (False, [X])):
                prefs(S, quietMode=quiet)
                with S() as db: db.merge(M.KV(ns="notif_digest", key=X, value={"items": ["a"], "since": 1})); db.commit(); NR.digest_due(db)
                assert [x for x in out if x == X] == want, quiet
                with S() as db: assert bool(db.get(M.KV, ("notif_digest", X)).value["items"]) is quiet      # nothing lost meanwhile
    finally: push.queue = keep

def the_status_page_answers_without_a_database(S):
    class Dead:
        def __init__(self, n): self.n = n
        def execute(self, *a): self._use()
        def get(self, *a, **k): self._use()
        def scalar(self, *a, **k): self._use()
        def scalars(self, *a, **k): self._use()
        def _use(self):
            self.n -= 1
            if self.n < 0: raise OSError("gone")
        def rollback(self): pass
        def close(self): pass
    keep = SS.SessionLocal
    try:
        for n in (0, 1):      # dead at once · lost after the first question
            SS.SessionLocal = lambda: Dead(n); SS._cache.update(at=0.0, v=None); r = SS.public_status()
            assert r["overall"] == "outage" and r["parts"]["database"] == "outage" and r["parts"]["api"] == "operational", n
    finally: SS.SessionLocal = keep; SS._cache.update(at=0.0, v=None)

def the_dial_counts_only_while_its_switch_is_on(S):
    world(S)
    with S() as db:
        u = db.get(M.User, X); u.social = {"feedDial": {"friends": 0.9, "hype": 0.1}}
        for on, want in ((True, (0.9, 0.1)), (False, (0.5, 0.5))):
            with switch(feedDial=on): c = RK.user_context(db, u); assert (c["friendsDial"], c["hypeDial"]) == want, on
        db.rollback()

def link(S, uses):
    with switch(callLinks=True), S() as db: return CL.create({"media": "audio", "hours": 1, "uses": uses}, db.get(M.User, A), db)["token"]
def redeem(S, t, who=X):
    with switch(callLinks=True), S() as db:
        try: CL.redeem(t, db.get(M.User, who), db); return 200
        except HTTPException as e: db.rollback(); return e.status_code
def a_link_is_used_as_often_as_it_says(S):
    world(S)
    for uses in (1, 2):
        t = link(S, uses); assert [redeem(S, t) for _ in range(uses + 1)] == [200] * uses + [404]
    t = link(S, 5)
    with switch(callLinks=True), S() as db: CL.revoke(CL._h(t), db.get(M.User, A), db)
    assert redeem(S, t) == 404
def a_count_never_writes_over_a_revoke(S):
    """The request has the link in its session; somebody turns it off; the request goes on."""
    world(S); t = link(S, 5); h = CL._h(t)
    with switch(callLinks=True), S() as db:
        u, old = db.get(M.User, X), db.get(M.KV, ("calllink", h)); assert old.value["used"] == 0; db.commit()
        with S() as o: r = o.get(M.KV, ("calllink", h)); r.value = {**r.value, "revoked": True}; o.commit()
        with pytest.raises(HTTPException): CL.redeem(t, u, db)
        db.rollback()
    with S() as db: v = db.get(M.KV, ("calllink", h)).value; assert v["revoked"] is True and v["used"] == 0

CASES = [what_a_function_is_given_it_does_not_overwrite, fifty_cost_as_much_as_one, ones_own_export_gives_no_words_of_a_drop, what_comes_in_the_quiet_time_stands_in_the_digest, who_may_not_see_a_drop_cannot_share_it, the_words_are_asked_for_each_reader, an_old_message_says_nothing_any_more_once_the_drop_is_closed, other_references_stay_as_they_are,
         a_closed_hood_is_found_by_its_members_only, quiet_mode_and_bedtime_hold_a_push, the_push_itself_asks, the_daily_digest_is_one_a_day, a_digest_waits_for_the_morning,
         the_status_page_answers_without_a_database, the_dial_counts_only_while_its_switch_is_on, a_link_is_used_as_often_as_it_says, a_count_never_writes_over_a_revoke]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

def test_two_people_at_once(client):
    """One use, two people at the same moment: exactly one gets it."""
    from app.db import SessionLocal as S
    world(S)
    for _ in range(5):
        t = link(S, 1); got, gate = [], threading.Barrier(2); real = CL._held
        def both(db, h):
            try: gate.wait(5)
            except threading.BrokenBarrierError: pass
            return real(db, h)
        CL._held = both
        try:
            with switch(callLinks=True):
                def one(who):
                    with S() as db:
                        try: CL.redeem(t, db.get(M.User, who), db); got.append(200)
                        except HTTPException as e: db.rollback(); got.append(e.status_code)
                ts = [threading.Thread(target=one, args=(w,)) for w in (F, X)]; [x.start() for x in ts]; [x.join(20) for x in ts]
        finally: CL._held = real
        assert sorted(got) == [200, 404], got
