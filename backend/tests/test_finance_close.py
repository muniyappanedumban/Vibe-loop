"""L1487: a day is closed by finance; exceptions need a written note; a reopen needs a reason; what changed after closing shows."""
import datetime as dt
import pytest
from app import models as M, models_recon as R
from app.config_resolver import BASE
from app.db import SessionLocal

DAY = 86_400_000; IST = 19_800_000

@pytest.fixture()
def on(monkeypatch):
    from app.cache import cache
    for k in ("money", "financeClose"): monkeypatch.setitem(BASE["features"], k, True)      # it depends on money (feature_registry)
    cache.clear()

def yesterday():
    d = dt.datetime.fromtimestamp((M.now_ms() + IST) / 1000, dt.timezone.utc).date() - dt.timedelta(days=1)
    return d.isoformat(), (d - dt.date(1970, 1, 1)).days * DAY - IST + 3_600_000

def order(at, status="paid", amount=10000, **kw):
    with SessionLocal() as db:
        o = M.Order(user_id="u1", kind="tip", ref_id="usr_riya", creator_id="usr_riya", amount=amount, currency="INR", provider="razorpay", status=status, at=at, paid_at=at if status == "paid" else None, fee=1000, test_mode=False, **kw)
        db.add(o); db.commit(); return o.id

def test_off(client, admin):
    assert client.get("/admin/money/close", headers=admin).status_code == 404

def test_close_with_exceptions_and_reopen(client, admin, riya, on):
    day, at = yesterday(); order(at); stuck = order(at, status="unknown")
    assert client.post(f"/admin/money/close/{day}", headers=riya, json={}).status_code == 403                                  # finance only
    d = client.get(f"/admin/money/close/{day}", headers=admin).json()
    assert d["figures"]["gross"] == 10000 and d["figures"]["fees"] == 1000 and [x["id"] for x in d["exceptions"]] == [stuck]
    assert client.post(f"/admin/money/close/{day}", headers=admin, json={}).status_code == 409                                 # an exception and no note
    c = client.post(f"/admin/money/close/{day}", headers=admin, json={"note": "Gateway asked; it will answer on Monday"}).json()
    assert c["closed"] and c["closedWith"] == [stuck] and c["changedSinceClose"] is None
    assert client.post(f"/admin/money/close/{day}", headers=admin, json={"note": "again and again"}).status_code == 409
    order(at, amount=5000)                                                                                                     # a late payment for that day
    assert client.get(f"/admin/money/close/{day}", headers=admin).json()["changedSinceClose"] == {"gross": 5000, "fees": 1000}
    assert client.post(f"/admin/money/close/{day}/reopen", headers=admin, json={"reason": "short"}).status_code == 422
    r = client.post(f"/admin/money/close/{day}/reopen", headers=admin, json={"reason": "A late payment arrived for this day"}).json()
    assert not r["closed"] and [h["what"] for h in r["history"]] == ["closed", "reopened"]
    today = dt.datetime.fromtimestamp((M.now_ms() + IST) / 1000, dt.timezone.utc).date().isoformat()
    assert client.post(f"/admin/money/close/{today}", headers=admin, json={"note": "too early for that"}).status_code == 409
    assert any(x["day"] == day for x in client.get("/admin/money/close?days=3", headers=admin).json())


def test_refund_exceptions_and_test_orders_apart(client, admin, on):
    day, at = yesterday(); paid = order(at)
    with SessionLocal() as db:
        db.add(M.Order(user_id="u1", kind="tip", ref_id="usr_riya", creator_id="usr_riya", amount=500, currency="INR", provider="razorpay", status="unknown", at=at, fee=0, test_mode=True)); db.commit()     # a test-mode payment: never an exception
        db.add(R.Refund(order_id=paid, amount=4000, status="requested", at=at, requested_by="t")); db.add(R.Refund(order_id=paid, amount=7000, status="processed", at=at, processed_at=at, requested_by="t")); db.add(R.Refund(order_id=paid, amount=5000, status="processed", at=at, processed_at=at, requested_by="t")); db.commit()
    kinds = sorted(x["kind"] for x in client.get(f"/admin/money/close/{day}", headers=admin).json()["exceptions"])
    assert kinds == ["over_refunded", "refund_open"]


