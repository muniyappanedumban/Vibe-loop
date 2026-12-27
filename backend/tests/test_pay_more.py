"""16 Dec: gateway messages listed, money files, month close, coupon rules, what we have for a dispute, notices about a payment."""
import pytest
from sqlalchemy import select
from app import models as M, pay_more as P, pay_notices as N
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_coupons import made, shop  # noqa: F401
from tests.test_finance_close import on, order, yesterday  # noqa: F401
DAY = 86_400_000

def test_messages_are_listed_and_refused_ones_dont_flood(client, admin, riya):
    P._last.clear(); P._missed.clear()
    for _ in range(3): assert client.post("/webhooks/razorpay", content=b"{}", headers={"x-razorpay-signature": "x"}).status_code == 401
    P._last.clear(); assert client.post("/webhooks/payu", content=b"a=1", headers={"content-type": "application/x-www-form-urlencoded"}).status_code == 401
    P._last.clear(); client.post("/webhooks/razorpay", content=b"{}")
    assert client.get("/admin/money/events", headers=riya).status_code == 403
    d = client.get("/admin/money/events", headers=admin).json(); rz = next(g for g in d["gateways"] if g["name"] == "razorpay")
    assert rz["count"]["refused"] >= 4 and rz["lastRefused"] and not rz["lastMessage"]
    assert [r["n"] for r in d["rows"] if r["gateway"] == "razorpay"][:2] == [3, 1] and all(r["result"] == "refused" for r in d["rows"])
    P.told("_wh_cashfree", (), {"ok": True, "order": "o1", "status": "paid"}); P.told("_wh_razorpayx", (), {})      # payouts aren't payments
    assert client.get("/admin/money/events?gateway=cashfree&result=received", headers=admin).json()["rows"][0]["order"] == "o1"

def test_files(client, admin, riya):
    now = M.now_ms(); q = f"?from={now - DAY}&to={now + DAY}"
    for w in P.FILES:
        r = client.get(f"/admin/money/files/{w}{q}", headers=admin); assert r.status_code == 200 and "," in r.text, w
    assert client.get(f"/admin/money/files/journal{q}&format=xlsx", headers=admin).content[:2] == b"PK"
    tb = client.get(f"/admin/money/files/trial-balance{q}", headers=admin).text.strip().splitlines()[-1].split(","); assert tb[0] == "total" and tb[2] == tb[3]
    assert client.get(f"/admin/money/files/nope{q}", headers=admin).status_code == 404 and client.get(f"/admin/money/files/journal{q}", headers=riya).status_code == 403
    assert client.get(f"/admin/money/files/journal?from=0&to={now}", headers=admin).status_code == 400

def test_month(client, admin, on, monkeypatch):
    import app.finance_close as F
    day, at = yesterday(); m = day[:7]; U = f"/admin/money/close-month/{m}"; order(at, amount=7000)
    monkeypatch.setattr(P, "_today", lambda: "2999-01-01")
    before = client.get(U, headers=admin).json(); assert before["figures"]["gross"] >= 7000 and day in before["openDays"]
    assert client.post(U, headers=admin, json={}).status_code == 409                                  # open days and no note
    c = client.post(U, headers=admin, json={"note": "first month, days not used yet"}).json(); assert c["closed"] and c["changedSinceClose"] is None
    order(at, amount=500); assert client.get(U, headers=admin).json()["changedSinceClose"]["gross"] == 500
    assert not client.post(U + "/reopen", headers=admin, json={"reason": "a late payment came in"}).json()["closed"]
    monkeypatch.setattr(P, "_today", F._today)
    assert client.post(f"/admin/money/close-month/{F._today()[:7]}", headers=admin, json={"note": "this is far too early"}).status_code == 409
    assert client.get("/admin/money/close-month/2026-13", headers=admin).status_code == 422

def test_coupon_rules(client, riya, shop):  # noqa: F811
    pid, full = shop; ask = lambda c: client.post("/money/coupon", headers=riya, json={"code": c, "planId": pid})  # noqa: E731
    made("CAPPED", percent=50, maxOff=200); assert ask("CAPPED").json()["amount"] == full - 200
    made("BIGONLY", percent=10, minPrice=full + 1); assert ask("BIGONLY").status_code == 409
    made("FORSOME", percent=10, people=["someoneelse"]); assert ask("FORSOME").status_code == 409
    me = client.get("/me", headers=riya).json()["handle"].lower(); made("FORRIYA", percent=10, people=[me]); assert ask("FORRIYA").status_code == 200
    with SessionLocal() as db:
        uid = db.scalar(select(M.User.id).where(M.User.handle.ilike(me))); o = M.Order(user_id=uid, kind="subscription", ref_id=pid, amount=100, currency="INR", provider="razorpay", status="paid", paid_at=M.now_ms()); db.add(o); db.commit(); oid = o.id
    made("FIRSTONE", percent=10, firstOnly=True); assert ask("FIRSTONE").status_code == 409
    with SessionLocal() as db: db.delete(db.get(M.Order, oid)); db.commit()
    assert ask("FIRSTONE").status_code == 200

