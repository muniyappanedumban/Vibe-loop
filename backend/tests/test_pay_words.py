"""One set of words for what became of a payment (vl5, 26 Dec 2026): the app and the server say the same, every stored state has its own words, "successful" is said of nothing
but a paid order, and the page, the list, "Why?", payment help and the hosted pages agree about one payment."""
import pathlib, re
import pytest
from app import models as M, models_recon as R, order_open, pay_words as W
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_my_orders import RESTART
from test_notice_routes import APP_ROUTES

TS = (pathlib.Path(__file__).parents[2] / "mobile/src/lib/paySay.ts").read_text(encoding="utf-8")
HOUR = 3_600_000


def order(oid: str, status: str = "created", age: int = 0, **k) -> str:
    with SessionLocal() as db:
        db.merge(M.Order(**{**dict(id=oid, user_id="usr_riya", kind="tip", ref_id="u2", creator_id="u2", amount=10_000, currency="INR", status=status, provider="razorpay", provider_ref=f"pl_{oid}", pay_url="https://pay.test/x",
                                   test_mode=False, at=M.now_ms() - age, paid_at=M.now_ms() if status in ("paid", "refunded", "chargeback") else None, note=""), **k})); db.commit()
    return oid

def ts(fn: str) -> dict[str, str]:
    body = TS[TS.index(f"const {fn} = "):]; body = body[:body.index("})[p]")]
    return {k: (a or b).replace("\\'", "'") for k, a, b in re.findall(r"""(\w+): \$t\('[\w.]+', (?:'((?:[^'\\]|\\.)*)'|"([^"]*)")\)""", body)}


def test_the_app_says_the_servers_words():
    title, short, say = ts("payTitle"), ts("payShort"), ts("says")
    assert set(title) == set(short) == set(say) == set(W.WORDS)
    for p, (t, s, line, _) in W.WORDS.items(): assert (title[p], short[p], say[p]) == (t, s, line), p
    assert dict(re.findall(r"(\w+): \$t\('app\.paySay\.c_\w+', '([^']*)'\)", TS)) == W.CREDITS and not re.search(r"\bbank\b", " ".join(W.CREDITS.values()))      # paid with service credits


def test_success_is_said_of_paid_only():
    for p, (t, s, line, steps) in W.WORDS.items():
        assert ("success" in f"{t} {s}".lower()) == (p == "paid"), p
        assert not re.search(r"razorpay|cashfree|phonepe|paytm|payu|gateway|provider|webhook", " ".join((t, s, line, *steps)), re.I) and "—" not in line, p
        if p in ("failed", "expired", "cancelled", "unsure", "utr_refused", "taken_back", "late"): assert "{id}" in line, f"{p}: the person needs the number to write to us"


STATES = [("created", 0, {}, "unpaid"), ("created", 30 * HOUR, {}, "late"), ("created", 30 * HOUR, {"provider_ref": "sbx_x"}, "expired"), ("creating", 0, {}, "checking"), ("unknown", 5 * HOUR, {}, "checking"), ("unknown", 60 * HOUR, {}, "unsure"),
          ("failed", 0, {}, "failed"), ("expired", 30 * HOUR, {}, "expired"), ("voided", 0, {}, "cancelled"), ("cancelled", 0, {}, "cancelled"), ("chargeback", 0, {}, "taken_back"), ("paid", 0, {}, "paid"), ("refunded", 0, {}, "back"),
          ("created", 40 * HOUR, {"provider": "upi_direct", "provider_ref": None, "pay_url": None}, "unpaid"), ("odd", 0, {}, "unsure")]

