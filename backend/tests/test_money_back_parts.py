"""Money given back by the admin, first a part and then the rest, for every kind of payment (vl5, 26 Dec 2026): only the admin pages' own addresses
and the test gateway, no real money. After the part the order stays paid and what was bought goes on; after the rest it is refunded. The journal, the
GST record and the person's own papers (receipt, refund, bill: PDF and photo) agree to the paisa."""
import time
import pytest
from sqlalchemy import func, select
from app import models as M, models_recon as R
from app.config_resolver import BASE
from app.db import SessionLocal
from app.money_pauses import KINDS, NAMES

FILES = ("money", "invoicePdf", "transactions", "billPhoto", "moneyStatement")
HELD = {"shop_wallet", "shop_order", "shop_fee", "shop_banner", "lift_fee", "ad_topup"}      # booked as held money, not as a sale
OURS = {"tip", "gift", "membership", "product", "coaching", "booking"}      # a creator gets the larger share


@pytest.fixture()
def files(monkeypatch):
    from app import gst, sandbox
    from app.cache import cache
    monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True)      # the test gateway, never a real one
    for k in FILES: monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(gst, "on", lambda db: True); cache.clear(); yield; cache.clear()


def bought(kind: str, amount: int = 10_000) -> str:
    from app import routes_money as RM
    oid = f"ord_part_{kind}"[:40]
    with SessionLocal() as db:
        db.merge(M.Order(id=oid, user_id="usr_riya", kind=kind, ref_id=f"part_{kind}", creator_id="u2" if kind in OURS else None, amount=amount, currency="INR", status="created",
                         provider="razorpay", provider_ref=f"sbx_part_{kind}", pay_url="https://x", test_mode=True, at=M.now_ms(), note="")); db.commit()
        assert RM.mark_paid(db, oid, "razorpay").status == "paid", kind; db.commit()
    return oid

def gateway(db, rids: list[str]) -> int:
    from app.journal import JournalEntry as E, JournalLine as L
    return int(db.scalar(select(func.coalesce(func.sum(L.amount), 0)).join(E, E.id == L.entry_id).where(E.idem.in_([f"refund:{r}" for r in rids]), L.account == "gateway_clearing")) or 0)

