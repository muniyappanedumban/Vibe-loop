"""A running deletion hides the person from others at once; the erasure itself waits until their money is settled, and never begins half."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import follow_lists as FL, leaving as LV, main, models as M, privacy_act as PA, public_site as PS, routes_feed as F, routes_leadforms as LF, routes_search2 as S2, routes_signature as SIG, routes_store as ST, routes_trust as T, routes_v6 as V6, spark_boost as SB
from app import private_account as PA_fresh
from app.blink_rule import Viewer, removed
from tests.counted import count_on, count_off
from tests.turns import blocked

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
    setup(S)
    with S() as db:
        me, seen = get(db, ME), []; hook = lambda c, cur, st, *a: seen.append(st); count_on(db.get_bind(), hook)
        try: LV.leaving_ids(db); LV.away_ids(db, me)
        finally: count_off(db.get_bind(), hook)
        assert seen and not any("users" in s.split("FROM", 1)[1] for s in seen)
def no_word_of_theirs_under_posts(S):
    from app.serial import posts_json
    setup(S)
    with S() as db:
        for x in (U, ME): db.add(M.Comment(post_id="p_" + OK, by=x, text="by " + x))
        db.commit(); me, u, p = get(db, ME), get(db, U), db.get(M.Post, "p_" + OK)
        L = lambda who: {c["text"] for c in F.list_comments(p.id, 0, "old", first=None, u=who, db=db)["items"]}; J = lambda who: {c["text"] for c in posts_json(db, [p], who)[0]["comments"]}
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
            blocked(threading.main_thread())
            try: db.execute(select(M.User.id).where(M.User.id == U).with_for_update(key_share=True)); db.commit(); out.append("other")
            except Exception as e: db.rollback(); out.append(type(e).__name__)
    t = threading.Thread(target=other); t.start(); assert go.wait(30)
    try:
        with S() as db: assert T.request_delete(T.DeleteIn(confirm=U), None, get(db, U), db) == {"deleted": True}
    finally: T.ua = keep; t.join(10)
    assert out == ["other"]
def changed_in_place_is_seen(S):
    from sqlalchemy.orm.attributes import flag_modified
    setup(S, at=None)
    for st, want in (({"deleteAt": 9}, True), ({"deleteAt": 0}, False)):
        with S() as db: u = get(db, U); u.settings.update(st); flag_modified(u, "settings"); db.commit()
        assert (q(S, lambda db: get(db, U)).settings["deleteAt"], U in q(S, LV.leaving_ids)) == (st["deleteAt"], want)
    with S() as db: u = get(db, U); u.settings.update(deleteAt=9); db.commit()      # without saying so it isn't written at all (no MutableDict): account and list still agree
    assert q(S, lambda db: get(db, U)).settings["deleteAt"] == 0 and U not in q(S, LV.leaving_ids)
def repaired_in_pages_and_at_the_start(S):
    import threading
    setup(S); keep = LV.PAGE, T.SessionLocal; T.SessionLocal = S; LV.PAGE = 1
    def lose():
        with S() as db: get(db, OK).settings = {"deleteAt": 2**45}; db.commit(); [db.delete(db.get(M.KV, (LV.LIST, x))) for x in (U, OK)]; db.commit()
    try:
        lose()
        with S() as db: assert LV.repair(db) == 2
        lose(); stop = threading.Event(); stop.set(); T.purge_loop(stop); assert {U, OK} <= q(S, LV.leaving_ids)
    finally: LV.PAGE, T.SessionLocal = keep; setup(S)
STATES = {"leaving": lambda u: setattr(u, "settings", {"deleteAt": 2**45}), "erased": lambda u: setattr(u, "settings", {"deletedAt": 5}), "suspended": lambda u: setattr(u, "suspended", True)}
class shop:
    """Two advertisers (U and OK), each with a due approved fixed-price campaign, a running one, a boost and a lead form. The wallet is looked at."""
    def __init__(self, S): self.S = S
    def __enter__(self):
        from app import models_ads as A, routes_advertisers as RA
        self.A, self.RA, self.spent = A, RA, []; setup(self.S, at=None); self.wipe()
        with self.S() as db:
            for o in (U, OK):
                if not db.get(A.Advertiser, "sh_" + o):
                    old = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == o))
                    if old: db.delete(old); db.flush()
                    db.add(A.Advertiser(id="sh_" + o, owner_id=o, business_name="n", email="a@example.com", category="shop", status="verified")); db.flush()
                kw = dict(advertiser_id="sh_" + o, name="n", start_at=1, end_at=2**45, placements=["feed"], targeting={}, creative={})
                db.add(A.Campaign(id="due_" + o, status="approved", pricing="fixed", budget=500, **kw)); db.add(A.Campaign(id="run_" + o, status="active", pricing="cpm", budget=500, **kw))
                db.add(SB.SparkBoost(target_kind="post", target_id="p_" + o, author_id=o, kind="awarded", max_impressions=10, by="t", starts_at=1, ends_at=2**45))
                f = LF.LeadForm(id="lf_" + o, owner_id=o, name="n", purpose="p", spec={}); db.add(f); db.flush(); db.add(LF.LeadPlacement(form_id=f.id, kind="qr", code="code_" + o))
            db.commit()
        self.keep = RA.BILL.can_spend, RA.wallet_add, RA.book_revenue, RA.CRV.servable, RA.MEAS.allowed, RA.ZN.allowed
        RA.BILL.can_spend, RA.wallet_add, RA.book_revenue = (lambda *a: 10**9), (lambda db, adv, kind, n, **k: self.spent.append((adv, n, k.get("idem"))) or True), (lambda db, c, n, k: self.spent.append((c.id, n, k)))
        RA.CRV.servable = RA.MEAS.allowed = RA.ZN.allowed = lambda *a: True; return self
    def wipe(self):
        with self.S() as db:
            for o in (U, OK):
                for c in ("due_" + o, "run_" + o):
                    if x := db.get(self.A.Campaign, c): db.delete(x)
                for b in db.scalars(select(SB.SparkBoost).where(SB.SparkBoost.author_id == o)): db.delete(b)
                for l in db.scalars(select(LF.LeadPlacement).where(LF.LeadPlacement.form_id == "lf_" + o)): db.delete(l)
                db.flush()
                if f := db.get(LF.LeadForm, "lf_" + o): db.delete(f)
            db.commit()
    def doors(self, o):
        """(did it start, is it served, is the boost live, is the form open) for this owner, and what was taken from their wallet."""
        A, RA = self.A, self.RA; self.spent.clear()
        with self.S() as db:
            me = get(db, ME); d = db.get(A.Campaign, "due_" + o); RA.start_if_due(db, d, M.now_ms()); started = d.status == "active"; served = RA.eligible(db, me, db.get(A.Campaign, "run_" + o), "feed", M.now_ms())
            live = bool(SB.live(db, "post", ["p_" + o])); form = not refused(lambda: LF._by_code(db, "code_" + o)); db.rollback()
        return (started, served, live, form), [x for x in self.spent if x[0] in ("sh_" + o, "due_" + o)]
    def __exit__(self, *a):
        RA = self.RA; RA.BILL.can_spend, RA.wallet_add, RA.book_revenue, RA.CRV.servable, RA.MEAS.allowed, RA.ZN.allowed = self.keep; self.wipe()
def the_four_money_doors(S):
    with shop(S) as sh:
        assert sh.doors(U)[0] == (True,) * 4 and sh.doors(U)[1]
        for name, change in STATES.items():
            with S() as db: u = get(db, U); u.suspended, u.settings = False, {}; change(u); db.commit()
            assert sh.doors(U) == ((False,) * 4, []) and sh.doors(OK)[0] == (True,) * 4, name
            with S() as db: u = get(db, U); u.suspended, u.settings = False, {}; db.commit()
            assert sh.doors(U)[0] == (True,) * 4, name      # it comes back
        with S() as db: assert LV.no_sale(db, None) and LV.no_sale(db, "nobody") and not LV.no_sale(db, OK) and not sh.RA.eligible(db, get(db, ME), sh.A.Campaign(id="x", advertiser_id="nobody", placements=["feed"], start_at=1, end_at=2**45, targeting={}), "feed", 5)
def cancelled_comes_back_once(S):
    with shop(S) as sh:
        with S() as db: sh.RA.start_if_due(db, db.get(sh.A.Campaign, "due_" + U), M.now_ms()); db.commit()
        n = len(sh.spent); assert n
        for st in ({"deleteAt": 2**45}, {}):
            with S() as db: get(db, U).settings = st; db.commit()
            with S() as db: c = db.get(sh.A.Campaign, "due_" + U); sh.RA.start_if_due(db, c, M.now_ms()); db.commit(); assert c.status == "active"
        assert len(sh.spent) == n      # not charged again
        with S() as db: get(db, U).settings = {"deleteAt": 2**45}; db.get(sh.A.Campaign, "due_" + U).end_at = 2; db.commit()
        with S() as db: get(db, U).settings = {}; db.commit(); c = db.get(sh.A.Campaign, "due_" + U); sh.RA.start_if_due(db, c, M.now_ms()); assert c.status == "completed" and len(sh.spent) == n; db.rollback()      # over meanwhile
def after_a_real_erasure(S):
    with shop(S) as sh:
        with S() as db: T.purge_user(db, get(db, U), "system"); db.commit()
        sh.spent.clear()
        with S() as db: sh.RA.campaign_for_slot(db, get(db, ME), "feed"); db.commit()
        assert not [x for x in sh.spent if x[0] in ("sh_" + U, "due_" + U, "run_" + U)] and [x for x in sh.spent if x[0] == "sh_" + OK]
        with S() as db: assert (c := db.get(sh.A.Campaign, "due_" + U)) is None or (c.status, c.spent or 0) == ("approved", 0)
    setup(S)
from tests.leaving_doors import IN_ADDONS, KEPT as KEPT_ROUTES, RULES, red_routes
CHATS = ("addons/routes_addons_b6.py", "addons/routes_addons_b7.py", "addons/routes_addons_b8.py", "addons/routes_addons_b9.py", "addons/routes_addons_b14.py", "addons/routes_addons_b15.py", "addons/routes_addons_b16.py", "addons/routes_addons_b17.py",
         "calls.py", "group_calls.py", "group_call_rooms.py", "routes_chat.py", "routes_groups.py", "routes_hush_settings.py", "routes_orbit.py")      # Hush: among people who are in a chat or friends, the name stays
OWN = {"auth_otp.py:register_verify", "auth_otp.py:finish_phone_only", "phone_accounts.py:_enter", "routes_identity.py:_otp_finish", "routes_identity.py:accounts_for_email", "routes_security.py:mfa_verify"}      # the person themselves
KEPT = {"biz_plan.py:_out": "who() is its own count of how many can get the message; it names nobody", "biz_plan.py:step": "the same who(): a count", "routes_identity.py:patch_friend": "one's own friend", "call_extras.py:frame": "only the people in that live call; the caller checked u is in the call", "routes_social2.py:status_viewers": "Hush Moods, friends", "routes_social2.py:list_bans": "moderators", "routes_social2.py:mood_mutes": "one's own list",
        "routes_social2.py:hood_requests": "moderators", "addons/routes_addons_b11.py:bucket_mine": "oneself", "addons/routes_addons_b10.py:board": "behind profile_owner", "addons/routes_addons_b4.py:mentor_notes": "the pair of a mentorship",
        "addons/routes_addons_b4.py:mentor_note_add": "the pair of a mentorship", "addons/routes_addons_b3.py:wish_mine": "oneself", "routes_addons.py:tab_list": "a split among friends",
        "social_more.py:duos": "_friend asks gone_for for each one before they are shown", "invoice_pdf.py:render_debit": "draws the buyer's name it is given, for finance staff; a tax record",
        "loop_sessions.py:_shown_to_all": "the host only: get() and the session list ask hidden_from for the host before a session is shown; the get(gate=False) callers are the exits (leave, the host's own actions with the module off), so a blocked person can still leave, as before the split (bg vibeloop4)"}
def every_door_asks(S):
    """Shows that a rule's NAME stands in the function, not that it decides: the proof are the cases above. Who answers with another person asks one of the rules, or stands here with a reason. A renderer (…_json, who) is asked by whoever calls it."""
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
            if {n.func.id for n in ast.walk(f) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)} & {"user_json", "creator_json", "who"} and not names & (RULES | (IN_ADDONS if rel.startswith("addons/") else set())): bad.append(f"{rel}:{f.name}")
    assert set(bad) == OWN | set(KEPT), (set(bad) ^ (OWN | set(KEPT)))
