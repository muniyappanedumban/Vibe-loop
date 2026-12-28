"""Personalized ads: a known adult who switched them on, nobody else. And "adults only" needs a known adult."""
import datetime as dt
import pytest
from types import SimpleNamespace as N
from fastapi import HTTPException
from app import models as M, ads_auction as A, routes_advertisers as R, promotions as P

YES, NO = {"adPrefs": {"personalized": True}}, {"adPrefs": {"personalized": False}}
ADULT = {"birthDate": "1995-01-01", "teen": False}
def born(years, days=0): t = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date(); return (t.replace(year=t.year - years, day=min(t.day, 28)) + dt.timedelta(days=days)).isoformat()
MINORS = [{}, {"teen": False}, {"birthDate": None}, {"birthDate": ""}, {"birthDate": "x"}, {"birthDate": 1995}, {"birthDate": "1995-13-40"}, {"birthDate": "2999-01-01"}, {"birthDate": "1800-01-01"}, {"teen": True}, {"birthDate": "1995-01-01", "teen": True}, {"birthDate": "2012-01-01"}, {"birthDate": "2012-01-01", "teen": False}, {"birthDate": born(18, 40)}]
def who(profile, social=None): return N(id="x", profile=profile, social=social, created_at=None)
def who_gets_them(S):
    assert A.personalized(who(ADULT, YES)) and A.personalized(who({"birthDate": born(18, -40)}, YES))
    for p in MINORS: assert not A.known_adult(who(p)) and not A.personalized(who(p, YES)), p
    assert not A.known_adult(who(None)) and not A.personalized(who(None, None)) and A.known_adult(who(ADULT))
    for s in (None, {}, NO, {"adPrefs": {}}, {"adPrefs": None}, {"adPrefs": "x"}, {"adPrefs": ["personalized"]}, {"adPrefs": {"personalized": None}}, {"adPrefs": {"personalized": 1}}, {"adPrefs": {"personalized": "true"}}): assert not A.personalized(who(ADULT, s)), s
def unreadable_in_the_database(S):
    from sqlalchemy import text
    with S() as db: u = db.get(M.User, "u5"); u.profile = dict(ADULT); u.social = YES; db.commit()
    with S() as db: assert A.personalized(db.get(M.User, "u5"))
    for col, bad in (("social", '{"adPrefs": {"personalized": "yes"}}'), ("social", '{"adPrefs": 5}'), ("social", "[]"), ("profile", "[]"), ("profile", '{"birthDate": 5}')):
        with S() as db: keep = db.get(M.User, "u5"); p, s = dict(keep.profile), dict(keep.social); db.execute(text(f"UPDATE users SET {col} = :v WHERE id = 'u5'"), {"v": bad}); db.commit()
        with S() as db: assert not A.personalized(db.get(M.User, "u5")), bad
        with S() as db: u = db.get(M.User, "u5"); db.execute(text("UPDATE users SET profile = '{}', social = '{}' WHERE id = 'u5'")); db.commit()
        with S() as db: u = db.get(M.User, "u5"); u.profile, u.social = dict(ADULT), dict(YES); db.commit()
def interests_count_only_then(S):
    c = N(id="c", advertiser_id=None, targeting={"interests": ["food"]}); cfg = {**A.AUCTION_DEFAULTS}
    with S() as db:
        q = lambda p, s: round(A.quality(db, c, who(p, {**s, "interests": ["Food"]}), 0.01, cfg), 6)
        assert q(ADULT, YES) > q(ADULT, NO) == q(ADULT, {}) == q({}, YES) == q({"birthDate": "2012-01-01"}, YES)
def the_preferences(S):
    for p in [ADULT] + MINORS[:9] + [{"birthDate": "2012-01-01"}]:
        with S() as db: u = db.get(M.User, "u5"); u.profile, u.social = dict(p), {}; db.commit()
        with S() as db:
            u = db.get(M.User, "u5"); g = R.get_ad_prefs(u, db); ok = p is ADULT; assert g["personalized"] is False and g["canPersonalize"] is ok and ("date of birth" in g["explain"]) is not ok, p
            assert R.put_ad_prefs(R.AdPrefsIn(personalized=False), u, db)["personalized"] is False      # off is always possible
            try: assert R.put_ad_prefs(R.AdPrefsIn(personalized=True), u, db)["personalized"] is True and ok, p
            except HTTPException as e: assert not ok and e.status_code == 403 and "date of birth" in e.detail, p
    with S() as db:
        u = db.get(M.User, "u5"); u.profile = {"teen": True}; u.social = YES; g = R.get_ad_prefs(u, db); assert g["personalized"] is False and not g["canPersonalize"] and "under 18" in g["explain"]
