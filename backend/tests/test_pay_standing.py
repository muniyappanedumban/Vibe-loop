"""payStatuses (booking27 A4): one word for each payment, the same in the list, the filter and the file; and the admin's number of automatic checks."""
import csv, io
import pytest
from app import models as M, models_recon as R, pay_orders as PO, pay_standing as PS
from app.config_resolver import BASE
from app.db import SessionLocal

@pytest.fixture
def plus(monkeypatch, client):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], PS.SWITCH, True); cache.clear(); yield monkeypatch
    cache.clear()

def make(status, refund=(), url=None, provider="payu", **kv):
    with SessionLocal() as db:
        o = M.Order(user_id="u1", kind="service", ref_id="standing", amount=1000, provider=provider, status=status, pay_url=url, provider_ref=M.nid("r"), paid_at=1 if status in ("paid", "refunded") else None); db.add(o); db.flush()
        for st, n in refund: db.add(R.Refund(order_id=o.id, amount=n, status=st, requested_by="t"))
        for ns, v in kv.items(): db.add(M.KV(ns=ns, key=o.id, value={**v, "orderId": o.id}))
        db.commit(); return o.id

def test_every_payment_has_one_word_and_the_filter_finds_it(client, admin, plus):
    want = {make("creating"): "created", make("created"): "created", make("created", url="https://x"): "pending", make("unknown"): "processing", make("created", url="https://x", provider="upi_direct", utr_check={"state": "waiting"}): "processing", make("paid"): "successful",
            make("failed"): "failed", make("expired"): "expired", make("voided"): "cancelled", make("voided", [("requested", 1000)]): "refund_pending", make("paid", [("processed", 100)]): "partly_refunded", make("paid", [("processed", 100), ("processing", 200)]): "refund_pending",
            make("paid", [("failed", 100)]): "successful", make("refunded", [("processed", 1000)]): "refunded", make("paid", disputes={"status": "open"}): "disputed", make("paid", disputes={"status": "won"}): "successful", make("chargeback"): "disputed"}
    get = lambda **p: client.get("/admin/money/orders", headers=admin, params={"limit": 500, **p}).json()      # noqa: E731
    got = {o["id"]: o for o in get()["orders"]}; assert {i: got[i]["standing"] for i in want} == want and got[next(iter(want))]["standingName"] == "Started"
    assert {i for i in want if "payUrl" in got[i]} == {i for i, s in want.items() if s == "pending"}      # the link staff can send again: only of a payment that waits for its payer
    for s in PS.NAMES: assert {o["id"] for o in get(standing=s)["orders"]} & set(want) == {i for i, x in want.items() if x == s}
    rows = {r["id"]: r["standing"] for r in csv.DictReader(io.StringIO(client.get("/admin/money/orders.csv", headers=admin).text))}; assert all(rows[i] == PS.NAMES[s] for i, s in want.items())

def test_off_nothing_new_is_told(client, admin):
    make("paid"); r = client.get("/admin/money/orders", headers=admin).json(); assert "standings" not in r and "standing" not in r["orders"][0] and "standing" not in client.get("/admin/money/orders.csv", headers=admin).text.splitlines()[0]

def test_admin_sets_how_often_an_unclear_payment_is_asked_again(client, admin, monkeypatch):
    assert client.get("/admin/money/settings", headers=admin).json()["recheckTimes"] == 13 and client.put("/admin/money/settings", headers=admin, json={"recheckTimes": 0}).status_code in (400, 422)
    monkeypatch.setattr("app.money_limits.get", lambda db, k: 2 if k == "recheckTimes" else __import__("app.money_limits", fromlist=["DEFAULTS"]).DEFAULTS[k])
    oid = make("unknown"); asked = []; monkeypatch.setattr(PO, "may_ask", lambda db, o: o.id == oid); monkeypatch.setattr(PO, "check", lambda db, i, by, by_order=False: asked.append(i) or (db.get(M.Order, i), {}))
    for _ in range(6):
        with SessionLocal() as db:
            if k := db.get(M.KV, (PO.NS, oid)): k.value = {**k.value, "next": 0 if k.value.get("tries", 0) <= 2 else k.value.get("next")}
            db.get(M.Order, oid).at = 1; db.commit(); PO.sweep(db, 1000)
    assert asked.count(oid) == 3      # the first look and two more