def taxed(db, refs: list[str]) -> list[int]:
    from app.gst import TaxSnapshot as T
    return [int(x or 0) for x in db.execute(select(func.sum(T.gross), func.sum(T.taxable), func.sum(T.cgst + T.sgst + T.igst)).where(T.ref.in_(refs))).one()]


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_a_part_and_then_the_rest(client, admin, riya, kind, files):
    oid = bought(kind); me = lambda p: client.get(p, headers=riya)      # noqa: E731
    ask = lambda n=None: client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "walk", **({"amount": n} if n else {})})      # noqa: E731
    with SessionLocal() as db: own = list(db.scalars(select(R.Refund.id).where(R.Refund.order_id == oid, R.Refund.status == "requested")))
    for rid in own:      # there was nothing to give for it, so the server asked for the money back itself; staff may say no and decide on their own
        assert client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "failed"}).status_code == 200, kind
    left = lambda: {k: v for k, v in client.get(f"/admin/money/orders/{oid}/back", headers=admin).json().items() if k in ("back", "coming", "left", "send")}      # noqa: E731  what staff read before they type an amount
    assert left() == {"back": 0, "coming": 0, "left": 10_000, "send": "test"} and ask(10_001).status_code == 400, f"{kind}: more than was paid"
    a = ask(3_333); assert a.status_code == 200 and a.json()["remaining"] == 6_667, (kind, a.text)
    page = lambda: {k: v for k, v in me(f"/me/orders/{oid}").json().items() if k in ("phase", "back")}; assert page() == {"phase": "paid", "back": {"done": 0, "coming": 3_333}}, (kind, page())      # noqa: E731  what the person reads on the payment page
    no = ask(6_668); assert no.status_code == 400 and "₹66.67" in no.text and left() == {"back": 0, "coming": 3_333, "left": 6_667, "send": "test"}, f"{kind}: more than what is left, while the first is on its way"
    a = a.json(); sent = client.post(f"/admin/money/refunds/{a['id']}/send", headers=admin); assert sent.status_code == 200 and sent.json()["status"] == "processed" and sent.json()["orderStatus"] == "paid", (kind, sent.text)
    assert page() == {"phase": "part_back", "back": {"done": 3_333, "coming": 0}}, (kind, page())
    paper = me(f"/me/invoices/{oid}").json(); assert paper["status"] == "paid" and [x["amount"] for x in paper["creditNotes"]] == [3_333], (kind, paper)
    with SessionLocal() as db:
        assert gateway(db, [a["id"]]) == -3_333, kind
        from app.gst import TaxSnapshot as T
        sale = db.scalar(select(T).where(T.ref == f"sale:{oid}"))
    b = ask(); assert b.status_code == 200 and b.json()["remaining"] == 0 and b.json()["amount"] == 6_667, (kind, b.text); b = b.json()
    sent = client.post(f"/admin/money/refunds/{b['id']}/send", headers=admin); assert sent.status_code == 200 and sent.json()["orderStatus"] == "refunded", (kind, sent.text)
    assert client.post(f"/admin/money/refunds/{b['id']}/send", headers=admin).status_code == 409 and ask(1).status_code == 409, f"{kind}: never twice"
    with SessionLocal() as db:
        assert gateway(db, [a["id"], b["id"]]) == -10_000, kind
        if sale: assert taxed(db, [f"sale:{oid}", f"refund:{a['id']}", f"refund:{b['id']}"]) == [0, 0, 0], f"{kind}: tax is left after everything went back"
        else: assert kind in HELD or not taxed(db, [f"refund:{a['id']}", f"refund:{b['id']}"])[0], kind
    assert page()["phase"] == "back" and left()["left"] == 0, (kind, page())
    rows = client.get(f"/admin/money/refunds?orderId={oid}&status=processed", headers=admin).json(); assert {(x["amount"], x["orderAmount"], x["test"], x["name"]) for x in rows} == {(3_333, 10_000, True, NAMES[kind]), (6_667, 10_000, True, NAMES[kind])}, (kind, rows)
    paper = me(f"/me/invoices/{oid}").json(); assert paper["status"] == "refunded" and sum(x["amount"] for x in paper["creditNotes"]) == 10_000, (kind, paper)
    for path in (f"/me/invoices/{oid}/pdf", f"/me/refunds/{a['id']}/pdf", f"/me/refunds/{b['id']}/pdf", f"/me/transactions/{oid}/file?format=pdf", f"/me/transactions/{oid}/file?format=pdf&copy=share",
                 f"/me/transactions/back:{a['id']}/file?format=pdf"):
        f = me(path); assert f.status_code == 200 and f.content[:5] == b"%PDF-" and len(f.content) > 1_000 and "attachment" in f.headers["content-disposition"], (kind, path, f.status_code, f.text[:200])
    f = me(f"/me/transactions/{oid}/file?format=png"); assert f.status_code == 200 and f.content[:4] == b"\x89PNG", (kind, f.text[:200])


def test_a_payment_to_our_own_upi_id_goes_back_by_hand(client, admin, riya, files):
    """Only a person at the bank can send that money: a part with its UTR, then the rest. No button pretends to do it."""
    from app import routes_money as RM
    oid = "ord_part_own_upi"; ask = lambda **k: client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "walk", **k})      # noqa: E731
    with SessionLocal() as db:
        db.merge(M.Order(id=oid, user_id="usr_riya", kind="tip", ref_id="u2", creator_id="u2", amount=10_000, currency="INR", status="created", provider="upi_direct", provider_ref=None, pay_url=None, test_mode=False, at=M.now_ms(), note="")); db.commit()
        assert RM.mark_paid(db, oid, "upi_direct", 10_000).status == "paid"; db.commit()
    assert client.get(f"/admin/money/orders/{oid}/back", headers=admin).json()["send"] == "hand"
    for n, (amount, phase) in enumerate(((2_500, "part_back"), (None, "back"))):
        r = ask(**({"amount": amount} if amount else {})).json(); at = f"/admin/money/refunds/{r['id']}"
        assert client.post(f"{at}/send", headers=admin).status_code == 409 and client.put(at, headers=admin, json={"status": "processed"}).status_code == 400      # no company to send it, and no number yet
        assert client.put(at, headers=admin, json={"status": "processed", "providerRef": f"4123456789{n:02d}"}).status_code == 200 and client.get(f"/me/orders/{oid}", headers=riya).json()["phase"] == phase