def adults_only(S):
    keep = R.CRV.servable, R.MEAS.allowed, R.BILL.can_spend, R.ZN.allowed, R._no_sale
    R.CRV.servable = R.MEAS.allowed = R.ZN.allowed = lambda *a: True; R.BILL.can_spend = lambda *a: 10; R._no_sale = lambda *a: False      # the advertiser is not what is proved here
    c = lambda **t: N(id="c", placements=["feed"], start_at=0, end_at=10, targeting=t, spent=0, budget=5, daily_cap=0, pricing="cpm", advertiser_id="a", creative={})
    cat = sorted(R.RESTRICTED)[0]
    try:
        with S() as db:
            go = lambda p, s=None, **t: R.eligible(db, who(p, {"interests": ["food"], **(s or {})}), c(**t), "feed", 5)
            for t in ({"adultsOnly": True}, {"category": cat}):
                assert go(ADULT, **t)
                for p in MINORS: assert not go(p, **t), (p, t)
            assert go(ADULT, YES, interests=["food"]) and not go(ADULT, NO, interests=["food"]) and not go(ADULT, interests=["food"]) and not go(ADULT, YES, interests=["cars"])
            for p in MINORS: assert go(p) and not go(p, YES, interests=["food"]), p      # an ordinary ad: as before
    finally: R.CRV.servable, R.MEAS.allowed, R.BILL.can_spend, R.ZN.allowed, R._no_sale = keep
def house_promotions_for_adults(S):
    from types import SimpleNamespace as N
    from app import brand_cross as BC, make_send as MS, promo_settings as PS
    row = N(id="p", brand_id="b", format="banner", segment={"adultsOnly": True}, style={}, zone={}, per_user_daily=9, skippable=True, surfaces=["feed"], klass=next(iter(P.LADDER)), priority=1, at=1)
    class Db:
        def scalar(self, q): return 0
        def scalars(self, q): return [row] if "FROM promotions" in str(q).replace("\n", " ") else ["b"]
        def execute(self, q): return N(all=lambda: [])
    keep = PS.settings, P.effective, P._zone_ok, MS.on, BC.on; MS.on = BC.on = lambda db: False      # makeSend starts OFF; this stand-in has no settings to read
    PS.settings = lambda db: {"enabled": True, "killedAt": None, "formats": {}, "nonSkippable": True, "maxNonSkipSec": 9, "nonSkipDailyCap": 9}; P.effective = lambda *a: "live"; P._zone_ok = lambda *a: True
    try:
        go = lambda p: bool(P.candidates(Db(), who(p), "card", "", "", surface="feed"))
        assert go(ADULT) and not any(go(p) for p in MINORS); row.segment = {}; assert go({}) and go(ADULT)
        row.format = "fullscreen"; assert go(ADULT) and not any(go(p) for p in MINORS)
        row.format, row.skippable, row.max_sec = "banner", False, 5; assert go(ADULT) and not any(go(p) for p in MINORS)
    finally: PS.settings, P.effective, P._zone_ok, MS.on, BC.on = keep
