"""Bills (REST_23 Z3): one page, the owner's bill only, the same words on PDF, picture and page, and one bill in Hush for one payment."""
import io, secrets
import pytest
from sqlalchemy import select
from app import invoice_pdf as P, models as M, routes_money as RM, transactions as T
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_recon import Refund

ALL = ("transactions", "billPhoto", "billSend", "billHush", "invoicePdf", "money")


@pytest.fixture()
def on(client, monkeypatch):
    for k in ALL: monkeypatch.setitem(BASE["features"], k, True)

def order(uid, status="created", amount=19900, kind="product", test=False, **k):
    oid = f"ord_{secrets.token_hex(6)}"
    with SessionLocal() as db:
        db.add(M.Order(id=oid, user_id=uid, kind=kind, ref_id="x", amount=amount, provider="razorpay", provider_ref=f"pay_{oid[4:]}", test_mode=test, status=status, paid_at=M.now_ms() if status == "paid" else None, **k)); db.commit()
    return oid

def me(client, h): return client.get("/me", headers=h).json()["id"]
def hush(uid):
    with SessionLocal() as db:
        c = db.scalar(select(M.Conv).where(M.Conv.pair_key == f"loopvib:{uid}")); return (c.id, [(m.id, m.text) for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id).order_by(M.ChatMsg.at))]) if c else (None, [])


def test_off_is_not_there_and_receipts_stay(client, riya):
    oid = order(me(client, riya), "paid")
    for path in ("", f"/{oid}", f"/{oid}/file"): assert client.get(f"/me/transactions{path}", headers=riya).status_code == 404
    assert client.get(f"/me/invoices/{oid}", headers=riya).status_code == 200


def test_the_list_says_paid_back_failed_waiting(client, riya, on):
    uid = me(client, riya); paid = order(uid, "paid"); wait = order(uid); bad = order(uid, "failed"); test = order(uid, "paid", 5000, test=True)
    with SessionLocal() as db: r = Refund(order_id=paid, amount=9900, reason="asked", status="processed", requested_by="@a", processed_at=M.now_ms(), provider_ref="rf_secret9"); db.add(r); db.commit(); rid = r.id
    month = T.dt.datetime.fromtimestamp(M.now_ms() / 1000, T.PA.IST).strftime("%Y-%m"); before = client.get(f"/me/transactions?month={month}", headers=riya).json()
    state = {x["id"]: x["state"] for x in before["items"]}; assert (state[paid], state[wait], state[bad], state[f"back:{rid}"]) == ("paid", "waiting", "failed", "refunded")
    assert {x["id"]: x["hasBill"] for x in before["items"]}[wait] is False and before["totals"]["refunded"] >= 9900
    real = sum(x["amount"] for x in before["items"] if x["state"] == "paid" and not x["test"]); assert before["totals"]["paid"] == real and any(x["id"] == test for x in before["items"])
    only = client.get(f"/me/transactions?month={month}&state=failed", headers=riya).json()["items"]; assert bad in {x["id"] for x in only} and {x["state"] for x in only} == {"failed"}
    got, cur = [], None
    while True:      # page by page: nothing twice, nothing left out
        d = client.get("/me/transactions", params={"month": month, "limit": 2, **({"before": cur} if cur else {})}, headers=riya).json(); got += [x["id"] for x in d["items"]]; cur = d["next"]
        if not cur: break
    assert got == [x["id"] for x in before["items"]]
    assert client.get("/me/transactions?month=2020-01", headers=riya).json()["items"] == [] and client.get("/me/transactions?month=2026-13", headers=riya).status_code == 422
    with SessionLocal() as db: rows = T.mine(db, db.get(M.User, uid), month); assert [x["id"] for x in rows] == got[:50] and "rf_secret9" not in str(rows)


def test_a_bill_is_given_to_its_owner_only(client, riya, admin, on):
    oid = order(me(client, admin), "paid"); none = "ord_000000000000"
    for path in ("", "/file", "/file?format=png", "/file?copy=share"):
        a, b = (client.get(f"/me/transactions/{i}{path}", headers=riya) for i in (oid, none)); assert a.status_code == b.status_code == 404 and a.json() == b.json()
        assert client.get(f"/me/transactions/{oid}{path}").status_code == 401
    assert client.get(f"/me/transactions/{order(me(client, riya))}/file", headers=riya).status_code == 404      # not paid yet


