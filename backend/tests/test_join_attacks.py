"""Attacks on the joining fee and on "payments only where switched on" (vibeloop8; REST_23 Z, Z2). What a changed app, a second phone, a late gateway or another person could try."""
# ruff: noqa: F811
import threading
import pytest
from app import join_fee as J, models as M, models_recon as RR, money_pauses as MP
from app.db import SessionLocal
from app.routes_money import create_order, mark_paid
from tests.test_join_fee import F, WHY, accept, open_, pay, person  # noqa: F401

def state(client, h): j = client.get("/me/join", headers=h).json(); return j["state"], j["why"]
def paid(oid):
    with SessionLocal() as db: o = db.get(M.Order, oid); mark_paid(db, oid, o.provider); db.commit()
def orders(uid):
    with SessionLocal() as db: return db.query(M.Order).filter(M.Order.user_id == uid).count()
def together(*fs):
    out, gate = [None] * len(fs), threading.Barrier(len(fs))
    def run(i, f):
        gate.wait(10)
        try: out[i] = f()
        except Exception as e: out[i] = e      # noqa: BLE001  looked at by the test
    ts = [threading.Thread(target=run, args=x) for x in enumerate(fs)]; [t.start() for t in ts]; [t.join(60) for t in ts]; return out


PARTS = 12      # one walk took over 900 s on CI (run 50978…, shard 3), a quarter still 3 to 5 min (26 Dec); each part walks every 12th address


@pytest.mark.timeout(900)   # every address with every method, twice
@pytest.mark.parametrize("part", range(PARTS))
def test_a_waiting_account_reaches_nothing_outside_the_list(client, open_, part):
    """Every address that asks for a sign-in, with every method: uploads, chats, posts, payments, settings."""
    from app.main import app
    uid, h = person(client); bad = []; n = 0
    def walk(rs, pre=""):
        for r in rs:
            if hasattr(r, "original_router"): yield from walk(r.original_router.routes, pre + (getattr(getattr(r, "include_context", None), "prefix", "") or "")); continue
            for m in (getattr(r, "methods", None) or set()) - {"HEAD", "OPTIONS"}: yield m, pre + r.path
    import re, threading
    from concurrent.futures import ThreadPoolExecutor, wait
    from starlette.testclient import TestClient
    todo = [(m, p) for m, path in sorted(set(walk(app.routes))) if not (J.free(p := re.sub(r"\{[^}]+\}", "x", path)) or p.startswith(("/docs", "/openapi", "/redoc")))][part::PARTS]
    mine = threading.local(); made = []
    def one(mp):      # every route, both calls, in 8 threads (CI timed out at 900 s walking them one by one)
        if not hasattr(mine, "c"): mine.c = TestClient(client.app, raise_server_exceptions=False); made.append(mine.c)
        m, p = mp; j = None if m == "GET" else {}
        if mine.c.request(m, p, json=j).status_code != 401: return None      # open without an account, or not found. Still 401 with a sign-in: a gateway's or a partner's own signature, no account reaches it
        r = mine.c.request(m, p, headers=h, json=j)
        return (1, None if r.status_code == 401 or (r.status_code == 403 and r.headers.get("x-error-code") == "join_fee") else (m, p, r.status_code))
    ex = ThreadPoolExecutor(4); futs = [(mp, ex.submit(one, mp)) for mp in todo]; got = []; late = []      # 4 threads, under the DB pool (CI 50567787417 hung in waiter.acquire with 8)
    wait([f for _, f in futs], timeout=420)      # one shared wait, not 60 s per stuck future
    for mp, f in futs:
        if not f.done() or f.cancelled() or f.exception(): late.append(mp); continue      # stuck or failed: asked again alone below, never skipped
        if (x := f.result()): got.append(x)
    ex.shutdown(wait=False, cancel_futures=True)
    wait([f for _, f in futs], timeout=120)      # every thread ends (or is cancelled) before the real client goes on: a thread left reading kv blocked the next DROP TABLE and every read behind it (CI 50960788781)
    for c in made:
        try: c.__exit__(None, None, None) if getattr(c, "portal", None) else c.close()      # ends the client's portal thread and its open requests, not only the socket
        except Exception: pass
    made.clear()
    from tests.conftest import _end_other_backends
    _end_other_backends()      # a thread that still holds a connection (and its kv read lock) is ended here, before the real client's requests and the next DROP TABLE kv
    for m, p in late:      # the same two calls, alone, with the real client
        if client.request(m, p, json=None if m == "GET" else {}).status_code == 401: got.append((1, (m, p, 0)))
    def again(m, p):      # a thread's answer that was not 401/join_fee (e.g. two threads seeding one table at once) is asked again alone, with the real client
        r = client.request(m, p, headers=h, json=None if m == "GET" else {})
        return None if r.status_code == 401 or (r.status_code == 403 and r.headers.get("x-error-code") == "join_fee") else (m, p, r.status_code)
    n = len(got); bad = [x for b in sorted(b for _, b in got if b) if (x := again(*b[:2]))]
    assert n > 900 // PARTS, n
    assert not bad, (len(bad), bad[:40])
    assert state(client, h)[0] == "wait" and orders(uid) == 0