def nothing_is_kept_of_who_is_not_known(S):
    from sqlalchemy import select
    from app import models_ads as AD, routes_ad_measure as ME
    with S() as db:
        db.add(AD.Advertiser(id="ak_adv", owner_id="u6", business_name="B", email="b@e.com", category="food")); db.flush()
        db.add(AD.Campaign(id="ak_c", advertiser_id="ak_adv", name="c", placements=["feed"], targeting={}, creative={"url": "https://x.example/a"}, budget=10, spent=0, start_at=0, end_at=M.now_ms() + 9_999_999, status="active", pricing="cpm")); db.flush()
        db.add(AD.AdEvent(campaign_id="ak_c", user_id="u5", kind="click", session="s", dedupe="d", cost=0, day=1, at=M.now_ms() - 1000)); db.add(AD.AdEvent(campaign_id="ak_c", user_id="u5", kind="impression", session="s", dedupe="d2", cost=0, day=1, at=M.now_ms() - 2000)); db.commit()
    for n, p in enumerate([ADULT] + MINORS):
        with S() as db: u = db.get(M.User, "u5"); u.profile, u.social = dict(p), dict(YES); db.commit()
        with S() as db:
            u = db.get(M.User, "u5"); ok = p is ADULT; assert (ME.attribute(db, "ak_adv", u, M.now_ms(), None) == ("ak_c", "click")) is ok and (ME.attribute(db, "ak_adv", u, M.now_ms(), "ak_c")[0] is not None) is ok, p
            ME.record(db, "ak_adv", {"event": "purchase", "eventId": f"e{n}", "value": 1}, "api", user=u); db.commit()
            cv = db.scalar(select(ME.AdConversion).where(ME.AdConversion.event_id == f"e{n}")); assert (cv.user_id, cv.campaign_id) == (("u5", "ak_c") if ok else (None, None)), p
            x = ME._app_event(u, "t1"); assert x.startswith("app:-:") and "u5" not in x and x == ME._app_event(u, "t1") != ME._app_event(u, "t2") and len(x) <= 80, p
            assert ("vlclid" in ME.landing("ak_c", u, db)["url"]) is ok and (ME.age_band(u) != "unknown") is ok, p
            keep, ME.K_MIN = ME.K_MIN, 1; import app.routes_advertisers as RA; own, RA.owned_campaign = RA.owned_campaign, lambda db, u, c: (None, None)
            try: assert ME.audience("ak_c", u, db)["reach"] == (1 if ok else "<1"), p
            finally: ME.K_MIN, RA.owned_campaign = keep, own
    assert ME.attribute(None, "ak_adv", None, 0, None) == (None, "none")
    for y, band in ((20, "18-24"), (25, "25-34"), (40, "35-44"), (50, "45-54"), (60, "55+")): assert ME.age_band(who({"birthDate": born(y, -40)})) == band
def forms_estimates_and_notices(S):
    """The real test database (vibeloop1, 8 Dec): approved creatives are inserted in a session that is never committed, so
    they roll back on close and nothing is left behind. for_slot reads them the way it does in production."""
    from app import routes_ad_creatives as C, promo_settings as PS, ad_zones as Z
    from app.routes_ad_creatives import AdCreative
    cid = "cmp_ka_forms_test"; place = sorted(C.FORMAT_PLACEMENTS["lead_form"])[0]
    feed_fmt = next(f for f in C.FORMATS if f != "lead_form" and "feed" in C.FORMAT_PLACEMENTS[f])
    def creative(cid_, fmt, cta):
        return AdCreative(id=f"crv_ka_{cta[:4]}", campaign_id=cid, advertiser_id="adv_ka_test", format=fmt, cta=cta, status="approved",
                          title="", body="", url="", media=[], lead_form={}, safety={})
    keep, PS.format_on = PS.format_on, lambda *a: True
    try:
        with S() as db:
            db.add(creative(cid, "lead_form", "Sign up")); db.flush()
            assert C.for_slot(db, N(id=cid), place, who(ADULT)) is not None
            assert not any(C.for_slot(db, N(id=cid), place, who(p)) for p in MINORS)
        with S() as db:
            db.add(creative(cid, feed_fmt, "Learn more")); db.flush()
            assert C.for_slot(db, N(id=cid), "feed", who({})) is not None
    finally: PS.format_on = keep
    # the raw count reaches audience() (buckets, never exact; 277413ea3); the 10-minute count cache is bypassed so each profile is counted
    from app.cache import cache
    n, aud, gos = [], Z.audience, cache.get_or_set
    Z.audience = lambda v: n.append(v) or aud(v); cache.get_or_set = lambda k, ttl, fn: fn()
    try:
        for p in [ADULT] + MINORS:
            with S() as db: db.get(M.User, "u5").profile = dict(p); db.commit(); Z.estimate(Z.EstimateIn(), db.get(M.User, "u6"), db)
    finally: Z.audience, cache.get_or_set = aud, gos
    assert len(set(n[1:])) == 1 and n[0] == n[1] + 1, n
