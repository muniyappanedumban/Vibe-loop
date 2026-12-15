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