@pytest.mark.parametrize("n,status,age,more,phase", [(i, *x) for i, x in enumerate(STATES)])
def test_every_state_has_its_words_on_every_page(client, riya, monkeypatch, n, status, age, more, phase):
    from app.cache import cache
    for k in ("money", "transactions", "payDoctor", "payHelpDesk"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); oid = order(f"ord_words{n}", status, age, **more); get = lambda p: client.get(p, headers=riya).json()      # noqa: E731
    d = get(f"/me/orders/{oid}"); assert (d["phase"], d["title"], d["word"]) == (phase, *W.WORDS[phase][:2]) and "{" not in d["say"], d
    assert next(x for x in get(f"/me/orders?limit=100&before={d['at'] + 1}")["orders"] if x["id"] == oid)["phase"] == phase
    why = get(f"/me/orders/{oid}/why"); assert (why["phase"], why["reason"]) == (phase, d["say"])
    helps = [x for x in get("/me/pay/help")["orders"] if x["id"] == oid]; assert (helps or age) and all(x["why"] == d["say"] for x in helps)      # help shows the newest 15
    t = get(f"/me/transactions/{oid}"); assert t["phase"] == phase
    assert (t["state"] == "failed") == (phase in ("failed", "expired", "cancelled") or n == 13), t["state"]      # "Not paid" is said of nothing that may have been taken
    assert d["canRetry"] == (n == 0) and (d["receipt"] is not None) == (status in ("paid", "refunded"))
    assert d["status"] in ("pending", "paid", "failed", "refunded", "cancelled", "expired") or n == 14      # the six an older app knows


def test_a_page_that_closed_early_is_not_offered_again(client, riya):
    """Staff gave this kind 30 minutes: after them the page can't be opened, and nobody is told that the bank is still being asked."""
    from app.kvutil import kv_put
    with SessionLocal() as db: kv_put(db, "money", "payTimes", {"gift": {"page": 30}}); db.commit()
    try:
        young, old = order("ord_late1", age=10 * 60_000, kind="gift"), order("ord_late2", age=60 * 60_000, kind="gift")
        a, b = (client.get(f"/me/orders/{x}", headers=riya).json() for x in (young, old))
        assert a["phase"] == "unpaid" and a["canRetry"] and b["phase"] == "late" and not b["canRetry"] and b["status"] == "pending" and client.post(f"/me/orders/{old}/retry", headers=riya).status_code == 409
    finally:
        with SessionLocal() as db: db.delete(db.get(M.KV, ("money", "payTimes"))); db.commit()


def test_what_went_back_is_on_the_page(client, riya):
    oid = order("ord_words_back", "paid")
    with SessionLocal() as db:
        db.add_all([R.Refund(order_id=oid, amount=3_333, reason="x", status="processed", requested_by="t"), R.Refund(order_id=oid, amount=1_000, reason="x", status="requested", requested_by="t"), R.Refund(order_id=oid, amount=500, reason="x", status="failed", requested_by="t")]); db.commit()
    d = client.get(f"/me/orders/{oid}", headers=riya).json(); assert d["phase"] == "part_back" and d["back"] == {"done": 3_333, "coming": 1_000} and "₹33.33 of your ₹100 " in d["say"], d
    assert next(x for x in client.get("/me/orders?limit=50", headers=riya).json()["orders"] if x["id"] == oid)["word"] == "Paid, part given back"


def test_a_wrong_utr_can_be_sent_again(client, riya, admin, monkeypatch):
    from app import pay_direct as D
    from app.cache import cache
    for k in ("money", "payDirectUpi"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); oid = order("ord_words_utr", provider="upi_direct", provider_ref=None, pay_url=None); see = lambda: client.get(f"/me/orders/{oid}", headers=riya).json()      # noqa: E731
    send = lambda n: client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": n}); check = lambda ok: client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": ok, "note": "looked"})      # noqa: E731
    with SessionLocal() as db:
        k = db.get(M.KV, (D.NS, oid))
        if k: db.delete(k); db.commit()
    assert see()["phase"] == "unpaid" and see()["canCancel"] and send("111122223333").status_code == 200
    d = see(); assert d["phase"] == "utr" and not d["canCancel"] and send("111122223334").status_code == 409
    c = client.post(f"/me/orders/{oid}/cancel", headers=riya, json={}); assert c.status_code == 409 and c.json()["detail"]["code"] == "checking"      # money was reported: it can't be thrown away
    assert check(False).status_code == 200 and see()["phase"] == "utr_refused"
    with SessionLocal() as db:
        n = db.query(M.Notice).filter_by(user_id="usr_riya", title="We couldn't find your payment").order_by(M.Notice.at.desc()).first(); assert (n.route, n.params) == ("PaymentResult", {"orderId": oid})
    r = send("111122223333"); assert r.status_code == 409 and r.json()["detail"]["code"] == "same"
    assert send("111122223335").status_code == 200 and see()["phase"] == "utr"
    row = next(x for x in client.get("/admin/money/utr-checks", headers=admin).json()["items"] if x["orderId"] == oid); assert row["utr"] == "111122223335" and [x["utr"] for x in row["before"]] == ["111122223333"]
    for last in ("111122223336", "111122223337"): assert check(False).status_code == 200 and send(last).status_code == 200, last
    assert check(False).status_code == 200; r = send("111122223338"); assert r.status_code == 409 and r.json()["detail"]["code"] == "many"
    # the money did come, with an earlier number: a person finds it later, and the payment is completed all the same
    late = lambda: [x for x in client.get("/admin/money/utr-checks?state=refused", headers=admin).json()["items"] if x["orderId"] == oid]; found = lambda n: client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "in the bank", "utr": n})      # noqa: E731
    assert len(late()) == 1 and check(False).status_code == 409 and found("999900001111").status_code == 422 and see()["phase"] == "utr_refused"      # turned down once is enough, and never with a number the payer didn't send
    assert found("111122223335").status_code == 200 and see()["phase"] == "paid" and not late() and found("111122223335").status_code == 409
    with SessionLocal() as db: v = db.get(M.KV, (D.NS, oid)).value; assert v["utr"] == "111122223335" and v["state"] == "paid" and {b["utr"] for b in v["before"]} == {"111122223333", "111122223336", "111122223337"}