def every_route_is_on_a_list(S):
    """From the app itself, all routes: whoever names somebody unasked stands in leaving_doors with a reason; nothing stands there that isn't so (any more)."""
    found = red_routes(); red, kept = set(found), [k for ks in KEPT_ROUTES.values() for k in ks]
    twice = sorted({k for k in kept if kept.count(k) > 1})
    missing = [f"{r}  <- {', '.join(map(str, found[r]))}" for r in sorted(red - set(kept))]
    stale = sorted(set(kept) - red)
    assert not twice and not missing and not stale, "\n".join(      # each owner adds their own line in tests/leaving_doors.py (KEPT: a reason, then the routes)
        (["names somebody unasked, not in tests/leaving_doors.py KEPT (route  <- where):"] + ["  " + m for m in missing] if missing else [])
        + (["in tests/leaving_doors.py KEPT but no longer names anybody (remove it):"] + ["  " + x for x in stale] if stale else [])
        + (["in tests/leaving_doors.py KEPT twice (keep one):"] + ["  " + x for x in twice] if twice else []))
def doors_that_build_the_name_themselves(S):
    from app import call_links as CL, routes_loop_extras as LX, routes_micro as MI, routes_soc_originals as SO, routes_sounds as SND
    setup(S, at=None)
    with S() as db:
        u, me, ok = get(db, U), get(db, ME), get(db, OK)
        L = M.Loop(id="lp_x", owner_id=U, title="t", status="testing", size_limit=5, members=[])
        for x in (u, me): x.profile = {"birthDate": "1990-01-01"}
        db.commit(); by = SND.Sound(id="s", title="t"); col = M.Collection(id="col_x", owner_id=U, name="n", items=[])
        shows = lambda: (LX.why_not_join(db, L, me) != "gone", SND.sound_json(by, u)["by"] is not None, MI.col_json(col, db, me)["owner"] is not None)
        assert shows() == (True, True, True); u.settings = {"deleteAt": 2**45}; db.commit(); assert shows() == (False, False, False)
        assert MI.col_json(col, db, u)["owner"] is not None and LX.why_not_join(db, M.Loop(id="lp_y", owner_id=OK, title="t", status="testing", size_limit=5, members=[]), u) == "gone"
        keep = CL._gate, CL._live, SO._gate, SO.time.time; CL._gate = SO._gate = lambda *a: None; CL._live = lambda db, h: {"owner": U}
        try:
            assert refused(lambda: CL._check(db, me, "x" * 12)) == 404
            seen = set()
            for m in range(60): SO.time.time = (lambda t: lambda: t)(m * 60.0); r = SO.fame(me, db)["creator"]; seen.add(r and r["id"])
            assert U not in seen and OK in seen
        finally: CL._gate, CL._live, SO._gate, SO.time.time = keep