def test_dispute_proof(client, admin, riya):
    _, at = yesterday(); oid = order(at); U = "/admin/money/disputes"
    did = client.post(U, headers=admin, json={"orderId": oid, "amount": 100, "providerRef": "disp_proof1", "reason": "card"}).json()["id"]; P1 = f"{U}/{did}/proof"
    assert client.post(P1, headers=riya, json={"note": "x"}).status_code == 403 and client.post(P1, headers=admin, json={}).status_code == 400
    assert client.post(P1, headers=admin, json={"dueAt": at + 9 * DAY}).json()["dueAt"] == at + 9 * DAY
    d = client.post(P1, headers=admin, json={"note": "Delivery shown in the app"}).json(); assert d["proof"][0]["note"].startswith("Delivery") and d["dueAt"] == at + 9 * DAY
    assert client.post(f"{U}/{did}/resolve", headers=admin, json={"outcome": "won", "note": "bank agreed"}).status_code in (200, 202)

def test_notices_and_mail(client, monkeypatch):
    from app.cache import cache
    from app.providers import smtp
    _, at = yesterday(); oid = order(at, status="created"); sent = []
    def over():
        with SessionLocal() as db: N.tell(db, db.get(M.Order, oid), "over"); db.commit()
        with SessionLocal() as db: return len(db.scalars(select(M.Notice).where(M.Notice.user_id == "u1", M.Notice.title == N.WORDS["over"][0])).all()), db.get(M.KV, (N.NS, f"{oid}:over")) is not None
    n, _ = over(); assert over() == (n, False)                                                          # both off: nothing
    for k in ("money", "payNotDone", "payMail"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); assert over() == (n + 1, True)
    ok = {"v": False}; monkeypatch.setattr(smtp, "config", lambda db: {"host": "x", "fromEmail": "a@b.c"})
    post = lambda cfg, **k: (sent.append(k), {"ok": ok["v"], "message": "m"})[1]  # noqa: E731
    with SessionLocal() as db: db.get(M.User, "u1").email = "payer@example.com"; db.commit(); assert N.send_due(db, post=post) == 0
    ok["v"] = True
    with SessionLocal() as db: assert N.send_due(db, post=post) == 1 and N.send_due(db, post=post) == 0
    assert len(sent) == 2 and "₹100.00" in sent[1]["body"] and "http" not in sent[1]["body"]

def test_every_invoice_in_one_file(client, admin, riya, monkeypatch):
    import io, zipfile
    from app.cache import cache
    day, at = yesterday(); oid = order(at); U = f"/admin/finance/invoices.zip?from={day[:7]}&to={day[:7]}&category=orders"
    assert client.get(U, headers=admin).status_code == 404
    for k in ("money", "invoiceRegister", "invoicePdf"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); assert client.get(U, headers=riya).status_code == 403
    z = zipfile.ZipFile(io.BytesIO(client.get(U, headers=admin).content)); n = z.namelist()
    assert "list.csv" in n and any(oid in x and z.read(x)[:4] == b"%PDF" for x in n) and z.read("list.csv").decode().count("\n") == len(n)
    import app.routes_invoice_register as R
    monkeypatch.setattr(R, "ZIP_MAX", 0); assert client.get(U, headers=admin).status_code == 400

# ---------- pause, a buyer's GSTIN, debit notes, the largest payment of a way, how it was paid ----------
def switches(monkeypatch, *ks):
    from app.cache import cache
    for k in ("money", *ks): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()