def test_a_cancelled_payment_is_never_completed(client, riya, admin, monkeypatch):
    """Not found, then cancelled by the payer: money that turns up has to go back, and staff are told so."""
    from app.cache import cache
    for k in ("money", "payDirectUpi"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); oid = order("ord_words_void", provider="upi_direct", provider_ref=None, pay_url=None); at = f"/admin/money/utr-checks/{oid}"
    assert client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "555566667777"}).status_code == 200 and client.post(at, headers=admin, json={"ok": False, "note": "not in the bank"}).status_code == 200 and client.post(f"/me/orders/{oid}/cancel", headers=riya, json={}).status_code == 200
    r = client.post(at, headers=admin, json={"ok": True, "note": "found"}); assert r.status_code == 409 and r.json()["detail"]["code"] == "cancelled" and "send it back" in r.text and client.get(f"/me/orders/{oid}", headers=riya).json()["phase"] == "cancelled"
    assert oid not in client.get("/admin/money/utr-checks?state=refused", headers=admin).text


def test_try_again_leads_to_a_page_the_app_has(client):
    with SessionLocal() as db:
        o = M.Order(id="ord_x", user_id="usr_riya", ref_id="r1", creator_id="u2", amount=100, currency="INR", status="failed", kind="tip")
        for k, f in order_open.SEE.items(): o.kind = k; assert (got := f(db, o)) is None or got[0] in APP_ROUTES, (k, got)
    assert set(RESTART.values()) <= APP_ROUTES, set(RESTART.values()) - APP_ROUTES


@pytest.mark.parametrize("status,says", [("unknown", "Waiting for the bank"), ("failed", "Payment failed"), ("voided", "Payment cancelled"), ("chargeback", "Your bank took this payment back"), ("paid", "Payment received")])
def test_the_page_a_bank_sends_people_back_to(client, status, says):
    from app.pay_pages import sig
    oid = order(f"ord_words_h{status}"[:40], status, provider="payu", provider_ref="x"); t = client.get(f"/pay/back/{oid}?t={sig(oid)}").text
    assert (says if status != "unknown" else "We are checking your payment") in t and ("successful" not in t)
    g = client.get(f"/pay/go/{oid}?t={sig(oid)}").text; assert ("Waiting for the bank" in g and "Start again" not in g) if status == "unknown" else ("closed" in g or "Already paid" in g)


def test_my_month_counts_what_was_kept_and_open_work_is_open_work(client, riya, admin, monkeypatch):
    from app import money_next as N
    from app.cache import cache
    for k in ("money", "spendCategories", "financeScore", "cashbackList"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); s = M.now_ms() - 1000; oid = order("ord_words_kept", "paid", kind="gift"); order("ord_words_test", "paid", kind="gift", test_mode=True)
    with SessionLocal() as db:
        was = N._spent(db, "usr_riya", s).get("gift", 0); db.add_all([R.Refund(order_id=oid, amount=4_000, reason="x", status="processed", requested_by="t"), R.Refund(order_id=oid, amount=2_000, reason="asked only", status="requested", requested_by="t")]); db.commit()
        assert N._spent(db, "usr_riya", s)["gift"] == was - 4_000 and N._spent(db, "usr_riya", s, test=True)["gift"] >= was + 6_000
    assert "asked only" not in client.get("/me/wallet/cashback", headers=riya).text
    fixes = lambda: {x["what"]: x["count"] for x in client.get("/admin/finance/health", headers=admin).json()["fixes"]}      # noqa: E731
    before = fixes().get("UPI payments to check", 0)
    with SessionLocal() as db:
        for i, st in enumerate(("waiting", "paid", "refused")): db.merge(M.KV(ns="utr_check", key=f"ord_health{i}", value={"utr": f"99998888777{i}", "uid": "usr_riya", "amount": 1, "state": st, "at": 1}))
        db.commit()
    assert fixes()["UPI payments to check"] == before + 1
    with SessionLocal() as db:
        for i in range(3): db.delete(db.get(M.KV, ("utr_check", f"ord_health{i}")))
        db.commit()


