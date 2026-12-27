"""Every kind of payment in money_pauses.KINDS, one walk each (vl5, 26 Dec): order → paid → journal → GST record → receipt →
full refund → refund in the journal → what was bought ends. A new kind must be added to TAKE_BACK or STATUS_ONLY below, or this fails."""
import pytest
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal
from app.money_pauses import KINDS

# How what a kind bought ends with a full refund: a function routes_recon.finalize calls, or the paid row itself is what grants it
TAKE_BACK = {"subscription": "money_back", "myday": "on_money_back", "shop_fee": "fee_returned", "lift_fee": "fee_returned", "join_fee": "money_gone", "join_second": "money_gone",
             "edition_fee": "money_gone", "ticket": "on_ticket_back", "brief": "on_money_back", "rji": "on_money_back", "service": "on_refunded", "membership": "on_membership_back",
             "shop_banner": "banner_money_back", "shop": "shop_money_back", "shop_wallet": "returned", "shop_order": "returned", "ad_topup": "topup_returned"}
STATUS_ONLY = {"product": "the download is open only while a paid order exists (routes_store.owns)", "early": "early_access.has_paid reads status paid",
               "coaching": "the slot is booked only while its order is paid (_slot_state)", "tip": "nothing is bought", "gift": "a gift that was given; the ledger takes the creator's share back",
               "booking": "service_pay._state reads the status of the booking's order", "apply_fee": "lead_billing.refund_fee: the fee only"}
HELD = {"shop_wallet", "shop_order", "shop_fee", "shop_banner", "lift_fee", "ad_topup"}      # booked as held money, not as a sale


def test_every_kind_is_classified():
    assert set(KINDS) == set(TAKE_BACK) | set(STATUS_ONLY), set(KINDS) ^ (set(TAKE_BACK) | set(STATUS_ONLY))
    import inspect
    from app import routes_recon, ledger
    src = inspect.getsource(routes_recon.finalize) + inspect.getsource(ledger.record_refund)
    assert [k for k, f in TAKE_BACK.items() if f not in src] == []      # each is really called on the refund path


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_walk(client, riya, kind, monkeypatch):
    from app import routes_money as RM, routes_recon as RR, models_recon as R, gst
    from app.journal import JournalEntry as JE
    monkeypatch.setattr(gst, "on", lambda db: True); was = gst.settings; monkeypatch.setattr(gst, "settings", lambda db: {**was(db), "rateBps": 1800})      # a rate that finance typed; without one there is no GST line (test_zone_and_gst.py)
    oid = f"ord_walk_{kind}"[:40]
    with SessionLocal() as db:
        db.merge(M.Order(id=oid, user_id="usr_riya", kind=kind, ref_id=f"ref_{kind}", creator_id="u2" if kind in ("tip", "gift", "membership", "product", "coaching") else None, amount=10000,
                         currency="INR", status="created", provider="razorpay", provider_ref=f"sbx_{kind}", pay_url="https://x", test_mode=True, at=M.now_ms(), note="")); db.commit()
        o = RM.mark_paid(db, oid, "razorpay"); db.commit()
        assert o.status in ("paid", "refunded"), (kind, o.status)
        assert db.scalar(select(JE.id).where(JE.ref.in_((oid, f"ref_{kind}")) | JE.idem.like(f"%{oid}%")).limit(1)), f"{kind}: nothing in the journal"
        if kind not in HELD and (o.fee or not o.creator_id): assert db.scalar(select(gst.TaxSnapshot.id).where(gst.TaxSnapshot.ref.like(f"%{oid}%")).limit(1)), f"{kind}: no GST record"
        if o.status == "paid":
            r = R.Refund(order_id=oid, amount=10000, reason="walk", status="requested", requested_by="test"); db.add(r); db.flush()
            RR.finalize(db, r, "processed", "rf_walk", "test"); db.commit()
            assert db.get(M.Order, oid).status == "refunded", kind
            assert db.scalar(select(JE.id).where(JE.idem.like(f"%{r.id}%")).limit(1)), f"{kind}: the refund is not in the journal"
    mine = client.get("/me/invoices", headers=riya); assert mine.status_code == 200, mine.text
    x = next((x for x in mine.json()["items"] if x["orderId"] == oid), None)
    from app.routes_my_orders import STATE
    assert x and (x["amount"], x["status"]) == (10000, STATE.get("refunded", "refunded")) and client.get(f"/me/invoices/{oid}", headers=riya).json()["orderId"] == oid, f"{kind}: no receipt"


def test_a_refunded_chat_request_no_longer_says_paid(client, riya, monkeypatch):
    from app import biz_tools as BT
    with SessionLocal() as db:
        db.merge(M.KV(ns="bizpay", key="rq_walk", value={"status": "paid", "orderId": "ord_w1", "conv": "c", "biz": "u2"})); db.commit()
        o = M.Order(id="ord_w1", ref_id="rq_walk", kind="shop"); BT.shop_money_back(db, o); db.commit()
        assert db.get(M.KV, ("bizpay", "rq_walk")).value["status"] == "refunded"
        db.merge(M.KV(ns="bizpay", key="rq_back", value={"status": "refunded", "orderId": "ord_w2", "conv": "c", "biz": "u2", "buyer": "usr_riya", "amount": 10000})); db.commit()
    from app import routes_money as RM
    monkeypatch.setattr(BT, "_on", lambda *a: True); monkeypatch.setattr(RM, "gate", lambda *a: None)
    again = client.post("/pay-requests/rq_back/pay", headers=riya); assert again.status_code == 409 and "given back" in again.text      # not paid a second time by a tap on the old request
    with SessionLocal() as db:
        o2 = M.Order(id="ord_other", ref_id="rq_walk", kind="shop"); db.get(M.KV, ("bizpay", "rq_walk")).value = {"status": "paid", "orderId": "ord_w1"}; db.commit()
        BT.shop_money_back(db, o2); db.commit(); assert db.get(M.KV, ("bizpay", "rq_walk")).value["status"] == "paid"      # another order's refund changes nothing


def test_a_refunded_banner_loses_its_place(client):
    from app import shop_banners as SB
    from app.models_shop import ShopBanner as B
    from app.promotions import Promotion as P
    now = M.now_ms()
    with SessionLocal() as db:
        db.add(P(id="prm_w", brand_id="loopvib", title="t", format="image", status="live", created_by="usr_admin", created_handle="a", edited_by="usr_admin", edited_handle="a"))
        for i, st in enumerate(("approved", "waiting", "refused")):
            db.add(B(id=f"sbn_w{i}", slot_id="home_top", person_id="usr_riya", from_at=now, until_at=now + 10**8, unit="day", key=f"walk{i}", price=10000, pay_state="paid", pay_order_id=f"ord_b{i}", state=st, promotion_id="prm_w" if not i else None))
        db.commit()
        for i in range(3): SB.banner_money_back(db, M.Order(id=f"ord_b{i}", kind="shop_banner"))
        SB.banner_money_back(db, M.Order(id="ord_other", kind="shop_banner")); db.commit(); db.expire_all()
        assert [(db.get(B, f"sbn_w{i}").state, db.get(B, f"sbn_w{i}").pay_state) for i in range(3)] == [("stopped", "back_all"), ("stopped", "back_all"), ("refused", "back_all")]
        assert db.get(P, "prm_w").status == "stopped"      # nobody sees it any more
