"""Every kind of payment by our own way (UPI ID, a person of finance confirms), beyond the straight walk of test_pay_day_one: a wrong reference, too little, too much, twice, a cancel, a part back and then the rest.
The kinds are the code's own list (money_pauses.KINDS): a new kind without a row fails here. The ground, the prices and the first step of each kind are those of test_pay_day_one (ads: /business/ addresses)."""
import inspect, json, os
import pytest
from sqlalchemy import func, select
from app import gst, journal as J, models as M, models_shop as S, pay_direct as PD, statements as ST
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_recon import Refund
from app.money_pauses import KINDS
from tests import test_pay_day_one as D
from tests.test_pay_day_one import arjun, day, lift, ok, open_day, people, store, two_stores, words      # noqa: F401
from tests.test_zone_and_gst import tax      # noqa: F401

OWN = {"shop_order": D.test_an_order_from_a_shop, "shop_fee": D.test_a_shop_plan, "shop_banner": D.test_a_banner_in_the_shop, "lift_fee": D.test_the_fee_of_a_lift, "edition_fee": D.test_an_edition,
       "join_fee": D.test_what_it_costs_to_open_an_account, "join_second": D.test_what_it_costs_to_open_an_account}
ROWS = {**dict.fromkeys(D.BEGIN, D.test_a_kind_from_the_price_to_the_refund), **OWN}

def test_every_kind_has_a_row(): assert set(ROWS) == set(KINDS), "a kind of payment without a rehearsal: give it a row"

# whose money it is when it is confirmed. sale: ours, less its GST. fee: the seller's, less our fee. held: kept for somebody, no income yet
SALE = ("subscription", "service", "rji", "myday", "join_fee", "join_second", "edition_fee", "shop_fee", "shop_banner", "lift_fee"); HELD = {"ad_topup": "advertiser_wallet", "shop_wallet": "shop_wallet", "shop_order": "shop_held"}
STAYS = ("gift", "join_fee", "join_second")      # a gift was given; an account stays open, staff decide

def thing(kind, db, o) -> bool:
    """Is there what this payment buys?"""
    from app import lead_billing as LB, models_lift as LF, price_book as PB, routes_creator_money as CM, service_pay as SV
    from app.models_hiring import Meeting
    from app.marketplace import Application
    if (g := D.given(kind, db, o)): return bool(g())
    paid_line = lambda: any(x.status == "paid" for x in db.scalars(select(PB.OrderLine).where(PB.OrderLine.order_id == o.id)))      # noqa: E731
    return bool({"tip": lambda: db.scalar(select(func.sum(CM_ledger().net)).where(CM_ledger().order_id == o.id, CM_ledger().account == "creator")), "shop": lambda: db.get(M.KV, ("bizpay", o.ref_id)).value.get("status") == "paid",
                 "coaching": lambda: any(CM._slot_state(db, s) == "booked" for s in CM._slots(db, o.creator_id).value or [] if s["id"] == o.ref_id), "service": lambda: paid_line() and o.status == "paid",
                 "booking": lambda: SV._state(db.get(Meeting, o.ref_id), SV._orders(db, [o.ref_id])[o.ref_id], M.now_ms()) == "paid", "brief": lambda: db.get(Application, o.ref_id).status == "paid", "apply_fee": lambda: LB.fee_order(db, o.user_id, o.ref_id),
                 "ad_topup": lambda: J.balances(db, party=True).get(("advertiser_wallet", o.ref_id), 0) < 0, "shop_wallet": lambda: db.scalar(select(func.sum(S.ShopWalletLine.amount)).where(S.ShopWalletLine.owner_id == o.user_id)),
                 "shop_order": lambda: db.get(S.ShopOrder, o.ref_id).pay_state in ("paid", "back_part"), "shop_fee": lambda: db.scalar(select(S.ShopPlanUse.state).where(S.ShopPlanUse.pay_order_id == o.id)) == "live",
                 "shop_banner": lambda: db.get(S.ShopBanner, o.ref_id).pay_state == "paid", "lift_fee": lambda: db.get(LF.LiftFee, o.ref_id).state == "paid"}[kind]())

def CM_ledger():
    from app.ledger import LedgerEntry; return LedgerEntry