def test_paid_with_credits_is_not_money_a_second_time(client, riya, admin, monkeypatch):
    """The money came when the credits were bought (#173). An order paid with them is shown to the person in words without a bank, and is in no sum of money: not theirs, not the company's."""
    from app import finance_close as FC, growth_metrics as G, money_next as N, raji_bills as RJ, routes_books as RB, routes_recon as RC
    from app.activity import today
    from app.cache import cache
    for k in ("money", "transactions", "moneyStatement", "rji", "rajiBills", "personBilling"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); month, day = today()[:7], today(); now = M.now_ms(); order("ord_words_cash", "paid", kind="service", ref_id="x", creator_id=None); look = lambda p: (r := client.get(p, headers=admin), r.raise_for_status(), r.json())[2]      # noqa: E731
    def sums() -> dict:
        with SessionLocal() as db:
            a = db.get(M.User, "usr_riya")
            out = {"my month": N._spent(db, "usr_riya", now - HOUR), "gateways": N._by_gateway(db, now - HOUR, now + HOUR), "the day": {k: v for k, v in FC.figures(db, day).items() if k in ("paid", "gross", "refunded")}, "books": RB.settlement(fromMs=now - HOUR, toMs=now + HOUR, provider=None, format="json", a=a, db=db)["totals"],
                   "check": {k: v for k, v in RC.ledger_check(db)[0].items() if k in ("paidOrders", "gross", "refunded", "net")}, "per person": [x["revenuePaise"] for x in G.arpu(months=1, a=a, db=db)["months"]], "raji": RJ.bill_answer(db, a, "how much did I pay this month")["say"]}
        fin, bi, sold = look("/admin/finance/overview?months=1"), look("/admin/bi/overview")["monetisation"], look("/admin/finance/sales?months=1")
        return {**out, "finance": {k: fin[k] for k in ("revenue", "refunds", "providers") if k in fin} or fin["currency"], "bi": bi["gross"], "sales": [sold["byKind"], sold["byState"]], "one person": look("/admin/users/usr_riya/billing")["totals"], "home": look("/admin/overview")["periods"]["day"]["paidPaise"]}
    before = sums(); oid = order("ord_words_credits", "paid", kind="service", ref_id="y", creator_id=None, provider="credits", provider_ref=None, pay_url=None, amount=7_300)
    with SessionLocal() as db: db.add(R.Refund(order_id=oid, amount=1_100, reason="x", status="processed", requested_by="t")); db.commit()
    after = sums(); assert after == before, {k: (before[k], after[k]) for k in before if before[k] != after[k]}
    d = client.get(f"/me/orders/{oid}", headers=riya).json(); assert d["credits"] and d["phase"] == "part_back" and d["say"] == "₹11 of your ₹73 was given back to you as service credits."
    t = client.get(f"/me/transactions?month={month}", headers=riya).json(); mine = {x["id"]: x for x in t["items"]}; assert mine[oid]["credits"] and not mine["ord_words_cash"]["credits"]
    assert t["totals"]["paid"] == sum(x["amount"] for x in t["items"] if x["state"] == "paid" and not x["test"] and not x["credits"]) and t["next"] is None
    s = client.get(f"/me/wallet/statement?month={month}", headers=riya).json(); assert s["paid"] == sum(x["amount"] for x in s["items"] if not x["test"] and not x["credits"]) and next(x for x in s["items"] if x["id"] == oid)["credits"]
    assert "with service credits, not counted" in client.get(f"/me/wallet/statement?month={month}&fmt=csv", headers=riya).text
