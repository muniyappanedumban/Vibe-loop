"""Gap parts 2, 3, 4, 10 (owner 19 Dec, all OFF): parcel proof, size and value, returns and claims; split orders and part cancels."""
from sqlalchemy import select
from app import models_shop as S, shop_parcels as PC
from app.config_resolver import BASE
from app.db import SessionLocal

from app.models_shop_drivers import ShopJob
import pytest
from tests.test_shop_drivers import go, people  # noqa: F401
from tests.test_shop_parcels import x, price, book, online, KEY  # noqa: F401
from tests.test_shop_orders import shop, ok, put, buy, do  # noqa: F401
from tests.test_v6 import upload_png as photo
pytestmark = pytest.mark.usefixtures("dated")


def _job(x):
    j = x.c.post("/me/driver/jobs", headers=x.d, json={}).json()["free"][0]["id"]; x.c.post(f"/shop-jobs/{j}/take", headers=x.d); return j

def test_off_by_default(client, riya):
    for k in ("parcelProof", "parcelSize", "parcelReturns", "orderSplit"): assert BASE["features"].get(k) is not True, k
    assert client.get("/shop/parcel-rules", headers=riya).json() == {"on": False}
    assert client.post("/shop/parcels/pcx/claim", headers=riya, json={"what": "lost"}).status_code == 404

def test_size_rules_forbidden_and_value(x, admin, monkeypatch):
    assert x.c.put("/admin/shop/parcel-rules", headers=admin, json={"forbidden": ["Fireworks"], "sizePaise": {"small": 1000}}).status_code == 200
    price(); online(x); assert x.c.post("/shop/parcels/ways", headers=x.me, json=x.ask).json()["ways"][0]["pricePaise"] == 4000      # OFF: no size price
    monkeypatch.setitem(BASE["features"], "parcelSize", True)
    r = x.c.get("/shop/parcel-rules", headers=x.me).json(); assert r["on"] and r["forbidden"] == ["fireworks"] and r["sizePaise"] == {"small": 1000}
    assert x.c.post("/shop/parcels/ways", headers=x.me, json=x.ask).json()["ways"][0]["pricePaise"] == 5000
    book(x, 422, what="Fireworks box", pricePaise=5000); book(x, 422, valuePaise=10_000_000, pricePaise=5000)
    p = book(x, valuePaise=200_000, pricePaise=5000); assert p["valuePaise"] == 200_000

def test_proof_pick_code_and_door_photo(x, monkeypatch):
    monkeypatch.setitem(BASE["features"], "parcelProof", True); price(); online(x); p = book(x); code = p["pickCode"]; assert code and len(code) == 4
    j = _job(x); mine = lambda: next(i for i in ok(x.c.post("/me/driver/jobs", headers=x.d, json={}))["running"] if i["id"] == j)      # noqa: E731
    assert mine()["needs"]["handover"] is True and mine()["proof"] == {"photo": False, "done": [], "takenBy": None}      # the driver's page asks for the sender's code
    go(x.c, x.d, j, "picked", 400, cashPaise=4000); go(x.c, x.d, j, "picked", 400, cashPaise=4000, code="0000" if code != "0000" else "1111")
    ok(x.c.post(f"/shop-jobs/{j}/parcel-proof", headers=x.d, json={"stage": "pick", "photo": photo(x.c, x.d)}))
    go(x.c, x.d, j, "picked", cashPaise=4000, code=code); assert x.c.get(f"/shop/parcels/{p['id']}", headers=x.me).json()["pickCode"] is None
    go(x.c, x.d, j, "at_door"); d = x.c.get(f"/shop-jobs/of/{p['id']}", headers=x.me).json()["code"]
    o_ = PC.B.rule; monkeypatch.setattr(PC.B, "rule", lambda db, n, *a, **k: 1 if n == "parcelDropPhoto" else o_(db, n, *a, **k)); go(x.c, x.d, j, "delivered", 422, code=d)
    assert x.c.post(f"/shop-jobs/{j}/parcel-proof", headers=x.me, json={"stage": "drop", "takenBy": "Meena"}).status_code == 404      # only the driver
    ok(x.c.post(f"/shop-jobs/{j}/parcel-proof", headers=x.d, json={"stage": "drop", "photo": photo(x.c, x.d), "takenBy": "Meena"})); go(x.c, x.d, j, "delivered", code=d)
    g = x.c.get(f"/shop/parcels/{p['id']}", headers=x.me).json(); assert g["state"] == "got" and [s["stage"] for s in g["proof"]] == ["pick", "drop"] and g["proof"][1]["takenBy"] == "Meena"