def test_how_the_money_of_a_payment_goes_back(client, admin, files, monkeypatch):
    """The payment company is offered only with its switch on and its keys there; the test gateway only while it is on; everything else by hand."""
    from app import routes_integrations as RI, sandbox
    from app.cache import cache
    with SessionLocal() as db:
        for oid, p, ref in (("ord_way_real", "razorpay", "pl_real"), ("ord_way_nokeys", "payu", "x"), ("ord_way_test", "razorpay", "sbx_way"), ("ord_way_own", "upi_direct", None)):
            db.merge(M.Order(id=oid, user_id="usr_riya", kind="tip", ref_id="u2", creator_id="u2", amount=100, currency="INR", status="paid", provider=p, provider_ref=ref, test_mode=False, at=M.now_ms(), paid_at=M.now_ms(), note=""))
        db.commit()
    monkeypatch.setattr(RI, "get_config", lambda db, p: {"keyId": "x"} if p == "razorpay" else None)
    way = lambda: {k: client.get(f"/admin/money/orders/ord_way_{k}/back", headers=admin).json()["send"] for k in ("real", "nokeys", "test", "own")}      # noqa: E731
    assert way() == {"real": "hand", "nokeys": "hand", "test": "test", "own": "hand"}
    monkeypatch.setitem(BASE["features"], "refundSend", True); cache.clear(); assert way() == {"real": "gateway", "nokeys": "hand", "test": "test", "own": "hand"}
    monkeypatch.setattr(sandbox, "SANDBOX_MONEY", False); assert way()["test"] == "hand"
    assert client.get("/admin/money/orders/ord_way_none/back", headers=admin).status_code == 404


def test_a_month_of_payments_tells_what_came_back(client, admin, riya, files):
    """The person's own month: a part refund counts, a test payment is shown and not counted; as a list, PDF, Excel and CSV."""
    from app.activity import today
    now, month = M.now_ms(), today()[:7]
    with SessionLocal() as db:
        for i, (st, test, back) in enumerate((("paid", False, 4_000), ("refunded", False, 0), ("paid", True, 0))):
            db.add(M.Order(id=f"ord_month{i}", user_id="usr_riya", kind="tip", ref_id="u2", creator_id="u2", amount=10_000, currency="INR", status=st, provider="razorpay", provider_ref=f"p{i}", test_mode=test, at=now, paid_at=now, note=""))
            if back: db.add(R.Refund(order_id=f"ord_month{i}", amount=back, reason="x", status="processed", requested_by="t")); db.add(R.Refund(order_id=f"ord_month{i}", amount=1_000, reason="x", status="requested", requested_by="t"))
        db.commit()
    me = riya; d = client.get(f"/me/wallet/statement?month={month}", headers=me).json()
    assert (d["paid"], d["back"], d["total"]) == (20_000, 14_000, 6_000) and {x["id"]: (x["back"], x["test"]) for x in d["items"] if x["id"].startswith("ord_month")} == {"ord_month0": (4_000, False), "ord_month1": (10_000, False), "ord_month2": (0, True)}
    for fmt, head in (("pdf", b"%PDF-"), ("xlsx", b"PK"), ("csv", "\ufeffWhen".encode())):
        f = client.get(f"/me/wallet/statement?month={month}&fmt={fmt}", headers=me); assert f.status_code == 200 and f.content.startswith(head) and f'loopvib-{month}.{fmt}' in f.headers["content-disposition"], (fmt, f.text[:200])
    assert "Part given back" in f.text and "60.00" in f.text and "test, not counted" in f.text


def test_a_creators_month_as_a_file(client, riya, files):
    for fmt, head in (("pdf", b"%PDF-"), ("xlsx", b"PK")):
        f = client.get(f"/me/earnings/statement?format={fmt}", headers=riya); assert f.status_code == 200 and f.content.startswith(head), (fmt, f.text[:200])
    assert client.get("/me/earnings/statement?format=csv", headers=riya).status_code == 200 and client.get("/me/earnings/statement?format=doc", headers=riya).status_code == 422


