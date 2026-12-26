"""Banners of the shop: places, bookings (two people, one place), staff's yes, what a person sees, own choice, results."""
import datetime as dt, io, sys, types
import pytest
from PIL import Image
from sqlalchemy import delete, select
from app import models as M, models_shop as S, promotions as P, shop_banners as N
from app.brands import Brand
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_shop_links import ids, on

R = "checked for the test"; DESK = "/admin/shop/desks/"
def day(n: int) -> str: return (dt.datetime.now(N.IST) + dt.timedelta(days=n)).strftime("%Y-%m-%d")
def pic(client, h) -> str:
    f = io.BytesIO(); Image.new("RGB", (60, 30), "red").save(f, "PNG"); r = client.post("/media", files={"file": ("a.png", f.getvalue(), "image/png")}, headers=h); assert r.status_code == 200, r.text; return r.json()["url"].split("?")[0]
def act(client, h, desk, rid, action, code=200, **v):
    if action == "yes" and "seen" not in v: v["seen"] = next((x.get("seen") for x in client.get(f"{DESK}{desk}/{rid}", headers=h).json().get("actions") or [] if x["key"] == "yes"), None)
    r = client.post(f"{DESK}{desk}/{rid}", json={"action": action, "reason": R, "values": v}, headers=h); assert r.status_code == code, r.text; return r.json()
def body(client, h, key, slot="home_top", area="TN:dharmapuri", start=0, **k):
    c = {"title": "New oak chairs", "text": "Come and sit", "button": "See them", "media": pic(client, h), **k.pop("creative", {})}; return {"slot": slot, "area": area, "start": day(start), "unit": "day", "count": 2, "key": f"key-{key}-long", "creative": c, **k}
def see(client, h, page="home", **q): return client.get("/shop/banners", params={"page": page, "state": "TN", "pin": "636701", **q}, headers=h).json()["places"]

@pytest.fixture
def arjun(client): 
    with SessionLocal() as db: e = db.get(M.User, "u2").email
    return login(client, e)

@pytest.fixture
def money(monkeypatch):
    """Stands in for vibeloop5's file: a price, and a list of what was given back."""
    m = types.ModuleType("app.shop_banner_money"); m.gone, m.plan = [], False
    m.quote = lambda db, st, **k: {"price": 1000, "gst": 180, "total": 0 if m.plan else 1180, "inPlan": m.plan, "why": None, "lines": []}
    m.use = lambda db, b: None; m.back = lambda db, b, why: m.gone.append(b.id)
    import app; monkeypatch.setitem(sys.modules, "app.shop_banner_money", m); monkeypatch.setattr(app, "shop_banner_money", m, raising=False); return m

@pytest.fixture
def shop(client, riya, arjun, admin, monkeypatch):
    on(monkeypatch, "shopFeatured", "shopDrivers"); a, b = ids(client, riya, arjun)
    with SessionLocal() as db:
        x = [S.ShopStore(owner_id=o, name=n, state="open", kind="home", state_code="TN", district="TN:dharmapuri") for o, n in ((a, "Oak corner"), (b, "Teak house"))]; db.add_all(x); db.commit(); sid = [s.id for s in x]
    act(client, admin, "banner-places", "home_top", "edit", most=1); act(client, admin, "banner-places", "home_top", "on")
    yield sid
    with SessionLocal() as db:
        br = list(db.scalars(select(Brand.id).where(Brand.slug.in_([f"shop-{s}" for s in sid] + ["own-shop-test"])))); pr = list(db.scalars(select(P.Promotion.id).where(P.Promotion.brand_id.in_(br))))
        db.execute(delete(N.B).where(N.B.store_id.in_(sid))); db.execute(delete(P.PromotionEvent).where(P.PromotionEvent.promotion_id.in_(pr))); db.execute(delete(P.PromotionVersion).where(P.PromotionVersion.promotion_id.in_(pr)))
        db.execute(delete(P.Promotion).where(P.Promotion.id.in_(pr))); db.execute(delete(Brand).where(Brand.id.in_(br))); db.execute(delete(M.KV).where((M.KV.ns == N.MINE) | ((M.KV.ns == "shop") & (M.KV.key == "banner_places")) | (M.KV.ns == "shopbannerlock")))
        from app.promo_settings import _save, settings
        now = settings(db); _save(db, {**now, "places": {**now["places"], **{x: False for x in N.PAGES.values()}}})
        db.execute(delete(S.ShopStore).where(S.ShopStore.id.in_(sid))); db.commit()