def test_returns_try_again_and_claim(x, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "parcelReturns", True); monkeypatch.setitem(BASE["features"], "parcelSize", True); price(); online(x); p = book(x, valuePaise=50_000); j = _job(x)
    go(x.c, x.d, j, "picked", cashPaise=4000); go(x.c, x.d, j, "at_door")
    with SessionLocal() as db: jj = db.get(ShopJob, j); jj.home = {"rings": 5, "waitUntil": 1}; db.commit()
    ok(x.c.post(f"/shop-jobs/{j}/nobody", headers=x.d, json={"do": "back"})); go(x.c, x.d, j, "came_back")
    g = x.c.get(f"/shop/parcels/{p['id']}", headers=x.me).json(); assert g["state"] == "back" and g["tries"] == 1 and g["canAgain2"]
    a = f"/shop/parcels/{p['id']}/again"; assert x.c.post(a, headers=x.other, json={"day": 1}).status_code == 404
    g = ok(x.c.post(a, headers=x.me, json={"day": 1})); assert g["state"] == "booked"
    with SessionLocal() as db: assert db.get(ShopJob, j).state == "open" and db.get(ShopJob, j).cash_paise == 0
    j = _job(x); go(x.c, x.d, j, "picked"); go(x.c, x.d, j, "at_door"); d = x.c.get(f"/shop-jobs/of/{p['id']}", headers=x.me).json()["code"]; go(x.c, x.d, j, "delivered", code=d)
    c = f"/shop/parcels/{p['id']}/claim"; g = ok(x.c.post(c, headers=x.me, json={"what": "broken", "text": "The box was crushed"})); assert g["claim"]["state"] == "open" and g["claim"]["upToPaise"] == 50_000
    rid = f"{x.uid}:{p['id']}"; o = x.c.get(f"/admin/shop/desks/parcels/{rid}", headers=admin).json(); assert "claim_yes" in [a["key"] for a in o["actions"]]
    assert x.c.post(f"/admin/shop/desks/parcels/{rid}", headers=admin, json={"action": "claim_yes", "reason": "Photo checked", "values": {"paise": 60_000}}).status_code == 422
    ok(x.c.post(f"/admin/shop/desks/parcels/{rid}", headers=admin, json={"action": "claim_yes", "reason": "Photo checked", "values": {"paise": 30_000}}))
    assert x.c.get(f"/shop/parcels/{p['id']}", headers=x.me).json()["claim"]["paise"] == 30_000

def test_split_and_part_cancel(shop, monkeypatch):
    x = shop; ok(put(x, x.rice, 3)); ok(put(x, x.dal, 1)); o = buy(x); p = o["parts"][0]["id"]
    with SessionLocal() as db: lines = {ln.name: ln.id for ln in db.scalars(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == p))}
    cut = f"/shop/orders/{o['id']}/parts/{p}/lines/{lines['Rice']}/cancel"
    assert x.c.post(cut, headers=x.buyer, json={"qty": 1}).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "orderSplit", True)
    r = ok(x.c.post(cut, headers=x.buyer, json={"qty": 1})); assert r["cut"]["paise"] == 5000
    assert x.c.post(f"/shop/orders/{o['id']}/parts/{p}/lines/{lines['Rice']}/cancel", headers=x.buyer, json={"qty": 9}).status_code == 422
    sp = f"/shop/stores/{x.sid}/parts/{p}/split"; assert x.c.post(sp, headers=x.seller, json={"lineIds": list(lines.values()), "why": "Dal comes tomorrow"}).status_code == 409
    s = ok(x.c.post(sp, headers=x.seller, json={"lineIds": [lines["Dal"]], "why": "Dal comes tomorrow"})); assert len(s["ships"]) == 2 and s["ships"][1]["lines"][0]["name"] == "Dal" and s["cut"][0]["qty"] == 1
    assert x.c.post(f"/shop/stores/{x.sid}/parts/{p}/lines/{lines['Dal']}/cancel", headers=x.seller, json={"qty": 1, "why": "x"}).status_code == 422
    assert x.c.get(f"/shop/orders/{o['id']}/parts/{p}/ships", headers=x.seller).status_code == 404
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); assert x.c.post(cut, headers=x.buyer, json={"qty": 1}).status_code == 409

def test_xl_parcels_by_van_or_truck(x, monkeypatch):
    price(); online(x); w = lambda g: x.c.post("/shop/parcels/ways", headers=x.me, json={**x.ask, "grams": g}).json()["ways"][0]["why"]      # noqa: E731
    assert w(300_000) == "Up to 50 kg"      # OFF: as before
    monkeypatch.setitem(BASE["features"], "parcelXL", True)
    assert w(300_000) == "Nobody is free now" and w(1_500_000 // 3) == "Nobody is free now"      # a van, a truck: our two-wheeler can't carry it
    from app import shop_parcels as P2
    assert P2._vehicle(1000, "small", 10) is None

def test_gift_wrap_and_note(shop, monkeypatch):
    x = shop; ok(put(x, x.rice, 1)); o = buy(x); p = o["parts"][0]["id"]; g = f"/shop/orders/{o['id']}/gift"
    assert x.c.put(g, headers=x.buyer, json={"wrap": True}).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "shopGiftWrap", True)
    assert ok(x.c.put(g, headers=x.buyer, json={"wrap": True, "note": "Happy birthday", "hidePrice": True}))["note"] == "Happy birthday"
    assert x.c.get(g, headers=x.seller).status_code == 404
    s = ok(x.c.get(f"/shop/stores/{x.sid}/parts/{p}/gift", headers=x.seller)); assert s["wrap"] and s["hidePrice"]
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); assert x.c.put(g, headers=x.buyer, json={"wrap": False}).status_code == 409
