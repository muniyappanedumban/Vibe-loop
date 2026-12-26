"""Where money is (26 Dec). Paid to our own UPI ID it is in our bank from the start, so the books must not wait for a payment company to send it. What a payment company does pay out
is written down one by one with its UTR, and what can't be booked is shown to staff instead of being forgotten."""
import datetime as dt, time
import pytest
from sqlalchemy import func, select
from app import journal as J, models as M, routes_money as RM
from app.db import SessionLocal
from app.money_pauses import KINDS
from tests.test_settlements import collect, fake_provider  # noqa: F401  (fake_provider: autouse there, asked for below)

OURS = {"tip", "gift", "membership", "product", "coaching", "booking"}
CFG = {"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
def books(db, *of):
    q = select(J.JournalLine.account, func.sum(J.JournalLine.amount)).join(J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id).where(*of).group_by(J.JournalLine.account); return {a: int(n) for a, n in db.execute(q) if n}


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_money_paid_to_our_own_upi_id_is_in_our_bank(client, admin, kind):
    oid = f"ord_till_{kind}"[:40]; client.put("/admin/approvals/settings", headers=admin, json={"enabled": False})
    with SessionLocal() as db:
        n = lambda a: J.balances(db, include_test=True).get(a, 0); was = n("bank"), n("gateway_clearing")
        db.merge(M.Order(id=oid, user_id="usr_riya", kind=kind, ref_id=f"till_{kind}", creator_id="u2" if kind in OURS else None, amount=10_000, currency="INR", status="created", provider="upi_direct", provider_ref=f"upi_{kind}", test_mode=True, at=M.now_ms(), note="")); db.commit()
        assert RM.mark_paid(db, oid, "upi_direct").status == "paid"; db.commit(); assert (n("bank"), n("gateway_clearing")) == (was[0] + 10_000, was[1])
    r = client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "amount": 4_000, "reason": "a part goes back"}); assert r.status_code == 200, r.text
    assert client.put(f"/admin/money/refunds/{r.json()['id']}", headers=admin, json={"status": "processed", "note": "sent by hand", "providerRef": "400000000001"}).status_code == 200
    with SessionLocal() as db: assert (J.balances(db, include_test=True).get("bank", 0), J.balances(db, include_test=True).get("gateway_clearing", 0)) == (was[0] + 6_000, was[1]) and J.trial_balance(db, include_test=True)["balanced"]


def test_the_sums_of_a_month_know_both(client, admin):
    month = dt.datetime.now(IST).strftime("%Y-%m"); look = lambda: client.get(f"/admin/finance/position?from={month}&to={month}", headers=admin).json()["period"]; a = look()
    with SessionLocal() as db:
        for i, p in enumerate(("razorpay", "upi_direct")):
            db.add(M.Order(id=f"ord_both_{i}", user_id="usr_riya", kind="subscription", ref_id="plus", amount=10_000, currency="INR", status="created", provider=p, provider_ref=f"both_{i}", test_mode=False, at=M.now_ms(), note="")); db.commit(); RM.mark_paid(db, f"ord_both_{i}", p); db.commit()
    b = look(); assert b["billings"] == a["billings"] + 20_000


def test_a_payout_that_does_not_fit_waits_in_sight_and_is_booked_later(client, admin, riya, fake_provider, monkeypatch):  # noqa: F811
    from app.providers import razorpay
    client.put("/admin/integrations", json=CFG, headers=admin); month = dt.datetime.now(IST).strftime("%Y-%m"); see = lambda: client.get(f"/admin/finance/settlements/each?month={month}", headers=admin).json()
    with SessionLocal() as db: free = J.balances(db).get("gateway_clearing", 0)
    old = int(time.time() * 1000) - 9 * 86_400_000; asked = []
    monkeypatch.setattr(razorpay, "settlements", lambda cfg, since, until: asked.append(until - since) or ([{"reference": "setl_late", "gross": free + 50_000, "fees": 1_000, "feeTax": 180, "utr": "N360999", "at": old}] if since <= old or len(asked) == 1 else []))
    sync = lambda: client.post("/admin/finance/settlements/sync", headers=admin).json()
    assert sync()["skipped"][0]["reference"] == "setl_late"; d = see(); w = next(x for x in d["notBooked"] if x["reference"] == "setl_late"); assert w["gross"] == free + 50_000 and w["utr"] == "N360999" and d["last"]["notBooked"] >= 1 and not [x for x in d["items"] if x["reference"] == "setl_late"]
    collect(client, admin, 50_000, False)      # the payment that was missing
    assert "setl_late" in [x["reference"] for x in sync()["booked"]] and asked[-1] >= 9 * 86_400_000; d = see(); x = next(x for x in d["items"] if x["reference"] == "setl_late")      # nine days old, and still asked for
    assert (x["company"], x["utr"], x["paidAt"], x["amount"], x["fees"], x["feeTax"], x["toBank"], x["takenBack"]) == ("razorpay", "N360999", old, free + 50_000, 1_000, 180, free + 48_820, False) and not [w for w in d["notBooked"] if w["reference"] == "setl_late"]
    day = dt.datetime.now(IST).date(); r = client.post("/admin/money/bank-check", headers=admin, json={"rows": [{"date": (day - dt.timedelta(days=9)).isoformat(), "amount": free + 48_820, "text": "NEFT-N360999-RAZORPAY"}, {"date": day.isoformat(), "amount": 1, "text": "x"}]}).json()
    assert r["agree"] >= 1 and not [w for w in r["notAtBank"] if w["amount"] == free + 48_820]      # found by the UTR, nine days apart
    now = M.now_ms(); f = client.get(f"/admin/money/files/settlements?from={now - 86_400_000}&to={now + 86_400_000}", headers=admin); assert f.status_code == 200 and "N360999" in f.text
    assert client.get(f"/admin/finance/settlements/each?month={month}", headers=riya).status_code == 403 and client.get("/admin/finance/settlements/each?month=2026-13", headers=admin).status_code == 422


