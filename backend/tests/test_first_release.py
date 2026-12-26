"""FIRST_RELEASE: no ads, 15+, minors only with consent, whatever the admin settings say."""
from datetime import date, datetime
import pytest
from fastapi import HTTPException
from app import first_release as F, models as M, ratelimit, routes_trust as T
from app.activity import IST
from app.db import SessionLocal
from tests.test_trust_safety import cfg

def born(age: int, days: int = 0) -> str:
    """Today's date `age` years ago, plus days (1 = the birthday is tomorrow). 29 February: 1 March in other years, when the age changes."""
    t = datetime.now(IST).date()      # India's day, as routes_trust.age_of: a UTC machine is a day behind from 00:00 to 05:30 IST
    try: d = t.replace(year=t.year - age)
    except ValueError: d = date(t.year - age, 3, 1)
    return date.fromordinal(d.toordinal() + days).isoformat()
def reg(client, h, b): return client.post("/auth/register", json={"handle": h, "name": "Xy", "email": f"{h}@ex.com", **({"birthDate": b} if b else {})})

@pytest.fixture()
def release(monkeypatch): monkeypatch.setenv("FIRST_RELEASE", "1"); monkeypatch.setenv("NO_ADS", "1")

@pytest.mark.parametrize("v,on", [(None, False), ("", False), ("0", False), (" 0 ", False), ("1", True), ("true", True), ("off", True)])
def test_anything_but_empty_or_zero_is_on_each_on_its_own(monkeypatch, v, on):
    for k, ask, other in (("FIRST_RELEASE", F.on, F.no_ads), ("NO_ADS", F.no_ads, F.on)):
        for x in ("FIRST_RELEASE", "NO_ADS"): monkeypatch.delenv(x, raising=False)
        if v is not None: monkeypatch.setenv(k, v)
        assert ask() is on and other() is False
@pytest.mark.parametrize("low", [13, 15, 17])
def test_the_floor_is_18_also_without_the_release_and_with_an_older_saved_value(client, monkeypatch, low):
    monkeypatch.delenv("FIRST_RELEASE", raising=False); real = T.ua
    monkeypatch.setattr(T, "ua", lambda db, k, *a: low if k == "safety.minAge" else real(db, k, *a))
    for i, b in enumerate((born(13), born(15), born(17), born(18, 1))): assert reg(client, f"young{i}", b).status_code == 403
    assert reg(client, "adult18x", born(18)).status_code == 200
def test_the_admin_cant_go_below_18():
    from app.user_app import BY_PATH, check_value
    s = BY_PATH["safety.minAge"]; assert s["default"] == 18 and check_value(s, 17) and not check_value(s, 18) and not check_value(s, 21)
def test_no_country_layer_goes_below_18(client, monkeypatch):
    from app import config_resolver as R
    monkeypatch.delenv("FIRST_RELEASE", raising=False); real = R.resolve
    monkeypatch.setattr(R, "resolve", lambda *a, **k: (lambda c: {**c, "safety": {**c["safety"], "minAge": 13}})(real(*a, **k))); assert reg(client, "layer17", born(17)).status_code == 403
def test_a_higher_age_of_the_admin_counts(client, admin, monkeypatch):
    monkeypatch.delenv("FIRST_RELEASE", raising=False); cfg(client, admin, {"safety": {"minAge": 21}}); assert reg(client, "age20", born(20)).status_code == 403 and reg(client, "age21", born(21)).status_code == 200
def test_the_date_is_asked_also_when_the_gate_is_switched_off(client, admin, release):
    cfg(client, admin, {"safety": {"ageGate": False}})
    assert reg(client, "nodate", None).status_code == 400 and reg(client, "kid14", born(14)).status_code == 403
    r = reg(client, "teen17", born(17)); assert r.status_code == 403 and "18" in r.json()["detail"]
    assert reg(client, "adult18", born(18, -1)).status_code == 200
    with SessionLocal() as db: assert not db.query(M.User).filter(M.User.handle.in_(["@nodate", "@kid14", "@teen17"])).count()
def test_the_day_before_the_birthday_is_too_young(client, release): assert reg(client, "almost18", born(18, 1)).status_code == 403
def test_the_old_password_sign_up_is_closed(client, release):
    r = client.post("/auth/signup", json={"email": "old@ex.com", "password": "Aa1aaaaaa", "name": "Old", "handle": "oldone"}); assert r.status_code == 403
    with SessionLocal() as db: assert not db.query(M.User).filter_by(email="old@ex.com").count()

