"""A street run from the first tap to the door (shop_street.py), through the addresses people use: three homes, one store, one home calls its order off, one gets money back. Once the store brings it, once our driver."""
import json, os
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_street as ST
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_bookings_all import me
from tests.test_shop_drivers import driver
from tests.test_shop_orders import buy, do, ok, photo, put, shop      # noqa: F401
from tests.test_shop_street import FEE, cost, join, row, shift, url
from tests.test_v6 import u

pytestmark = pytest.mark.usefixtures("dated"); PART = -(-FEE // 3)
def note(name, v):
    """The whole answers for a person who wants to read them: STREET_WALK=file."""
    if f := os.environ.get("STREET_WALK"): open(f, "a").write(f"## {name}\n{json.dumps(v, ensure_ascii=False)}\n")

@pytest.mark.parametrize("ours", [False, True], ids=["store_brings", "our_driver"])
def test_three_homes_to_the_door(shop, monkeypatch, ours):      # noqa: F811
    assert ST.PART == "shopStreetFee"; x = shop; c = x.c; monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr("app.location_gate.allowed", lambda db, u: True)
    for f in (ST.PART, *(("shopDrivers", "trust", "trustVault") if ours else ())): monkeypatch.setitem(BASE["features"], f, True)
    third = u(c, "u4"); people = {"A": x.buyer, "B": x.other, "C": third}; ids = {n: me(c, h) for n, h in people.items()}
    with SessionLocal() as db:
        db.get(M.User, ids["C"]).profile = {**(db.get(M.User, ids["C"]).profile or {}), "birthDate": "1990-01-01"}
        f = S.ShopFeeRule(kind="delivery", rule={"kind": "delivery", "amount": FEE, "gstBps": 0, "on": True, "scope": {"store": [x.sid]}}, from_at=1, by_id="t"); db.add(f); r = db.get(M.KV, ("shop", "settings")); was = dict(r.value) if r else None
        db.merge(M.KV(ns="shop", key="settings", value={**(was or {}), "streetOurs": int(ours)})); db.commit(); fid = f.id
    began = M.now_ms()
    try:
        ok(c.patch(f"/shop/stores/{x.sid}", headers=x.seller, json={"settings": {"streetRun": True}, "selfDelivery": not ours})); home = {}
        for n, h in people.items():
            home[n] = ok(c.post("/shop/addresses", headers=h, json={"label": "Street", "name": f"Home {n}", "phone": "9876543210", "text": f"{n} house, Lake Street", "pin": "560001", "lat": 12.98, "lng": 77.6}))["id"]
            ok(put(x, x.dal, 1, h)); ok(c.put("/shop/cart", headers=h, json={"addressId": home[n], "ways": {x.sid: "standard"}})); assert cost(x, h) == FEE; v = join(x, h, home[n])
        assert v["homes"] == 3; shift(x, close=-1000); o = {}
        for n, h in people.items(): assert cost(x, h) == PART; o[n] = buy(x, h); assert o[n]["total"] == 8000 + PART
        note("cart and order of A", o["A"]); part = {n: v["parts"][0]["id"] for n, v in o.items()}
        store = lambda n: next(i for i in ok(c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller))["items"] if i["id"] == part[n])      # noqa: E731
        assert len({store(n)["street"]["run"] for n in o}) == 1 and store("A")["street"]["orders"] == 3; note("store, list", store("A"))
        # home C calls it off: the two others pay what they were told
        ok(c.post(f"/shop/orders/{o['C']['id']}/parts/{part['C']}/cancel", headers=third, json={"why": "Not at home"})); assert [ok(c.get(f"/shop/orders/{o[n]['id']}", headers=people[n]))["total"] for n in "AB"] == [8000 + PART] * 2 and store("A")["street"]["orders"] == 2      # nobody waits for the third parcel
        assert cost(x, third) == 0 and ok(put(x, x.dal, 1, third)) and cost(x, third) == PART      # until the run ends C may order again with its part
        if ours: uid = me(c, u(c, "u2")); d = u(c, "u2"); driver(uid, lat=12.97, lng=77.59, pin="560001", km=15); ok(c.post("/me/driver/online", headers=d, json={"on": True}))
        for n in "AB":
            h = people[n]; do(x, part[n], "accept"); do(x, part[n], "packed", media=[photo(c, x.seller)]); mine = ok(c.get(f"/shop/orders/{o[n]['id']}", headers=h))["parts"][0]
            if ours:
                j = next(i for i in ok(c.post("/me/driver/jobs", headers=d, json={}))["free"] if i["from"] == "Selvi Foods"); note(f"driver, offer {n}", j); assert "house" not in str(j) and j["street"] == store(n)["street"]
                t = ok(c.post(f"/shop-jobs/{j['id']}/take", headers=d)); note(f"driver, taken {n}", t); assert t["street"] == j["street"]; ok(c.post(f"/shop-jobs/{j['id']}/step", headers=d, json={"to": "picked"})); code = ok(c.get(f"/shop/orders/{o[n]['id']}", headers=h))["parts"][0]["doorCode"]
                ok(c.post(f"/shop-jobs/{j['id']}/step", headers=d, json={"to": "at_door"})); ok(c.post(f"/shop-jobs/{j['id']}/step", headers=d, json={"to": "delivered", "code": code, "cashPaise": 8000 + PART}))
            else: note(f"store, card {n}", do(x, part[n], "picked_up")); do(x, part[n], "delivered", code=mine["doorCode"])
            b = ok(c.get(f"/shop/orders/{o[n]['id']}/bill", headers=h)); note(f"bill {n}", b); assert sum(p["total"] for p in b["papers"]) == 8000 + PART and ok(c.get(f"/shop/orders/{o[n]['id']}", headers=h))["parts"][0]["state"] == "delivered"
        # home B gets money back for its product: the others and the number of homes don't move
        ln = ok(c.get(f"/shop/orders/{o['B']['id']}", headers=people["B"]))["parts"][0]["lines"][0]["id"]; ok(c.post(f"/shop/orders/{o['B']['id']}/parts/{part['B']}/problem", headers=people["B"], json={"what": "damaged", "want": "money", "lineId": ln}))
        pr = ok(c.get(f"/shop/stores/{x.sid}/orders/{part['B']}", headers=x.seller))["problems"][0]; ok(c.post(f"/shop/stores/{x.sid}/orders/{part['B']}/problem/{pr['id']}/answer", headers=x.seller, json={"text": "Sorry", "agree": True}))
        b = ok(c.get(f"/shop/orders/{o['B']['id']}/bill", headers=people["B"])); note("bill B after money back", b); back = sum(p["total"] for p in b["papers"] if p["credit"]); note("money back", back); assert back in (8000, 8000 + PART)
        with SessionLocal() as db:
            for n in "ABC":
                s = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == part[n])); note(f"money of the store, {n}", {"amount": s.amount, "state": s.state, "sums": s.sums} if s else None)
            note("notices", [(k_, n.title, n.body) for k_, i in {**ids, "store": me(c, x.seller)}.items() for n in db.scalars(select(M.Notice).where(M.Notice.user_id == i, M.Notice.kind == "orders").order_by(M.Notice.at.desc()).limit(9))])
        with SessionLocal() as db: told = [n.title for n in db.scalars(select(M.Notice).where(M.Notice.user_id == ids["A"], M.Notice.kind == "orders", M.Notice.at >= began))]; assert told.count("On the way") == told.count("Delivered") == 1      # once, also when a driver brings it
        shift(x, close=-2000, end=-1000); assert cost(x, third) == FEE      # over: the usual fee again
        assert len(row(x)["runs"]) == 1 and c.get(url(x), headers=third, params={"addressId": home["C"]}).json()["phase"] == "none"
    finally:
        with SessionLocal() as db:
            db.get(S.ShopFeeRule, fid).until_at = 2; r = db.get(M.KV, ("shop", "settings"))
            if was is None: db.delete(r)
            else: r.value = was
            if r := db.get(M.KV, (ST.NS, x.sid)): db.delete(r)
            db.commit()