def planted_slips_are_found(S):
    """vibeloop5's planted routes: the machine finds what a static rule can find, and lets the one that asks through."""
    import pathlib, tempfile
    from types import SimpleNamespace as N
    src = """
from .v2common import user_json
from . import serial as sl
def asks(u): return gone_for(u, u)
def names(x): return {"name": x.name}
def control(u=Depends(current_user)): return {"name": x.name}
def by_helper(u=Depends(current_user)): return names(1)
def helper_asks(u=Depends(current_user)): asks(u); return {"name": x.name}
def loop_b(u=Depends(current_user)): return [{"name": b.name} for b in rows]
def keyword(u=Depends(current_user)): return dict(name=x.name)
def mapped(u=Depends(current_user)): return list(map(user_json, rows))
def local_name(u=Depends(current_user)): removed = 1; return {"name": x.name}
def alias(u=Depends(current_user)): return sl.user_json(x)
def in_a_list(u=Depends(current_user)): return [x.id, x.name]
def by_key(u=Depends(current_user)): out = {}; out["name"] = x.name; return out
def oneself(u=Depends(current_user)): return {"name": u.name}
def right(u=Depends(current_user)): return None if gone_for(u, x) else {"name": x.name}
"""
    with tempfile.TemporaryDirectory() as d:
        (pathlib.Path(d) / "planted.py").write_text(src)
        names = [l.split("(")[0][4:] for l in src.splitlines() if "Depends" in l]
        routes = [N(path="/" + n, methods={"GET"}, endpoint=N(__module__="app.planted", __name__=n)) for n in names]
        found = {k.split("/")[1] for k in red_routes(pathlib.Path(d), routes)}
    assert found == set(names) - {"oneself", "right"}, found