def test_pause_a_plan(client, admin, riya, shop, monkeypatch):  # noqa: F811
    from app import plan_pause as PP
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); switches(monkeypatch); pid = shop[0]; now = M.now_ms()
    with SessionLocal() as db:
        uid = db.scalar(select(M.User.id).where(M.User.id == "usr_riya")); o = M.Order(user_id=uid, kind="subscription", ref_id=pid, amount=100, currency="INR", provider="razorpay", status="paid", paid_at=now); db.add(o); db.flush()
        s = M.Subscription(user_id=uid, plan_id=pid, status="active", renews_at=now + 10 * DAY, order_id=o.id); db.add(s); db.commit(); sid, oid = s.id, o.id
    act = lambda p: client.post(f"/me/subscription/{p}", headers=riya)  # noqa: E731
    try:
        assert act("pause").status_code == 404; switches(monkeypatch, "planPause")
        d = act("pause").json(); assert d["paused"]["daysLeft"] == 9 and client.get("/me/subscription", headers=riya).json()["subscription"] is None
        assert act("pause").status_code == 404 and client.post("/money/subscribe", headers=riya, json={"planId": pid}).status_code == 409
        with SessionLocal() as db: assert PP.end_due(db) == 0
        d = act("unpause").json(); assert d["paused"] is None and abs(d["subscription"]["renewsAt"] - (M.now_ms() + 10 * DAY)) < 120_000
        assert act("pause").status_code == 409                                                        # once in a paid time
        with SessionLocal() as db:                                                                     # over its longest time: it starts by itself; refunded: it ends
            x = db.get(M.Subscription, sid); x.status = "paused"; db.add(M.KV(ns=PP.NS, key=sid, value={"left": 5 * DAY, "at": 1, "until": 2})); db.commit()
            assert PP.end_due(db) == 1; db.refresh(x); assert x.status == "active"
            x.status = "paused"; db.add(M.KV(ns=PP.NS, key=sid, value={"left": 5 * DAY, "at": 1, "until": M.now_ms() + DAY})); db.get(M.Order, oid).status = "refunded"; db.commit()
        act("unpause")
        with SessionLocal() as db: assert db.get(M.Subscription, sid).status == "cancelled"
        assert client.put("/admin/subscriptions/pause-days", headers=admin, json={"days": 45}).json()["days"] == 45 and client.put("/admin/subscriptions/pause-days", headers=admin, json={"days": 0}).status_code == 422
    finally:
        with SessionLocal() as db:
            from app.routes_subs import SubEvent, SubLifecycle
            for c, col in ((SubEvent, SubEvent.sub_id), (SubLifecycle, SubLifecycle.sub_id)): db.query(c).filter(col == sid).delete()
            db.delete(db.get(M.Subscription, sid)); db.delete(db.get(M.Order, oid)); db.commit()

G = "33AABCU9603R1Z"
def gstin():
    from app.routes_org import gstin_ok
    return next(G + c for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if gstin_ok(G + c))

def test_gst_number_of_a_buyer_then_a_debit_note(client, admin, riya, monkeypatch):
    from app import gst, journal
    from tests.test_makerchecker import finance_staff
    switches(monkeypatch); B = "/me/billing-details"; body = {"name": "Riya Stores", "gstin": gstin().lower(), "address": "1 Market Road, Chennai"}; D = "/admin/finance/debit-notes"
    assert client.put(B, headers=riya, json=body).status_code == 404 and client.get(D, headers=admin).status_code == 404
    switches(monkeypatch, "buyerGstin", "debitNotes")
    assert client.put(B, headers=riya, json={**body, "gstin": G + "?"}).status_code == 400 and client.put(B, headers=riya, json=body).json()["details"]["gstin"] == gstin()
    with SessionLocal() as db:
        old = db.get(M.KV, ("money", "gst")); was = dict(old.value) if old else None; db.merge(M.KV(ns="money", key="gst", value={**gst.DEFAULTS, "rateBps": 1800, "enabled": True, "gstin": gstin(), "stateCode": "33"})); db.commit()
        o = M.Order(user_id="usr_riya", kind="subscription", ref_id="x", amount=11800, currency="INR", provider="razorpay", status="paid", paid_at=M.now_ms(), test_mode=False); db.add(o); db.flush(); oid = o.id
        assert journal._gst(db, "subscription", f"sale:{oid}", 11800, "usr_riya", False) == 1800; db.commit()
    try:
        d = client.get(f"/me/invoices/{oid}", headers=riya).json(); assert d["tax"]["buyer"]["gstin"] == gstin() and d["tax"]["buyer"]["name"] == "Riya Stores"
        client.delete(B, headers=riya); assert client.get(f"/me/invoices/{oid}", headers=riya).json()["tax"]["buyer"]["name"] == "Riya Stores"      # an old receipt stays
        note = {"ref": oid, "amount": 1180, "reason": "Two more seats in October", "idemKey": "note-0001"}
        r = client.post(D, headers=admin, json=note); assert r.status_code == 202 and client.get(D, headers=admin).json()["items"] == []
        two = finance_staff(client); assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=two, json={}).json()["status"] == "executed"
        x = client.get(D, headers=admin).json(); n = x["items"][0]; assert x["toCome"] == 1180 and (n["taxable"], n["cgst"], n["sgst"]) == (1000, 90, 90)
        with SessionLocal() as db: b = journal.balances(db); assert b["receivable"] == 1180 and sum(b.values()) == 0
        mon = __import__("datetime").datetime.fromtimestamp((M.now_ms() + 19_800_000) / 1000, __import__("datetime").timezone.utc).strftime("%Y-%m")
        assert any(c["noteType"] == "D" and c["value"] == 1180 for c in client.get(f"/admin/gst/gstr1?month={mon}", headers=admin).json()["cdnr"])
        assert client.get(f"{D}/{n['id']}/pdf", headers=admin).content[:4] == b"%PDF" and client.get(f"{D}/{n['id']}/pdf", headers=riya).status_code == 403
        assert client.post(f"{D}/{n['id']}/received", headers=admin, json={"reference": "UTR1234"}).json()["receivedAt"] and client.post(f"{D}/{n['id']}/received", headers=admin, json={"reference": "UTR1234"}).status_code == 409
        with SessionLocal() as db: assert journal.balances(db)["receivable"] == 0
        assert client.post(D, headers=admin, json={**note, "ref": "nothing-here", "idemKey": "note-0002"}).status_code == 404
    finally:
        with SessionLocal() as db:
            if was is None: db.delete(db.get(M.KV, ("money", "gst")))
            else: db.get(M.KV, ("money", "gst")).value = was
            db.commit()