def whoever_switched_it_off_is_not_tracked(S):
    """Only a stored True. Off, never chose, or what nobody can read: counted, not tracked."""
    for soc, ok in ((YES, True), ({"adPrefs": {"personalized": True, "hidden": ["c"]}}, True), (NO, False), ({}, False), (None, False), ({"adPrefs": {}}, False), ({"adPrefs": {"hidden": ["c"]}}, False), ({"adPrefs": None}, False), ({"adPrefs": "x"}, False), ({"adPrefs": []}, False), ({"adPrefs": {"personalized": 1}}, False), ({"adPrefs": {"personalized": None}}, False)):
        assert A.trackable(who(ADULT, soc)) is ok, soc
        assert not any(A.trackable(who(p, soc)) for p in MINORS)
    assert A.trackable(None) is False
def selling_and_leads_need_a_known_adult(S):
    from app import routes_leadforms as L, routes_money as RM
    gate, RM.gate = RM.gate, lambda *a: None
    opened, R.drafts_open = R.drafts_open, lambda *a: None      # the ads / payments switches (OFF by default) answer 403 first; this case is about the age gate (as d921ce204)
    try:
        for p in [ADULT] + MINORS:
            ok = p is ADULT
            with S() as db:
                db.get(M.User, "u5").profile = dict(p); db.commit(); u = db.get(M.User, "u5")
                assert _code(lambda: L._adult(u)) == (None if ok else 403), p
                assert (_code(lambda: R.create_account(R.AdvIn(businessName="Biz Name", email="a@b.co", category="food"), u, db)) == 403) is not ok, p
                assert _code(lambda: A.adults_only(u, "x")) == (None if ok else 403)
    finally: RM.gate, R.drafts_open = gate, opened
    from app import routes_ad_creatives as C, spark_boost as B
    keep, B.settings = B.settings, lambda db: {"enabled": True, "minBudget": 100, "maxDays": 9, "maxMultiplier": 2}; pr, B.price = B.price, lambda s: 10
    lead = N(get=lambda m, i: N(format="lead_form", status="approved"))
    try:
        for p in [ADULT] + MINORS:
            ok = p is ADULT; u = who(p)
            assert B.quote(1000, u, None)["canBuy"] is ok and (_code(lambda: B.buy(N(budget=1, days=1), u, None)) == (400 if ok else 403)) and _code(lambda: C.submit_lead("c", N(consent=False), u, lead)) == (400 if ok else 403), p
    finally: B.settings, B.price = keep, pr
    try: A.adults_only(who({}), "Boosts are for adults")
    except HTTPException as e: assert e.detail == "Boosts are for adults. Add your date of birth first (Edit profile). It can be set once."
    try: A.adults_only(who({"teen": True}), "Boosts are for adults")
    except HTTPException as e: assert e.detail == "Boosts are for adults"
def _code(f):
    try: f(); return None
    except HTTPException as e: return e.status_code
from contextlib import contextmanager
@contextmanager
def _measuring():
    """Conversion tracking has its own switch now (adworks.measure, OFF): these rules are about what it tells, so it is on here."""
    from app import routes_ad_measure as ME
    keep, ME.measures = ME.measures, lambda db, a: True
    try: yield
    finally: ME.measures = keep
def the_persons_rows_are_found(S):
    with _measuring(): return _the_persons_rows_are_found(S)
