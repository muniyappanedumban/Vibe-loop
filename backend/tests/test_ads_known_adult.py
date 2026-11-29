"""Personalized ads: a known adult who switched them on, nobody else. And "adults only" needs a known adult."""
import datetime as dt
import pytest
from types import SimpleNamespace as N
from fastapi import HTTPException
from app import models as M, ads_auction as A, routes_advertisers as R, promotions as P

YES, NO = {"adPrefs": {"personalized": True}}, {"adPrefs": {"personalized": False}}
ADULT = {"birthDate": "1995-01-01", "teen": False}
def born(years, days=0): t = dt.date.today(); return (t.replace(year=t.year - years, day=min(t.day, 28)) + dt.timedelta(days=days)).isoformat()
MINORS = [{}, {"teen": False}, {"birthDate": None}, {"birthDate": ""}, {"birthDate": "x"}, {"birthDate": 1995}, {"birthDate": "1995-13-40"}, {"birthDate": "2999-01-01"}, {"birthDate": "1800-01-01"}, {"teen": True}, {"birthDate": "1995-01-01", "teen": True}, {"birthDate": "2012-01-01"}, {"birthDate": "2012-01-01", "teen": False}, {"birthDate": born(18, 40)}]
def who(profile, social=None): return N(id="x", profile=profile, social=social)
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
            u = db.get(M.User, "u5"); g = R.get_ad_prefs(u); ok = p is ADULT; assert g["personalized"] is False and g["canPersonalize"] is ok and ("date of birth" in g["explain"]) is not ok, p
            assert R.put_ad_prefs(R.AdPrefsIn(personalized=False), u, db)["personalized"] is False      # off is always possible
            try: assert R.put_ad_prefs(R.AdPrefsIn(personalized=True), u, db)["personalized"] is True and ok, p
            except HTTPException as e: assert not ok and e.status_code == 403 and "date of birth" in e.detail, p
    with S() as db:
        u = db.get(M.User, "u5"); u.profile = {"teen": True}; u.social = YES; g = R.get_ad_prefs(u); assert g["personalized"] is False and not g["canPersonalize"] and "under 18" in g["explain"]
def adults_only(S):
    keep = R.CRV.servable, R.MEAS.allowed, R.BILL.can_spend, R.ZN.allowed
    R.CRV.servable = R.MEAS.allowed = R.ZN.allowed = lambda *a: True; R.BILL.can_spend = lambda *a: 10
    c = lambda **t: N(id="c", placements=["feed"], start_at=0, end_at=10, targeting=t, spent=0, budget=5, daily_cap=0, pricing="cpm", advertiser_id="a")
    cat = sorted(R.RESTRICTED)[0]
    try:
        with S() as db:
            go = lambda p, s=None, **t: R.eligible(db, who(p, {"interests": ["food"], **(s or {})}), c(**t), "feed", 5)
            for t in ({"adultsOnly": True}, {"category": cat}):
                assert go(ADULT, **t)
                for p in MINORS: assert not go(p, **t), (p, t)
            assert go(ADULT, YES, interests=["food"]) and not go(ADULT, NO, interests=["food"]) and not go(ADULT, interests=["food"]) and not go(ADULT, YES, interests=["cars"])
            for p in MINORS: assert go(p) and not go(p, YES, interests=["food"]), p      # an ordinary ad: as before
    finally: R.CRV.servable, R.MEAS.allowed, R.BILL.can_spend, R.ZN.allowed = keep
def house_promotions_for_adults(S):
    from types import SimpleNamespace as N
    from app import promo_settings as PS
    row = N(id="p", brand_id="b", format="banner", segment={"adultsOnly": True}, zone={}, per_user_daily=9, skippable=True, surfaces=["feed"], klass=next(iter(P.LADDER)), priority=1, at=1)
    class Db:
        def scalars(self, q): return [row] if "FROM promotions" in str(q).replace("\n", " ") else ["b"]
        def execute(self, q): return N(all=lambda: [])
    keep = PS.settings, P.effective, P._zone_ok
    PS.settings = lambda db: {"enabled": True, "killedAt": None, "formats": {}}; P.effective = lambda *a: "live"; P._zone_ok = lambda *a: True
    try:
        go = lambda p: bool(P.candidates(Db(), who(p), "card", "", "", surface="feed"))
        assert go(ADULT) and not any(go(p) for p in MINORS); row.segment = {}; assert go({}) and go(ADULT)
    finally: PS.settings, P.effective, P._zone_ok = keep
CASES = [house_promotions_for_adults, who_gets_them, unreadable_in_the_database, interests_count_only_then, the_preferences, adults_only]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
