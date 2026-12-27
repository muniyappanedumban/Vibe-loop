"""Suppliers of a store (owner 27 Dec, audit 38): the old list moves over with its ids, one list with the business page, bills and payments as notes, faults, what they are like from real papers, and an order
suggested from the low list. The orders themselves: test_shop_supply.py."""
import io, threading
import pytest
from sqlalchemy import func, select
from app import models as M, models_food as F, models_shop as S, shop_supply as SU
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import k, ok, shop  # noqa: F401  shop is the fixture

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
@pytest.fixture
def x(shop, monkeypatch, tmp_path):  # noqa: F811
    from app import trust; monkeypatch.setattr(trust, "BLOB_DIR", str(tmp_path / "blobs"))
    for p in ("shopSuppliers", "shopPantry"): monkeypatch.setitem(BASE["features"], p, True)
    shop.u = f"/shop/stores/{shop.sid}"; return shop
def one(x, name="Ravi Traders", **f): return ok(x.c.put(f"{x.u}/suppliers/one", headers=x.seller, json={"name": name, **f}))
def post(x, end, want=200, h=None, **b): return ok(x.c.post(f"{x.u}/{end}", headers=h or x.seller, json={"key": k(), **b}), want)
def item(x, name="Flour", **f): return ok(x.c.post(f"{x.u}/pantry", headers=x.seller, json={"name": name, "unit": "kg", "qty": 0, "key": k(), **f}))
def sku(x, code="DAL1", **f): return ok(x.c.post(f"{x.u}/products", headers=x.seller, json={"name": f"Pack {code}", "price": 14000, "pictures": [x.pic], "key": k(), "sku": code, "stock": 2, **f}))
def both(f):
    gate = threading.Barrier(2, timeout=20); got = []
    def go(): gate.wait(); got.append(f())
    ts = [threading.Thread(target=go) for _ in "ab"]; [t.start() for t in ts]; [t.join() for t in ts]; return got

OLD = {"suppliers": [{"id": "sup_aa11bb22", "name": "Old Mill", "phone": "+919800000001", "note": "Mondays"}],
       "orders": [{"id": "po_0011223344", "key": "old-key-0001", "supplier": "sup_aa11bb22", "state": "open", "at": 1000, "by": "nobody", "lines": [{"sku": "DAL1", "qty": 5, "cost": 9000, "came": 2}], "keys": ["rc-old-0001"]},
                  {"id": "po_5566778899", "key": "old-key-0002", "supplier": "sup_gone0000", "state": "received", "at": 500, "by": "nobody", "lines": [{"sku": "DAL1", "qty": 1, "cost": None, "came": 1}]}]}

def test_the_old_list_moves_over_once_and_nothing_is_lost(x):
    sku(x)
    with SessionLocal() as db: db.merge(M.KV(ns=SU.NS, key=x.sid, value=OLD)); db.commit()
    for r in both(lambda: x.c.get(f"{x.u}/supply", headers=x.seller)):
        d = ok(r); assert [(s["id"], s["phone"], s["note"]) for s in d["suppliers"]] == [("sup_aa11bb22", "+919800000001", "Mondays")] and [o["id"] for o in d["orders"]] == ["po_0011223344", "po_5566778899"]
        o = d["orders"][0]; assert (o["state"], o["at"], o["lines"][0]["came"], o["key"]) == ("open", 1000, 2, "old-key-0001")
    with SessionLocal() as db:
        v = db.get(M.KV, (SU.NS, x.sid)).value; assert v.get("moved") and "98000" not in str(v) and "98000" not in (db.get(F.Supplier, "sup_aa11bb22").phone_enc or "") and db.get(F.Supplier, "sup_gone0000").state == "gone"
    u = f"{x.u}/supply-orders/po_0011223344/receive"      # the old addresses go on, and an old key still counts once
    assert ok(x.c.post(u, headers=x.seller, json={"lines": [{"sku": "DAL1", "qty": 2}], "key": "rc-old-0001"}))["lines"][0]["came"] == 2
    assert ok(x.c.post(u, headers=x.seller, json={"lines": [{"sku": "DAL1", "qty": 3}], "key": k()}))["state"] == "received"
    assert ok(x.c.post(f"{x.u}/supply-orders", headers=x.seller, json={"supplier": "sup_aa11bb22", "lines": [{"sku": "DAL1", "qty": 9}], "key": "old-key-0001"}))["id"] == "po_0011223344"