def test_pdf_picture_and_page_say_the_same(client, riya, on, monkeypatch):
    from PIL import Image
    uid = me(client, riya); oid = order(uid, "paid", 123456); drawn = []; real = P.picture; monkeypatch.setattr(P, "picture", lambda L: drawn.append(L) or real(L)); pdf = P.render_lines; monkeypatch.setattr(P, "render_lines", lambda L: drawn.append(L) or pdf(L))
    a = client.get(f"/me/transactions/{oid}/file?format=pdf&copy=share", headers=riya); b = client.get(f"/me/transactions/{oid}/file?format=png&copy=share", headers=riya)
    wide = Image.open(io.BytesIO(b.content)).size[0]; assert a.content[:4] == b"%PDF" and wide == 1080 and "no-store" in b.headers["cache-control"]
    assert drawn[0] == drawn[1] and ["Total paid", "Rs 1,234.56"] in drawn[0]["rows"]
    d = client.get(f"/me/transactions/{oid}", headers=riya).json(); assert d["shared"] == T.shown(drawn[0]) and d["bill"]["orderId"] == oid
    said = str(d["shared"]); assert oid not in said and oid[4:].upper() not in said and f"pay_{oid[4:]}" not in said      # no order number, no payment reference on the copy for others
    own = client.get(f"/me/transactions/{oid}/file", headers=riya); assert own.status_code == 200 and oid in str(drawn[-1])


def test_a_picture_grows_with_its_words_and_shows_a_test():
    from PIL import Image
    d = {"id": "RCPT-1", "orderId": "ord_1", "kind": "product", "label": "தமிழ் हिंदी " + "Long" * 80, "document": "Receipt", "amount": 100, "currency": "INR", "paidAt": M.now_ms(), "status": "paid", "testMode": True}
    one = P.bill_lines({**d, "label": "A"}, {}, "Riya"); long = P.bill_lines(d, {"legalName": "L", "address": "word " * 90}, "Riya"); assert "TEST" in one["title"] and one["test"]
    a, b = (Image.open(io.BytesIO(P.picture(x))) for x in (one, long)); assert b.size[1] > a.size[1] and a.size[0] == b.size[0] == 1080
    plain = Image.open(io.BytesIO(P.picture({**one, "test": False}))); pink = (0xFB, 0xE3, 0xE3)
    assert pink in {c for _, c in a.getcolors(1 << 24)} and pink not in {c for _, c in plain.getcolors(1 << 24)}


def test_one_payment_one_bill_in_hush(client, riya, on):
    uid = me(client, riya); oid = order(uid); other = order(uid, "failed")
    assert not [i for i, _ in hush(uid)[1] if oid in i]
    for _ in range(3):      # the gateway's message comes three times
        with SessionLocal() as db: RM.mark_paid(db, oid, "razorpay", 19900); db.commit()
    cid, ms = hush(uid); mine = [(i, t) for i, t in ms if oid in i]; assert len(mine) == 1 and not [i for i, _ in ms if other in i]
    assert mine[0][1].startswith("Payment successful!") and "₹199.00" in mine[0][1] and f"Order ID: {oid}" in mine[0][1] and f"pay_{oid[4:]}" not in mine[0][1]
    c = client.get(f"/conv/{cid}/messages", headers=riya)
    assert c.status_code == 200 and oid in c.text
    assert client.post(f"/conv/{cid}/messages", headers=riya, json={"kind": "text", "text": "hello"}).status_code in (403, 409)      # can't be answered


def test_each_event_is_said_once_and_only_when_it_happened(client, riya, admin, on):
    """The owner's six messages: waiting, not paid, refund asked for, refund sent; nothing before the server knows it."""
    from app import pay_orders as PO
    uid = me(client, riya); said = lambda x: [(i, t) for i, t in hush(uid)[1] if x in i]      # noqa: E731
    bad = order(uid); odd = order(uid); good = order(uid); assert not said(bad) and not said(odd)      # only started: nothing is said
    for _ in range(2):
        with SessionLocal() as db: PO.apply(db, bad, {"state": "dead"}, "test"); PO.apply(db, odd, {"state": "down"}, "test", claimed_paid=True); RM.mark_paid(db, good, "razorpay", 19900); db.commit()
    assert [i for i, _ in said(bad)] == [f"cm_over_{bad}"] and "unsuccessful" in said(bad)[0][1]
    assert [i for i, _ in said(odd)] == [f"cm_wait_{odd}"] and "don't pay again" in said(odd)[0][1]
    r = client.post("/admin/money/refunds", headers=admin, json={"orderId": good, "amount": 5000, "reason": "they asked"}); assert r.status_code == 200, r.text
    rid = r.json()["id"]; assert [i for i, _ in said(rid)] == [f"cm_ask_{rid}"]
    for _ in range(2): client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "processed", "providerRef": "rf_1"})
    assert [i for i, _ in said(rid)] == [f"cm_ask_{rid}", f"cm_back_{rid}"] and "has been sent" in said(rid)[1][1]
    assert client.get(f"/me/transactions/back:{rid}", headers=riya).json()["state"] == "refunded"


def test_confirmed_only_when_the_store_said_yes(client, riya, on):
    from types import SimpleNamespace as N
    from app import shop_orders as SO
    uid = me(client, riya); o = N(id="sor_aa11", buyer_id=uid, number="LV-AAAA-BBBB"); p = N(id=f"sop_{secrets.token_hex(5)}"); assert T._accepted in SO.ON_MOVE
    with SessionLocal() as db:
        for frm, to in (("", "placed"), ("placed", "refused"), ("accepted", "packed")): T._accepted(db, o, p, frm, to)
        db.commit(); assert not [1 for i, _ in hush(uid)[1] if p.id in i]
        for _ in range(2): T._accepted(db, o, p, "placed", "accepted")
        db.commit(); m = db.get(M.ChatMsg, f"cm_yes_{p.id}"); assert m.ref["order"] == "sor_aa11" and "LV-AAAA-BBBB" in m.text
    assert len([1 for i, _ in hush(uid)[1] if p.id in i]) == 1


