"""A running deletion hides the person from others at once; the erasure itself waits until their money is settled, and never begins half."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import follow_lists as FL, leaving as LV, main, models as M, privacy_act as PA, public_site as PS, routes_feed as F, routes_leadforms as LF, routes_search2 as S2, routes_signature as SIG, routes_store as ST, routes_trust as T, routes_v6 as V6, spark_boost as SB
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
CASES = [hidden_at_once, cancelling_brings_everything_back, it_waits_for_money, an_odd_note_holds_nothing_up, a_question_that_fails_erases_nobody, suspended_and_waiting, at_once_waits_too, the_staff_wait_too, every_kind_has_words, nothing_more_is_sold_for_them]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