def _the_persons_rows_are_found(S):
    """Rows from before this change name the person in the event id: exported, and taken out by an erasure. Ids are compared whole."""
    from sqlalchemy import select
    from app import models_ads as AD, routes_ad_measure as ME
    with S() as db:
        db.add(AD.Advertiser(id="ak_adv", owner_id="u6", business_name="B", email="b@e.com", category="food")); db.flush()
        for i, (uid, eid) in enumerate(((None, "app:u5:o1"), ("u5", "o2"), (None, "app:u55:o1"), (None, "app:xu5:o1"), (None, "app:u5"), (None, "o:app:u5:o1"), ("u4", "app:u4:o1"), (None, "app:U5:o1"))): db.add(ME.AdConversion(advertiser_id="ak_adv", event="purchase", event_id=eid, value=i, source="app", user_id=uid, campaign_id=None, attribution="none", at=i))
        db.commit(); left = lambda: sorted((c.value, c.user_id, c.event_id) for c in db.scalars(select(ME.AdConversion)))
        assert [x["value"] for x in ME.export(db, "u5")] == [0, 1] and [x["value"] for x in ME.export(db, "u4")] == [6] and ME.export(db, "nobody") == [] and not any("app:" in str(x) for x in ME.export(db, "u5"))
        was = left(); ME.forget(db, "u5"); db.commit(); now = left()
        assert [b for a, b in zip(was, now) if a == b] == [x for x in was if x[0] not in (0, 1)] and now[0][1] is None and now[0][2].startswith("app:-:") and "u5" not in now[0][2] and now[1][1:] == (None, "o2") and ME.export(db, "u5") == []
        ME.forget(db, "u5"); ME.forget(db, "nobody"); db.commit(); assert left() == now
        keep_m, ME.measures = ME.measures, lambda db, a: True      # measuring ON (75e3e6b8a: OFF answers "rejected")
        try: r = ME.app_event(ME.AppEventIn(advertiserId="ak_adv", event="purchase", eventId="mine"), db.get(M.User, "u5"), db)
        finally: ME.measures = keep_m
        assert r["eventId"] == "mine" and r["status"] == "accepted" and "campaignId" not in r
        keep_m, ME.measures = ME.measures, lambda db, a: True
        try:
            assert ME.app_event(ME.AppEventIn(advertiserId="ak_adv", event="purchase", eventId="mine"), db.get(M.User, "u5"), db)["status"] == "duplicate" and ME.app_event(ME.AppEventIn(advertiserId="ak_adv", event="purchase", eventId="mine"), db.get(M.User, "u4"), db)["status"] == "accepted"
        finally: ME.measures = keep_m
        for src in ("api", "pixel"): assert ME.record(db, "ak_adv", {"event": "purchase", "eventId": "app:u4:o1"}, src)["status"] == "rejected" and ME.record(db, "ak_adv", {"event": "purchase", "eventId": "o9" + src}, src)["status"] == "accepted"
def the_seed_leaves_people_undated(S):
    with S() as db: n = [u.id for u in db.query(M.User) if not (u.profile or {}).get("birthDate")]; assert {"usr_riya", "u1", "u4", "u5"} <= set(n), n      # unknown age stays a case of its own
def _adv(S):
    from app import models_ads as AD
    with S() as db:
        for a, o in (("ak_adv", "u6"), ("ak_two", "u4")): db.add(AD.Advertiser(id=a, owner_id=o, business_name="B", email="b@e.com", category="food")); db.flush(); db.add(AD.Campaign(id="c_" + a, advertiser_id=a, name="c", placements=["feed"], targeting={}, creative={"url": "https://x.example/a"}, budget=10, spent=0, start_at=0, end_at=M.now_ms() + 9_999_999, status="active", pricing="cpm"))
        u = db.get(M.User, "u5"); u.profile, u.social = dict(ADULT), dict(YES); db.commit()