def test_prices_people_set_stay_inside_the_admin_range(client, admin, riya):
    """L865: a range the admin set for a category is kept by sessions, services and store items; no range, no limit (as before)."""
    from tests.test_creator_money import on as money_and_sales
    money_and_sales(client, admin); client.put("/admin/money/settings", json={"store": True}, headers=admin)
    n = iter(range(2, 60)); slot = lambda p: client.post("/me/coaching/slots", headers=riya, json={"startAt": M.now_ms() + next(n) * 24 * 3_600_000, "minutes": 30, "price": p})      # noqa: E731  a new day each time: never over another slot
    assert slot(500_000).status_code == 200
    with SessionLocal() as db:
        for k in ("session", "store_item"): db.add(M.KV(ns="priceRanges", key=k, value={"min": 10_000, "max": 100_000}))
        db.commit()
    assert slot(500_000).status_code == 400 and slot(50_000).status_code == 200
    assert client.post("/store/products", headers=riya, json={"title": "Pack", "price": 200_000, "mediaUrl": "/media/x.png", "rightsDeclared": True}).status_code == 400


def test_gstr1_sections(client, admin, riya):
    """L1440: registered buyers one by one (b2b), their credit notes (cdnr), everyone else added up by place and rate (b2cs); test mode left out."""
    from app.gst import TaxSnapshot as T
    import datetime as dt
    now = M.now_ms(); month = dt.datetime.fromtimestamp((now + IST) / 1000, dt.timezone.utc).strftime("%Y-%m")
    with SessionLocal() as db:
        db.add_all([T(source="subscription", ref="sale:b1", buyer_gstin="33ABCDE1234F1Z5", place_of_supply="33", gross=11800, taxable=10000, rate_bps=1800, cgst=900, sgst=900, at=now),
                    T(source="refund", ref="cn:b1", buyer_gstin="33ABCDE1234F1Z5", place_of_supply="33", gross=-11800, taxable=-10000, rate_bps=1800, cgst=-900, sgst=-900, at=now),
                    T(source="subscription", ref="sale:c1", place_of_supply="29", gross=11800, taxable=10000, rate_bps=1800, igst=1800, at=now),
                    T(source="subscription", ref="sale:c2", place_of_supply="29", gross=5900, taxable=5000, rate_bps=1800, igst=900, at=now),
                    T(source="subscription", ref="sale:t1", place_of_supply="29", gross=5900, taxable=5000, rate_bps=1800, igst=900, at=now, test_mode=True),
                    T(source="subscription", ref="sale:big", place_of_supply="29", gross=11_800_000, taxable=10_000_000, rate_bps=1800, igst=1_800_000, at=now),          # inter-state above ₹1 lakh: b2cl
                    T(source="subscription", ref="sale:bigin", place_of_supply="33", gross=11_800_000, taxable=10_000_000, rate_bps=1800, cgst=900_000, sgst=900_000, at=now)]); db.commit()   # same state: stays in b2cs
    assert client.get(f"/admin/gst/gstr1?month={month}", headers=riya).status_code == 403
    g = client.get(f"/admin/gst/gstr1?month={month}", headers=admin).json()
    assert [x["ref"] for x in g["b2b"]] == ["sale:b1"] and [x["ref"] for x in g["cdnr"]] == ["cn:b1"]
    assert g["b2cs"] == [{"placeOfSupply": "29", "ratePct": 18.0, "taxable": 15000, "igst": 2700, "cgst": 0, "sgst": 0},
                         {"placeOfSupply": "33", "ratePct": 18.0, "taxable": 10_000_000, "igst": 0, "cgst": 900_000, "sgst": 900_000}]
    assert [x["ref"] for x in g["b2cl"]] == ["sale:big"]
    cn = g["cdnr"][0]; assert cn["noteType"] == "C" and cn["value"] == 11800 and cn["taxable"] == 10000 and cn["cgst"] == 900