def run(client, admin, h, sid, key, **k) -> str:
    r = client.post(f"/shop/stores/{sid}/banners", json=body(client, h, key, **k), headers=h); assert r.status_code == 200, r.text; bid = r.json()["id"]
    with SessionLocal() as db: N.paid(db, bid, f"pay-{key}"); db.commit()
    act(client, admin, "banner-waiting", bid, "yes"); return bid

def test_off_means_nothing(client, riya, admin, shop, money, monkeypatch):
    run(client, admin, riya, shop[0], "off"); assert see(client, riya)
    monkeypatch.setitem(BASE["features"], "shopFeatured", False); assert see(client, riya) == []
    assert client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "off2"), headers=riya).status_code == 404 and client.get(f"/shop/stores/{shop[0]}/banners", headers=riya).status_code == 200
    monkeypatch.setitem(BASE["features"], "shopFeatured", True); act(client, admin, "banner-places", "home_top", "off"); assert see(client, riya) == []

def test_no_price_no_booking(client, riya, shop, monkeypatch):
    monkeypatch.setattr(N, "_money", lambda: None); r = client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "np"), headers=riya); assert r.status_code == 409 and "no price" in r.json()["detail"]
    x = client.get(f"/shop/stores/{shop[0]}/banners/places", params={"area": "IN", "start": day(0)}, headers=riya).json()["items"]; assert [i["id"] for i in x] == ["home_top"] and x[0]["quote"]["total"] is None and x[0]["free"] == 1

def test_the_first_paid_one_gets_the_place(client, riya, arjun, admin, shop, money):
    a = client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "one"), headers=riya).json(); b = client.post(f"/shop/stores/{shop[1]}/banners", json=body(client, arjun, "two", area="TN", start=1), headers=arjun).json(); assert a["state"] == b["state"] == "paying"
    assert client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "one"), headers=riya).json()["id"] == a["id"]
    with SessionLocal() as db:
        assert N.paid(db, b["id"], "p2").state == "waiting"; db.commit(); assert N.paid(db, a["id"], "p1").state == "full"; db.commit(); assert N.paid(db, a["id"], "p1").state == "full"; db.commit()
    assert money.gone == [a["id"]]
    r = client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "three"), headers=riya); assert r.status_code == 409 and r.json()["detail"]["code"] == "full"
    assert client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "four", area="KL"), headers=riya).status_code == 200      # another state is free

def test_two_pay_in_the_same_second(client, riya, arjun, shop, money):
    from concurrent.futures import ThreadPoolExecutor
    got = [client.post(f"/shop/stores/{s}/banners", json=body(client, h, f"race{i}"), headers=h).json()["id"] for i, (s, h) in enumerate(zip(shop, (riya, arjun)))]
    def pay(x):
        with SessionLocal() as db: r = N.paid(db, x, x).state; db.commit(); return r
    with ThreadPoolExecutor(2) as ex: assert sorted(ex.map(pay, got)) == ["full", "waiting"]

def test_a_person_says_yes_then_it_is_seen(client, riya, arjun, admin, shop, money):
    r = client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "yes", creative={"text": "The cheapest chairs"}), headers=riya).json()
    with SessionLocal() as db: N.paid(db, r["id"], "p"); db.commit()
    assert see(client, arjun) == []; row = client.get(DESK + "banner-waiting", headers=admin).json(); assert row["tabs"][0] == ["today", "Today, 1"] and "proof?" in row["rows"][0]["cells"][4]
    assert client.get(DESK + "banner-waiting", headers=arjun).status_code == 403
    act(client, admin, "banner-waiting", r["id"], "yes"); p = see(client, arjun); i = p[0]["items"][0]; assert i["sponsored"] and i["brand"]["name"] == "Oak corner" and shop[0] in i["cta"]["deepLink"] and i["why"]
    assert see(client, arjun, state="KL", pin="695001") == []; n = client.get(f"/shop/stores/{shop[0]}/banners", headers=riya).json()["items"][0]; assert n["state"] == "running" and n["orders"] == 0
    assert client.get(DESK + "banner-calendar", headers=admin).json()["calendar"][0]["bars"][0]["id"] == r["id"] and client.get(DESK + "banner-results", headers=admin).json()["rows"]
    c = client.put(f"/shop/stores/{shop[0]}/banners/{r['id']}/creative", json={"title": "Oak tables", "media": pic(client, riya)}, headers=riya).json(); assert c["changeWaits"] and see(client, arjun)[0]["items"][0]["title"] == "New oak chairs"
    act(client, admin, "banner-waiting", r["id"], "yes"); assert see(client, arjun)[0]["items"][0]["title"] == "Oak tables"
    assert client.post(f"/shop/stores/{shop[0]}/banners/{r['id']}/stop", headers=riya).json()["state"] == "stopped" and see(client, arjun) == []