def strangers_moods_and_new_chats(S):
    from app import routes_chat as RC, v2common as V
    setup(S, at=None)
    with S() as db:
        u, me, ok = get(db, U), get(db, ME), get(db, OK)
        for f in db.scalars(select(M.Friend).where(M.Friend.user_id.in_((U, ME)))): db.delete(f)
        for c in db.scalars(select(M.Conv)):
            if U in c.members: db.delete(c)
        for s in db.scalars(select(M.Status).where(M.Status.user_id == U)): db.delete(s)
        db.add(M.Status(id="ew_s", user_id=U, kind="text", text="t", audience="public")); db.commit(); s = db.get(M.Status, "ew_s")
        sees = lambda: (RC.status_visible(db, s, me), any(x["id"] == "ew_s" for x in RC.list_status(100, before=None, u=me, db=db)), not refused(lambda: V.can_message(db, me, u)))
        assert sees() == (True,) * 3
        for st, sus in (({"deleteAt": 2**45}, False), ({"deletedAt": 5}, False), ({}, True)): u.settings, u.suspended = st, sus; db.commit(); assert sees() == (False,) * 3, (st, sus)
        u.suspended, u.settings = False, {"deleteAt": 2**45}; db.add(M.Friend(user_id=U, friend_id=ME)); db.commit(); assert sees()[:2] == (True, True)      # a friend keeps them
        assert RC.status_visible(db, s, u) and not refused(lambda: V.can_message(db, me, ok)); n = len(list(db.scalars(select(M.Conv))))
        assert refused(lambda: RC.open_dm(db, me, u)) and len(list(db.scalars(select(M.Conv)))) == n
        c = M.Conv(id="ew_c1", title="", group=False, members=[ME, U], created_by=ME, state={}); db.add(c); db.commit(); assert RC.open_dm(db, me, u).id == "ew_c1"      # the chat that is there stays
        db.delete(c); db.delete(s); db.delete(db.get(M.Friend, (U, ME))); db.commit()