def test_an_older_phone_wipes_nothing(x):
    a = one(x, person="Ravi", email="ravi@mill.in", address="2 Mill Road", phone="+919800000001", sells=[{"name": "Flour", "price": 4000, "pack": "25 kg sack"}]); assert a["address"] == "2 Mill Road" and a["sells"][0]["pack"] == "25 kg sack"
    r = ok(x.c.put(f"{x.u}/suppliers", headers=x.seller, json={"items": [{"id": a["id"], "name": "Ravi Traders", "phone": "+919800000002", "note": ""}, {"name": "Second"}]}))["suppliers"]; assert r[0]["id"] == a["id"] and r[0]["person"] == "Ravi" and r[0]["address"] == "2 Mill Road" and r[0]["phone"] == "+919800000002" and r[0]["sells"]
    assert x.c.put(f"{x.u}/suppliers/one", headers=x.seller, json={"name": "second"}).status_code == 409 and x.c.put(f"{x.u}/suppliers/one", headers=x.other, json={"name": "Mine"}).status_code == 404
    ok(x.c.put(f"{x.u}/suppliers", headers=x.seller, json={"items": []})); d = ok(x.c.get(f"{x.u}/suppliers/{a['id']}", headers=x.seller)); assert d["gone"] and d["name"] == "Ravi Traders" and ok(x.c.get(f"{x.u}/supply", headers=x.seller))["suppliers"] == []

def test_ingredients_come_in_with_price_and_date(x):
    a, f = one(x), item(x); o = post(x, "supply-orders", supplier=a["id"], lines=[{"item": f["id"], "qty": 5000, "cost": 4000}], due=M.now_ms() + 86_400_000); assert o["lines"][0]["name"] == "Flour" and o["due"]
    b = {"lines": [{"item": f["id"], "qty": 2000, "endsOn": "2099-01-05"}], "key": k()}; u = f"{x.u}/supply-orders/{o['id']}/receive"; assert both(lambda: x.c.post(u, headers=x.seller, json=b).status_code) == [200, 200]
    p = ok(x.c.get(f"{x.u}/pantry/{f['id']}", headers=x.seller)); assert p["qty"] == 2000 and p["price"] == 4000 and [(z["ends"], z["qty"]) for z in p["batches"]] == [("2099-01-05", 2000)]
    assert "more" in x.c.post(u, headers=x.seller, json={"lines": [{"item": f["id"], "qty": 4000}], "key": k()}).json()["detail"]
    g = ok(x.c.get(f"{x.u}/supply/papers?kind=goods", headers=x.seller))["items"]; assert len(g) == 1 and g[0]["amount"] == 8000 and g[0]["ref"] == o["id"]

def test_bills_and_payments_are_notes(x):
    a = one(x); f = ok(x.c.post(f"{x.u}/supply/files", headers=x.seller, files={"file": ("bill.pdf", io.BytesIO(PDF), "application/pdf")}))["file"]
    assert x.c.post(f"{x.u}/supply/files", headers=x.seller, files={"file": ("a.txt", io.BytesIO(b"hello there"), "text/plain")}).status_code == 400
    b = post(x, "supply/bills", supplier=a["id"], number="A-17", day="2026-12-20", amount=100_000, gst=5000, file=f); assert b["file"] and b["open"] == 100_000 and b["gst"] == 5000
    post(x, "supply/bills", 409, supplier=a["id"], number="a-17", day="2026-12-20", amount=1); post(x, "supply/bills", 400, supplier=a["id"], number="A-18", day="2026-12-20", amount=1, file=f)      # the same number; a file that is used already
    r = x.c.get(f"{x.u}/supply/papers/{b['id']}/file", headers=x.seller); assert r.status_code == 200 and r.content == PDF and x.c.get(f"{x.u}/supply/papers/{b['id']}/file", headers=x.other).status_code == 404
    pay = {"supplier": a["id"], "bill": b["id"], "amount": 60_000, "how": "bank", "day": "2026-12-21", "key": k()}; assert len({ok(x.c.post(f"{x.u}/supply/paid", headers=x.seller, json=pay))["id"] for _ in "ab"}) == 1
    assert sorted(both(lambda: x.c.post(f"{x.u}/supply/paid", headers=x.seller, json={**pay, "amount": 40_000, "key": k()}).status_code)) == [200, 409]      # two people write down the last part: once
    d = ok(x.c.get(f"{x.u}/suppliers/{a['id']}", headers=x.seller)); assert d["open"] == 0
    with SessionLocal() as db: assert db.scalar(select(func.count()).select_from(M.Order).where(M.Order.ref_id == b["id"])) == 0      # no order to pay was made
    csv = x.c.get(f"{x.u}/supply/papers.csv", headers=x.seller).text; assert "A-17" in csv and "1000.00" in csv