def test_no_gives_the_money_back(client, riya, admin, shop, money):
    r = client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "no"), headers=riya).json()
    with SessionLocal() as db: N.paid(db, r["id"], "p"); db.commit()
    act(client, admin, "banner-waiting", r["id"], "no"); assert money.gone == [r["id"]]; act(client, admin, "banner-waiting", r["id"], "yes", 409)

def test_days_over_before_anybody_looked(client, riya, shop, money):
    r = client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "late"), headers=riya).json()
    with SessionLocal() as db:
        N.paid(db, r["id"], "p"); db.get(N.B, r["id"]).until_at = M.now_ms() - 1; db.commit(); assert N.sweep(db) == 1 and db.get(N.B, r["id"]).state == "refused"
    assert money.gone == [r["id"]]

def test_not_another_stores(client, riya, arjun, shop, money):
    r = client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "mine"), headers=riya).json(); b = body(client, arjun, "their")
    assert client.post(f"/shop/stores/{shop[0]}/banners", json=b, headers=arjun).status_code == 404 and client.post(f"/shop/stores/{shop[1]}/banners/{r['id']}/cancel", headers=arjun).status_code == 404
    b["creative"]["media"] = pic(client, riya); assert client.post(f"/shop/stores/{shop[1]}/banners", json=b, headers=arjun).status_code in (400, 403, 404)      # somebody else's picture
    assert client.post(f"/shop/stores/{shop[0]}/banners/{r['id']}/cancel", headers=riya).json()["state"] == "cancelled"
    for slot in ("open_full", "driver_home", "foot", "side", "none"): assert client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, f"s-{slot}", slot=slot), headers=riya).status_code == 404, slot
    for bad in ({"area": "XX"}, {"area": "TN:nowhere"}, {"start": -3}, {"start": 400}, {"count": 99}): assert client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, "bad", **bad), headers=riya).status_code == 400, bad

def test_rules_of_a_place(client, admin, shop):
    act(client, admin, "banner-places", "open_full", "edit", 400, perDay=2); act(client, admin, "banner-places", "open_full", "edit", 400, who="store"); act(client, admin, "banner-places", "between", "edit", 400, every=2)
    act(client, admin, "banner-places", "new", "make", name="Second row", page="home", size="wide", pos=2); x = [r for r in client.get(DESK + "banner-places", headers=admin).json()["rows"] if r["cells"][0] == "Second row"]; assert x and x[0]["on"] is False
    act(client, admin, "banner-places", x[0]["id"], "remove"); assert "Second row" not in client.get(DESK + "banner-places", headers=admin).text

def test_free_counts_the_fullest_day_and_corner():
    s = {"most": 2}; mk = lambda area, f, u, kind=None, words=(): N.B(id=f"{area}{f}{kind}{words}", slot_id="x", area=area, from_at=f, until_at=u, kind_id=kind, words=list(words))      # noqa: E731
    def left(rows, kind=None, words=(), area="TN", f=0, u=10):
        class Db: scalars = staticmethod(lambda q: rows)
        return N.free(Db, s, "x", kind, list(words), area, f, u)
    assert left([mk("TN:a", 0, 5), mk("TN:b", 0, 5)]) == 1 and left([mk("IN", 0, 5), mk("TN:b", 3, 5)]) == 0 and left([mk("IN", 0, 5), mk("TN:b", 5, 8)]) == 1
    assert left([mk("TN", 0, 5, "sofa"), mk("TN", 0, 5, "bed")], "sofa") == 1 and left([mk("TN", 0, 5, None, ["chair"])], None, ["table"]) == 2 and left([mk("KL", 0, 5)]) == 2
    f = N.midnight("2027-01-31"); assert N.until(f, "month", 1) == N.midnight("2027-02-28") and N.until(f, "month", 12) == N.midnight("2028-01-31")