def the_live_position_ends(S):
    from app import routes_orbit as RO
    from app.routes_orbit import OrbitPosition, OrbitShare
    def shares():
        setup(S, at=None)
        with S() as db:
            for t in (OrbitShare, OrbitPosition): [db.delete(x) for x in db.scalars(select(t))]
            db.flush()
            for o in (U, OK):
                db.add(OrbitShare(id="os_" + o, owner_id=o, viewer_id=ME, precision="approx", started_at=1, expires_at=2**45)); db.add(OrbitPosition(owner_id=o, lat=1.0, lng=2.0))
                for a, b in ((o, ME), (ME, o)):
                    if not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
            for x in (U, OK, ME): get(db, x).profile = {"birthDate": "1990-01-01"}      # live positions are for known adults
            db.commit()
    state = lambda o: q(S, lambda db: (db.get(OrbitShare, "os_" + o).ended_at is not None, db.get(OrbitPosition, o) is None))
    with_me = lambda: q(S, lambda db: {x["owner"]["id"] for x in RO.status(get(db, ME), db)["withMe"]})
    keep, keep2, RO._enabled, T.sec_event = RO._enabled, T.sec_event, lambda *a: True, lambda *a, **k: None
    try:
        shares(); assert with_me() == {U, OK}
        with S() as db: get(db, U).settings = {"deleteAt": 2**45, "deleteRequestedAt": 1}; db.commit()
        assert with_me() == {OK} and state(U) == (True, True)      # ended at the next read already (939ff7204), not only at the hourly run
        with S() as db: assert refused(lambda: RO.update_location(RO.LocIn(lat=1, lng=1), get(db, U), db)) == 403
        with S() as db: LV.repair(db)
        assert state(U) == (True, True) and state(OK) == (False, False)      # hourly: for good
        with S() as db: T.cancel_delete(None, get(db, U), db)
        assert with_me() == {OK}
        shares()      # cancelled before the hourly run: it doesn't start again either
        with S() as db: get(db, U).settings = {"deleteAt": 2**45, "deleteRequestedAt": 1}; db.commit()
        with S() as db: T.cancel_delete(None, get(db, U), db)
        assert state(U) == (True, True) and with_me() == {OK}
    finally:
        RO._enabled, T.sec_event = keep, keep2
        with S() as db:
            for t in (OrbitShare, OrbitPosition): [db.delete(x) for x in db.scalars(select(t))]
            for f in db.scalars(select(M.Friend).where(M.Friend.user_id.in_((U, OK, ME)))): db.delete(f)
            db.commit()
