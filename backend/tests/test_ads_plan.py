"""Ads Manager by plan (adsManagerPlan, OFF): before a paid tool, for new businesses only, the same in the app and on the website; never in the way of looking or stopping."""
import pytest
from app import ads_plan as AP, models as M, models_ads as A
from app.db import SessionLocal
from tests.test_org import biz
from tests.test_v5 import set_features
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000


@pytest.fixture(autouse=True)
def _fresh(monkeypatch, client, admin):
    from app import config; from app.cache import cache; from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear(); monkeypatch.setitem(BASE["features"], "adsManager", True)
    client.put("/admin/money/settings", json={"money": True, "ads": True, "subscriptions": True, "reason": "test setup"}, headers=admin)

def plan(pid="plan_ads", keys=("ads_manager",), price=10000):
    with SessionLocal() as db:
        db.merge(M.Plan(id=pid, name="Advertiser " + pid, perks=[], period="month", prices={"IN": price}, active=True, sort=9))
        db.merge(M.KV(ns="plans", key=f"meta:{pid}", value={"type": "business"})); db.merge(M.KV(ns="plan_features", key=pid, value={"keys": list(keys)})); db.commit()

def sub(uid, pid="plan_ads", status="active", ends=30 * DAY):
    with SessionLocal() as db:
        s = db.get(M.Subscription, "sub_" + pid) or M.Subscription(id="sub_" + pid, user_id=uid, plan_id=pid, order_id="o_" + pid, status=status, renews_at=0)
        s.status, s.renews_at = status, M.now_ms() + ends; db.add(s); db.commit()

AUD = {"name": "Near us", "targeting": {"states": ["TN"]}}
def tool(client, h): return client.post("/business/audiences", json=AUD, headers=h)
def look(client, h): return client.get("/business/ads-plan", headers=h).json()

def test_off_and_old_businesses_need_nothing(client, admin, riya):
    biz(client, admin, riya); plan(); assert look(client, riya)["open"] and look(client, riya)["why"] == "off"
    set_features(client, admin, adsManagerPlan=True, businessPlans=True)
    d = look(client, riya); assert d["open"] and d["why"] == "before" and d["plans"] == [] and tool(client, riya).status_code != 402

def test_a_new_business_needs_a_plan(client, admin, riya):
    plan(); set_features(client, admin, adsManagerPlan=True, businessPlans=True)
    biz(client, admin, riya); uid = client.get("/me", headers=riya).json()["id"]
    d = look(client, riya); assert not d["open"] and d["owner"] and [p["id"] for p in d["plans"]] == ["plan_ads"] and d["waiting"] is None
    for web in ({}, {"X-Platform": "web"}):      # one answer for the app and the website
        r = tool(client, {**riya, **web}); assert r.status_code == 402 and r.json()["detail"]["code"] == "ads_plan"
    assert client.post("/business/wallet/topup", json={"amount": 100000}, headers=riya).status_code == 402      # no money for ads that can't be made
    for p in ("account", "campaigns", "invoices", "leads", "billing"): assert client.get(f"/business/{p}", headers=riya).status_code == 200, p
    assert client.post("/business/campaigns/none/pause", headers=riya).status_code == 404 and client.post("/business/campaigns/none/cancel", headers=riya).status_code == 404
    sub(uid); d = look(client, riya); assert d["open"] and d["why"] == "plan" and d["until"] > M.now_ms() and tool(client, riya).status_code != 402
    sub(uid, status="past_due"); assert look(client, riya)["open"]      # the plan's days of grace
    sub(uid, status="expired", ends=-DAY); assert not look(client, riya)["open"]
    with SessionLocal() as db:
        from app.entitlements import grant, revoke
        grant(db, uid, "ads_manager", "ord_edition", M.now_ms() + DAY, "edition"); db.commit(); assert AP.state(db, db.query(A.Advertiser).filter_by(owner_id=uid).one())["why"] == "plan"      # an edition that has it
        revoke(db, uid, "ads_manager", "ord_edition"); db.commit()
    assert not look(client, riya)["open"]
    set_features(client, admin, adsManagerPlan=False); assert tool(client, riya).status_code != 402      # nobody stays locked out

def test_free_when_nothing_has_a_price(client, admin, riya):
    set_features(client, admin, adsManagerPlan=True, businessPlans=True); biz(client, admin, riya)
    assert look(client, riya)["why"] == "free" and tool(client, riya).status_code != 402
    plan(price=0); assert look(client, riya)["open"]

def test_nobody_pays_twice(client, admin, riya):
    plan(); plan("plan_big", ("ads_manager", "business_team")); set_features(client, admin, adsManagerPlan=True, businessPlans=True); biz(client, admin, riya)
    uid = client.get("/me", headers=riya).json()["id"]; sub(uid, "plan_big")
    r = client.post("/money/subscribe", json={"planId": "plan_ads"}, headers=riya); assert r.status_code == 409 and "already" in r.json()["detail"]
    with SessionLocal() as db: assert db.query(M.Order).filter_by(user_id=uid, kind="subscription").count() == 0 and AP.covered(db, db.get(M.User, uid), "plan_big") is None

