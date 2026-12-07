"""Gates that need an adult need a KNOWN adult: no date of birth is not "adult". And what an under-18 watches isn't kept or used."""
import datetime as dt
import pathlib
import re
import pytest
from types import SimpleNamespace as N
from fastapi import HTTPException
from sqlalchemy import select
from app import adult as A, main, models as M

Y = dt.date.today().year
def birthday(age, days=0): t = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date(); return (dt.date(t.year - age, t.month, min(t.day, 28)) + dt.timedelta(days=days)).isoformat()
ADULT = [{"birthDate": "1995-01-01"}, {"birthDate": "1995-01-01", "teen": False}, {"birthDate": birthday(18, -3)}]
NOT = [{}, None, {"teen": False}, {"birthDate": None}, {"birthDate": ""}, {"birthDate": "x"}, {"birthDate": 1995}, {"birthDate": "1995-13-01"}, {"birthDate": f"{Y + 1}-01-01"}, {"birthDate": "1800-01-01"}, {"teen": True}, {"birthDate": "1995-01-01", "teen": True}, {"birthDate": birthday(18, 5)}, {"birthDate": birthday(15), "teen": True}, {"birthDate": birthday(15)}]
def put(S, uid, profile):
    with S() as db: db.get(M.User, uid).profile = profile; db.commit()
def who_is_known(S):
    for p in ADULT: assert A.is_known_adult(N(profile=p)), p
    for p in NOT: assert not A.is_known_adult(N(profile=p)), p
    assert not A.is_known_adult(None)
def the_words(S):
    for p in ADULT: A.need_adult(N(profile=p), "No")
    for p, more in ((None, True), ({}, True), ({"birthDate": "x"}, True), ({"teen": True}, False), ({"birthDate": birthday(15)}, False)):
        with pytest.raises(HTTPException) as e: A.need_adult(N(profile=p), "No")
        assert e.value.status_code == 403 and (A.ADD in e.value.detail) is more, p
        with pytest.raises(HTTPException) as e: A.need_adult(N(profile=p), "No", "them")
        assert "date of birth" not in e.value.detail and "under" not in e.value.detail      # somebody else's age isn't told
def set_(S, uid, b):
    with S() as db:
        try: return A.set_birth(A.BirthIn(birthDate=b), db.get(M.User, uid), db)
        except HTTPException as e: db.rollback(); return e.status_code
def it_is_set_once(S):
    put(S, "u4", {"chat_bio": "kept"}); assert set_(S, "u4", "1990-02-02") == {"birthDate": "1990-02-02", "canSet": False, "knownAdult": True}
    for b in ("1990-02-02", "1980-01-01", birthday(15)): assert set_(S, "u4", b) == 409
    with S() as db: p = db.get(M.User, "u4").profile; assert p["birthDate"] == "1990-02-02" and p["teen"] is False and p["chat_bio"] == "kept" and not p.get("social_private")
def a_teen_stays_one(S):
    # Sign-up is 18+ on this base (safety.minAge default 18, min 18), so a 15-year-old's date is refused and nothing is saved (was: saved as a teen, when minAge was 13).
    put(S, "u4", {}); assert set_(S, "u4", birthday(15)) == 403
    with S() as db: assert db.get(M.User, "u4").profile == {}
    put(S, "u4", {"birthDate": birthday(15), "teen": True}); assert set_(S, "u4", "1990-01-01") == 409   # an account already known to be a teen can't make itself an adult
    put(S, "u4", {"teen": True}); assert set_(S, "u4", "1990-01-01") == 409      # marked, without a date: not by oneself
def what_is_refused_leaves_nothing(S):
    for b, code in (("1990-13-01", 400), (f"{Y + 1}-01-01", 400), ("1800-01-01", 400), (birthday(9), 403)):
        put(S, "u4", {}); assert set_(S, "u4", b) == code
        with S() as db: assert db.get(M.User, "u4").profile == {}
    assert set_(S, "u4", "1990-01-01")["knownAdult"] is True      # and the right one afterwards
def a_profile_save_can_not_write_it(S):
    from app import routes_identity as I
    assert not {"birthDate", "teen"} & set(I.ProfilePatch.model_fields)