def friends_series_reels_and_shops(S):
    from app import routes_creator_money as CM, routes_creator_tools as CT, routes_identity as RI, routes_lifereel as LR
    setup(S, at=None)
    with S() as db:
        for f in (*db.scalars(select(M.FriendRequest).where(M.FriendRequest.from_id.in_((U, ME)))), *db.scalars(select(M.Friend).where(M.Friend.user_id.in_((U, ME))))): db.delete(f)
        db.flush(); db.add(M.FriendRequest(id="fr_in", from_id=U, to_id=ME, status="pending"))
        db.merge(M.KV(ns="ctool", key=f"series:{U}", value={"items": [{"id": "ser_x", "title": "t", "posts": ["p_" + U], "plan": []}]})); db.merge(M.KV(ns="ctool", key="seriesowner:ser_x", value={"owner": U}))
        db.merge(M.KV(ns="lifereel", key="lr_x", value={"owner": U, "audience": "public", "sections": [], "createdAt": 1, "expiresAt": 2**45, "data": {}})); db.commit()
    keep, CT._gate = CT._gate, lambda *a: None
    def open_(me=ME):
        with S() as db:
            m = get(db, me); out = (not refused(lambda: CT.public_series("ser_x", m, db)), not refused(lambda: LR._viewable(db, "lr_x", m)), not refused(lambda: CM._creator(db, U, m)), bool(RI.friends(m, db)["incoming"])); db.rollback(); return out
    try:
        assert open_() == (True,) * 4
        for st, sus in (({"deleteAt": 2**45}, False), ({"deletedAt": 5}, False), ({}, True)):
            with S() as db: u = get(db, U); u.settings, u.suspended = st, sus; db.commit()
            assert open_() == (False,) * 4, (st, sus)
            with S() as db: assert refused(lambda: RI.friend_decide("fr_in", "accept", get(db, ME), db)) == 404
            assert q(S, lambda db: db.get(M.FriendRequest, "fr_in").status) == "pending" and q(S, lambda db: db.get(M.Friend, (ME, U))) is None
        with S() as db: u = get(db, U); u.suspended, u.settings = False, {"deleteAt": 2**45}; db.commit()
        assert open_(U)[:3] == (True,) * 3      # oneself
        with S() as db: u = get(db, U); u.settings = {}; u.profile = {"social_private": True}; db.delete(db.get(M.Edge, (ME, "follow", U))); db.commit()
        with S() as db: assert refused(lambda: CT.public_series("ser_x", get(db, ME), db)) == 404      # a private account's series: not to a non-follower at all (list-g, test_series_reads)
    finally:
        CT._gate = keep
        with S() as db: db.delete(db.get(M.FriendRequest, "fr_in")); [db.delete(db.get(M.KV, k)) for k in (("ctool", f"series:{U}"), ("ctool", "seriesowner:ser_x"), ("lifereel", "lr_x"))]; db.commit()
        setup(S)
