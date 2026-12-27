"""More doors of money switches (27 Dec): the ones whose own test never named them, or never opened them."""
import pytest
from app import models as M, models_ads as A
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok, put, buy, do  # noqa: F401

F = BASE["features"]

@pytest.fixture
def sw(monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); return lambda k, v: monkeypatch.setitem(F, k, v)


def test_ad_balance_is_given_once_after_a_yes_and_never_from_a_credit_line(client, admin, riya, sw):
    from app.routes_ad_billing import profile
    from app.routes_advertisers import wallet
    with SessionLocal() as db:
        for i, o in (("adv_g1", "usr_riya"), ("adv_g2", "u5")): db.merge(A.Advertiser(id=i, owner_id=o, business_name=i, email=f"{i}@demo.vibeloop.app", category="food"))
        db.flush(); db.merge(A.AdWalletEntry(advertiser_id="adv_g1", kind="topup", amount=1000, idem="door-gift")); db.commit()
    def bal():
        with SessionLocal() as db: return wallet(db, "adv_g1"), wallet(db, "adv_g2")
    ask = lambda n, h=riya: client.post("/business/ads/gifts", headers=h, json={"to": "adv_g2", "amount": n})      # noqa: E731
    sw("adCreditGift", False); sw("rivalBlock", False); assert ask(400).status_code == 404 and client.get("/ads/rivals?q=adv", headers=riya).status_code == 404
    sw("adCreditGift", True); g = ok(ask(400)); assert g["status"] == "waiting" and bal() == (1000, 0)      # asked: nothing moved yet
    yes = lambda i, h=admin: client.post(f"/admin/ads/gifts/{i}", headers=h, json={"yes": True, "reason": "checked"})      # noqa: E731
    assert yes(g["id"], riya).status_code == 403 and bal() == (1000, 0)
    ok(yes(g["id"])); assert bal() == (600, 400) and yes(g["id"]).status_code == 404 and bal() == (600, 400)      # a second yes moves nothing
    with SessionLocal() as db: p = profile(db, "adv_g1"); p.credit_limit = 50_000; db.commit()
    assert ask(700).status_code == 400      # more than was paid in: a credit line is not theirs to give
    h = ok(ask(500))["id"]
    with SessionLocal() as db: db.get(A.Advertiser, "adv_g2").owner_id = "usr_admin"; db.commit()
    assert yes(h).status_code == 403 and bal() == (600, 400)      # their own business: somebody else decides


def test_the_gst_month_counts_what_was_delivered_and_is_for_the_store(shop, sw):  # noqa: F811
    x = shop; month = __import__("app.near_base", fromlist=["today"]).today()[:7]; url = f"/shop/stores/{x.sid}/gst-month?month={month}"
    sw("bizGstMonth", False); assert x.c.get(url, headers=x.seller).status_code == 404
    sw("bizGstMonth", True)
    assert ok(x.c.get(url, headers=x.seller))["rates"] == [] and x.c.get(url, headers=x.buyer).status_code in (403, 404)
    ok(put(x, x.rice, 2)); buy(x); assert ok(x.c.get(url, headers=x.seller))["rates"] == []      # ordered is not sold
    from app import models_shop as S
    with SessionLocal() as db:
        p = db.query(S.ShopOrderPart).filter_by(store_id=x.sid).first(); p.state = "delivered"
        for l in db.query(S.ShopOrderLine).filter_by(part_id=p.id): l.gst_bps = 500
        db.commit()
    r = ok(x.c.get(url, headers=x.seller)); assert r["rates"] == [{"ratePct": 5.0, "taxable": 9523, "gst": 477, "lines": 1}] and r["total"] == {"taxable": 9523, "gst": 477}


def test_every_part_a_store_asks_for_is_known_to_the_shop(shop, sw):  # noqa: F811
    """A part that isn't in the shop's own list is answered no everywhere: the switch would do nothing."""
    from app import biz_money as BM, shop_admin as SA
    x = shop; assert set(BM.PARTS) <= set(SA.PARTS)
    for k, p in (("bizMorning", "morning"), ("bizClosing", "closing")):
        url = f"/shop/stores/{x.sid}/{p}"; sw(k, False); assert x.c.get(url, headers=x.seller).status_code == 404; sw(k, True); ok(x.c.get(url, headers=x.seller)); assert x.c.get(url, headers=x.buyer).status_code in (403, 404)
    url = f"/shop/stores/{x.sid}/khata/u1/remind"; sw("shopKhata", True); sw("bizKhataNudge", False); assert x.c.post(url, headers=x.seller).status_code == 404
    sw("bizKhataNudge", True); assert x.c.post(url, headers=x.seller).status_code == 409      # open, and nothing is owed
    with SessionLocal() as db: db.merge(M.KV(ns="shop_khata", key=x.sid, value={"u1": [{"amount": 25000}]})); db.commit()
    assert ok(x.c.post(url, headers=x.seller))["open"] == 25000 and x.c.post(url, headers=x.seller).status_code == 429      # once in three days


def test_one_switch_answers_of_other_money_parts(client, sw):
    """planLengths, planAgreed, planGrace, planTransfer, payMatch, payStatuses, savedPay, shopSettle, rewardSkin, rjiPricesLimits, productReviews: each asks its own name and no other."""
    from app import money_match, money_sending, more_chat, pay_standing, plan_give, plan_terms, r78_rewards, rji_limits, routes_reviews
    me = lambda db: db.get(M.User, "usr_riya")      # noqa: E731
    asks = {"planLengths": lambda db: plan_terms.on(db), "planAgreed": lambda db: plan_terms.on(db, "planAgreed"), "planGrace": lambda db: plan_terms.on(db, "planGrace"), "planTransfer": lambda db: plan_give.on(db, me(db)),
            "payMatch": money_match.on, "payStatuses": pay_standing.on, "shopSettle": money_sending.live, "rjiPricesLimits": lambda db: rji_limits.on(db, me(db)), "productReviews": lambda db: routes_reviews.review_on(db, me(db), "product")}
    for k in ("reviews", "money", "store", "shop", "rji", *asks): sw(k, True)
    for k, f in asks.items():
        with SessionLocal() as db: assert f(db) is True, k
        sw(k, False)
        with SessionLocal() as db: assert f(db) is False and [j for j, g in asks.items() if j != k and g(db) is not True] == [], k
        sw(k, True)
    assert r78_rewards.TYPE_KEY["skin"] == "rewardSkin" and F["rewardSkin"] is False and F["savedPay"] is False and more_chat