def test_own_choice(client, riya, arjun, admin, shop, money):
    run(client, admin, riya, shop[0], "pick", creative={"moving": True}); i = see(client, arjun)[0]["items"][0]; assert i["moving"] and not i["plays"]
    me = client.put("/shop/banners/me", json={"moving": False, "hide": i["brand"]["id"]}, headers=arjun).json(); assert me["hidden"] == [{"id": i["brand"]["id"], "name": "Oak corner"}] and see(client, arjun) == [] and see(client, riya)
    client.put("/shop/banners/me", json={"show": i["brand"]["id"]}, headers=arjun); assert see(client, arjun)[0]["items"][0]["moving"] is False and client.get("/shop/banners/me", headers=riya).json()["picked"] is False

def test_seen_so_many_times_a_day(client, riya, arjun, admin, shop, money):
    run(client, admin, riya, shop[0], "cap"); act(client, admin, "banner-places", "home_top", "edit", perDay=3); assert [bool(see(client, arjun)) for _ in range(4)] == [True, True, True, False]

def test_a_blocked_or_closed_store_is_not_shown(client, riya, arjun, admin, shop, money):
    run(client, admin, riya, shop[0], "closed")
    with SessionLocal() as db: db.get(S.ShopStore, shop[0]).state = "paused"; db.commit()
    assert see(client, arjun) == []


def test_a_store_downloads_its_own_numbers(client, riya, arjun, shop, money):
    sid = shop["sid"][0] if isinstance(shop, dict) else shop[0]
    r = client.post(f"/shop/stores/{sid}/banners", json=body(client, riya, "rep", creative={"title": "=1+1 chairs"}), headers=riya); assert r.status_code == 200, r.text
    for f, start in (("csv", b"\xef\xbb\xbf"), ("pdf", b"%PDF"), ("xlsx", b"PK")):
        x = client.get(f"/shop/stores/{sid}/banners/report?format={f}", headers=riya); assert x.status_code == 200 and x.content.startswith(start), x.text[:200]
        if f == "csv": assert "'=1+1 chairs" in x.text and ",0.00," in x.text      # not paid yet: no money in the report
    assert client.get(f"/shop/stores/{sid}/banners/report", headers=arjun).status_code in (403, 404)


def test_with_the_real_prices(client, riya, admin, shop, monkeypatch):
    """vibeloop5's shop_banner_money, not a stand-in: a price from the desk, the payment, the money back, and a package."""
    from app import gst, shop_banner_money as BM
    monkeypatch.setattr(gst, "on", lambda db: True)      # our GST number is in: only then is GST added
    from app.models_recon import Refund as RF
    def price(**v): r = client.post("/admin/shop/desks/banner-prices/new", headers=admin, json={"action": "add", "reason": R, "values": v}); assert r.status_code == 200, r.text; return r.json().get("id")
    sid = shop[0]; url = f"/shop/stores/{sid}/banners"; get = lambda **q: client.get(url + "/places", params={"area": "TN:dharmapuri", "start": day(1), **q}, headers=riya).json()["items"]      # noqa: E731
    assert get()[0]["quote"]["total"] is None; price(unit="day", amount=10000, gstBps=1800, gstOnTop=True); assert get(unit="day", count=2)[0]["quote"]["total"] == 23600 and get(unit="own", count=3)[0]["quote"]["total"] == 35400
    def book(key, **k): r = client.post(url, json=body(client, riya, key, start=1, **k), headers=riya); assert r.status_code == 200, r.text; return r.json()
    def pay(bid, oid):
        with SessionLocal() as db:
            b = db.get(N.B, bid); o = M.Order(id=f"{oid}{bid}"[:40], user_id=b.person_id, kind="shop_banner", ref_id=bid, amount=b.quote["total"], provider="sandbox", provider_ref=f"sbx_{oid}{bid}", status="paid", paid_at=M.now_ms()); db.add(o); db.flush(); BM.on_paid(db, o); db.commit(); return b.state, b.pay_state, b.pay_order_id
    def backs(bid):
        with SessionLocal() as db: return sorted(x.amount for x in db.scalars(select(RF).where(RF.order_id.in_(select(M.Order.id).where(M.Order.ref_id == bid)))))
    a, b, c = book("r1"), book("r2"), book("r3"); assert a["price"] == 23600 and a["mayCancel"]
    assert pay(a["id"], "a") [:2] == ("waiting", "paid") and pay(a["id"], "z")[0] == "waiting" and backs(a["id"]) == [23600]      # paid twice: the second comes back
    assert pay(b["id"], "b")[:2] == ("full", "back_all") and backs(b["id"]) == [23600]
    assert client.post(f"{url}/{c['id']}/pay", headers=riya).status_code == 409 and client.post(f"{url}/{c['id']}/cancel", headers=riya).json()["state"] == "cancelled" and pay(c["id"], "c")[:2] == ("cancelled", "back_all") and backs(c["id"]) == [23600]
    act(client, admin, "banner-waiting", a["id"], "yes"); x = client.get(url, headers=riya).json()["items"]; assert next(i for i in x if i["id"] == a["id"])["mayCancel"] is False      # the admin set no hours: no
    assert client.post(f"{url}/{a['id']}/cancel", headers=riya).status_code == 409 and client.post(f"{url}/{a['id']}/stop", headers=riya).json()["back"] == 0
    pk = price(unit="pack", amount=50000, name="Start", days=5); q = get(unit="pack", package=pk); assert q[0]["quote"]["total"] == 50000
    d = book("r5", unit="pack", package=pk); assert round((d["until"] - d["from"]) / N.DAY) == 5 and d["price"] == 50000; assert client.post(url, json=body(client, riya, "r6", unit="pack", package="none"), headers=riya).status_code == 404