def test_a_payout_of_any_of_the_five_companies_can_be_written_down(client, admin, fake_provider):  # noqa: F811
    collect(client, admin, 20_000, False); today = dt.datetime.now(IST).date(); put = lambda **x: client.post("/admin/finance/settlements", headers=admin, json={"provider": "phonepe", "reference": "pp_set_1", "utr": "P77001", "amount": 20_000, "fees": 400, "feeTax": 72, "day": today.isoformat(), **x})
    assert put(day=(today + dt.timedelta(days=3)).isoformat()).status_code == 422 and put(day="2026-02-31").status_code == 422 and put(provider="other").status_code == 422
    r = put(); assert r.status_code == 200 and r.json()["toBank"] == 19_528, r.text
    assert put().json() == {"duplicate": True}; x = next(x for x in client.get(f"/admin/finance/settlements/each?month={today:%Y-%m}", headers=admin).json()["items"] if x["reference"] == "pp_set_1"); assert (x["company"], x["utr"], x["toBank"]) == ("phonepe", "P77001", 19_528)


def test_a_payment_company_that_is_late_is_noticed(client, admin, monkeypatch):
    from app import money_limits, pay_more as P
    real = money_limits.get; monkeypatch.setattr(money_limits, "get", lambda db, k: 2 if k.startswith("settleDays_") else real(db, k)); look = lambda: client.get("/admin/money/expected", headers=admin).json()["late"]
    a = look(); now = M.now_ms()
    with SessionLocal() as db:
        for i, days in enumerate((0, 12)):      # paid today: not due yet. Paid twelve days ago: its day is over
            db.add(M.Order(id=f"ord_late_{i}", user_id="usr_riya", kind="subscription", ref_id="plus", amount=30_000, currency="INR", status="created", provider="payu", provider_ref=f"late_{i}", test_mode=False, at=now - days * 86_400_000, note="")); db.commit()
            RM.mark_paid(db, f"ord_late_{i}", "payu"); db.get(M.Order, f"ord_late_{i}").paid_at = now - days * 86_400_000; db.commit()
    assert look() == a + 30_000
    monkeypatch.setattr(money_limits, "get", lambda db, k: 0 if k == "settleDays_payu" else 2 if k.startswith("settleDays_") else real(db, k)); assert look() is None      # not guessed
from app import journal as J, models as M, models_recon as R, routes_money as RM



    with SessionLocal() as db: own = [(x.id, x.amount) for x in db.scalars(select(R.Refund).where(R.Refund.order_id == oid))]      # what was paid for is not there: the server asked for all of it back by itself
    if own: (rid, part), = own; assert part == 10_000
    else: r = client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "amount": (part := 4_000), "reason": "a part goes back"}); assert r.status_code == 200, r.text; rid = r.json()["id"]
    assert client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "processed", "note": "sent by hand", "providerRef": "400000000001"}).status_code == 200
    with SessionLocal() as db: assert (J.balances(db, include_test=True).get("bank", 0), J.balances(db, include_test=True).get("gateway_clearing", 0)) == (was[0] + 10_000 - part, was[1]) and J.trial_balance(db, include_test=True)["balanced"]










def test_own_upi_payments_booked_the_old_way_move_to_the_bank_once(client, admin):
    """Booked before 26 Dec: the sale and a part given back stood at a payment company. A payment through a company and a sale that was reversed stay as they are."""
    from app import settlements as ST
    look = lambda db: (J.balances(db).get("bank", 0), J.balances(db).get("gateway_clearing", 0))      # noqa: E731
    with SessionLocal() as db:
        ST.own_upi_to_bank(db); db.commit()
        if (k := db.get(M.KV, ("money", "tillMoved"))): db.delete(k); db.commit()      # as on a server where it never ran
        bank, held = look(db)
        for i, (p, amount) in enumerate((("upi_direct", 10_000), ("razorpay", 7_000), ("upi_direct", 3_000))):
            db.add(M.Order(id=f"ord_was_{i}", user_id="usr_riya", kind="subscription", ref_id="plus", amount=amount, currency="INR", status="paid", provider=p, provider_ref=f"was_{i}", test_mode=False, at=M.now_ms(), note="")); db.flush()
            e = J.post(db, "platform_sale", [("gateway_clearing", None, amount), ("revenue_commission", None, -amount)], idem=f"sale:ord_was_{i}", ref=f"ord_was_{i}")
        J.reverse(db, e.id, "test", "wrong"); r = R.Refund(order_id="ord_was_0", amount=4_000, reason="part", requested_by="test", status="processed"); db.add(r); db.flush()
        J.post(db, "refund", [("gateway_clearing", None, -4_000), ("revenue_commission", None, 4_000)], idem=f"refund:{r.id}", ref=r.id); db.commit()
        assert look(db) == (bank, held + 13_000)
        assert ST.own_upi_to_bank(db) == 2; db.commit(); assert look(db) == (bank + 6_000, held + 7_000)
        assert not ST.own_upi_to_bank(db) and db.get(M.KV, ("money", "tillMoved")); db.commit(); assert look(db) == (bank + 6_000, held + 7_000) and J.trial_balance(db)["balanced"]
