"""More ways to get points, and points for bringing a friend: once each, only after it was finished, inside the admin's places, limits and dates."""
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_loyalty as SL, shop_rewards as RW
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_food import Brought
from tests.test_shop_orders import ok, put, shop  # noqa: F401  shop is the fixture
from tests.test_shop_reviews import got

MORE = {"visit": 10, "home": 0, "lift": 4, "parcel": 0, "waitHours": 1, "places": [], "plans": {}, "campaigns": [], "least": 0, "mostUse": 0, "mostMonth": 0, "friend": {"on": True, "by": 50, "friend": 20, "days": 30, "least": 0, "month": 5}}

@pytest.fixture
def x(shop, monkeypatch):  # noqa: F811
    for f in ("shopRewards", "shopLoyalty", "moreRewards", "friendRewards", "inviteAttribution"): monkeypatch.setitem(BASE["features"], f, True)
    from app.cache import cache; cache.clear()
    ok(shop.c.put("/admin/shop/loyalty", headers=shop.admin, json={"on": True, "per100": 10, "cap": 100, "days": 30, "worth": 100})); ok(shop.c.put(f"/shop/stores/{shop.sid}/loyalty", headers=shop.seller, json={"on": True})); rule(shop)
    with SessionLocal() as db: shop.uid = db.scalar(select(S.ShopAddress.user_id).order_by(S.ShopAddress.at)); shop.uid2 = db.scalar(select(S.ShopAddress.user_id).where(S.ShopAddress.user_id != shop.uid))
    run(M.now_ms() - 5 * SL.DAY); return shop
def rule(x, **k): return ok(x.c.put("/admin/shop/rewards", headers=x.admin, json={**MORE, **k}))
def run(since=None):
    from app.kvutil import kv_put
    with SessionLocal() as db:
        if since: kv_put(db, SL.NS, "until", {"until": since}); db.commit(); return
        return RW.sweep(db)
def lines(uid):
    with SessionLocal() as db: return {(t.key.split(":")[0], t.points) for t in db.scalars(select(S.ShopPointLine).where(S.ShopPointLine.user_id == uid))}
def visit(x, uid=None, key="k1", ago=2):
    with SessionLocal() as db: db.add(S.ShopBooking(store_id=x.sid, user_id=uid or x.uid, key=key, what="Table", from_at=1, until_at=2, people=2, state="came", state_at=M.now_ms() - ago * 3_600_000, data={})); db.commit()
def invite(x, by, new):
    from app.invite_links import BY
    with SessionLocal() as db: db.add(M.KV(ns=BY, key=new, value={"by": by, "at": M.now_ms()})); db.get(M.User, new).created_at = M.now_ms() - SL.DAY; db.commit()

def phones(x, one, two):
    """Which phone each of them signed in from: the test client is one device for everybody."""
    with SessionLocal() as db:
        for uid, d in ((x.uid, one), (x.uid2, two)):
            for a in db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == uid)): a.device_id = d
        db.commit()

def test_a_visit_gives_points_once_and_only_after_the_wait(x):
    visit(x); visit(x, key="k2", ago=0); assert run() == 1 and run() == 0 and lines(x.uid) == {("earn", 10)}
    run(M.now_ms() - 5 * SL.DAY); assert run() == 0      # the same time looked at twice: nothing twice

def test_places_and_campaigns(x):
    now = M.now_ms(); assert x.c.put("/admin/shop/rewards", headers=x.admin, json={**MORE, "places": ["ZZ"]}).status_code == 400
    rule(x, campaigns=[{"name": "Pongal", "fromAt": now - 1000, "untilAt": now + SL.DAY, "percent": 50, "services": ["visit"], "places": []}, {"name": "Later", "fromAt": now + SL.DAY, "untilAt": now + 2 * SL.DAY, "percent": 500}]); visit(x); run(); assert lines(x.uid) == {("earn", 15)}
    with SessionLocal() as db: st = db.get(S.ShopStore, x.sid).state_code
    rule(x, places=["TN" if st != "TN" else "KL"]); visit(x, key="k3", ago=1.5); run(M.now_ms() - 5 * SL.DAY); run(); assert lines(x.uid) == {("earn", 15)}