def test_the_ad_wallets_month_adds_up(client, admin, riya, files):
    """The business's own statement: what the month began with, every movement, what is left; only its own, and only while the papers are switched on."""
    from app import models_ads as A
    from app.routes_advertisers import wallet, wallet_add
    now = M.now_ms()
    with SessionLocal() as db:
        db.add(A.Advertiser(id="adv_month", owner_id="usr_riya", business_name="Riya Sweets", email="r@example.in", category="food", status="verified")); db.flush()
        wallet_add(db, "adv_month", "topup", 50_000, idem="m1", note="test mode"); wallet_add(db, "adv_month", "spend", -12_000, idem="m2"); wallet_add(db, "adv_month", "promo", 1_000, idem="m3"); wallet_add(db, "adv_month", "adjust", -700, idem="gift-out:g1", note="Gift to Other"); wallet_add(db, "adv_month", "adjust", 700, idem="m4", note="put right"); db.commit()
        db.execute(A.AdWalletEntry.__table__.update().where(A.AdWalletEntry.idem == "m1").values(at=now - 70 * 86_400_000)); db.commit(); left = wallet(db, "adv_month")
    d = client.get("/business/billing/statement", headers=riya).json()
    assert (d["opening"], d["in"], d["out"], d["closing"]) == (50_000, 1_700, 12_700, 39_000) and d["closing"] == left == d["rows"][-1]["left"] and {r["what"] for r in d["rows"]} == {"Ads", "Promo credit", "Ad credit given to another business", "Corrected by our team"}      # a gift is no correction
    for fmt, head in (("pdf", b"%PDF-"), ("xlsx", b"PK"), ("csv", "\ufeffDay".encode())):
        f = client.get(f"/business/billing/statement?fmt={fmt}", headers=riya); assert f.status_code == 200 and f.content.startswith(head), (fmt, f.text[:200])
    assert "390.00" in f.text and client.get("/business/billing/statement?month=2026-13", headers=riya).status_code == 400
    assert client.get("/business/billing/statement", headers=admin).status_code in (403, 404)      # somebody without a business


def test_the_receipt_of_money_added_to_an_ad_wallet(client, admin, riya, files, monkeypatch):
    """The business that added it gets the receipt; another business, a payment for something else and a switch that is off get none."""
    from app import models_ads as A
    from app.cache import cache
    from app.routes_advertisers import wallet_add
    now = M.now_ms(); get = lambda oid, who: client.get(f"/business/billing/receipts/{oid}/pdf", headers=who)      # noqa: E731
    with SessionLocal() as db:
        mine = db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == "usr_riya"))
        if not mine: mine = "adv_receipt"; db.add(A.Advertiser(id=mine, owner_id="usr_riya", business_name="Riya Sweets", email="r@example.in", category="food", status="verified")); db.flush()
        db.add(A.Advertiser(id="adv_other", owner_id="u2", business_name="Other", email="o@example.in", category="food", status="verified")); db.flush()
        for oid, uid, kind, adv in (("ord_rc_mine", "usr_riya", "ad_topup", mine), ("ord_rc_other", "u2", "ad_topup", "adv_other"), ("ord_rc_tip", "usr_riya", "tip", None)):
            db.merge(M.Order(id=oid, user_id=uid, kind=kind, ref_id=adv or "u2", amount=50_000, currency="INR", status="paid", provider="razorpay", provider_ref=f"p_{oid}", test_mode=False, at=now, paid_at=now, note="")); db.flush()
            if adv: wallet_add(db, adv, "topup", 50_000, idem=f"topup:{oid}", order_id=oid)
        db.commit()
    f = get("ord_rc_mine", riya); assert f.status_code == 200 and f.content[:5] == b"%PDF-" and "attachment" in f.headers["content-disposition"], f.text[:200]
    for oid in ("ord_rc_other", "ord_rc_tip", "ord_none"): assert get(oid, riya).status_code == 404, oid
    monkeypatch.setitem(BASE["features"], "invoicePdf", False); cache.clear(); assert get("ord_rc_mine", riya).status_code == 404