def test_the_largest_payment_of_a_way(client, admin):
    from app import pay_methods as PM
    from fastapi import HTTPException
    with SessionLocal() as db:
        was = PM.settings(db); assert PM.check_order(db, 5000) is None
        db.merge(M.KV(ns="money", key="methods", value={**was, "maxOf": {**was["maxOf"], "card": 4000}})); db.commit()
        assert PM.check_order(db, 5000) == {"upi": True, "card": False, "netbanking": True, "wallet": True} and PM.check_order(db, 4000) is None
        s = PM.settings(db); assert PM.wider(s, {**s, "maxOf": {**s["maxOf"], "card": 0}}) == ["maxOf.card"] and PM.wider(was, s) == []
        only = {**was, "upi": {**was["upi"], "enabled": False}, "netbanking": False, "wallet": False, "maxOf": {**was["maxOf"], "card": 4000}}; db.merge(M.KV(ns="money", key="methods", value=only)); db.commit()
        with pytest.raises(HTTPException): PM.check_order(db, 5000)
        db.delete(db.get(M.KV, ("money", "methods"))); db.commit()
    assert PM.problem({"maxOf": {"upi": 5}}) and PM.problem({"maxOf": {"card": 5}}) and not PM.problem({"maxOf": {"card": 0}})

def test_how_it_was_paid(client, admin):
    import json
    assert P.how("razorpay", json.dumps({"payload": {"payment": {"entity": {"method": "upi", "error_description": None}}}}).encode()) == {"way": "upi"}
    assert P.how("payu", b"status=failure&mode=CC&error_Message=Card+refused&txnid=o9") == {"way": "cc", "why": "Card refused", "order": "o9"}
    assert P.how("phonepe", b'{"payload": {"merchantOrderId": "o1", "paymentDetails": [{"paymentMode": "UPI_QR"}]}}') == {"way": "upi qr", "order": "o1"} and P.how("cashfree", b"not json") == {}
    P.note_how("phonepe", (b'{"payload": {"paymentDetails": {"a": 1}}}',), {"order": "o1"})      # another shape: no error
    _, at = yesterday(); oid = order(at)
    P.note_how("razorpay", (json.dumps({"payload": {"payment": {"entity": {"method": "card"}}}}).encode(),), {"order": oid})
    assert client.get(f"/admin/money/orders?q={oid}", headers=admin).json()["orders"][0]["way"] == "card"

