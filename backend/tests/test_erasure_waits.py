"""A running deletion hides the person from others at once; the erasure itself waits until their money is settled, and never begins half."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import follow_lists as FL, leaving as LV, main, models as M, privacy_act as PA, public_site as PS, routes_feed as F, routes_leadforms as LF, routes_search2 as S2, routes_signature as SIG, routes_store as ST, routes_trust as T, routes_v6 as V6, spark_boost as SB
from app import private_account as PA_fresh
from app.blink_rule import Viewer, removed

U, ME, OK = "ew_u", "ew_me", "ew_ok"      # leaving · looks at them · an ordinary person beside them
def setup(S, at=8_888_888_888_888, **more):
    with S() as db:
        for x in (U, ME, OK):
            if not db.get(M.User, x): db.add(M.User(id=x, email=f"{x}@example.com", handle="@" + x, name="Ew Zork", role="creator", hue=1, password_hash="x", verified=True)); db.flush()
            t = db.get(M.User, x); t.suspended, t.settings, t.profile, t.social, t.verified = False, {}, {}, {}, True; t.email, t.handle, t.name = f"{x}@example.com", "@" + x, "Ew Zork"
        db.get(M.User, U).settings = {"deleteAt": at, "deleteRequestedAt": 1, **more} if at else {}
        for c, w in ((M.Order, M.Order.user_id), (M.Notice, M.Notice.user_id), (M.PrivacyRequest, M.PrivacyRequest.user_id), (M.Post, M.Post.author_id)):
            for r in db.scalars(select(c).where(w.in_((U, OK, ME)))): db.delete(r)
        for k in db.scalars(select(M.KV).where(M.KV.ns.in_((LV.NS, PA.NS)))): db.delete(k)
        for x in (U, OK): db.merge(M.Edge(user_id=ME, kind="follow", target=x)); db.add(M.Post(id="p_" + x, author_id=x, kind="thought", text="zork"))
        db.commit()
def q(S, f):
    with S() as db: return f(db)
def order(S, status="created", i="ew_o", **k):
    with S() as db: db.merge(M.Order(**{"id": i, "user_id": U, "kind": "tip", "ref_id": "x", "provider": "mock", "amount": 100, "status": status, "at": M.now_ms(), **k})); db.commit()
def get(db, i): return db.get(M.User, i)
def refused(f):
    try: f(); return False
    except HTTPException as e: return e.status_code
def hidden_at_once(S):
    setup(S)
    with S() as db:
        me, u, ok = get(db, ME), get(db, U), get(db, OK)
        assert LV.leaving(u) and not LV.leaving(ok) and not LV.leaving(None) and U in LV.leaving_ids(db) and OK not in LV.leaving_ids(db)
        p = lambda x: db.get(M.Post, "p_" + x)
        assert not F.can_see(db, p(U), me) and F.can_see(db, p(OK), me) and F.can_see(db, p(U), u)
        hid = V6.hidden_private(db, me); assert U in hid and OK not in hid and U not in V6.hidden_private(db, u) and not F.can_see(db, p(U), me, set(), hid)
        assert refused(lambda: F.viewable_post(db, "p_" + U, me)) == 404 and F.viewable_post(db, "p_" + OK, me)
        assert refused(lambda: F.user_posts(U, 0, me, db)) == 404 and F.user_posts(OK, 0, me, db)["items"] and F.user_posts("me", 0, u, db)["items"]
        r = F.search("zork", me, db); assert {x["id"] for x in r["people"]} == {OK} and {x["id"] for x in r["posts"]} == {"p_" + OK}
        assert removed(u) and not removed(ok) and not Viewer(db, me).person(U) and Viewer(db, me).person(OK) and Viewer(db, u).person(U)
        assert refused(lambda: SIG.user_face(U, me, db)) == 404 and SIG.user_face(OK, me, db)
        assert refused(lambda: FL._list(U, "followers", 0, "", me, db)) == 404 and {x["id"] for x in FL._list(ME, "following", 0, "", me, db)["items"]} == {OK}
        assert not PS._visible_user(u) and PS._visible_user(ok)
        assert LV.hidden_from(None, u) and not LV.hidden_from(u, u)
def cancelling_brings_everything_back(S):
    setup(S); order(S)
    with S() as db: u = get(db, U); assert LV.may_erase(db, u); db.commit()
    keep, T.sec_event = T.sec_event, lambda *a, **k: None
    try:
        with S() as db: T.cancel_delete(None, get(db, U), db)
    finally: T.sec_event = keep
    with S() as db: assert F.can_see(db, db.get(M.Post, "p_" + U), get(db, ME)) and U not in LV.leaving_ids(db) and db.get(M.KV, (LV.NS, U)) is None
def ended(S): return bool((q(S, lambda db: get(db, U)).settings or {}).get("deletedAt"))
def it_waits_for_money(S):
    notes = lambda: q(S, lambda db: [n.body for n in db.scalars(select(M.Notice).where(M.Notice.user_id == U))])
    setup(S, at=5); order(S); assert q(S, T.purge_due) == 0 and not ended(S)
    k = q(S, lambda db: db.get(M.KV, (LV.NS, U)).value); assert k["reasons"] == ["payment:ew_o"] and len(notes()) == 1 and "ew_o" not in notes()[0] and "payment" in notes()[0]
    assert q(S, lambda db: get(db, U)).settings["deleteAt"] == 5 and q(S, lambda db: db.get(M.Post, "p_" + U)).hidden is False      # nothing half
    q(S, T.purge_due); assert len(notes()) == 1 and q(S, lambda db: db.get(M.KV, (LV.NS, U)).value)["since"] == k["since"]
    with S() as db: r = db.get(M.KV, (LV.NS, U)); r.value = {**r.value, "told": M.now_ms() - LV.TELL_AGAIN - 1}; db.commit()
    q(S, T.purge_due); assert len(notes()) == 2
    order(S, "paid"); q(S, T.purge_due); assert ended(S) and q(S, lambda db: db.get(M.KV, (LV.NS, U))) is None
def an_odd_note_holds_nothing_up(S):
    for odd in ([], "x", {"told": "x", "since": None}, None):
        setup(S, at=5); order(S)
        with S() as db: db.merge(M.KV(ns=LV.NS, key=U, value=odd)); db.commit()
        assert q(S, T.purge_due) == 0 and isinstance(q(S, lambda db: db.get(M.KV, (LV.NS, U)).value)["since"], int), odd
def a_question_that_fails_erases_nobody(S):
    setup(S, at=5); keep = LV.reasons
    def broken(*a): raise RuntimeError("no answer")
    LV.reasons = broken
    try: assert q(S, T.purge_due) == 0 and not ended(S)
    finally: LV.reasons = keep
    assert q(S, T.purge_due) == 1 and ended(S)
def suspended_and_waiting(S):
    setup(S, at=5)
    with S() as db: get(db, U).suspended = True; db.commit()
    assert q(S, T.purge_due) == 0 and q(S, lambda db: db.get(M.KV, (LV.NS, U))) is None and not ended(S)
def at_once_waits_too(S):
    """Without days to think: the account is hidden and signed out, and erased when the money is settled."""
    keep = T.ua, T.sec_event
    T.ua, T.sec_event = (lambda db, k, *a: 0 if k == "privacy.deletionGraceDays" else True), (lambda *a, **k: None)
    try:
        setup(S, at=None); order(S)
        with S() as db: tv = get(db, U).token_version or 0; r = T.request_delete(T.DeleteIn(confirm=U), None, get(db, U), db)
        assert r["scheduled"] and "payment" in r["waits"] and not ended(S) and q(S, lambda db: get(db, U)).token_version == tv + 1 and q(S, lambda db: U in LV.leaving_ids(db))
        with S() as db: d = T.my_deletion(get(db, U), db); assert "payment" in d["waits"] and d["scheduled"]
        order(S, "failed"); assert q(S, T.purge_due) == 1 and ended(S)
        setup(S, at=None)
        with S() as db: assert T.request_delete(T.DeleteIn(confirm=U), None, get(db, U), db) == {"deleted": True}
    finally: T.ua, T.sec_event = keep[0], keep[1]
def the_staff_wait_too(S):
    setup(S, at=5); order(S); staff = lambda db: get(db, "usr_admin")
    with S() as db: u = get(db, U); u.settings = {"deleteAt": 5, "deleteRequestedAt": 4}; db.add(M.PrivacyRequest(id="ew_r", user_id=U, kind="deletion", status="scheduled", at=4)); db.commit()
    with S() as db:
        with pytest.raises(HTTPException) as e: PA.act(db, "ew_r", "fulfil", staff(db))
        assert e.value.status_code == 409 and "ew_o" in e.value.detail
    assert not ended(S) and q(S, lambda db: db.get(M.KV, (PA.NS, "ew_r"))) is None      # no first word is kept either
    q(S, T.purge_due); i = q(S, lambda db: PA.open_infos(db, [(db.get(M.PrivacyRequest, "ew_r"), get(db, U))]))[0]; assert i["money"] == ["payment:ew_o"] and isinstance(i["moneySince"], int)
def every_kind_has_words(S):
    assert LV.words([]) == "" and "settled" in LV.words(["new_kind:1"]) and LV.words(["payment:1", "payment:2"]).count("payment") == 1
    import inspect, re
    from app import money_settled
    assert set(re.findall(r'f"(\w+):\{', inspect.getsource(money_settled.unsettled))) == set(LV.WORDS)
def nothing_more_is_sold_for_them(S):
    from types import SimpleNamespace as N
    from app import routes_advertisers as RA
    setup(S)
    with S() as db:
        seen = []; real = RA.CRV.servable; RA.CRV.servable = lambda *a: seen.append(1)
        try:
            g, keep = {"A1": U, "A2": OK}, db.get
            db.get = lambda m, i, **k: N(owner_id=g[i]) if m is RA.A.Advertiser else keep(m, i, **k)
            c = lambda a: N(id="c", placements=["feed"], advertiser_id=a)
            assert not RA.eligible(db, get(db, ME), c("A1"), "feed", 0) and not seen
            RA.eligible(db, get(db, ME), c("A2"), "feed", 0); assert seen == [1]      # the other one is asked further
        finally: RA.CRV.servable = real
        setup(S)
def the_list_is_written_with_the_date(S):
    """Whoever writes settings.deleteAt writes the list, in the same transaction; a wrong value hides nobody; the hourly run repairs."""
    setup(S, at=None); ids = lambda: U in q(S, LV.leaving_ids)
    def put(st):
        with S() as db: get(db, U).settings = st; db.commit()
    assert not ids(); put({"deleteAt": 5}); assert ids(); put({"deleteAt": 5, "deletedAt": 6}); assert not ids()
    put({"deleteAt": 9}); assert ids(); put({"k": 1}); assert not ids()
    for odd in (0, -1): put({"deleteAt": odd}); assert not ids() and not q(S, lambda db: LV.leaving(get(db, U))), odd
    for odd in (True, "x", [], {}): put({"deleteAt": odd}); assert ids() and q(S, lambda db: LV.leaving(get(db, U))) and q(S, T.purge_due) == 0, odd      # unreadable: in force as everywhere (user_json), never erased
    put({"k": 1})
    with S() as db: get(db, U).settings = {"deleteAt": 9}; db.flush(); db.rollback()
    assert not ids()
    with S() as db: db.add(M.KV(ns=LV.LIST, key=U, value={})); db.commit()
    with S() as db: LV.repair(db)
    assert not ids(); put({"deleteAt": 2**45})
    with S() as db: db.delete(db.get(M.KV, (LV.LIST, U))); db.merge(M.KV(ns=LV.LIST, key="nobody", value={})); db.commit()
    with S() as db: assert LV.repair(db) == 2 and LV.repair(db) == 0
    assert ids() and "nobody" not in q(S, LV.leaving_ids)
def no_question_reads_all_people(S):
    from sqlalchemy import event as ev
    setup(S)
    with S() as db:
        me, seen = get(db, ME), []; hook = lambda c, cur, st, *a: seen.append(st); ev.listen(db.get_bind(), "before_cursor_execute", hook)
        try: LV.leaving_ids(db); LV.away_ids(db, me)
        finally: ev.remove(db.get_bind(), "before_cursor_execute", hook)
        assert seen and not any("users" in s.split("FROM", 1)[1] for s in seen)
def no_word_of_theirs_under_posts(S):
    from app.serial import posts_json
    setup(S)
    with S() as db:
        for x in (U, ME): db.add(M.Comment(post_id="p_" + OK, by=x, text="by " + x))
        db.commit(); me, u, p = get(db, ME), get(db, U), db.get(M.Post, "p_" + OK)
        L = lambda who: {c["text"] for c in F.list_comments(p.id, 0, "old", who, db)["items"]}; J = lambda who: {c["text"] for c in posts_json(db, [p], who)[0]["comments"]}
        assert L(me) == J(me) == {"by " + ME} and L(u) == J(u) == {"by " + ME, "by " + U}
        for c in db.scalars(select(M.Comment).where(M.Comment.post_id == p.id)): db.delete(c)
        db.commit()
def no_live_of_theirs(S):
    from app import routes_live as RL
    setup(S)
    with S() as db:
        v = lambda x: M.LiveEvent(id="lv_" + x, author_id=x, title="t", audience="everyone", room="live_x")
        assert refused(lambda: RL._may_watch(db, v(U), get(db, ME))) == 404 and not refused(lambda: RL._may_watch(db, v(OK), get(db, ME))) and not refused(lambda: RL._may_watch(db, v(U), get(db, U)))
        qs = [{"id": x, "text": "t", "by": x, "up": [], "answered": False, "at": 1} for x in (U, OK)]; assert {r["id"] for r in RL._q_out(qs, ME, db)} == {OK} and len(RL._q_out(qs, U, db)) == 2
def nothing_is_sent_with_their_name(S):
    from app import social_notify as SN
    setup(S)
    with S() as db: assert SN.activity(db, OK, get(db, U), "reaction", "reacted", "PostDetail", {}) is False and SN.activity(db, OK, get(db, ME), "reaction", "reacted", "PostDetail", {}) is True
def the_wallet_is_not_touched(S):
    """A due, approved campaign of fixed price, in the slot, in the preview and by itself."""
    from types import SimpleNamespace as N
    from app import ads_auction as AU, models_ads as A, routes_advertisers as RA
    setup(S)
    with S() as db:
        for c in db.scalars(select(A.Campaign).where(A.Campaign.id.in_(("ew_c", "ew_c2")))): db.delete(c)
        for e in db.scalars(select(A.AdWalletEntry).where(A.AdWalletEntry.advertiser_id.in_(("ew_a", "ew_a2")))): db.delete(e)
        for a, o in (("ew_a", U), ("ew_a2", OK)):
            if not db.get(A.Advertiser, a): db.add(A.Advertiser(id=a, owner_id=o, business_name="n", email="a@example.com", category="shop", status="verified")); db.flush()
        for c, a in (("ew_c", "ew_a"), ("ew_c2", "ew_a2")):
            db.add(A.Campaign(id=c, advertiser_id=a, name="n", status="approved", pricing="fixed", budget=500, start_at=1, end_at=2**45, placements=["feed"], targeting={}, creative={}))
        db.commit()
    spent, taken = [], lambda db: (db.get(A.Campaign, "ew_c").status, db.get(A.Campaign, "ew_c").spent or 0, db.scalar(select(A.AdWalletEntry.id).where(A.AdWalletEntry.advertiser_id == "ew_a")))
    keep = RA.BILL.can_spend, RA.wallet_add, RA.book_revenue
    RA.BILL.can_spend, RA.wallet_add, RA.book_revenue = (lambda *a: 10**9), (lambda db, adv, kind, n, **k: spent.append((adv, n)) or True), (lambda db, c, n, k: spent.append((c.id, n)))
    try:
        for f in (lambda db: RA.start_if_due(db, db.get(A.Campaign, "ew_c"), M.now_ms()), lambda db: RA.campaign_for_slot(db, get(db, ME), "feed"), lambda db: RA.auction_preview(ME, "feed", get(db, "usr_admin"), db)):
            with S() as db: f(db); db.commit()
            assert q(S, taken) == ("approved", 0, None) and not [x for x in spent if x[0] in ("ew_a", "ew_c")]
        assert ("ew_a2", -500) in spent      # the one beside it started
        with S() as db: get(db, U).settings = {}; db.commit()
        with S() as db: RA.start_if_due(db, db.get(A.Campaign, "ew_c"), M.now_ms()); db.commit()
        assert ("ew_a", -500) in spent and q(S, taken)[0] == "active"
    finally:
        RA.BILL.can_spend, RA.wallet_add, RA.book_revenue = keep
        with S() as db: [db.delete(db.get(A.Campaign, c)) for c in ("ew_c", "ew_c2")]; db.commit()
def the_strong_lock_comes_first(S):
    """Without days to think the row is taken FOR UPDATE at once; raised later, it would be a circle with whoever points at the person and then wants the row."""
    seen = []; keep = T.ua, PA_fresh.fresh_settings
    T.ua = lambda db, k, *a: 0 if k == "privacy.deletionGraceDays" else True
    def note(db, u, staff=False, whole=False): seen.append(whole); raise HTTPException(418)
    PA_fresh.fresh_settings = note
    try:
        setup(S, at=None)
        with S() as db: assert refused(lambda: T.request_delete(T.DeleteIn(confirm=U), None, get(db, U), db)) == 418
        T.ua = lambda db, k, *a: 30 if k == "privacy.deletionGraceDays" else True
        with S() as db: refused(lambda: T.request_delete(T.DeleteIn(confirm=U), None, get(db, U), db))
    finally: T.ua, PA_fresh.fresh_settings = keep
    assert seen == [True, False]
def no_circle(S):
    """Two connections: one has pointed at the person and then wants the row, the other deletes at once. Only Postgres has these locks."""
    import threading
    from app import db as D
    if D.engine.dialect.name != "postgresql": return
    setup(S, at=None); go, out = threading.Event(), []; keep = T.ua
    T.ua = lambda db, k, *a: 0 if k == "privacy.deletionGraceDays" else True
    def other():
        with S() as db:
            db.execute(select(M.User.id).where(M.User.id == U).with_for_update(read=True, key_share=True)); go.set()
            import time; time.sleep(0.7)
            try: db.execute(select(M.User.id).where(M.User.id == U).with_for_update(key_share=True)); db.commit(); out.append("other")
            except Exception as e: db.rollback(); out.append(type(e).__name__)
    t = threading.Thread(target=other); t.start(); go.wait(5)
    try:
        with S() as db: assert T.request_delete(T.DeleteIn(confirm=U), None, get(db, U), db) == {"deleted": True}
    finally: T.ua = keep; t.join(10)
    assert out == ["other"]
RULES = {"gone_for", "hidden_from", "leaving", "leaving_ids", "away_ids", "removed", "can_see", "viewable_post", "Viewer", "can_view", "profile_owner", "blocked_between", "blocked_ids", "blocked_set", "hidden_private"}
CHATS = ("addons/routes_addons_b6.py", "addons/routes_addons_b7.py", "addons/routes_addons_b8.py", "addons/routes_addons_b9.py", "addons/routes_addons_b14.py", "addons/routes_addons_b15.py", "addons/routes_addons_b16.py", "addons/routes_addons_b17.py",
         "calls.py", "group_calls.py", "group_call_rooms.py", "routes_chat.py", "routes_groups.py", "routes_hush_settings.py", "routes_orbit.py")      # Hush: among people who are in a chat or friends, the name stays
OWN = {"auth_otp.py:register_verify", "routes_identity.py:otp_verify", "routes_identity.py:accounts_for_email", "routes_security.py:mfa_verify"}      # the person themselves
KEPT = {"routes_identity.py:friends": "friends keep the chat", "routes_social2.py:status_viewers": "Hush Moods, friends", "routes_social2.py:list_bans": "moderators", "routes_social2.py:mood_mutes": "one's own list",
        "routes_social2.py:hood_requests": "moderators", "addons/routes_addons_b11.py:bucket_mine": "oneself", "addons/routes_addons_b10.py:board": "behind profile_owner", "addons/routes_addons_b4.py:mentor_notes": "the pair of a mentorship",
        "addons/routes_addons_b4.py:mentor_note_add": "the pair of a mentorship", "addons/routes_addons_b3.py:wish_mine": "oneself", "routes_addons.py:tab_list": "a split among friends"}
def every_door_asks(S):
    """Who answers with another person asks one of the rules, or stands here with a reason. A renderer (…_json, who) is asked by whoever calls it."""
    import ast, pathlib, app
    root, bad = pathlib.Path(app.__file__).parent, []
    for p in sorted(root.rglob("*.py")):
        rel = str(p.relative_to(root)); src = p.read_text()
        if rel.startswith("addons/") and rel not in CHATS and "routes_addons_b" in rel:
            tree = ast.parse(src); assert not [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module in ("v2common", "routes_feed") and {a.name for a in n.names} & {"blocked_between", "blocked_ids"}], rel
        if rel in CHATS: continue
        for f in [n for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            if f.name == "who" or f.name.endswith("_json") or f.name.startswith("admin"): continue
            names = {n.id for n in ast.walk(f) if isinstance(n, ast.Name)} | {a.name for n in ast.walk(f) if isinstance(n, ast.ImportFrom) for a in n.names}
            if {n.func.id for n in ast.walk(f) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)} & {"user_json", "creator_json", "who"} and not names & RULES: bad.append(f"{rel}:{f.name}")
    assert set(bad) == OWN | set(KEPT), (set(bad) ^ (OWN | set(KEPT)))
CASES = [the_list_is_written_with_the_date, no_question_reads_all_people, no_word_of_theirs_under_posts, no_live_of_theirs, nothing_is_sent_with_their_name, the_wallet_is_not_touched, the_strong_lock_comes_first, no_circle, every_door_asks, hidden_at_once, cancelling_brings_everything_back, it_waits_for_money, an_odd_note_holds_nothing_up, a_question_that_fails_erases_nobody, suspended_and_waiting, at_once_waits_too, the_staff_wait_too, every_kind_has_words, nothing_more_is_sold_for_them]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
