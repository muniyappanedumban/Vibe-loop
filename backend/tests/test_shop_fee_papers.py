"""LoopVib's monthly invoice to a store (shop_fee_papers.py): made once, never changed, corrected with a credit note, nothing without GST."""
import pytest
from app import models as M, models_shop as S, shop_fee_papers as F, shop_pay as PAY
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_shop_orders import buy, ok, put, shop      # noqa: F401

Q = {"saleFee": {"bps": 1800}, "storePays": [{"kind": "delivery", "gross": 4000, "tax": 610, "bps": 1800}]}
def x(fee, tax, pays=4000, **k): return {"fee": fee, "feeTax": tax, "storePays": pays, **k}

def test_what_a_month_needs():
    w = F.owed([(x(1180, 180), Q), (x(590, 90), Q), (x(99, 9, test=True), Q), (x(500, 0, 0), {"saleFee": {"bps": 0}})]); assert {k: (r["qty"], r["gross"], r["tax"]) for k, r in w.items()} == {"fee:1800": (2, 1770, 270), "delivery:1800": (2, 8000, 1220)}
    up, down = F.missing(w, []); assert not down and sum(r["gross"] for r in up) == 9770; first = [{"kind": "bill", "rows": up}]; assert F.missing(w, first) == ([], [])
    less = {**w, "fee:1800": {**w["fee:1800"], "gross": 1180, "tax": 180}}; up2, down2 = F.missing(less, first); assert not up2 and [(r["gross"], r["tax"]) for r in down2] == [(590, 90)] and F.missing(less, [*first, {"kind": "credit", "rows": down2}]) == ([], [])
    assert F.before("2026-01") == "2025-12" and F.before("2026-12", 3) == "2026-09" and F.word("2026-12") == "December 2026"

@pytest.fixture
def month(shop, monkeypatch):      # noqa: F811
    """One delivered order of last month with a fee."""
    s = shop; assert put(s, s.rice, 1).status_code == 200; p = buy(s)["parts"][0]["id"]; now = M.now_ms(); s.month = F.before(F.month_of(now)); a, _ = F.PA.period("month", s.month + "-01")
    with SessionLocal() as db:
        part = db.get(S.ShopOrderPart, p); part.quote = {**(part.quote or {}), **Q}; row = S.ShopSettlement(part_id=p, store_id=s.sid, sums=x(1180, 180), amount=0, state="waiting", at=a + 5 * 86_400_000); db.add(row); db.commit(); s.row = row.id
    monkeypatch.setattr(PAY, "_ours", lambda db: {"name": "Test Company", "address": "1 Road", "gstin": "33AAAAA0000A1Z5", "state": "33"}); yield s
    with SessionLocal() as db:
        kv_put(db, "money", "gstSeries", {}); r = db.get(M.KV, (F.NS, f"{s.sid}:{s.month}"))
        if r: db.delete(r)
        db.commit()

def made(s):
    with SessionLocal() as db: out = F.make(db, db.get(S.ShopStore, s.sid), s.month); db.commit(); return out

def test_once_then_a_credit_note(month, monkeypatch):
    s = month; assert made(s) == []      # no numbers, no invoice
    with SessionLocal() as db: kv_put(db, "money", "gstSeries", {"enabled": True}); db.commit()
    d, = made(s); assert d["title"] == "Tax invoice" and d["number"] and d["total"] == 5180 and d["tax"] == 790 and sum(t["cgst"] + t["sgst"] + t["igst"] for t in d["taxes"]) == 790 and made(s) == []
    with SessionLocal() as db: db.get(S.ShopSettlement, s.row).sums = x(590, 90); db.commit()
    c, = made(s); assert c["title"] == "Credit note" and c["against"] == d["number"] and c["number"] != d["number"] and c["total"] == 590 and made(s) == []
    v = ok(s.c.get(f"/shop/stores/{s.sid}/fee-papers", headers=s.seller))["items"][0]; assert v["month"] == s.month and [p["credit"] for p in v["papers"]] == [False, True] and v["papers"][0]["total"] == 5180
    path = f"/shop/stores/{s.sid}/fee-papers/{s.month}"; assert s.c.get(path, headers=s.buyer).status_code == 404
    for f, head in (("pdf", b"%PDF"), ("png", b"\x89PNG"), ("xlsx", b"PK")): assert s.c.get(f"{path}?format={f}", headers=s.seller).content.startswith(head)
    from app.shop_reports import rows
    now = M.now_ms()
    with SessionLocal() as db: g = [r for r in rows(db, "gst", now - 60_000, now + 60_000) if r["paper"] in (d["number"], c["number"])]; assert len(g) == 2 and sum(r["taxable"] for r in g) == 5180 - 790 - 500

def test_nothing_without_our_gst_number(month, monkeypatch):
    s = month
    with SessionLocal() as db: kv_put(db, "money", "gstSeries", {"enabled": True}); db.commit()
    monkeypatch.setattr(PAY, "_ours", lambda db: {"name": "Test Company", "address": "1 Road", "gstin": None, "state": ""}); assert made(s) == []