def test_bank_statement_and_failed_payments_and_low_credits(client, admin, riya, monkeypatch):
    import datetime as dt
    from app import journal, routes_risk as RR, service_credits as SC
    ref = "setl_bankcheck"; today = dt.datetime.fromtimestamp((M.now_ms() + IST_) / 1000, dt.timezone.utc).date().isoformat()
    with SessionLocal() as db: journal.on_settlement(db, "razorpay", ref, 100_000, 2_000, 360, "t"); journal.on_settlement(db, "cashfree", "setl_two", 5_000, 0, 0, "t"); db.commit()
    r = client.post("/admin/money/bank-check", headers=admin, json={"rows": [{"date": today, "amount": 97_640, "text": f"NEFT {ref.upper()}"}, {"date": today, "amount": 777, "text": "rent back"}]}).json()
    assert r["agree"] == 1 and any(x["ref"] == "setl_two" for x in r["notAtBank"]) and not any(x["ref"] == ref for x in r["notAtBank"]) and [x["amount"] for x in r["notInBooks"]] == [777]
    assert client.post("/admin/money/bank-check", headers=riya, json={"rows": [{"date": today, "amount": 5}]}).status_code == 403
    for _ in range(3): order(M.now_ms(), status="failed")
    with SessionLocal() as db:
        cfg = {**RR.DEFAULTS, "failedOrders24h": 3}; assert RR.d_failed(db, cfg, M.now_ms()) == []
        assert any(f and f.subject_id == "u1" for f in RR.d_failed(db, {**cfg, "failedCheck": True}, M.now_ms())); db.rollback()
        SC._entry(db, "usr_riya", "topup", "t:low", available=30); switches(monkeypatch, "creditsLow"); said = lambda: len(db.scalars(select(M.Notice).where(M.Notice.user_id == "usr_riya", M.Notice.title == "Your service credits are low")).all())  # noqa: E731
        left = SC.balance(db, "usr_riya")["available"]; SC.spend(db, "usr_riya", left - 12, "low-a"); assert said() == 0
        SC.spend(db, "usr_riya", 5, "low-b"); SC.spend(db, "usr_riya", 1, "low-c"); assert said() == 1; db.rollback()
IST_ = 19_800_000

def test_paid_mail_carries_the_receipt_and_top_up_has_its_own_words(client, monkeypatch):
    from app.cache import cache
    from app.providers import smtp
    _, at = yesterday(); oid = order(at); top = order(at, status="created"); sent = []
    for k in ("money", "payNotDone", "payMail"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); monkeypatch.setattr(smtp, "config", lambda db: {"host": "x", "fromEmail": "a@b.c"}); post = lambda cfg, **k: (sent.append(k), {"ok": True})[1]  # noqa: E731
    def go(i, what):
        with SessionLocal() as db: db.get(M.User, "u1").email = "payer@example.com"; N.tell(db, db.get(M.Order, i), what); db.commit()
        with SessionLocal() as db: assert N.send_due(db, post=post) == 1
        return sent[-1]
    assert "pdf" not in go(oid, "paid")                                      # invoicePdf off
    monkeypatch.setitem(BASE["features"], "invoicePdf", True); cache.clear(); name, body = go(oid, "paid")["pdf"]
    assert name == f"LoopVib-{oid}.pdf" and body[:5] == b"%PDF-" and "pdf" not in go(oid, "refund")
    with SessionLocal() as db: db.get(M.Order, top).kind = "ad_topup"; db.commit()
    assert "top-up" in go(top, "over")["subject"]
    with SessionLocal() as db: assert db.scalar(select(M.Notice).where(M.Notice.user_id == "u1", M.Notice.route == "Business", M.Notice.title.like("%top-up%")))

def test_expected_payout_day(client, admin, riya):
    import datetime as dt
    from app.money_limits import DEFAULTS
    assert P.bank_day(dt.date(2026, 12, 11), 2) == dt.date(2026, 12, 15) and P.bank_day(dt.date(2026, 12, 14), 1) == dt.date(2026, 12, 15)      # a Friday and a Monday
    assert all(DEFAULTS[f"settleDays_{g}"] == 0 for g in P.GATEWAYS) and client.get("/admin/money/expected", headers=riya).status_code == 403
    _, at = yesterday(); oid = order(at)
    with SessionLocal() as db: o = db.get(M.Order, oid); o.provider, o.test_mode, o.paid_at = "payu", False, M.now_ms(); db.commit(); n = o.amount
    r = client.get("/admin/money/expected", headers=admin).json(); assert any(x["gateway"] == "payu" and x["amount"] >= n for x in r["notSet"]) and not any(x["gateway"] == "payu" for x in r["rows"])
    with SessionLocal() as db: k = db.get(M.KV, ("money", "settings")); old = dict(k.value) if k else {}; db.merge(M.KV(ns="money", key="settings", value={**old, "settleDays_payu": 3})); db.commit()
    try: r = client.get("/admin/money/expected", headers=admin).json(); assert any(x["gateway"] == "payu" and x["amount"] >= n for x in r["rows"]) and not any(x["gateway"] == "payu" for x in r["notSet"])
    finally:
        with SessionLocal() as db: db.merge(M.KV(ns="money", key="settings", value=old)); db.commit()