def a_click_id_says_nothing(S):
    """Not who, not that two clicks are one person; noise for another advertiser; over with the click window; forged, it is nothing."""
    import base64
    from app import routes_ad_measure as ME
    _adv(S); now = M.now_ms(); a, b = ME.click_id("u5", "c_ak_adv", now, "ak_adv"), ME.click_id("u5", "c_ak_adv", now, "ak_adv")
    assert a != b and len(a) <= 200 and all(w not in x and w.encode() not in base64.urlsafe_b64decode(x[3:] + "==") for x in (a, b) for w in ("c_ak_adv", str(now))) and len(ME.click_id("usr_" + "x" * 36, "cmp_" + "y" * 36, now, "ak_adv")) <= 200
    who = "usr_zqxj" * 5; hidden = lambda x: who not in x and who.encode() not in base64.urlsafe_b64decode(x[3:] + "==")      # a long person: "u5" can stand in random base64 by chance
    assert hidden(ME.click_id(who, "c_ak_adv", now, "ak_adv")) and ME.parse_click(ME.click_id(who, "c_ak_adv", now, "ak_adv"), "ak_adv")[0] == who
    assert ME.parse_click(a, "ak_adv") == ME.parse_click(b, "ak_adv") == ("u5", "c_ak_adv", now) and ME.parse_click(a, "ak_two") is None and ME.parse_click(a) is None
    for bad in (a[:-1], a[:-4] + "AAAA", a + "A", "v2.", "v2.!!!", "v2." + "A" * 60, "", None, "x", "u5.c.1.x"): assert ME.parse_click(bad, "ak_adv") is None, bad
    assert ME.parse_click(ME.click_id("u5", "c", now - ME.CLICK_WINDOW - 1, "ak_adv"), "ak_adv") is None and ME.parse_click(ME.click_id("u5", "c", now + 900_000, "ak_adv"), "ak_adv") is None
    import hmac, hashlib, os, time
    from app import hmac_keys as HK      # the old derivation (JWT_SECRET) counts only inside the changeover window (HMAC_LEGACY_UNTIL)
    def old(at, k=None): body = f"u5.c_ak_adv.{at}"; return body + "." + hmac.new(k or HK.legacy_secret(), b"vlclid:" + body.encode(), hashlib.sha256).hexdigest()[:20]
    keep = os.environ.get("HMAC_LEGACY_UNTIL")
    try:
        os.environ["HMAC_LEGACY_UNTIL"] = "0"; assert ME.parse_click(old(now), "ak_adv") is None and ME.parse_click(old(now, HK.subkey("ads.click")), "ak_adv") == ("u5", "c_ak_adv", now)
        os.environ["HMAC_LEGACY_UNTIL"] = str(time.time() + 600)
        assert ME.parse_click(old(now), "ak_adv") == ("u5", "c_ak_adv", now) and ME.parse_click(old(now - ME.CLICK_WINDOW - 1), "ak_adv") is None
        assert ME.parse_click(old(now)[:-2] + "zz", "ak_adv") is None and ME.parse_click(old(now, b"another key"), "ak_adv") is None
    finally:
        if keep is None: os.environ.pop("HMAC_LEGACY_UNTIL", None)
        else: os.environ["HMAC_LEGACY_UNTIL"] = keep
    with S() as db:
        if not db.get(M.User, who): db.add(M.User(id=who, email="ak_long@example.com", handle="@ak_long", name="n", role="creator", hue=1, password_hash="x", verified=True)); db.flush()
        t = db.get(M.User, "u5"); w = db.get(M.User, who); w.profile, w.social, w.settings = dict(t.profile or {}), dict(t.social or {}), dict(t.settings or {}); db.flush()
        far = ME.landing("c_ak_adv", db.get(M.User, who), db)["url"]; assert who not in far and hidden(far.split("vlclid=")[1]); db.rollback()
        url = ME.landing("c_ak_adv", db.get(M.User, "u5"), db)["url"]; x = url.split("vlclid=")[1]; assert x.startswith("v2.") and ME.match_user(db, "ak_adv", {"vlclid": x})[0].id == "u5" and ME.match_user(db, "ak_two", {"vlclid": x}) == (None, None)
def a_list_of_people_teaches_nothing(S):
    with _measuring(): return _a_list_of_people_teaches_nothing(S)