def test_how_they_were_is_counted_from_papers(x):
    a = one(x); r = ok(x.c.get(f"{x.u}/suppliers/{a['id']}", headers=x.seller))["record"]; assert r["orders"] == 0 and r["onTime"] is None and r["short"] is None      # no papers: nothing is said
    sku(x); now = M.now_ms()
    for due, cost in ((now + 86_400_000, 9000), (now - 3 * 86_400_000, 9500)):
        o = post(x, "supply-orders", supplier=a["id"], lines=[{"sku": "DAL1", "qty": 2, "cost": cost}], due=due); post(x, f"supply-orders/{o['id']}/receive", lines=[{"sku": "DAL1", "qty": 2}])
    f = post(x, "supply/faults", supplier=a["id"], what="damaged", order=o["id"], note="Two torn bags"); assert f["state"] == "open"
    r = ok(x.c.get(f"{x.u}/suppliers/{a['id']}", headers=x.seller))["record"]; assert (r["orders"], r["received"], r["withDay"], r["onTime"], r["faultsOpen"]) == (2, 2, 2, 1, 1) and (r["prices"][0]["first"], r["prices"][0]["last"]) == (9000, 9500)
    s = ok(x.c.post(f"{x.u}/supply/papers/{f['id']}/settle", headers=x.seller, json={"answer": "Sent two new bags"})); assert s["state"] == "done" and s["answer"] == "Sent two new bags"

def test_what_to_order_from_the_low_list(x):
    a = one(x); f = item(x, low=500, supplierId=a["id"]); g = ok(x.c.get(f"{x.u}/supply/suggest", headers=x.seller))["groups"]; by = {(q["supplier"] or {}).get("name"): q["lines"] for q in g}
    assert [l["name"] for l in by["Ravi Traders"]] == ["Flour"] and by["Ravi Traders"][0]["lastQty"] is None, g
    post(x, "supply-orders", supplier=a["id"], lines=[{"item": f["id"], "qty": 5000}]); l = ok(x.c.get(f"{x.u}/supply/suggest", headers=x.seller))["groups"][0]["lines"][0]; assert (l["lastQty"], l["coming"]) == (5000, True)

def test_one_list_with_the_business(x, monkeypatch):
    from app import biz_extra as X
    from app.models_ads import Advertiser
    for p in ("loopvibBusiness", "bizSuppliers"): monkeypatch.setitem(BASE["features"], p, True)
    with SessionLocal() as db:
        s = db.get(S.ShopStore, x.sid); a = db.scalar(select(Advertiser).where(Advertiser.owner_id == s.owner_id)) or Advertiser(owner_id=s.owner_id, business_name="Selvi", email="s@x.in", category="food"); a.status = "verified"; db.add(a); db.flush(); s.advertiser_id = a.id
        db.merge(M.KV(ns="org", key=a.id, value={"members": {}, "departments": [], "seats": 5, "verification": {"status": "verified"}})); db.commit(); oid = a.id
    w = lambda **b: ok(x.c.put("/org/suppliers", headers=x.seller, json=b))  # noqa: E731
    try:
        i = w(name="Bean House", person="Mani", phone="9876543210", email="a@bean.in", brings="Coffee, Milk")["id"]
        with SessionLocal() as db: assert db.get(M.KV, (X.SUP, f"{oid}:{i}")) and not db.get(F.Supplier, i)      # the store's part not opened yet: as before
        s = ok(x.c.get(f"{x.u}/supply", headers=x.seller))["suppliers"]; assert [(y["id"], y["phone"], y["person"], [z["name"] for z in y["sells"]]) for y in s] == [(i, "9876543210", "Mani", ["Coffee", "Milk"])]
        with SessionLocal() as db: assert not db.get(M.KV, (X.SUP, f"{oid}:{i}"))
        b = ok(x.c.get("/org/suppliers", headers=x.seller))["items"]; assert [(y["id"], y["brings"], y["email"]) for y in b] == [(i, "Coffee, Milk", "a@bean.in")]
        w(id=i, name="Bean House", brings="Coffee", note="Fridays"); n = w(name="Second")["id"]; assert {y["id"]: y["note"] for y in ok(x.c.get(f"{x.u}/supply", headers=x.seller))["suppliers"]} == {i: "Fridays", n: ""}
        assert [y["name"] for y in ok(x.c.delete(f"/org/suppliers/{n}", headers=x.seller))["items"]] == ["Bean House"]
        monkeypatch.setitem(BASE["features"], "shopSuppliers", False); assert [y["name"] for y in ok(x.c.get("/org/suppliers", headers=x.seller))["items"]] == ["Bean House"]      # switched off again: nothing is lost
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == X.SUP).delete(synchronize_session=False); db.get(S.ShopStore, x.sid).advertiser_id = None; db.commit()

def test_who_leaves(x, tmp_path):
    a = one(x); f = ok(x.c.post(f"{x.u}/supply/files", headers=x.seller, files={"file": ("b.pdf", io.BytesIO(PDF), "application/pdf")}))["file"]; post(x, "supply/bills", supplier=a["id"], number="1", day="2026-12-20", amount=1, file=f); assert list((tmp_path / "blobs").rglob("*"))
    with SessionLocal() as db: SU.erase(db, db.get(S.ShopStore, x.sid).owner_id); db.commit(); assert not any(db.scalar(select(func.count()).select_from(t).where(t.store_id == x.sid)) for t in (F.Supplier, F.SupplierPaper))
    assert not [p for p in (tmp_path / "blobs").rglob("*") if p.is_file()]