def test_the_chat_goes_with_the_account(client, on):
    from app.routes_trust import purge_user
    uid = f"bye{secrets.token_hex(6)}"
    with SessionLocal() as db: db.add(M.User(id=uid, email=f"{uid}@example.com", handle=f"@{uid}", name="Bye", password_hash="!x", role="creator", hue=1, created_at=M.now_ms(), profile={}, settings={})); db.commit()
    oid = order(uid)
    with SessionLocal() as db: RM.mark_paid(db, oid, "razorpay", 19900); db.commit()
    assert hush(uid)[1]
    with SessionLocal() as db: purge_user(db, db.get(M.User, uid), "test"); db.commit()
    with SessionLocal() as db: assert db.get(M.ChatMsg, f"cm_bill_{oid}") is None and db.scalar(select(M.Conv).where(M.Conv.pair_key == f"loopvib:{uid}")) is None


def test_their_own_switch_and_leaving(client, riya, admin, on):
    uid = me(client, riya); url = "/me/transactions/auto"; assert client.put(url, headers=riya, json={"on": False}).json() == {"auto": False}
    oid = order(uid)
    with SessionLocal() as db: RM.mark_paid(db, oid, "razorpay", 19900); db.commit()
    assert not [i for i, _ in hush(uid)[1] if oid in i]
    assert client.post(f"/admin/bills/{oid}/again", headers=admin, json={"reason": "they asked"}).status_code == 409      # staff can't go past it
    assert client.put(url, headers=riya, json={"on": True}).json() == {"auto": True}
    assert client.post(f"/admin/bills/{oid}/again", headers=admin, json={"reason": "they asked"}).json()["sent"]; assert [1 for i, _ in hush(uid)[1] if oid[4:] in i] == [1]
    assert client.post(f"/admin/bills/{oid}/again", headers=riya, json={"reason": "they asked"}).status_code == 403


def test_a_bill_that_cant_be_posted_never_stops_a_payment(client, riya, on, monkeypatch):
    oid = order(me(client, riya)); monkeypatch.setattr(T, "_post", lambda *a: 1 / 0)
    with SessionLocal() as db: RM.mark_paid(db, oid, "razorpay", 19900); db.commit()
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "paid"


def test_staff_words_and_kinds(client, riya, admin, on):
    u = "/admin/bills"; assert client.get(u, headers=riya).status_code == 403
    assert client.put(u, headers=admin, json={"words": "Thank you", "logo": False, "kinds": {"product": False}, "reason": "test"}).json()["words"] == "Thank you" and client.put(u, headers=admin, json={"kinds": {"nothing": True}, "reason": "test"}).status_code == 422
    uid = me(client, riya); oid = order(uid)
    with SessionLocal() as db: RM.mark_paid(db, oid, "razorpay", 19900); db.commit()
    assert not [i for i, _ in hush(uid)[1] if oid in i] and ["", "Thank you"] in client.get(f"/me/transactions/{oid}", headers=riya).json()["shared"]
    client.put(u, headers=admin, json={"words": "", "logo": True, "kinds": {"product": True}, "reason": "test"})


def test_tx_lines_only_with_their_switch_and_only_what_is_kept(client, riya, on, monkeypatch):
    uid = me(client, riya); oid = order(uid, "paid", 25000); wait = order(uid)
    assert "detail" not in client.get(f"/me/transactions/{oid}", headers=riya).json()      # txLines OFF: the page is as before
    monkeypatch.setitem(BASE["features"], "txLines", True)
    d = client.get(f"/me/transactions/{oid}", headers=riya).json(); x = d["detail"]
    assert x["lines"] == [{"key": "item", "name": "Product", "amount": 25000}] or (len(x["lines"]) == 1 and x["lines"][0]["amount"] == 25000)
    assert x["way"] == "online" and x["ref"] == f"pay_{oid[4:]}" and x["gst"] is None and x["number"] is None and f"pay_{oid[4:]}" not in str(d["shared"])
    w = client.get(f"/me/transactions/{wait}", headers=riya).json()["detail"]; assert w["way"] is None and w["ref"] is None      # not paid: no way and no reference are made up
    with SessionLocal() as db: r = Refund(order_id=oid, amount=5000, reason="asked", status="requested", requested_by="@a", provider_ref="rf_x1"); db.add(r); db.commit(); rid = r.id
    back = client.get(f"/me/transactions/{oid}", headers=riya).json()["detail"]["steps"][-1]; assert back["key"] == "refund_asked" and back["amount"] == 5000      # how much goes back is said
    b = client.get(f"/me/transactions/back:{rid}", headers=riya).json()["detail"]; assert b["lines"][0]["amount"] == 5000 and b["ref"] is None      # the reference only once it was sent