def _a_list_of_people_teaches_nothing(S):
    """An advertiser controls every event: answers and reports, called for real, say at most whether 50 people were passed in a month that is over."""
    import hashlib, json, inspect
    from app import routes_ad_measure as ME, models_ads as AD
    _adv(S); h = lambda e: hashlib.sha256(e.encode()).hexdigest(); clock, M.now_ms = M.now_ms, None
    ms = lambda y, m, d: int(dt.datetime(y, m, d, 12, tzinfo=dt.timezone.utc).timestamp() * 1000); now = [ms(2026, 3, 10)]; M.now_ms = lambda: now[0]
    try:
        with S() as db:
            keep, ME._adv_by_key = ME._adv_by_key, lambda db, k: "ak_adv"; keep_m, ME.measures = ME.measures, lambda db, a: True;      # measuring ON (75e3e6b8a: OFF refuses)
            ids = [f"al{i}" for i in range(70)]
            for i in ids: db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash="x", profile=dict(ADULT), social=dict(YES))); db.flush(); db.add(AD.AdEvent(campaign_id="c_ak_adv", user_id=i, kind="click", session="s", dedupe=i, cost=0, day=1, at=now[0] - 5000))
            c = db.get(AD.Campaign, "c_ak_adv"); c.start_at = c.at = ms(2026, 2, 5); db.commit(); n = [0]
            def send(who, event="purchase", value=100): n[0] += 1; return ME.conversions(ME.BatchIn(events=[ME.ConvIn(event=event, eventId=f"e{n[0]}", emailSha256=h(who), value=value)]), "k", db)["results"][0]
            rep = lambda: json.dumps(ME.campaign_report(db, db.get(AD.Campaign, "c_ak_adv")), sort_keys=True)
            first = rep(); assert json.loads(first)["conversionsByMonth"] == [{"month": "2026-02", "people": "fewer than 50"}]
            hit, miss = send("al0@example.com"), send("nobody@example.com"); assert {k: v for k, v in hit.items() if k != "eventId"} == {k: v for k, v in miss.items() if k != "eventId"} == {"status": "accepted"} and rep() == first
            for e in ("signup", "app_install"): send("al1@example.com", e, 99_999_999)
            assert rep() == first      # another event name, a huge value: nothing
            assert db.query(ME.AdConversion).filter_by(event_id="e1").one().campaign_id == "c_ak_adv" and db.query(ME.AdConversion).filter_by(event_id="e2").one().campaign_id is None
            for i in ids[:49]: [send(f"{i}@example.com") for _ in range(3)]      # 49 of one's own, many times each
            month = lambda: json.loads(rep())["conversionsByMonth"][-1]
            now[0] = ms(2026, 4, 2); assert month()["month"] == "2026-02"; now[0] = ms(2026, 4, 3); assert month() == {"month": "2026-03", "people": "fewer than 50"}      # 49 people, each once
            for i in ids: db.add(ME.AdConversion(advertiser_id="ak_adv", event="purchase", event_id="late" + i, value=1, source="api", user_id=i, campaign_id="c_ak_adv", attribution="click", at=ms(2026, 3, 20)))
            db.commit(); assert month() == {"month": "2026-03", "people": "fewer than 50"}      # fixed for ever: late ones count nowhere
            for k in range(57): db.add(ME.AdConversion(advertiser_id="ak_adv", event="purchase", event_id=f"apr{k}", value=1, source="api", user_id=ids[k], campaign_id="c_ak_adv", attribution="click", at=ms(2026, 4, 20)))
            db.commit(); now[0] = ms(2026, 5, 3); assert month() == {"month": "2026-04", "people": 50}
            x = ME.AdExperiment(advertiser_id="ak_adv", name="t", campaign_ids=["c_ak_adv", "c_ak_two"], metric="purchase"); db.add(x); db.commit(); j = ME.exp_json(db, x); assert all(a["conversions"] is None and a["rate"] == 0.0 for a in j["arms"]) and j["confidence"] is None and j["leader"] is None
            assert ME.my_campaign_measurement.__name__ and not {"conversions", "value", "cpa", "roas", "byEvent", "byAttribution"} & set(json.loads(rep())) and all(set(d) == {"day", "impressions", "clicks", "spend"} for d in json.loads(rep())["days"])
            ME._adv_by_key = keep; ME.measures = keep_m
    finally: M.now_ms = clock
CASES = [a_click_id_says_nothing, a_list_of_people_teaches_nothing, the_persons_rows_are_found, the_seed_leaves_people_undated, nothing_is_kept_of_who_is_not_known, forms_estimates_and_notices, whoever_switched_it_off_is_not_tracked, selling_and_leads_need_a_known_adult, house_promotions_for_adults, who_gets_them, unreadable_in_the_database, interests_count_only_then, the_preferences, adults_only]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)


@pytest.fixture(autouse=True)
def _admin_personalization_on(monkeypatch):
    """R32 (1 Dec): personalised ads are the admin's switch, OFF by default (tests/test_personalized_admin_only.py).
    These cases test the per-person rules that apply once the admin has it on."""
    from app import ads_auction
    monkeypatch.setattr(ads_auction, "admin_personalization_on", lambda db=None: True)
