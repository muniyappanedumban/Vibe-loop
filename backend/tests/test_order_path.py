"""One order, end to end in test money (owner 19 Dec): paid, accepted, packed, on the way, delivered; the store's share waits its days, then is ready;
a chargeback holds it until it is decided; money back is asked for the buyer and finance decides. No real money anywhere."""
from sqlalchemy import select
from app import models as M, shop_pay as SP, disputes as DI, refund_requests as RR
from app.db import SessionLocal
from tests.test_shop_pay import books, on, order, shop, step  # noqa: F401

def test_one_order_from_payment_to_the_stores_money(shop):
    with SessionLocal() as db:
        o, p = order(db, shop); x = db.get(M.Order, o.pay_order_id); assert x.provider == "sandbox"
        step(db, o, p, "accepted", "packed", "picked_up", "delivered"); db.flush()
        r = db.scalar(select(SP.SE).where(SP.SE.part_id == p.id)); assert r and r.amount > 0 and r.state == "waiting"; books(db)
        r.state = "ready"; db.flush(); assert [y.part_id for y in SP.ready_rows(db, shop["id"])] == [p.id]
        d = DI.open_dispute(db, "sandbox", "cb_e2e_1", x.id, x.amount, "not received", "test"); assert d["status"] == "open"
        assert SP.ready_rows(db, shop["id"]) == []                     # a chargeback holds the store's money of that order
        DI._save(db, DI.resolve(db, d, "won", "test")); assert [y.part_id for y in SP.ready_rows(db, shop["id"])] == [p.id]
        t = RR.open_for(db, x, "the buyer asked"); assert t and t.category == "refund" and t.status == "open" and x.status == "paid"      # a request, not a refund: finance decides
        books(db); db.rollback()

import pytest
from app.kvutil import kv_put
from app.journal import JournalEntry as JE

@pytest.mark.parametrize("who", ["hand", "store", "loopvib"])
def test_a_lost_chargeback_is_borne_as_the_admin_set(shop, who):
    """Admin, Shop, Plans: lostChargeback. hand (the start) changes nothing here; store lowers its share; loopvib books our loss and the store keeps it."""
    with SessionLocal() as db:
        if who != "hand": kv_put(db, "shop", "money", {**((db.get(M.KV, ("shop", "money")) or M.KV(value={})).value or {}), "lostChargeback": who})
        o, p = order(db, shop); x = db.get(M.Order, o.pay_order_id); step(db, o, p, "accepted", "packed", "picked_up", "delivered"); db.flush()
        was = db.scalar(select(SP.SE).where(SP.SE.part_id == p.id)).amount
        d = DI.open_dispute(db, "sandbox", f"cb_{who}", x.id, x.amount, "not received", "test"); d = DI.resolve(db, d, "lost", "test"); DI._save(db, d); db.flush()
        now = db.scalar(select(SP.SE).where(SP.SE.part_id == p.id).execution_options(populate_existing=True)).amount
        ours = db.scalar(select(JE.id).where(JE.ref == o.id, JE.kind == "shop_chargeback"))
        assert d["bornBy"] == who and (now < was if who == "store" else now == was) and bool(ours) == (who == "loopvib"); books(db)
        db.rollback()