def a_members_boost_asks_the_wallets_owner(S):
    with shop(S) as sh:
        with S() as db:
            b = db.scalar(select(SB.SparkBoost).where(SB.SparkBoost.author_id == OK)); b.kind, b.budget, b.advertiser_id = "paid", 10**6, "sh_" + U; db.commit()
        keep = sh.RA.wallet; sh.RA.wallet = lambda *a: 10**9
        live = lambda: q(S, lambda db: bool(SB.live(db, "post", ["p_" + OK])))
        try:
            assert not live()      # 9960b0a7: a paid boost spends only from its author's own business wallet (may_spend), so a member's boost from another's wallet never runs, whatever the owner's state
            for name, change in STATES.items():
                with S() as db: u = get(db, U); u.suspended, u.settings = False, {}; change(u); db.commit()
                assert not live(), name
            with S() as db: u = get(db, U); u.suspended, u.settings = False, {}; db.scalar(select(SB.SparkBoost).where(SB.SparkBoost.author_id == OK)).advertiser_id = None; db.commit()
            assert not live()      # no wallet, no owner
            # the proof the loop above can't give any more: the owner's OWN boost from their own wallet runs, and each state of theirs stops it (vibeloop5)
            with S() as db:
                mine = db.scalar(select(SB.SparkBoost).where(SB.SparkBoost.author_id == U)); mine.kind, mine.budget, mine.advertiser_id = "paid", 10**6, "sh_" + U; kind, tid = mine.target_kind, mine.target_id; db.commit()
            own = lambda: q(S, lambda db: bool(SB.live(db, kind, [tid])))
            with S() as db: u = get(db, U); u.suspended, u.settings = False, {}; db.commit()
            assert own()
            for name, change in STATES.items():
                with S() as db: u = get(db, U); u.suspended, u.settings = False, {}; change(u); db.commit()
                assert not own(), name
            with S() as db: u = get(db, U); u.suspended, u.settings = False, {}; db.commit()
        finally: sh.RA.wallet = keep