def test_a_friend_counts_once_and_never_the_same_phone(x):
    invite(x, x.uid2, x.uid); phones(x, "phone-1", "phone-2"); visit(x); visit(x, key="k2"); run()
    with SessionLocal() as db: assert [(b.state, b.why) for b in db.scalars(select(Brought))] == [("done", "")]
    assert ("friend", 50) in lines(x.uid2) and ("friend", 20) in lines(x.uid)
    f = ok(x.c.get("/shop/points/friends", headers=x.other)); assert f["got"] == 50 and "id" not in str(f.keys())
    run(M.now_ms() - 5 * SL.DAY); run()
    with SessionLocal() as db: assert [b.state for b in db.scalars(select(Brought))] == ["done"]

def test_the_same_phone_waits_for_a_person(x):
    invite(x, x.uid2, x.uid); phones(x, "same-phone-1", "same-phone-1")
    visit(x); run(); assert not any(k == "friend" for k, _ in lines(x.uid2)); d = ok(x.c.get("/admin/shop/desks/friends", headers=x.admin))["rows"]; assert d[0]["cells"][3] == "Both used the same phone"
    for _ in range(2): r = x.c.post(f"/admin/shop/desks/friends/{d[0]['id']}", headers=x.admin, json={"action": "give", "reason": "a family phone"})
    assert r.status_code == 409 and ("friend", 50) in lines(x.uid2) and len(ok(x.c.get("/admin/shop/desks/points-book?tab=friends", headers=x.admin))["rows"]) == 2

def test_limits_when_using_and_used_points_end_with_the_earned(x):
    with SessionLocal() as db: db.add(S.ShopPointLine(user_id=x.uid, name="a", points=30, key="t:1", ends_at=M.now_ms() + SL.DAY, at=M.now_ms())); db.add(S.ShopPointLine(user_id=x.uid, name="b", points=30, key="t:2", ends_at=M.now_ms() + 9 * SL.DAY, at=M.now_ms())); db.commit()
    rule(x, least=5, mostUse=40, mostMonth=45); use = lambda n: x.c.post("/shop/points/spend", headers=x.buyer, json={"storeId": x.sid, "points": n})      # noqa: E731
    assert use(3).status_code == 409 and use(41).status_code == 409; ok(use(40)); assert use(6).status_code == 409
    with SessionLocal() as db:
        left = SL.balance(db, x.uid); out = [(t.points, t.ends_at) for t in db.scalars(select(S.ShopPointLine).where(S.ShopPointLine.user_id == x.uid, S.ShopPointLine.points < 0).order_by(S.ShopPointLine.ends_at))]
        assert sum(p for p, _ in out) == -40 and all(e for _, e in out) and out[0][0] == -30 and left == SL.balance(db, x.uid)

def test_money_back_takes_the_points_back_once(x):
    ok(put(x, x.dal, 2)); p = got(x, x.rice, x.buyer); assert lines(x.uid) == {("earn", 20)}      # Rs 210: 10 for each full hundred
    with SessionLocal() as db: db.add(S.ShopProblem(part_id=p, buyer_id=x.uid, what="wrong", want="money", state="agreed")); db.commit()
    run(); run(); assert lines(x.uid) == {("earn", 20), ("back", -20)}

def test_leaving_and_off(x, monkeypatch):
    invite(x, x.uid2, x.uid); visit(x); run()
    with SessionLocal() as db: RW.erase(db, x.uid); db.commit(); b = db.scalar(select(Brought)); assert b.user_id is None and b.by_id == x.uid2
    for f in ("moreRewards", "friendRewards"): monkeypatch.setitem(BASE["features"], f, False)
    visit(x, key="k9"); assert run() == 0 and x.c.get("/shop/points/friends", headers=x.buyer).status_code == 404