def test_a_minor_needs_consent_whatever_the_settings_say(client, admin, riya, release):
    cfg(client, admin, {"safety": {"parentalConsent": False}})
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "teen": True}; db.commit()
        with pytest.raises(HTTPException) as e: T.consent_block(db, u)
        assert e.value.status_code == 403
    assert client.get("/me/guardian-consent", headers=riya).json()["required"] is True
    with SessionLocal() as db:
        db.merge(M.KV(ns="guardian", key="usr_riya", value={"status": "granted"})); db.commit(); T.consent_block(db, db.get(M.User, "usr_riya"))

def test_no_ads_whatever_the_settings_say(client, admin, riya, release):
    assert client.put("/admin/promotions/settings", json={"enabled": True}, headers=admin).status_code == 200
    with SessionLocal() as db:
        db.add(M.Ad(id="ad_x", title="Buy", url="https://a.test/x", sponsor="S", places=["feed", "explore"], active=True))
        db.add(M.Promo(id="pr_x", title="P", kind="card", placement=["feed"], target={"global": True}, active=True, by="x"))
        db.merge(M.KV(ns="ads", key="slabs", value={k: {"enabled": True, "places": ["feed", "explore"], "frequency": 8} for k in ("starter", "rising", "pro")})); db.merge(M.KV(ns="boost", key="settings", value={"enabled": True})); db.commit()
    for p in ("feed", "explore", "flicks", "blinks", "chat_list"): assert client.get(f"/ads/slot?place={p}", headers=riya).json() == {"ad": None, "slab": None}, p
    assert client.get("/promos?country=IN", headers=riya).json() == []
    for s in ("home", "explore", "launch", "feed", "flicks", "blinks", "web"): assert client.get(f"/promos/slot?surface={s}", headers=riya).json()["item"] is None
    for m in ("glow", "hush"): assert client.get(f"/inapp/messages?screen=Home&module={m}", headers=riya).json() == []
    assert client.get("/apps/family", headers=riya).json() == {"enabled": False, "items": []}
    from app import promo_settings as P, spark_boost as B
    with SessionLocal() as db: assert B.settings(db)["enabled"] is True and not B.delivering(db) and P.settings(db)["enabled"] is True and not P.live(db) and P.public(db)["enabled"] is False
    assert client.get("/boosts/quote?budget=20000", headers=riya).json()["enabled"] is False
    r = client.post("/boosts", json={"targetKind": "post", "targetId": "p1", "budget": 20000, "days": 1, "multiplier": 1.2}, headers=riya); assert r.status_code == 403 and "turned off" in r.json()["detail"]
def test_the_same_ad_shows_without_the_release(client, riya, monkeypatch):
    """So the case above isn't green only because nothing could be shown anyway."""
    monkeypatch.delenv("NO_ADS", raising=False); from app import routes_ads as A
    monkeypatch.setattr(A, "feature_on", lambda db, u, k: True)
    with SessionLocal() as db:
        db.add(M.Ad(id="ad_x", title="Buy", url="https://a.test/x", sponsor="S", places=["feed"], active=True))
        db.merge(M.KV(ns="ads", key="slabs", value={k: {"enabled": True, "places": ["feed"], "frequency": 8} for k in ("starter", "rising", "pro")})); db.commit()
    assert client.get("/ads/slot?place=feed", headers=riya).json()["ad"] is not None
    monkeypatch.setenv("NO_ADS", "1"); assert client.get("/ads/slot?place=feed", headers=riya).json()["ad"] is None

@pytest.mark.parametrize("env,off", [("NO_PAYMENTS", lambda c: [c["features"].get(k) for k in F.MONEY]), ("NO_HEALTH", lambda c: [c["addons"]["hush"][k] for k in F.HEALTH]), ("NO_LIFEREEL", lambda c: [c["features"]["lifeReel"]])])
def test_the_resolved_config_says_off_for_everybody_and_the_cache_isnt_changed(client, admin, monkeypatch, env, off):
    from app import config_resolver as R
    assert client.put("/admin/money/settings", json={"money": True, "tips": True, "store": True, "subscriptions": True, "ads": True, "reason": "test setup"}, headers=admin).status_code == 200
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); monkeypatch.delenv(env, raising=False); assert any(off(R.resolve(db, u)))
        monkeypatch.setenv(env, "1")
        for who in (u, None):
            for n in (True, False): assert not any(off(R.resolve(db, who, narrow=n)))
        monkeypatch.delenv(env); assert any(off(R.resolve(db, u)))
def test_the_money_flags_are_all_of_them():
    from app.routes_money import FLAGS
    assert set(FLAGS) <= set(F.MONEY) and set(F.MONEY) - set(FLAGS) == {"payouts", "paidLoops", "playBilling"}
