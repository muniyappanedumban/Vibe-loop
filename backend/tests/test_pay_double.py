"""Nobody pays twice, on each of the five gateways (vibeloop8; REST_23 Z6). Made-up gateway answers: no network, no real keys."""
# ruff: noqa: F811
import uuid
import httpx, pytest
from app import models as M, pay_orders as PO
from app.db import SessionLocal
from tests.conftest import login
from tests.test_join_attacks import together
from tests.test_pay_activate import KEYS, gate, person  # noqa: F401
from tests.test_pay_order_safety import _signed, alerts
from tests.test_pay_three_gateways import event
G = list(KEYS); LINK = ("razorpay", "cashfree"); SECRET = {"razorpay": "whsec_r", "cashfree": "whsec_c"}

def ready(client, admin, g):
    h, uid, plan = person(client); k = {**KEYS[g], **({"webhookSecret": SECRET[g]} if g in LINK else {})}
    assert client.put("/admin/integrations", headers=admin, json={g: k}).status_code == 200
    r = client.post("/admin/money/activate", headers=admin, json={"gateway": g, "ours": True}); assert r.status_code == 200, r.text
    return h, uid, plan
def buy(client, h, plan, key=None): return client.post("/money/subscribe", json={"planId": plan}, headers={**h, "Idempotency-Key": key or uuid.uuid4().hex})
def rows(uid, plan):
    with SessionLocal() as db: return db.query(M.Order).filter_by(user_id=uid, ref_id=plan).order_by(M.Order.at, M.Order.id).all()
def money_came(gate, g, oid):
    links, three = gate
    if g in LINK:
        with SessionLocal() as db: links.paid.add(db.get(M.Order, oid).provider_ref)
    else: three.paid[oid] = 4900
def message(client, g, oid):
    if g not in LINK: return event(client, g, oid)
    body, hs = _signed(g, oid); return client.post(f"/webhooks/{g}", content=body, headers=hs)
def subs(oids):
    with SessionLocal() as db: return db.query(M.Subscription).filter(M.Subscription.order_id.in_(oids)).count()


@pytest.mark.parametrize("g", G)
def test_taps_phones_and_an_app_opened_again_share_one_page(client, admin, gate, g):
    h, uid, plan = ready(client, admin, g); key = uuid.uuid4().hex
    rs = together(*[lambda k=k: buy(client, h, plan, k) for k in (key, key, "second-phone", "third-phone")]); assert all(getattr(r, "status_code", 0) in (200, 409) for r in rs), rs
    assert any(r.status_code == 200 for r in rs)
    again = buy(client, h, plan).json(); os_ = rows(uid, plan); assert len(os_) == 1 and again["orderId"] == os_[0].id and again["payUrl"] == os_[0].pay_url and again["reused"]      # closed and opened: the same page
    assert {r.json()["orderId"] for r in rs if r.status_code == 200} == {os_[0].id} and any(x["id"] == os_[0].id for x in client.get("/me/orders", headers=h).json()["orders"])

@pytest.mark.parametrize("g", LINK)
def test_pay_again_while_nobody_knows(client, admin, gate, monkeypatch, g):
    """The gateway may have made a page, its answer was lost: no second page until the gateway was asked."""
    links, _ = gate; h, uid, plan = ready(client, admin, g); post = links.post
    def lost(*a, **k): post(*a, **k); raise httpx.ReadTimeout("t")
    monkeypatch.setattr(links, "post", lost); r = buy(client, h, plan); assert r.status_code == 503 and r.headers["x-order-id"]
    monkeypatch.setattr(links, "post", post); n = len(links.made)
    for r in (buy(client, h, plan), buy(client, h, plan, "another-phone")): assert r.status_code == 409 and r.headers["x-order-id"] == rows(uid, plan)[0].id
    assert len(links.made) == n and [o.status for o in rows(uid, plan)] == ["unknown"]

@pytest.mark.parametrize("g", G)
def test_the_same_signed_message_many_times_and_late(client, admin, gate, g):
    h, uid, plan = ready(client, admin, g); oid = buy(client, h, plan).json()["orderId"]
    message(client, g, oid); assert rows(uid, plan)[0].status != "paid" and subs([oid]) == 0      # signed, but the gateway says nothing came
    money_came(gate, g, oid); assert not [e for e in together(*[lambda: message(client, g, oid)] * 3) if isinstance(e, Exception)]
    assert client.post(f"/me/orders/{oid}/check", headers=h).status_code == 200      # a message that came too early is not read twice; asking the gateway finds the money
    with SessionLocal() as db: db.get(M.Order, oid).at -= 30 * 86_400_000; db.commit()
    message(client, g, oid); assert rows(uid, plan)[0].status == "paid" and subs([oid]) == 1
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.paid", M.Audit.detail.startswith(oid)).count() == 1
    assert len([i for i in client.get("/me/invoices", headers=h).json()["items"] if i["orderId"] == oid]) == 1