class Walk:
    """Takes the place of test_pay_day_one.walk. saw: what each step showed, for .coord/OWN_PAY_REHEARSAL.md."""
    def __init__(w, how, last): w.how, w.last, w.saw = how, last, {}
    def __call__(w, c, admin, h, r, way, net, kind):
        r = r.get("pay") if isinstance(r.get("pay"), dict) else r; w.c, w.admin, w.h, w.kind, w.oid = c, admin, h, kind, r["orderId"]; w.no = int(__import__("hashlib").sha256(w.oid.encode()).hexdigest(), 16) % 10**11; w.again = w.last[-1]
        w.was = w.books(); w.amount = w.look()["amount"]; assert not w.open() and w.look()["status"] == "created"; getattr(w, w.how)()
    def utr(w, n): return f"{n}{w.no:011d}"
    def look(w):
        with SessionLocal() as db: o = db.get(M.Order, w.oid); return {"status": o.status, "amount": o.amount, "creator": o.creator_id}
    def open(w):
        with SessionLocal() as db: return thing(w.kind, db, db.get(M.Order, w.oid))
    def books(w):
        with SessionLocal() as db: assert J.trial_balance(db)["balanced"]; pl = ST.profit_and_loss(db, 0, M.now_ms() + 86_400_000, False); return {**{a: n for a, n in J.balances(db).items() if n}, "_profit": -pl["profit"]}
    def moved(w): now = w.books(); return {a: now.get(a, 0) - w.was.get(a, 0) for a in sorted({*now, *w.was}) if now.get(a, 0) != w.was.get(a, 0)}
    def send(w, n): return w.c.post(f"/me/orders/{w.oid}/utr", headers=w.h, json={"utr": w.utr(n)})
    def says(w, **k): return w.c.post(f"/admin/money/utr-checks/{w.oid}", headers=w.admin, json={"ok": True, "note": "seen in the bank", **k})
    def nothing(w): assert not w.open() and w.moved() == {}, (w.open(), w.moved())
    def back(w, amount=None):
        r = w.c.post("/admin/money/refunds", headers=w.admin, json={"orderId": w.oid, "reason": "the rehearsal", **({"amount": amount} if amount else {})})
        if r.status_code == 400 and "lines" in r.text: r = w.c.post("/admin/money/refunds", headers=w.admin, json={"orderId": w.oid, "reason": "the rehearsal", "amount": amount, "line": "other"})
        assert r.status_code == 200, r.text; ok(w.c.put(f"/admin/money/refunds/{r.json()['id']}", headers=w.admin, json={"status": "processed", "note": "sent by hand", "providerRef": f"{9 if amount else 8}{w.no:011d}"}))

    def paid(w):
        used = w.utr(3)      # a number that paid something else before
        with SessionLocal() as db: db.merge(M.KV(ns=PD.NS, key=f"ord_other_{w.no}", value={"utr": used, "amount": 1, "uid": "usr_riya", "state": "paid", "at": M.now_ms()})); db.commit()
        ok(w.send(3)); assert w.look()["status"] == "created"; w.nothing()                                            # "I paid" opens nothing
        assert w.send(1).status_code == 409 and w.says().json()["detail"]["code"] == "utr_used"; w.nothing()          # one number can't pay twice
        ok(w.says(ok=False, note="not in the bank")); w.nothing(); assert w.send(3).status_code == 409                # the wrong reference: said, and another one can be sent
        ok(w.send(1)); assert w.c.post(f"/me/orders/{w.oid}/cancel", headers=w.h, json={}).status_code == 409         # money may have come: no cancel now
        assert w.c.post(f"/admin/money/utr-checks/{w.oid}", headers=w.h, json={"ok": True, "note": "I say so"}).status_code in (401, 403); w.nothing()
        ok(w.says()); assert w.look()["status"] == "paid" and w.open(), "paid, and what was bought isn't there"
        m = w.moved(); assert w.says().status_code == 409 and w.moved() == m; w.saw["books"] = m                       # confirmed twice: once
        with SessionLocal() as db: assert db.scalar(select(func.count()).select_from(J.JournalEntry).where(J.JournalEntry.ref == w.oid, J.JournalEntry.kind.in_(("sale", "platform_sale", "shop_order", "shop_wallet", "ad_topup")))) == 1
        assert m["bank"] == w.amount; t = -m.get("tax_payable", 0)
        if w.kind in HELD: assert m == {"bank": w.amount, HELD[w.kind]: -w.amount}
        else:
            base = w.amount if w.kind in SALE else w.amount + m["creator_payable"]; assert t == gst.split_inclusive(base, 1800)[1] and (t > 0) == (base > 0), m
            assert -m.get("_profit", 0) - m.get("deferred_revenue", 0) == base - t, m      # the P&L line: ours less the GST. A plan is earned day by day
        d = ok(w.c.get(f"/me/invoices/{w.oid}", headers=w.h)); w.saw["bill"] = {k: d.get(k) for k in ("document", "amount", "tax")}; assert (d["orderId"], d["amount"], d["testMode"]) == (w.oid, w.amount, False) and d["direct"]["utr"] == w.utr(1)
        assert bool((d.get("tax") or {}).get("onFee")) == (t > 0 and w.kind not in SALE)      # the GST of our fee is called that, not GST on the whole sum
        assert w.c.get(f"/me/invoices/{w.oid}/pdf", headers=w.h).content[:4] == b"%PDF"
        if t and w.kind in SALE: x = d["tax"]; assert (x["supplier"]["gstin"], x["total"], x["cgst"] + x["sgst"] + x["igst"], x["rateBps"]) == ("33ABCDE1234F1Z5", w.amount, t, 1800) and x["supplier"]["legalName"] == "DENDO test"      # the GST seller's legal name comes from legal.gstLegalName (R111b)
        part = w.amount // 3; w.back(part); w.saw["afterPart"] = w.open(); assert w.look()["status"] == "paid" and w.moved()["bank"] == w.amount - part
        assert w.open(), "a part went back, and what was bought is gone"
        w.back(); assert w.look()["status"] == "refunded" and w.moved() == {}, w.moved()      # to the paisa: bank, income, tax, what others are owed
        w.saw["afterAll"] = w.open(); assert w.open() == (w.kind in STAYS), "the money went back and what was bought is still there" if w.open() else "it should stay"
        d = ok(w.c.get(f"/me/invoices/{w.oid}", headers=w.h)); assert sum(x["amount"] for x in d["creditNotes"]) == w.amount
        assert w.c.post("/admin/money/refunds", headers=w.admin, json={"orderId": w.oid, "reason": "once more"}).status_code == 409 and not [x for x in ok(w.c.post("/admin/money/reconcile", headers=w.admin))["issues"] if x.get("orderId") == w.oid and x.get("severity") == "error"]

    def other(w, came):
        ok(w.send(1)); r = ok(w.says(ok=False, came=came)); assert r["state"] == "other_amount" and w.look()["status"] == "voided" and not w.open() and w.moved() == {"bank": came, "to_give_back": -came}
        assert w.says(ok=False, came=came).status_code == 409 and w.says().status_code == 409; w.back(); w.nothing(); w.fresh()
    def less(w): w.other(w.amount - 100)
    def more(w): w.other(w.amount + 100)
    def cancel(w):
        ok(w.c.post(f"/me/orders/{w.oid}/cancel", headers=w.h, json={})); assert w.look()["status"] == "voided"; w.nothing(); assert w.send(1).status_code == 409
        assert w.oid not in {x["orderId"] for x in ok(w.c.get("/admin/money/utr-checks", headers=w.admin))["items"]}; w.fresh()
    def late(w):
        """Nobody paid: it ends by itself and lets go. The money comes after that: the number still finds it, and what was bought opens (a shop order whose goods were let go gives the money back)."""
        with SessionLocal() as db: db.get(M.Order, w.oid).at -= 73 * 3_600_000; db.commit(); PD.close_old(db)
        me = lambda: ok(w.c.get(f"/me/orders/{w.oid}", headers=w.h)); d = me()      # noqa: E731
        assert w.look()["status"] == "expired" and (d["phase"], d["status"]) == ("expired", "expired") and d["direct"]["late"] is True and "intent" not in d["direct"] and "UTR" in d["say"]; w.nothing()
        ok(w.send(1)); assert me()["phase"] == "utr"
        with SessionLocal() as db: PD.close_old(db)
        w.nothing(); ok(w.says()); assert w.look()["status"] == "paid"; w.saw["late"] = w.open()
        with SessionLocal() as db: back = db.scalar(select(func.sum(Refund.amount)).where(Refund.order_id == w.oid))
        assert w.open() or (w.kind == "shop_order" and back == w.amount), "the money came late, and what was bought isn't there"      # a shop order goes on when its goods are still there, else all of the money goes back
    def fresh(w):
        """The same tap again gives a new payment, not a dead one."""
        (a, k) = w.again; r = w.c.post(*a, **k); j = r.json(); j = j.get("pay") if isinstance(j, dict) and isinstance(j.get("pay"), dict) else j; w.saw["again"] = [a[0], r.status_code, "new" if isinstance(j, dict) and j.get("orderId") not in (None, w.oid) else r.text[:200]]
        if w.kind != "shop_order": assert w.saw["again"][2] == "new", w.saw["again"]
        else:      # the tap carries the key of the order that ended: the cart makes a new one. Its goods are free at once
            with SessionLocal() as db: o = db.get(S.ShopOrder, db.get(M.Order, w.oid).ref_id); assert o.pay_state == "failed" and {p.state for p in db.scalars(select(S.ShopOrderPart).where(S.ShopOrderPart.order_id == o.id))} == {"cancelled"}