def test_no_order_and_no_payout(client, admin, riya, monkeypatch):
    from app import payouts as PO, routes_money as RM
    monkeypatch.setenv("NO_PAYMENTS", "1")
    with SessionLocal() as db:
        n = db.query(M.Order).count(), db.query(M.Payout).count(); u = db.get(M.User, "usr_riya")
        for kind in ("tip", "gift", "membership", "subscription", "product", "coaching", "ad_topup"):
            with pytest.raises(HTTPException) as e: RM.create_order(db, u, kind=kind, ref_id="x", creator_id=None, amount=5000, currency="INR", provider="razorpay", description="d")
            assert e.value.status_code == 403
        with pytest.raises(HTTPException) as e: PO.send_payout("none", PO.SendIn(provider="razorpayx"), db.query(M.User).filter(M.User.role == "owner").first(), db)
        assert e.value.status_code == 403 and (db.query(M.Order).count(), db.query(M.Payout).count()) == n
def test_no_card_and_no_workouts_and_nothing_is_deleted(client, riya, monkeypatch):
    card = {"blood": "O+", "allergies": "none", "meds": "", "notes": "", "contacts": [], "sharedWith": []}
    assert client.put("/addons/b8/emergency", json=card, headers=riya).status_code == 200
    monkeypatch.setenv("NO_HEALTH", "1")
    for r in (client.get("/addons/b8/emergency", headers=riya), client.put("/addons/b8/emergency", json=card, headers=riya), client.delete("/addons/b8/emergency", headers=riya),
              client.get("/addons/b8/emergency/usr_riya", headers=riya), client.get("/addons/b16/convs/cv_weekend/workouts", headers=riya), client.get("/addons/b16/convs/cv_weekend/weather", headers=riya)): assert r.status_code == 403, r.text
    monkeypatch.delenv("NO_HEALTH"); assert client.get("/addons/b8/emergency", headers=riya).json()["card"]["blood"] == "O+"

def test_the_health_list_is_made_of_real_switches():
    from app.user_app import BY_PATH
    assert all(BY_PATH[f"addons.hush.{k}"]["type"] == "bool" for k in F.HEALTH) and len(F.HEALTH) == 5
def test_lifereel_is_off_and_an_old_share_is_closed_but_can_be_deleted(client, riya, monkeypatch):
    monkeypatch.delenv("NO_LIFEREEL", raising=False)
    sid = client.post("/me/lifereel/share", json={"period": "all", "audience": "link"}, headers=riya).json()["id"]
    assert client.get(f"/lifereel/{sid}", headers=riya).status_code == 200
    monkeypatch.setenv("NO_LIFEREEL", "1")
    for r in (client.get(f"/lifereel/{sid}", headers=riya), client.get(f"/lifereel/{sid}.pdf", headers=riya)): assert r.status_code == 404
    assert client.get("/me/lifereel", headers=riya).status_code == 403 and client.delete(f"/me/lifereel/shares/{sid}", headers=riya).status_code == 200
def test_a_child_safety_report_is_urgent_and_first(client, riya):
    from app import routes_speakup as SU
    assert client.post("/speakup", json={"category": "child_safety", "targetType": "none", "details": "somebody is asking children for pictures", "urgent": False}, headers=riya).status_code == 200
    with SessionLocal() as db:
        t = db.query(M.Ticket).filter_by(category="child_safety").one(); assert t.priority == "urgent" and SU.PRIORITY_RANK[t.priority] == 0 and SU.resolve_window(t) == 24 * SU.HOUR

def test_the_page_of_an_earlier_order_isnt_given_out_again(client, riya, monkeypatch):
    with SessionLocal() as db: db.add(M.Order(id="ord_old", user_id="usr_riya", kind="tip", ref_id="u1", creator_id="u1", amount=5000, currency="INR", provider="razorpay", status="created", pay_url="https://pay.test/x")); db.commit()
    from app import routes_money as RM
    def seen():
        with SessionLocal() as db: return RM.order_json(db.get(M.Order, "ord_old"), db)["payUrl"]
    monkeypatch.delenv("NO_PAYMENTS", raising=False)
    assert client.post("/me/orders/ord_old/retry", headers=riya).json()["payUrl"] == "https://pay.test/x" and seen() and client.get("/me/orders/ord_old", headers=riya).json()["canRetry"] is True
    monkeypatch.setenv("NO_PAYMENTS", "1")
    r = client.post("/me/orders/ord_old/retry", headers=riya); assert r.status_code == 403 and "pay.test" not in r.text and seen() is None
    r = client.get("/me/orders/ord_old", headers=riya); assert r.status_code == 200 and r.json()["canRetry"] is False and "pay.test" not in r.text      # it can still be looked at
    for p in ("/me/orders", "/money/me", "/me/billing"):
        assert "pay.test" not in client.get(p, headers=riya).text
