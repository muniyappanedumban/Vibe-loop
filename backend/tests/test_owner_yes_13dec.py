"""Owner 13 Dec (a) partner regions, (b) live customer payments, and 41 decisions #32 Campaign Mirror."""
import pytest
from sqlalchemy import select
from app import models as M, pay_live as P, promotions as PR, routes_onetap_orders as R
from app.brands import Brand
from app.db import SessionLocal
from app.routes_integrations import get_config
from app.routes_money import usable
from tests.test_admin_roles import as_role


@pytest.fixture(autouse=True)
def no_env(monkeypatch):
    for g in P.ENV.values():
        for v in g.values(): monkeypatch.delenv(v, raising=False)

def keys(c, admin, kid): return c.put("/admin/integrations", json={"razorpay": {"keyId": kid, "keySecret": "sekret-value", "webhookSecret": "w"}}, headers=admin)
def can():
    with SessionLocal() as db: return usable(db, "razorpay")


def test_live_keys_take_nothing_until_the_owner_allows(client, admin, monkeypatch):
    keys(client, admin, "rzp_test_x"); assert can()
    keys(client, admin, "rzp_live_x"); assert not can()                       # the page still says "test": the key decides
    r = client.get("/admin/money/live", headers=admin); g = r.json()["gateways"][0]
    assert r.json()["live"] is False and (g["set"], g["mode"], g["source"]) == (True, "live", "admin") and "sekret" not in r.text and "rzp_live" not in r.text
    fin = as_role(client, "finance_admin")
    assert client.put("/admin/money/live", json={"on": True}, headers=fin).status_code == 403 and not can()
    # every step first (owner, 16 Dec): one missing step keeps it shut
    put = lambda b, h=admin: client.put("/admin/money/live/steps", json=b, headers=h); shut = lambda: client.put("/admin/money/live", json={"on": True}, headers=admin)      # noqa: E731
    r = shut(); assert r.status_code == 409 and "accountant" in r.json()["detail"] and "bank account" in r.json()["detail"] and not can()
    from tests.test_company_account import set_account; set_account(client, admin); client.put("/admin/company/account/gateways", json={"gateway": "razorpay", "last4": "4321", "yes": True}, headers=admin)
    assert put({"approved": {"gateway": "razorpay", "yes": True}}, fin).status_code == 200; put({"accountant": {"name": "A. Rao", "date": "2026-12-16", "ok": True}}); assert shut().status_code == 409
    put({"trial": {"gateway": "razorpay", "reference": "pay_123", "amount": 100, "ok": True}}); assert "not tested" in shut().json()["detail"]
    monkeypatch.setattr("app.providers.razorpay.test", lambda cfg: {"ok": True, "message": "ok"}); client.post("/admin/integrations/razorpay/test", headers=admin)
    s = client.get("/admin/money/live", headers=admin); assert s.json()["ready"] and s.json()["gateways"][0]["missing"] == [] and "sekret" not in s.text
    keys(client, admin, "rzp_live_y"); assert shut().status_code == 409      # new keys: the old test says nothing about them
    client.post("/admin/integrations/razorpay/test", headers=admin); assert shut().status_code == 200 and can()
    assert client.put("/admin/money/live", json={"on": False}, headers=fin).status_code == 200 and not can()


def test_server_secrets_win_whole_or_not_at_all(client, admin, monkeypatch):
    keys(client, admin, "rzp_test_stored"); monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_env")
    with SessionLocal() as db: assert get_config(db, "razorpay")["keyId"] == "rzp_test_stored"      # no secret beside it: not used
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "s2")
    with SessionLocal() as db: assert get_config(db, "razorpay")["keyId"] == "rzp_test_env"
    g = client.get("/admin/money/live", headers=admin).json()["gateways"][0]; assert g["source"] == "server" and g["webhookSet"] is False


def test_a_partner_is_open_only_in_its_states(client, admin, riya, monkeypatch):
    monkeypatch.setattr(R, "on", lambda db, u, app: True)
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: db.get(M.User, uid).state = "TN"; db.commit()
    apps = lambda: {a["app"] for a in client.get("/onetap/status", headers=riya).json()["apps"]}      # noqa: E731
    assert apps() == {"food", "ride"}
    put = lambda app, st, h=admin: client.put(f"/admin/onetap/{app}/areas", json={"states": st, "reason": "launch area"}, headers=h).status_code      # noqa: E731
    assert put("ride", ["KL"]) == 200 and apps() == {"food"}
    assert client.post("/onetap/ride/quote", json={"from": {"lat": 11, "lng": 78}, "to": {"lat": 11.1, "lng": 78}}, headers=riya).status_code in (404, 422)
    assert put("ride", ["kl", "tn"]) == 200 and apps() == {"food", "ride"}
    assert put("ride", ["XX"]) == 400 and put("food", [], riya) in (401, 403)
    with SessionLocal() as db: db.merge(M.KV(ns="onetap", key="areas", value="?")); db.commit()
    assert apps() == set()                                                    # unreadable: open nowhere


def test_campaign_mirror(client, admin, monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    get = lambda: client.get("/public/promos/web")      # noqa: E731
    assert get().status_code == 404                                           # OFF by default
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "campaignMirror", True); cache.clear()
    assert get().json() == {"item": None}
    with SessionLocal() as db:
        who = db.scalar(select(M.User)); bid = db.scalar(select(Brand.id).where(Brand.status == "active"))
        if not bid: b = Brand(name="Shop", slug="shop-mirror", ownership="external", status="active"); db.add(b); db.flush(); bid = b.id
        p = PR.Promotion(created_by=who.id, created_handle=who.handle); PR._apply(p, PR.PromotionIn(brandId=bid, title="Hello web", klass="commercial", format="card", surfaces=["home", "web"], cta={"label": "See", "url": "https://shop.example/x"}), who)
        p.brand_id = bid; p.status = "live"; db.add(p); db.commit(); pid = p.id
    i = get().json()["item"]; assert i["id"] == pid and i["label"].startswith("Sponsored · ") and i["cta"]["url"] == "https://shop.example/x"
    def change(**k):
        with SessionLocal() as db:
            for f, v in k.items(): setattr(db.get(PR.Promotion, pid), f, v)
            db.commit()
    for k, bad, good in (("surfaces", ["home"], ["web"]), ("zone", {"states": ["TN"]}, {}), ("segment", {"adultsOnly": True}, {}), ("segment", {"includeTeens": False}, {}),
                         ("skippable", False, True), ("cta", {"label": "Open", "deepLink": "vibeloop://open/x"}, None), ("status", "paused", "live")):
        change(**{k: bad}); assert get().json()["item"] is None, (k, bad)
        change(**{k: good}); assert get().json()["item"], k
    client.post("/admin/promotions/kill", json={"reason": "stop everything"}, headers=admin); assert get().json()["item"] is None