@pytest.mark.parametrize("how", ["paid", "less", "more", "cancel", "late"])
@pytest.mark.parametrize("kind", KINDS)
def test_own_way(kind, how, request, day, tax, monkeypatch):
    tax(1800); fn = ROWS[kind]; last = []; post = day.post
    with SessionLocal() as db: r = db.get(M.KV, ("money", "gst")); r.value = {**r.value, "gstLegalName": "DENDO test"}; db.commit()
    monkeypatch.setitem(BASE["features"], "invoicePdf", True); ok(day.put("/admin/money/settings", headers=request.getfixturevalue("admin"), json={"platformFees": True, "feePercent": 10}))
    monkeypatch.setattr(day, "post", lambda *a, **k: (last.append((a, k)), post(*a, **k))[1]); w = Walk(how, last); monkeypatch.setattr(D, "walk", w)
    args = {n: request.getfixturevalue(n) for n in inspect.signature(fn).parameters if n not in ("way", "kind")}
    try: fn(**args, way="upi", **({"kind": kind} if "kind" in inspect.signature(fn).parameters else {})); assert hasattr(w, "oid")
    finally:
        if p := os.environ.get("OWN_PAY_SAW"): open(p, "a").write(json.dumps({"kind": kind, "how": how, **w.saw}) + "\n")