def test_the_page_of_an_earlier_renewal_isnt_given_out_again(client, monkeypatch):
    """The route itself. Its other question (the money switch) is answered yes, so that only this one is asked."""
    from types import SimpleNamespace as N
    from app import routes_money as RM, routes_subs as RS
    with SessionLocal() as db:
        db.add(M.Order(id="ord_ren", user_id="usr_riya", kind="subscription", ref_id="x", amount=5000, currency="INR", provider="razorpay", status="created", pay_url="https://pay.test/r")); db.commit()
        monkeypatch.setattr(RM, "gate", lambda *a: None); monkeypatch.setattr(RS, "_mine", lambda db, u: N(plan_id="none", status="past_due", renews_at=0))
        monkeypatch.setattr(RS, "life", lambda db, s: N(pending_plan_id=None, cancel_at_period_end=False, renewal_order_id="ord_ren")); u = db.get(M.User, "usr_riya")
        monkeypatch.delenv("NO_PAYMENTS", raising=False); assert RS.renew(RS.RenewIn(), u, db)["payUrl"] == "https://pay.test/r"
        monkeypatch.setenv("NO_PAYMENTS", "1")
        with pytest.raises(HTTPException) as e: RS.renew(RS.RenewIn(), u, db)
        assert e.value.status_code == 403
def test_the_export_has_no_payment_page(client, riya):
    with SessionLocal() as db: db.add(M.Order(id="ord_exp", user_id="usr_riya", kind="tip", ref_id="u1", creator_id="u1", amount=5000, currency="INR", provider="razorpay", status="created", pay_url="https://pay.test/e")); db.commit()
    r = client.get("/me/export", headers=riya); assert r.status_code == 200 and "ord_exp" in r.text and "pay.test" not in r.text
def test_staff_give_no_boost(client, admin, monkeypatch):
    b = {"targetKind": "post", "targetId": "p1", "impressions": 10, "reason": "featured"}
    monkeypatch.setenv("NO_ADS", "1"); r = client.post("/admin/boosts/award", json=b, headers=admin); assert r.status_code == 403 and "off in this version" in r.json()["detail"]
    monkeypatch.delenv("NO_ADS"); assert "off in this version" not in client.post("/admin/boosts/award", json=b, headers=admin).text

@pytest.mark.parametrize("env", [None, "1"])
def test_every_door_asks_for_18_with_every_switch_off(client, admin, monkeypatch, env):
    monkeypatch.delenv("FIRST_RELEASE", raising=False); cfg(client, admin, {"safety": {"ageGate": False}})
    if env: monkeypatch.setenv("FIRST_RELEASE", env)
    old = lambda h, b: (ratelimit.limiter.reset(), client.post("/auth/signup", json={"email": f"{h}@o.co", "password": "Strong1pass", "name": "Old", "handle": h, **({"birthDate": b} if b else {})}))[1].status_code   # limiter reset: eight sign-ups from one test address would hit 429, not the age check
    for i, b in enumerate((None, "", "2999-01-01", "nonsense", born(15), born(17), born(18, 1))):
        assert reg(client, f"door{i}", b).status_code in (400, 403) and old(f"olddoor{i}", b) in (400, 403, 422), b
    assert reg(client, "dooradult", born(18)).status_code == 200 and old("olddooradult", born(18)) == (403 if env else 200)
    with SessionLocal() as db: assert {u.handle for u in db.query(M.User).filter(M.User.handle.like("%door%"))} == ({"@dooradult"} if env else {"@dooradult", "@olddooradult"})
def test_an_older_lifereel_isnt_sent_while_it_is_off(client, riya, monkeypatch):
    monkeypatch.delenv("NO_LIFEREEL", raising=False)
    sid = client.post("/me/lifereel/share", json={"period": "all"}, headers=riya).json()["id"]
    with SessionLocal() as db: cid = next(c.id for c in db.query(M.Conv) if "usr_riya" in c.members); n = db.query(M.ChatMsg).count()
    monkeypatch.setenv("NO_LIFEREEL", "1"); assert client.post(f"/me/lifereel/shares/{sid}/send", json={"convId": cid}, headers=riya).status_code == 403
    with SessionLocal() as db: assert db.query(M.ChatMsg).count() == n