def a_real_gate(S):
    from app import routes_advertisers as R, routes_money, routes_pro_profile as PP
    keep, keep_open = routes_money.gate, R.drafts_open; routes_money.gate = lambda *a: None
    R.drafts_open = lambda *a: None      # the ads / payments switches (OFF by default) answer 403 first; this case is about the age gate behind them
    def go():
        with S() as db:
            try: return bool(PP._adult(db.get(M.User, "u4"))), R.create_account(R.AdvIn(**{k: v for k, v in (("businessName", "Shop"), ("legalName", "Shop Ltd"), ("email", "s@example.com"), ("category", "retail"), ("country", "IN"), ("gstin", None), ("phone", "9876543210"), ("address", "12 Main Road, Coimbatore 641001")) if k in R.AdvIn.model_fields}), db.get(M.User, "u4"), db) and 200
            except HTTPException as e: db.rollback(); return bool(PP._adult(db.get(M.User, "u4"))), e.status_code
    try:
        for p in ({}, {"teen": True}, {"birthDate": birthday(15)}): put(S, "u4", p); assert go() == (False, 403), p
        put(S, "u4", {"birthDate": "1990-01-01"}); assert go() == (True, 200)
    finally: routes_money.gate, R.drafts_open = keep, keep_open
def teens_are_not_profiled(S):
    from app import ranking as RK, routes_signals as SG, routes_ranking as RR
    from app.models_signals import PostView
    for p, kept in (({}, True), ({"birthDate": "1990-01-01"}, True), ({"teen": True}, False)):
        put(S, "u4", p)
        with S() as db:
            u = db.get(M.User, "u4"); u.settings = {"personalization": {"activity": True, "crossModule": True}}; db.commit(); r = RK.personalization(u); assert (r["activity"], r["crossModule"], bool(r.get("locked"))) == (kept, kept, not kept)
            for body in ({"activity": True}, {"crossModule": True}):
                try: RR.put_personalization(RR.PersonalizationIn(**body), u, db); code = 200
                except HTTPException as e: code = e.status_code
                assert code == (200 if kept else 403)
            if not kept: assert SG.record(db, u, [SG.ViewItem(postId="p1", watchMs=900, completed=True)]) == {"recorded": 0, "ignored": 1} and db.scalar(select(PostView).where(PostView.viewer_id == "u4")) is None
            if not kept: assert RR.put_personalization(RR.PersonalizationIn(activity=False), u, db)["activity"] is False
CASES = [who_is_known, the_words, it_is_set_once, a_teen_stays_one, what_is_refused_leaves_nothing, a_profile_save_can_not_write_it, a_real_gate, teens_are_not_profiled]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

# A gate that only asks "is a teen?" lets everybody through whose age nobody knows. Those that do it on purpose: they protect teens, they don't need an adult.
ON_PURPOSE = {"adult.py", "routes_advertisers.py", "routes_earn.py", "routes_signals.py"}
def loose():
    root = pathlib.Path(main.__file__).parent
    return sorted({f"{p.name}: {l.strip()[:90]}" for p in root.rglob("*.py") for l in p.read_text().split("\n") if re.search(r'get\("teen"\)\s*: raise', l)})
def test_no_gate_takes_an_unknown_age_for_an_adult():
    assert [x for x in loose() if x.split(":")[0] not in ON_PURPOSE] == []
    root = pathlib.Path(main.__file__).parent
    asks = {p.name: p.read_text().count("need_adult(") + p.read_text().count("is_known_adult(") for p in root.glob("*.py")}
    for f, n in (("routes_advertisers.py", 2), ("routes_leadforms.py", 1), ("spark_boost.py", 1), ("payouts.py", 1), ("plan_extras.py", 1), ("routes_live.py", 3), ("routes_earn.py", 3), ("routes_shoptags.py", 1), ("routes_ad_creatives.py", 1), ("routes_account_mode.py", 1), ("routes_pro_profile.py", 2), ("routes_org.py", 1), ("routes_brand_enquiry.py", 3), ("promotions.py", 1), ("monetize_eligibility.py", 1)): assert asks[f] >= n, (f, asks[f])
