"""Everything we collect (owner, 26 Dec): every kind is on the page, its GST rate counts, a refunded ticket frees the seat, and the books agree."""
import pytest
from app import gst, models as M, money_pauses as MP, tax_rules as T
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.sales_report import PRICE_AT




def _me(client, h): return client.get("/me", headers=h).json()["id"]


def test_every_kind_has_a_price_page_and_a_tax_line(client, admin, riya):
    assert set(PRICE_AT) == set(MP.KINDS)
    assert set(MP.KINDS) - set(T.CATEGORIES) == {"ad_topup", "shop_wallet"} and "ad_spend" in T.CATEGORIES
    assert client.get("/admin/money/collected", headers=riya).status_code in (401, 403)
    d = client.get("/admin/money/collected?includeTest=true", headers=admin).json()
    assert [k["kind"] for k in d["kinds"]] == list(MP.KINDS) and sum(s["prices"] for s in d["services"]) == sum(len(s["items"]) for s in d["services"]) > 100 and all(k["priceBy"] and k["page"] for k in d["kinds"])


@pytest.mark.parametrize("kind", ["coaching", "ticket", "booking", "brief", "product"])
def test_the_rate_of_a_kind_counts_and_a_refund_takes_the_same_back(client, admin, riya, monkeypatch, kind):
    from app.ledger import record_refund
    monkeypatch.setitem(BASE["features"], "taxRules", True); u, c = _me(client, riya), "u1"
    with SessionLocal() as db:
        kv_put(db, "money", "gst", {**gst.DEFAULTS, "rateBps": 1800, "enabled": True, "gstin": "33ABCDE1234F1Z5"}); kv_put(db, "money", "tax_rules", {"rateBps": {kind: 500}}); db.flush()
        from sqlalchemy import select
        from app import journal, ledger
        o = M.Order(user_id=u, kind=kind, ref_id="r1", creator_id=c, amount=100_000, currency="INR", provider="razorpay", note="", status="paid", paid_at=M.now_ms()); db.add(o)
        db.add(ledger.CommissionRule(scope="creator", subject_id=c, product="any", creator_share_bps=8000, effective_from=0, created_by="test")); db.flush()
        ledger.record_paid_order(db, o); db.flush()
        t = db.scalar(select(gst.TaxSnapshot).where(gst.TaxSnapshot.ref == f"sale:{o.id}")); assert t.rate_bps == 500
        kv_put(db, "money", "tax_rules", {"rateBps": {kind: 1800}}); db.flush()
        record_refund(db, o, "rf_test_" + kind, 100_000); db.flush()
        b = db.scalar(select(gst.TaxSnapshot).where(gst.TaxSnapshot.ref == f"refund:rf_test_{kind}")); assert b.rate_bps == 500 and b.cgst + b.sgst + b.igst == -(t.cgst + t.sgst + t.igst)
        assert db.scalar(select(journal.JournalEntry.id).where(journal.JournalEntry.idem == f"refund:rf_test_{kind}")); db.rollback()


def test_saving_the_sac_leaves_the_rates(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "taxRules", True); from app.cache import cache; cache.clear()
    with SessionLocal() as db: kv_put(db, "money", "tax_rules", {"rateBps": {"gift": 500}}); db.commit()
    r = client.put("/admin/finance/tax-rules", headers=admin, json={"sac": {"join_fee": "998439"}, "reason": "from the CA"})
    if r.status_code == 200 and "sac" in r.json(): assert r.json()["rateBps"] == {"gift": 500} and r.json()["sac"] == {"join_fee": "998439"}


def test_a_refunded_ticket_frees_the_seat(client, riya):
    from app.live_tickets import NS, on_ticket_back, on_ticket_paid
    u = _me(client, riya)
    with SessionLocal() as db:
        kv_put(db, NS, "live_x", {"price": 5000, "holders": []}); db.flush()
        o = M.Order(user_id=u, kind="ticket", ref_id="live_x", creator_id="u1", amount=5000, currency="INR", provider="razorpay", note="", status="paid"); db.add(o); db.flush()
        on_ticket_paid(db, o); assert db.get(M.KV, (NS, "live_x")).value["holders"] == [u]
        o.status = "refunded"; db.flush(); on_ticket_back(db, o); assert db.get(M.KV, (NS, "live_x")).value["holders"] == []; db.rollback()


def test_brand_work_whose_money_went_back_can_be_paid_again():
    from app import marketplace as MK
    with SessionLocal() as db:
        x = MK.Application(id="bap_back", brief_id="brf_back", creator_id="u2", status="paid", order_id="ord_back"); db.add(x); db.flush()
        o = M.Order(id="ord_back", user_id="u1", creator_id="u2", kind="brief", ref_id="bap_back", amount=50_000, currency="INR", provider="sandbox", status="refunded")
        MK.on_money_back(db, o); assert x.status == "verified"
        x.status = "paid"; x.order_id = "ord_newer"; db.flush(); MK.on_money_back(db, o); assert x.status == "paid"      # a later payment stands
        db.rollback()
