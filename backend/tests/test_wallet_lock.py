"""The fixed price of a campaign is taken under the same locks as everything else that spends a wallet; a dispute opened by hand belongs to its order; a paid word for what was never sent is told."""
import threading
import pytest
from app import models as M, models_ads as A, disputes as D, payouts as P, routes_advertisers as RA
from app.db import SessionLocal
from app.routes_advertisers import wallet

ADV, NOW = "wl_adv", M.now_ms()
@pytest.fixture()
def shop(client, dated):
    with SessionLocal() as db:
        db.add(A.Advertiser(id=ADV, owner_id="u5", business_name="B", email="b@example.com", category="other", status="verified")); db.flush()
        for i in ("wl_1", "wl_2"): db.add(A.Campaign(id=i, type="profile_promotion", advertiser_id=ADV, name=i, status="approved", pricing="fixed", budget=10000, start_at=1, end_at=2**45, placements=["feed"], targeting={}, creative={}))
        db.add(A.AdWalletEntry(advertiser_id=ADV, kind="topup", amount=15000, idem="wl_t")); db.commit()
    return ADV
def start(cid):
    with SessionLocal() as db: RA.start_if_due(db, db.get(A.Campaign, cid), NOW); db.commit()
def st(cid):
    with SessionLocal() as db: c = db.get(A.Campaign, cid); return c.status, c.spent or 0
def funds():
    with SessionLocal() as db: return wallet(db, ADV)
def test_two_starts_at_once_never_pass_the_wallet(client, shop):
    """There is money for one of them."""
    gate = threading.Barrier(2)
    def go(c): gate.wait(10); start(c)
    ts = [threading.Thread(target=go, args=(c,)) for c in ("wl_1", "wl_2")]; [t.start() for t in ts]; [t.join(30) for t in ts]
    for c in ("wl_1", "wl_2"): start(c)      # whoever was late comes again
    assert sorted(st(c)[0] for c in ("wl_1", "wl_2")) == ["active", "paused"] and funds() == 5000
def test_one_start_twice_at_once_is_charged_once(client, shop):
    gate = threading.Barrier(4)
    def go(): gate.wait(10); start("wl_1")
    ts = [threading.Thread(target=go) for _ in range(4)]; [t.start() for t in ts]; [t.join(30) for t in ts]; start("wl_1")
    assert st("wl_1") == ("active", 10000) and funds() == 5000
@pytest.mark.parametrize("row", ["campaign", "advertiser"])
def test_starting_waits_for_nobody(client, shop, row):
    out = []
    with SessionLocal() as a:
        a.get(A.Campaign, "wl_1", with_for_update=True) if row == "campaign" else a.get(A.Advertiser, ADV, with_for_update=True)
        t = threading.Thread(target=lambda: (start("wl_1"), out.append(1))); t.start(); t.join(5); late = t.is_alive(); a.rollback()
    t.join(10); assert not late and out and st("wl_1") == ("approved", 0) and funds() == 15000
    start("wl_1"); assert st("wl_1") == ("active", 10000) and funds() == 5000
@pytest.mark.parametrize("change", [{"status": "rejected"}, {"status": "paused"}, {"start_at": 2**44}, {"pricing": "cpm"}])
def test_what_was_changed_meanwhile_is_not_started(client, shop, change):
    """The page had read it as approved; somebody changed it; nothing is taken."""
    with SessionLocal() as db:
        c = db.get(A.Campaign, "wl_1"); assert c.status == "approved"
        with SessionLocal() as o: x = o.get(A.Campaign, "wl_1"); [setattr(x, k, v) for k, v in change.items()]; o.commit()
        RA.start_if_due(db, c, NOW); db.commit()
    assert funds() == 15000 and st("wl_1")[0] == change.get("status", "approved")

@pytest.fixture()
def two(client, admin):
    with SessionLocal() as db:
        for i in ("ord_a", "ord_b"): db.add(M.Order(id=i, user_id="usr_riya", kind="product", ref_id="prd_zine", creator_id="u4", amount=10000, provider="razorpay", provider_ref="pl_" + i, status="paid"))
        db.commit()
def open_(c, h, oid, amount=10000, ref="dp_1"): return c.post("/admin/money/disputes", headers=h, json={"orderId": oid, "amount": amount, "providerRef": ref, "reason": "bank letter"})
def test_a_number_of_another_orders_dispute_opens_nothing(client, admin, two):
    assert open_(client, admin, "ord_a").json()["orderId"] == "ord_a"; r = open_(client, admin, "ord_b"); assert r.status_code == 409 and "another order" in r.text
    assert open_(client, admin, "ord_a").status_code == 200      # the same one again is the same one
    with SessionLocal() as db: assert db.query(M.KV).filter_by(ns=D.NS).count() == 1
def test_one_without_an_order_is_linked_not_opened(client, admin, two):
    with SessionLocal() as db: D.open_dispute(db, "razorpay", "dp_1", None, 10000, "x", "webhook:razorpay"); db.commit()
    r = open_(client, admin, "ord_a"); assert r.status_code == 409 and "link it" in r.text
def test_more_than_the_order_is_refused_not_made_smaller(client, admin, two):
    assert open_(client, admin, "ord_a", 10001).status_code == 400
    with SessionLocal() as db: assert db.query(M.KV).filter_by(ns=D.NS).count() == 0
    assert open_(client, admin, "ord_a", 10000).json()["amount"] == 10000

@pytest.mark.parametrize("was", ["pending_review", "rejected", "a_new_word"])
@pytest.mark.parametrize("word,by,told", [("paid", "webhook:razorpayx", True), ("failed", "webhook:razorpayx", False), ("paid", "provider:razorpayx", False), ("paid", "sandbox", False)])
def test_paid_for_what_was_never_sent_is_told_once(client, was, word, by, told):
    with SessionLocal() as db: db.add(M.Payout(id="po_t", creator_id="usr_riya", amount=10, status=was, token_id="t")); db.commit()
    for _ in range(2):
        with SessionLocal() as db: P.settle(db, "po_t", word, "UTR", by); db.commit()
    with SessionLocal() as db: assert db.get(M.Payout, "po_t").status == was and db.query(M.Audit).filter(M.Audit.action == "payout.alert", M.Audit.detail.startswith("po_t")).count() == int(told)