def test_a_refund_that_failed_and_was_done_again(client, admin, riya, files):
    """The payer is told of what is still missing only, and staff are never led to give the same money back twice: once in one sum, once in two parts."""
    from app import refund_requests as RR
    oid = bought("tip", 12_000); ask = lambda n: client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "amount": n, "reason": "walk"}).json()["id"]; put = lambda rid, **b: client.put(f"/admin/money/refunds/{rid}", headers=admin, json=b)      # noqa: E731
    me = lambda: {x["id"][5:]: x["phase"] for x in client.get("/me/transactions?limit=100", headers=riya).json()["items"] if x["id"].startswith("back:") and client.get(f"/me/transactions/{x['id']}", headers=riya).status_code == 200}      # noqa: E731
    row = lambda rid: next(x for x in client.get(f"/admin/money/refunds?orderId={oid}", headers=admin).json() if x["id"] == rid)      # noqa: E731
    def fail(n): r = ask(n); assert put(r, status="failed").status_code == 200; time.sleep(0.003); return r
    a = fail(5_000); assert me()[a] == "refund_failed" and "again" not in row(a)      # nothing has taken its place: the payer is told that our team is on it
    b = ask(2_000); time.sleep(0.003); assert a in me() and "again" not in row(a)      # a part of it is no replacement
    c = ask(3_000); assert me() == {b: "refund_coming", c: "refund_coming"} and row(a)["again"] == c      # the two parts add up to it
    for x in (b, c): assert client.post(f"/admin/money/refunds/{x}/send", headers=admin).status_code == 200
    time.sleep(0.003); d = fail(1_000); e = fail(1_000); f = ask(1_000); assert row(d)["again"] == e and row(e)["again"] == f and "again" not in row(f) and set(me()) == {b, c, f}      # failed twice, then written down once more
    with SessionLocal() as db:      # the person's request follows it to the newest
        t = M.Ticket(code="VL-again1", reporter_id="usr_riya", category="refund", target_type="order", target_id=oid, details="other\n", evidence=[], priority="high", status="actioned", at=1, updated_at=1, history=[{"at": 1, "status": "actioned", "refundId": d, "public": "Approved"}]); db.add(t); db.commit()
        assert RR.rj(db, t)["refund"]["id"] == f and RR.rj(db, t)["status"] == "approved"
    assert client.post(f"/admin/money/refunds/{f}/send", headers=admin).status_code == 200
    with SessionLocal() as db: assert RR.rj(db, db.scalar(select(M.Ticket).where(M.Ticket.code == "VL-again1")))["status"] == "refunded"


def test_a_refund_written_down_by_mistake(client, admin, riya, files):
    """The wrong sum was typed: it is taken back, the payer waits for nothing, the request it answered is open again; never for one that was sent."""
    oid = bought("gift"); q = client.post("/me/refund-requests", headers=riya, json={"orderId": oid, "reason": "accidental", "note": ""}).json(); r = client.post(f"/admin/money/refund-requests/{q['id']}/approve", headers=admin, json={"amount": 9_000}).json()["refund"]["id"]
    put = lambda rid, **b: client.put(f"/admin/money/refunds/{rid}", headers=admin, json=b); mine = lambda: next(x for x in client.get("/me/refund-requests", headers=riya).json() if x["id"] == q["id"])      # noqa: E731
    assert mine()["status"] == "approved" and put(r, status="processed", mistake=True, providerRef="x").status_code == 409 and put(r, status="failed", mistake=True).status_code == 200
    m = mine(); assert m["status"] == "requested" and m["refund"] is None and "by mistake" in m["message"] and f"back:{r}" not in client.get("/me/transactions?limit=100", headers=riya).text
    assert next(x for x in client.get(f"/admin/money/refunds?orderId={oid}", headers=admin).json() if x["id"] == r)["again"] == "mistake" and client.get(f"/admin/money/orders/{oid}/back", headers=admin).json()["left"] == 10_000
    n = client.post(f"/admin/money/refund-requests/{q['id']}/approve", headers=admin, json={"amount": 900}).json(); assert n["status"] == "approved" and n["refund"]["amount"] == 900 and mine()["refund"]["id"] == n["refund"]["id"]
    assert client.post(f"/admin/money/refunds/{n['refund']['id']}/send", headers=admin).status_code == 200 and put(n["refund"]["id"], status="failed", mistake=True).status_code == 409 and mine()["status"] == "refunded"