def test_the_app_cannot_say_paid(client, open_):
    uid, h = person(client); accept(uid); r = client.post("/me/join/pay", headers=h, json={"amount": 50_000, "status": "paid", "state": "open", "paid": True}); oid = r.json()["orderId"]
    for m, p, j in (("GET", f"/me/orders/{oid}?status=paid", None), ("POST", f"/me/orders/{oid}/check", {"status": "paid"}), ("POST", "/me/join/pay", {"amount": 1, "orderId": oid, "status": "paid"}), ("POST", f"/admin/join/people/{uid}", {"to": "open", "reason": "let me in"}), ("PUT", "/me", {"role": "admin", "join": {"state": "open"}})):
        client.request(m, p, headers=h, json=j); assert state(client, h)[0] == "wait", p
    for n in (1, 49_999, 50_001): assert client.post("/me/join/pay", headers=h, json={"amount": n}).json()["code"] == "price_changed"
    for n in (0, -50_000, 1.5, "free"): assert client.post("/me/join/pay", headers=h, json={"amount": n}).status_code == 422
    assert client.put("/me/join/place", headers=h, json={"state": "TN"}).json()["code"] == "place_set"      # not after the price was seen on a payment page

def test_one_accounts_payment_opens_only_that_account(client, open_):
    a, ha = person(client); b, hb = person(client); x = pay(client, a, ha, done=False)["orderId"]
    for m, p in (("GET", f"/me/orders/{x}"), ("POST", f"/me/orders/{x}/retry"), ("POST", f"/me/orders/{x}/check"), ("GET", f"/me/invoices/{x}"), ("GET", f"/me/invoices/{x}/pdf")): assert client.request(m, p, headers=hb, json={} if m == "POST" else None).status_code in (403, 404, 405), p
    paid(x); assert state(client, ha) == ("open", "paid") and state(client, hb)[0] == "wait" and client.get("/me/join", headers=hb).json()["pay"] is None
    same = {**hb, "Idempotency-Key": "the-same-key-for-both"}; c, hc = person(client); accept(b); accept(c)
    y, z = client.post("/me/join/pay", headers=same, json={"amount": 50_000}).json(), client.post("/me/join/pay", headers={**hc, "Idempotency-Key": "the-same-key-for-both"}, json={"amount": 50_000}).json(); assert y["orderId"] != z["orderId"]

def test_two_taps_and_two_phones_make_one_page(client, open_):
    uid, h = person(client); accept(uid); tap = lambda k: lambda: client.post("/me/join/pay", headers={**h, "Idempotency-Key": k}, json={"amount": 50_000})      # noqa: E731
    rs = together(tap("phone-one-1"), tap("phone-two-2"), tap("phone-one-1")); ids = {r.json().get("orderId") for r in rs if r.status_code == 200}
    assert len(ids) == 1 and all(r.status_code in (200, 409) for r in rs) and orders(uid) == 1, [r.text for r in rs]

def test_the_same_message_twice_at_once_and_late(client, open_):
    uid, h = person(client); x = pay(client, uid, h, done=False)["orderId"]; assert not [e for e in together(*[lambda: paid(x)] * 3) if e]
    paid(x)
    with SessionLocal() as db:
        assert db.query(M.Notice).filter_by(user_id=uid, title="Welcome to LoopVib").count() == 1 and db.query(M.Audit).filter(M.Audit.action == "join.open", M.Audit.detail.startswith(uid)).count() == 1 and db.query(RR.Refund).filter_by(order_id=x).count() == 0

def test_paid_after_the_switch_went_off_goes_back_once(client, open_):
    """The person opened the page, the admin turned the fee off, then the bank said yes."""
    uid, h = person(client); x = pay(client, uid, h, done=False)["orderId"]
    with SessionLocal() as db: J.turned_off(db, "base", {"features": {"joinFee": True}}, {"features": {"joinFee": False}}); db.commit()
    assert state(client, h) == ("open", "off") and client.post("/me/join/pay", headers=h, json={"amount": 50_000}).json()["code"] == "already_open"
    for _ in range(2): paid(x)
    with SessionLocal() as db: assert db.get(M.Order, x).status == "paid" and [r.amount for r in db.query(RR.Refund).filter_by(order_id=x)] == [50_000]
    assert state(client, h) == ("open", "off")