@pytest.mark.parametrize("g", G)
def test_two_real_payments_are_flagged_and_staff_are_told(client, admin, gate, g):
    """The page of yesterday was paid after all, after a new one was paid."""
    h, uid, plan = ready(client, admin, g); a = buy(client, h, plan).json()["orderId"]
    with SessionLocal() as db: db.get(M.Order, a).at -= 40 * 86_400_000; db.commit()      # its page is closed for us
    b = buy(client, h, plan).json()["orderId"]; assert a != b
    for x in (b, a): money_came(gate, g, x); message(client, g, x)
    with SessionLocal() as db: PO.sweep(db) if hasattr(PO, "sweep") else None
    assert {o.status for o in rows(uid, plan)} == {"paid"}, [o.status for o in rows(uid, plan)]
    assert len(alerts(a) + alerts(b)) == 1 and "refund" in (alerts(a) + alerts(b))[0]
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.title == "A payment needs checking", M.Notice.body.contains(a) | M.Notice.body.contains(b)).count() >= 1
    message(client, g, a); assert len(alerts(a) + alerts(b)) == 1

@pytest.mark.parametrize("g", G)
def test_somebody_elses_order_and_receipt(client, admin, gate, g):
    h, uid, plan = ready(client, admin, g); oid = buy(client, h, plan).json()["orderId"]; money_came(gate, g, oid); message(client, g, oid); other = login(client, "u3@demo.vibeloop.app")
    assert client.get(f"/me/invoices/{oid}", headers=h).status_code == 200
    for m, p in (("GET", f"/me/orders/{oid}"), ("POST", f"/me/orders/{oid}/check"), ("POST", f"/me/orders/{oid}/retry"), ("GET", f"/me/invoices/{oid}"), ("GET", f"/me/invoices/{oid}/pdf"), ("POST", f"/me/invoices/{oid}/link")):
        assert client.request(m, p, headers=other, json={} if m == "POST" else None).status_code in (403, 404), p
        assert client.request(m, p, json={} if m == "POST" else None).status_code == 401, p
    assert client.get(f"/pay/back/{oid}").status_code in (404, 422) and client.get(f"/pay/back/{oid}?t=bad").status_code == 404

def test_more_money_than_the_order_is_told(client, admin, gate):
    from app.routes_money import mark_paid
    h, uid, plan = ready(client, admin, "razorpay"); oid = buy(client, h, plan).json()["orderId"]
    with SessionLocal() as db: mark_paid(db, oid, "razorpay", paid=9_800); db.commit()
    assert rows(uid, plan)[0].status == "paid" and "more than once" in alerts(oid)[0] and subs([oid]) == 1

def test_another_colour_is_another_order(client, admin, gate):
    """The same item, price and words: only what the caller says is the same is given out again."""
    from app.routes_money import create_order
    ready(client, admin, "razorpay")
    def make(same):
        with SessionLocal() as db: return create_order(db, db.get(M.User, "usr_riya"), kind="product", ref_id="prd_col", creator_id="u4", amount=4900, currency="INR", provider=None, description="d", same=same)["orderId"]
    a = make(None); assert make(lambda o: o.id == a) == a and make(lambda o: False) != a

@pytest.mark.parametrize("g", G)
def test_a_page_whose_time_is_over_is_not_given_again(client, admin, gate, g):
    from app.money_limits import link_ttl_ms
    h, uid, plan = ready(client, admin, g); a = buy(client, h, plan).json()["orderId"]
    with SessionLocal() as db: db.get(M.Order, a).at -= link_ttl_ms(db, "subscription") - 60_000; db.commit()      # a minute left: too short to pay
    r = buy(client, h, plan).json(); assert r["orderId"] != a and not r.get("reused")

def test_another_price_plan_or_gateway_is_another_page(client, admin, gate):
    h, uid, plan = ready(client, admin, "razorpay"); a = buy(client, h, plan).json()["orderId"]; assert buy(client, h, plan).json()["orderId"] == a
    with SessionLocal() as db: db.get(M.Plan, plan).prices = {"IN": 5900}; db.commit()
    b = buy(client, h, plan).json()["orderId"]; assert b != a and [o.amount for o in rows(uid, plan)] == [4900, 5900]
    with SessionLocal() as db: p = M.Plan(name="Other", prices={"IN": 5900}, period="month", active=True); db.add(p); db.commit(); other = p.id
    assert buy(client, h, other).json()["orderId"] not in (a, b)
    ready(client, admin, "payu"); c = buy(client, h, plan).json()["orderId"]; assert c not in (a, b) and rows(uid, plan)[-1].provider == "payu" and buy(client, h, plan).json()["orderId"] == c

@pytest.mark.parametrize("g", G)
def test_two_requests_at_the_same_moment_make_one_row(client, admin, gate, g):
    """The lock, not a look first: ten times two phones, each with its own key."""
    h, uid, plan = ready(client, admin, g)
    for _ in range(10):
        with SessionLocal() as db: p = M.Plan(name="Race", prices={"IN": 4900}, period="month", active=True); db.add(p); db.commit(); pid = p.id
        rs = together(lambda: buy(client, h, pid), lambda: buy(client, h, pid)); assert len(rows(uid, pid)) == 1, [getattr(r, "text", r) for r in rs]