def test_a_payment_that_waits_is_told_in_the_payment_pages_words(client, admin, riya):
    from app import pay_direct as D, pay_words as W
    plan(); set_features(client, admin, adsManagerPlan=True, businessPlans=True); biz(client, admin, riya); uid = client.get("/me", headers=riya).json()["id"]; n = [0]; own = dict(provider=D.PROVIDER, provider_ref=None, pay_url=None)
    def begun(status="created", age=0, utr=None, **k):
        n[0] += 1; oid = f"ord_adswait{n[0]}"
        with SessionLocal() as db:
            db.query(M.Order).filter(M.Order.id.like("ord_adswait%")).delete(synchronize_session=False)
            db.add(M.Order(**{**dict(id=oid, user_id=uid, kind="subscription", ref_id="plan_ads", amount=10000, currency="INR", status=status, provider="razorpay", provider_ref=f"pl_{oid}", pay_url="https://pay.test/x", test_mode=False, at=M.now_ms() - age, note=""), **k}))
            if utr: db.merge(M.KV(ns=D.NS, key=oid, value={"utr": "123456789012", "uid": uid, "amount": 10000, "state": utr, "at": M.now_ms()}))
            db.commit()
        return look(client, riya)["waiting"]
    w = begun(); assert (w["phase"], w["payUrl"], w["amount"], w["canCancel"]) == ("unpaid", "https://pay.test/x", 10000, True)
    for w, phase in ((begun(**own), "unpaid"), (begun(utr="waiting", **own), "utr"), (begun(utr="refused", **own), "utr_refused"), (begun("unknown"), "checking"), (begun("unknown", age=9 * DAY), "unsure")):
        assert (w["phase"], w["title"], w["payUrl"]) == (phase, W.WORDS[phase][0], None) and "{" not in w["say"] and w["canCancel"] == (phase in ("unpaid", "utr_refused")), w      # nothing to open again, and the plan isn't offered a second time meanwhile
    begun(**own); oid = f"ord_adswait{n[0]}"; assert client.post(f"/me/orders/{oid}/cancel", headers=riya, json={}).status_code == 200 and look(client, riya)["waiting"] is None and [p["id"] for p in look(client, riya)["plans"]] == ["plan_ads"]      # cancelled: the plans can be chosen again
    assert begun(age=9 * DAY) is None and begun("failed") is None and begun("paid") is None      # a page that closed isn't in the way of a new payment
    seen = client.get("/me/orders?kind=subscription", headers=riya).json()["orders"]; assert [o["id"] for o in seen if o["id"].startswith("ord_adswait")] == [f"ord_adswait{n[0]}"] and {o["kind"] for o in seen} == {"subscription"}

def test_running_ads_stop_safely_when_the_plan_ends(client, admin, riya):
    plan(); set_features(client, admin, adsManagerPlan=True, businessPlans=True); biz(client, admin, riya); uid = client.get("/me", headers=riya).json()["id"]; sub(uid)
    with SessionLocal() as db:
        a = db.query(A.Advertiser).filter_by(owner_id=uid).one(); w = a.wallet if hasattr(a, "wallet") else None
        for i, st in enumerate(("active", "approved", "draft")): db.add(A.Campaign(id=f"c_{i}", advertiser_id=a.id, name=f"Ad {i}", budget=10000, start_at=M.now_ms() - DAY, end_at=M.now_ms() + DAY, status=st))
        db.commit(); assert AP.stop_ended(db) == 0      # the plan runs
    sub(uid, status="expired", ends=-DAY)
    with SessionLocal() as db:
        assert AP.stop_ended(db) == 2 and AP.stop_ended(db) == 0
        assert [db.get(A.Campaign, f"c_{i}").status for i in range(3)] == ["paused", "paused", "draft"] and db.get(M.KV, ("ad_hold", "c_0")).value["by"] == "plan"
        assert db.query(M.Notice).filter_by(user_id=uid, title="Your ads are paused").count() == 1
        if w is not None: assert db.query(A.Advertiser).filter_by(owner_id=uid).one().wallet == w
    assert look(client, riya)["pausedAds"] == 2 and client.post("/business/campaigns/c_0/resume", headers=riya).status_code == 402
    sub(uid); r = client.post("/business/campaigns/c_0/resume", headers=riya); assert r.status_code != 402 and "our team" not in r.text

def test_the_line_is_drawn_again_after_off(client, admin, riya):
    set_features(client, admin, adsManagerPlan=True, businessPlans=True); plan()
    with SessionLocal() as db: first = AP.since(db); db.commit()
    set_features(client, admin, adsManagerPlan=False); biz(client, admin, riya)
    set_features(client, admin, adsManagerPlan=True); assert look(client, riya)["why"] == "before"      # opened while it was off
    with SessionLocal() as db: assert AP.since(db) >= first

def test_nobody_is_asked_for_a_plan_that_is_not_sold(client, admin, riya, monkeypatch):
    from app import money_pauses
    plan(); set_features(client, admin, adsManagerPlan=True, businessPlans=True); biz(client, admin, riya)
    monkeypatch.setattr(money_pauses, "shown", lambda db, u, kind: False, raising=False); assert look(client, riya)["open"] and tool(client, riya).status_code != 402
    monkeypatch.setattr(money_pauses, "shown", lambda db, u, kind: kind == "subscription", raising=False); assert not look(client, riya)["open"]