def test_two_real_payments_for_one_account_keep_one(client, open_):
    """An expired page that was paid after all, and a new one."""
    uid, h = person(client); x = pay(client, uid, h, done=False)["orderId"]
    with SessionLocal() as db: o = db.get(M.Order, x); o.status = "expired"; db.commit()
    y = pay(client, uid, h)["orderId"]; assert y != x and state(client, h) == ("open", "paid"); paid(x); paid(x)
    with SessionLocal() as db: assert [(r.order_id, r.amount) for r in db.query(RR.Refund).filter(RR.Refund.order_id.in_([x, y]))] == [(x, 50_000)]
    assert client.get("/me/join", headers=h).json()["paid"]["orderId"] == y

def test_refund_then_use(client, admin, open_):
    uid, h = person(client); x = pay(client, uid, h)["orderId"]; url = f"/admin/join/people/{uid}"
    assert client.post(url, headers=admin, json={"to": "wait", **WHY}).status_code == 409      # nothing went back: nobody can close it
    with SessionLocal() as db: J.money_gone(db, db.get(M.Order, x)); db.commit()
    assert client.post(url, headers=admin, json={"to": "wait", **WHY}).status_code == 200 and state(client, h)[0] == "wait" and client.get("/me/credits", headers=h).status_code == 403
    paid(x); assert state(client, h)[0] == "wait"      # the old payment doesn't open it a second time
    with SessionLocal() as db: o = db.get(M.Order, x); o.status = "refunded"; db.commit()
    assert pay(client, uid, h)["orderId"] != x and state(client, h) == ("open", "paid")

def test_five_people_at_once(client, open_):
    ps = [person(client) for _ in range(5)]; [accept(u) for u, _ in ps]
    rs = together(*[(lambda h: lambda: client.post("/me/join/pay", headers=h, json={"amount": 50_000}).json()["orderId"])(h) for _, h in ps]); assert len(set(rs)) == 5, rs
    assert not [e for e in together(*[(lambda x: lambda: paid(x))(x) for x in rs]) if e]
    assert all(state(client, h) == ("open", "paid") and client.get("/me/join", headers=h).json()["paid"]["orderId"] == x for (_, h), x in zip(ps, rs))


# ---------------------------------------------------------------- Z2: only what the admin switched on
def make(db, kind, amount=4900): return create_order(db, db.get(M.User, "usr_riya"), kind=kind, ref_id="z2_" + kind, creator_id=None, amount=amount, currency="INR", provider=None, description="d")
@pytest.mark.parametrize("kind", MP.KINDS)
def test_every_kind_is_refused_while_off(client, riya, open_, monkeypatch, kind):
    n = orders("usr_riya")
    for k in ("payments", f"pay_{kind}"):
        monkeypatch.setitem(F, k, False)
        with SessionLocal() as db:
            assert not MP.shown(db, db.get(M.User, "usr_riya"), kind)
            with pytest.raises(Exception) as e: make(db, kind)
        assert getattr(e.value, "status_code", 0) == 409, e.value
        monkeypatch.setitem(F, k, True)
    assert orders("usr_riya") == n

def test_a_kind_nobody_listed_is_off(client, open_):
    with SessionLocal() as db:
        assert not MP.shown(db, db.get(M.User, "usr_riya"), "brand_new")
        with pytest.raises(Exception): make(db, "brand_new")

def test_off_in_the_middle_of_a_payment(client, riya, open_, monkeypatch):
    """What is under way is finished, also late; receipts and money back stay; nothing new begins."""
    tip = lambda n: client.post("/money/tips", headers=riya, json={"to": "u4", "amount": n})      # noqa: E731  as an old app sends it
    a, b = tip(1_100).json()["orderId"], tip(1_200).json()["orderId"]
    with SessionLocal() as db: db.get(M.Order, b).at -= 40 * 86_400_000; db.commit()      # its time ran out long ago
    monkeypatch.setitem(F, "payments", False)
    for x in (a, b): assert client.get(f"/me/orders/{x}", headers=riya).status_code == 200; paid(x); paid(x)
    with SessionLocal() as db: assert {db.get(M.Order, x).status for x in (a, b)} == {"paid"}
    ids = {i.get("orderId", i.get("id")) for i in client.get("/me/invoices", headers=riya).json()["items"]}; assert {a, b} <= ids and tip(1_300).status_code == 409 and client.get("/me/refund-requests", headers=riya).status_code == 200