def test_yes_is_only_for_what_staff_looked_at(client, riya, admin, shop, money):
    sid = shop[0]; b = client.post(f"/shop/stores/{sid}/banners", json=body(client, riya, "swap"), headers=riya).json()["id"]
    with SessionLocal() as db: N.paid(db, b, "pay-swap"); db.commit()
    look = lambda: next(x["seen"] for x in client.get(f"{DESK}banner-waiting/{b}", headers=admin).json()["actions"] if x["key"] == "yes")      # noqa: E731
    new = lambda t: client.put(f"/shop/stores/{sid}/banners/{b}/creative", json={**body(client, riya, "x")["creative"], "title": t}, headers=riya).status_code      # noqa: E731
    old = look(); assert new("Something else") == 200
    act(client, admin, "banner-waiting", b, "yes", 409, seen=old); act(client, admin, "banner-waiting", b, "yes", 409, seen=None); act(client, admin, "banner-waiting", b, "yes", seen=look())
    assert new("A third one") == 200; mid = look(); assert new("A fourth one") == 200      # a running banner: the waiting change counts
    act(client, admin, "banner-waiting", b, "yes", 409, seen=mid); act(client, admin, "banner-waiting", b, "yes", seen=look())

NEW = {"store_page": "store", "book_top": "book", "lift_home": "lift", "store_desk": "desk"}
def test_new_places_start_off_and_three_are_ours(client, riya, admin, shop, money, monkeypatch):
    on(monkeypatch, "lift"); own = {k for k, p in NEW.items() if p in N.OWN_PAGES}; assert own == {"store_page", "lift_home", "store_desk"}
    with SessionLocal() as db: every = N.slots(db)
    for slot, page in NEW.items():
        assert every[slot]["on"] is False and N.PAGES[page] in P.SHOP_SURFACES and len(N.PAGES[page]) <= 16 and see(client, riya, page) == []
        if slot in own: act(client, admin, "banner-places", slot, "edit", 400, who="store")
        assert client.post(f"/shop/stores/{shop[0]}/banners", json=body(client, riya, f"n-{slot}", slot=slot), headers=riya).status_code == 404, slot      # off, or never for sale

def test_no_banner_while_a_lift_runs(client, riya):
    from app.models_lift import LiftOrder as L
    with SessionLocal() as db:
        me = client.get("/me", headers=riya).json()["id"]; u = db.get(M.User, me); assert not N._lift_runs(db, u, "lift")
        o = L(number="LT-BAN-1", key="ban-1", person_id=me, service="lift", from_name="A", to_name="B", km=3, state="asking", begin_at=M.now_ms(), end_at=M.now_ms() + 1); db.add(o); db.flush()
        assert N._lift_runs(db, u, "lift") and not N._lift_runs(db, u, "driver"); o.driver_id = me; db.flush(); assert N._lift_runs(db, u, "driver"); o.state = "done"; db.flush(); assert not N._lift_runs(db, u, "lift"); db.rollback()