def a_copied_name_goes_too(S):
    """Loop.members and mention stickers hold a copy of the name; found by the sweep. An id that only looks alike stays."""
    from app.routes_blink_stickers import BlinkSticker
    setup(S, at=None)
    seat = lambda i: {"id": i, "name": "N " + i, "hue": 1, "joinedAt": 1}
    with S() as db:
        for i in ("cp_l", "cp_l2"):
            if x := db.get(M.Loop, i): db.delete(x)
        for i in ("cp_s", "cp_s2"):
            if x := db.get(BlinkSticker, i): db.delete(x)
        db.flush(); db.add(M.Loop(id="cp_l", owner_id=OK, title="t", template="x", status="testing", size_limit=5, min_score=1, window_hours=1, members=[seat(U), seat(ME), seat(U + "2")])); db.add(M.Loop(id="cp_l2", owner_id=OK, title="t", template="x", status="testing", size_limit=5, min_score=1, window_hours=1, members=[seat(U + "2")]))
        db.add(M.Spark(id="cp_sp", author_id=OK, text="t", hue=1)) if not db.get(M.Spark, "cp_sp") else None; db.flush()
        for i, w in (("cp_s", U), ("cp_s2", U + "2")): db.add(BlinkSticker(id=i, spark_id="cp_sp", kind="mention", config={"userId": w, "handle": "@" + w, "name": "N"}))
        db.commit()
    with S() as db: assert "copied names" not in T.purge_user.__globals__["erase_steps"](db, U); db.commit()
    assert [m["id"] for m in q(S, lambda db: db.get(M.Loop, "cp_l").members)] == [ME, U + "2"] and q(S, lambda db: db.get(M.Loop, "cp_l2").members) == [seat(U + "2")]
    assert q(S, lambda db: db.get(BlinkSticker, "cp_s").config) == {"userId": U, "handle": "", "name": "Deleted account"} and q(S, lambda db: db.get(BlinkSticker, "cp_s2").config["name"]) == "N"
    with S() as db: [db.delete(db.get(M.Loop, i)) for i in ("cp_l", "cp_l2")]; [db.delete(db.get(BlinkSticker, i)) for i in ("cp_s", "cp_s2")]; db.delete(db.get(M.Spark, "cp_sp")); db.commit()
    setup(S)
def a_request_to_follow_is_not_accepted(S):
    setup(S, at=None); keep, V6.need = V6.need, lambda *a: None
    try:
        with S() as db: [db.delete(r) for r in db.scalars(select(M.FollowRequest).where(M.FollowRequest.to_id == ME))]; db.flush(); db.add(M.FollowRequest(id="fo_in", from_id=U, to_id=ME, status="pending")); db.commit()
        inc = lambda: q(S, lambda db: [x["id"] for x in V6.follow_requests(get(db, ME), db)["incoming"]]); assert inc() == ["fo_in"]
        for st, sus in (({"deleteAt": 2**45}, False), ({"deletedAt": 5}, False), ({}, True)):
            with S() as db: u = get(db, U); u.settings, u.suspended = st, sus; db.commit()
            assert inc() == [] and q(S, lambda db: refused(lambda: V6.follow_decide("fo_in", "accept", get(db, ME), db))) == 404
            assert q(S, lambda db: db.get(M.FollowRequest, "fo_in").status) == "pending" and q(S, lambda db: db.get(M.Edge, (U, "follow", ME))) is None
        with S() as db: u = get(db, U); u.settings, u.suspended = {}, False; db.commit()
        with S() as db: assert V6.follow_decide("fo_in", "accept", get(db, ME), db)["status"] == "accepted"
    finally:
        V6.need = keep
        with S() as db:
            for x in (db.get(M.FollowRequest, "fo_in"), db.get(M.Edge, (U, "follow", ME))):
                if x: db.delete(x)
            db.commit()
        setup(S)
CASES = [a_request_to_follow_is_not_accepted, a_copied_name_goes_too, friends_series_reels_and_shops, planted_slips_are_found, strangers_moods_and_new_chats, the_live_position_ends, a_members_boost_asks_the_wallets_owner, every_route_is_on_a_list, doors_that_build_the_name_themselves, the_four_money_doors, cancelled_comes_back_once, after_a_real_erasure, changed_in_place_is_seen, repaired_in_pages_and_at_the_start, the_list_is_written_with_the_date, no_question_reads_all_people, no_word_of_theirs_under_posts, no_live_of_theirs, nothing_is_sent_with_their_name, the_wallet_is_not_touched, the_strong_lock_comes_first, no_circle, every_door_asks, hidden_at_once, cancelling_brings_everything_back, it_waits_for_money, an_odd_note_holds_nothing_up, a_question_that_fails_erases_nobody, suspended_and_waiting, at_once_waits_too, the_staff_wait_too, every_kind_has_words, nothing_more_is_sold_for_them]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
