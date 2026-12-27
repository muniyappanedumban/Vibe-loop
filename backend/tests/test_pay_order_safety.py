"""An order is saved before the gateway is called, is never lost with the answer, and is paid at most once."""
import threading
import httpx, pytest
from app import models as M, ledger as L, pay_orders as PO
from app.db import SessionLocal
from app.providers import cashfree, razorpay
from app.providers.adapters import adapter
from app.providers.common import ProviderError, ProviderRefused
from app.routes_money import create_order, mark_paid, confirm_and_mark

LINK_MS = 86_400_000  # the admin's default payLinkHours
CFG = {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "whsec_r"}


class R:
    def __init__(self, code, body=None, bad=False): self.status_code, self._b, self._bad, self.text = code, body or {}, bad, ""
    def json(self):
        if self._bad: raise ValueError("not json")
        return self._b


@pytest.fixture()

def rzp(client, admin):
    from app import resilience; resilience.reset()
    assert client.put("/admin/integrations", json={"razorpay": CFG}, headers=admin).status_code == 200
    assert client.put("/admin/money/settings", json={"money": True}, headers=admin).status_code == 200      # a real gateway is asked only while money is on
    yield
    client.put("/admin/integrations", json={"razorpay": {k: "" for k in CFG}}, headers=admin); resilience.reset()


def make(post, monkeypatch, amount=4900, ref="prd_zine"):
    """create_order with the network replaced; returns (result or error, the order rows as ANOTHER connection sees them)."""
    from app import resilience; resilience.reset()
    monkeypatch.setattr(httpx, "post", post)
    with SessionLocal() as db:
        before = set(db.query(M.Order.id).all()); u = db.get(M.User, "usr_riya")
        try: out = create_order(db, u, kind="product", ref_id=ref, creator_id="u4", amount=amount, currency="INR", provider="razorpay", description="d")
        except Exception as e: out = e
    with SessionLocal() as db:
        return out, [o for o in db.query(M.Order).all() if (o.id,) not in before]


def clear():
    with SessionLocal() as db:
        db.query(M.Order).filter(M.Order.status.in_(PO.UNRESOLVED)).update({"status": "failed"}); db.commit()


def order(status="unknown", amount=4900, ref=None, **kw):
    with SessionLocal() as db:
        o = M.Order(user_id="usr_riya", kind=kw.pop("kind", "product"), ref_id="prd_zine", creator_id="u4", amount=amount, provider="razorpay", provider_ref=ref, status=status, **kw)
        db.add(o); db.commit(); return o.id


def get(oid):
    with SessionLocal() as db: return db.get(M.Order, oid)


def raiser(e):
    def f(*a, **k): raise e
    return f


# ---------- A ----------
@pytest.mark.parametrize("post", [raiser(httpx.ReadTimeout("t")), raiser(httpx.ReadError("r")), raiser(httpx.WriteError("w")), raiser(httpx.RemoteProtocolError("p")),
                                  lambda *a, **k: R(500), lambda *a, **k: R(503), lambda *a, **k: R(302), lambda *a, **k: R(408), lambda *a, **k: R(409),
                                  lambda *a, **k: R(200, bad=True), lambda *a, **k: R(200, {}), lambda *a, **k: R(200, {"id": "pl_1"})])
def test_a_lost_answer_keeps_the_order_as_unknown(rzp, monkeypatch, post):
    clear(); out, new = make(post, monkeypatch)
    assert getattr(out, "status_code", None) == 503 and len(new) == 1 and new[0].status == "unknown"
    assert out.headers["X-Order-Id"] == new[0].id
    again, more = make(post, monkeypatch)   # no second link for the same thing while we don't know
    assert again.status_code == 409 and more == []
    clear()


@pytest.mark.parametrize("post", [raiser(httpx.ConnectError("c")), raiser(httpx.ConnectTimeout("c")), lambda *a, **k: R(400), lambda *a, **k: R(401), lambda *a, **k: R(422)])
def test_a_definite_refusal_is_failed_and_can_be_tried_again(rzp, monkeypatch, post):
    clear(); out, new = make(post, monkeypatch)
    assert out.status_code == 502 and out.code == "refused" and "azorpay" not in out.detail and [o.status for o in new] == ["failed"]
    out, new = make(lambda *a, **k: R(200, {"id": "pl_ok", "short_url": "https://x/1"}), monkeypatch)
    assert out["status"] == "created" and new[0].provider_ref == "pl_ok"


def test_the_order_is_committed_and_unlocked_while_the_gateway_is_called(rzp, monkeypatch):
    clear(); seen = {}
    def post(url, json=None, **k):
        with SessionLocal() as db:   # a different connection, as a webhook would be
            o = db.get(M.Order, json["reference_id"], with_for_update={"nowait": True}); seen.update(status=o.status); db.rollback()
        seen["expire"] = json["expire_by"]
        return R(200, {"id": "pl_ok2", "short_url": "https://x/2"})
    out, new = make(post, monkeypatch)
    assert out["status"] == "created" and seen["status"] == "creating" and seen["expire"] == (new[0].at + LINK_MS) // 1000


def test_paid_before_the_create_call_returned_stays_paid(rzp, monkeypatch):
    clear()
    def post(url, json=None, **k):
        with SessionLocal() as db: mark_paid(db, json["reference_id"], "razorpay"); db.commit()
        raise httpx.ReadTimeout("t")
    _, new = make(post, monkeypatch); assert [o.status for o in new] == ["paid"]


LINK = {"ref": "pl_found", "url": "https://x/f", "amount": 4900, "paid": 0, "currency": "INR", "state": "open"}


@pytest.mark.parametrize("links,age,want", [
    ([{**LINK, "state": "paid", "paid": 4900}], 0, "paid"), ([LINK], 0, "created"), ([{**LINK, "state": "dead"}], 0, "failed"),
    ([], 0, "unknown"), ([], PO.ABSENT_MS + 1, "failed"),
    ([{**LINK, "state": "paid", "paid": 4900, "currency": "USD"}], 0, "unknown"), ([{**LINK, "state": "paid", "paid": 4900, "amount": 4901}], 0, "unknown"),
    ([{**LINK, "state": "paid", "paid": 100}], 0, "unknown"), ([{**LINK, "paid": 100}], 0, "unknown"),
    ([{**LINK, "state": "paid", "paid": 4900}, {**LINK, "ref": "b", "state": "paid", "paid": 4900}], 0, "unknown"), ([LINK, {**LINK, "ref": "b"}], 0, "unknown")])
def test_an_unknown_order_is_settled_only_by_what_the_gateway_says(rzp, monkeypatch, links, age, want):
    oid = order(at=M.now_ms() - age); asked = []; monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: asked.append(o) or links)
    with SessionLocal() as db: PO.check(db, oid, "test")
    assert get(oid).status == want and asked == [oid]
    clear()


def test_a_key_change_or_a_silent_gateway_never_settles_an_order(rzp, monkeypatch):
    asked = []; monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: asked.append(o) or [])
    live = order(at=M.now_ms() - 10 * PO.ABSENT_MS, test_mode=False)   # created with live keys, test keys now
    with SessionLocal() as db: PO.check(db, live, "test")
    assert get(live).status == "unknown" and asked == []   # never with the wrong keys
    monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: asked.append(o) or raiser(ProviderError("down"))()); oid = order(at=M.now_ms() - 10 * PO.ABSENT_MS)
    with SessionLocal() as db: PO.check(db, oid, "test")
    assert get(oid).status == "unknown" and asked == [oid]
    clear()


def test_the_job_is_bounded_and_then_tells_finance(rzp, monkeypatch):
    clear(); calls = []; monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: calls.append(o) or raiser(ProviderError("down"))())
    oid = order(at=M.now_ms() - PO.GRACE_MS - 1)
    for _ in range(40):
        with SessionLocal() as db:
            PO.sweep(db)
            if (k := db.get(M.KV, (PO.NS, oid))): k.value = {**k.value, "next": 0}; db.commit()
    assert len(calls) == len(PO.BACKOFF_MS) + 1 and get(oid).status == "unknown"
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).count() == 1
    clear()


def test_lookups_that_prove_nothing_are_not_read_as_absent(monkeypatch):
    from app import resilience; resilience.reset()
    for r in (R(500), R(401), R(200, bad=True), R(200, {}), R(200, {"payment_links": [{"reference_id": "someone_else"}]})):
        monkeypatch.setattr(httpx, "get", lambda *a, r=r, **k: r); monkeypatch.setattr(resilience, "_sleep", lambda s: None)
        with pytest.raises(ProviderError): razorpay.find_links(CFG, "ord_1")
    monkeypatch.setattr(httpx, "get", lambda *a, **k: R(200, {"payment_links": []})); assert razorpay.find_links(CFG, "ord_1") == []
    cf = {"appId": "a", "secretKey": "s"}
    for r in (R(500), R(401), R(200, {}), R(200, {"link_id": "other"})):
        monkeypatch.setattr(httpx, "get", lambda *a, r=r, **k: r)
        with pytest.raises(ProviderError): cashfree.find_links(cf, "ord_1")
    monkeypatch.setattr(httpx, "get", lambda *a, **k: R(404)); assert cashfree.find_links(cf, "ord_1") == []
    monkeypatch.setattr(httpx, "get", lambda *a, **k: R(200, {"link_id": "ord_1", "link_amount": 0.29, "link_amount_paid": "0.29", "link_currency": "INR", "link_status": "PAID"}))
    assert cashfree.find_links(cf, "ord_1")[0] == {"ref": "ord_1", "url": None, "amount": 29, "paid": 29, "currency": "INR", "state": "paid"}
    resilience.reset()


# ---------- B ----------
def test_two_connections_mark_paid_once(client):
    oid = order("created", ref="pl_x"); a, b = SessionLocal(), SessionLocal(); done = []
    had = b.get(M.Order, oid)                          # b read it as unpaid before a paid it, as a second webhook does
    mark_paid(a, oid, "razorpay")                # a holds the row lock, not committed
    t = threading.Thread(target=lambda: (mark_paid(b, oid, "razorpay"), b.commit(), done.append(1))); t.start()
    t.join(1); assert not done                   # b waits for a
    a.flush(); a.commit(); t.join(10); assert done
    a.close(); b.close()
    with SessionLocal() as db:
        assert db.query(M.Audit).filter(M.Audit.action == "order.paid", M.Audit.detail.startswith(oid)).count() == 1
        assert db.query(L.LedgerEntry).filter_by(order_id=oid, account="creator").count() == 1


def test_two_renewals_at_once_both_extend_the_period(client):
    from app.routes_subs import period_ms
    with SessionLocal() as db:
        pl = db.query(M.Plan).filter(M.Plan.period != "once").first().id
        s = M.Subscription(user_id="usr_riya", plan_id=pl, status="active", renews_at=M.now_ms(), order_id="x"); db.add(s); db.commit(); sid, start = s.id, s.renews_at; step = period_ms(db, pl)
    oids = []
    with SessionLocal() as db:
        for _ in range(2):
            o = M.Order(user_id="usr_riya", kind="subscription", ref_id=pl, amount=4900, provider="razorpay", provider_ref="pl_r", note=f"renewal:{sid}"); db.add(o); db.flush(); oids.append(o.id)
        db.commit()
    a, b = SessionLocal(), SessionLocal(); had = b.get(M.Subscription, sid); mark_paid(a, oids[0], "razorpay"); done = []
    a.flush(); t = threading.Thread(target=lambda: (mark_paid(b, oids[1], "razorpay"), b.commit(), done.append(1))); t.start(); t.join(1)
    a.commit(); t.join(10); a.close(); b.close(); assert done
    with SessionLocal() as db: assert db.get(M.Subscription, sid).renews_at == start + 2 * step


# ---------- D, C, e, f ----------
def test_a_signed_event_without_a_gateway_reference_is_not_proof(rzp, monkeypatch):
    for links, want in (([], "unknown"), ([{**LINK, "state": "paid", "paid": 4900, "currency": "USD"}], "unknown"), ([{**LINK, "state": "paid", "paid": 4900}], "paid")):
        oid = order("created"); monkeypatch.setattr(razorpay, "find_links", lambda cfg, o, links=links: links)
        with SessionLocal() as db: confirm_and_mark(db, oid, "razorpay"); db.commit()
        assert get(oid).status == want
        with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).count() == (want == "unknown")
    clear()


def test_an_unknown_gateway_is_refused_everywhere(client, admin, monkeypatch):
    with pytest.raises(ProviderRefused): adapter("stripe")
    for name in ("link_paid", "find_links", "create_link", "refund"): monkeypatch.setattr(cashfree, name, raiser(AssertionError("sent to another gateway")))
    with SessionLocal() as db:
        with pytest.raises(Exception) as e: create_order(db, db.get(M.User, "usr_riya"), kind="product", ref_id="p", creator_id=None, amount=4900, currency="INR", provider="stripe", description="d")
        assert e.value.status_code == 400
    oid = order("created", ref="x1")
    with SessionLocal() as db: db.get(M.Order, oid).provider = "stripe"; db.commit()
    with SessionLocal() as db: assert PO.ask(db, db.get(M.Order, oid))["state"] == "down"


@pytest.mark.parametrize("st", ["refunded", "voided", "chargeback"])
def test_a_late_payment_never_reopens_a_closed_order(client, st):
    oid = order(st, ref="pl_late")
    for f in (mark_paid, confirm_and_mark):
        with SessionLocal() as db: f(db, oid, "razorpay"); db.commit()
    assert get(oid).status == st
    with SessionLocal() as db: said = [x.detail for x in db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid))]
    # the proven payment (mark_paid) of a cancelled order is also written down as money to give back (routes_money.late), once
    assert len([x for x in said if "a payment event arrived" in x]) == 1 and len([x for x in said if "give it back" in x]) == (st == "voided") and len(said) == 1 + (st == "voided")


@pytest.mark.parametrize("st", ["failed", "expired", "cancelled"])
@pytest.mark.parametrize("bought_again", [False, True])
def test_a_payment_after_failed_is_kept_and_reported_with_the_second_purchase(client, st, bought_again):
    oid = order(st, ref="pl_1"); twin = order("created", ref="pl_2") if bought_again else None
    with SessionLocal() as db:
        if twin: mark_paid(db, twin, "razorpay"); db.commit()
        mark_paid(db, oid, "razorpay"); db.commit()
    assert get(oid).status == "paid"
    with SessionLocal() as db:
        a = db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).all(); assert len(a) == 1 and (twin in a[0].detail if twin else "refund one" not in a[0].detail)
        assert not db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(twin or "-")).count()


@pytest.mark.parametrize("kind,age,again,alerted", [("product", 0, True, True), ("product", 2, True, True), ("product", 2, False, False), ("subscription", 2, True, True), ("subscription", 0, True, True), ("tip", 0, True, False), ("tip", 2, False, False)])
def test_a_pending_order_paid_after_a_second_one_is_reported(client, kind, age, again, alerted):
    """Its page can't be reopened after a day, so the person may have started again: the first payment must not pass silently."""
    at = M.now_ms() - age * 86_400_000 - 1; oid = order("created", ref="pl_1", kind=kind, at=at)
    with SessionLocal() as db:
        if again: t = order("created", ref="pl_2", kind=kind); mark_paid(db, t, "razorpay"); db.commit()
        mark_paid(db, oid, "razorpay"); db.commit(); n = db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).all()
    assert get(oid).status == "paid" and bool(n) is alerted and (not n or t in n[0].detail)


def test_an_order_belongs_to_the_gateway_it_was_made_with(client):
    oid = order("created", ref="pl_f")
    for f in (mark_paid, confirm_and_mark):
        with SessionLocal() as db: f(db, oid, "cashfree"); db.commit()
    assert get(oid).status == "created"


def test_a_recheck_never_pays_a_sandbox_order(client, admin, monkeypatch):
    from app import sandbox; monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True)
    oid = order("created", ref="sbx_t")
    assert client.post(f"/admin/money/orders/{oid}/recheck", headers=admin).status_code == 409 and get(oid).status == "created"


def test_check_again_is_the_payers_own_bounded_and_releases_the_block(rzp, client, riya, admin, monkeypatch):
    clear(); n = []; oid = order(at=M.now_ms() - PO.ABSENT_MS - 1); monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: n.append(o) or [])
    assert client.post(f"/me/orders/{oid}/check", headers=admin).status_code == 404 and not n
    out, _ = make(lambda *a, **k: R(200, {"id": "x", "short_url": "https://x"}), monkeypatch)
    assert out.status_code == 409 and out.headers["X-Order-Id"] == oid and "49.00" in out.detail
    r = client.post(f"/me/orders/{oid}/check", headers=riya).json(); assert r["status"] == "failed" and r["checkedAt"] and len(n) == 1
    out, _ = make(lambda *a, **k: R(200, {"id": "x2", "short_url": "https://x"}), monkeypatch); assert out["status"] == "created"
    oid = order(); monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: n.append(o) or raiser(ProviderError("down"))())
    for _ in range(3): client.post(f"/me/orders/{oid}/check", headers=riya)
    assert len(n) == 2; clear()


def test_no_automatic_call_for_live_orders_or_without_a_key(rzp, client, admin, riya, monkeypatch):
    clear(); n = []; monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: n.append(o) or [])
    live = order(at=M.now_ms() - PO.ABSENT_MS - 1, test_mode=False)
    with SessionLocal() as db: PO.sweep(db)
    client.post(f"/me/orders/{live}/check", headers=riya); assert n == [] and get(live).status == "unknown"
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(live)).count() == 1
    from tests.test_admin_roles import as_role
    assert client.put("/admin/money/recheck-live", json={"on": True}, headers=as_role(client, "finance_admin")).status_code == 403
    assert client.put("/admin/money/recheck-live", json={"on": True}, headers=admin).status_code == 200
    with SessionLocal() as db: assert PO.may_ask(db, db.get(M.Order, live))
    assert client.put("/admin/money/recheck-live", json={"on": False}, headers=admin).status_code == 200
    test = order(at=M.now_ms() - PO.ABSENT_MS - 1)
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_live_x"}}, headers=admin)   # mode still says "test"
    with SessionLocal() as db: assert not PO.may_ask(db, db.get(M.Order, test))
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x"}}, headers=admin)
    with SessionLocal() as db: assert PO.may_ask(db, db.get(M.Order, test))
    client.put("/admin/integrations", json={"razorpay": {k: "" for k in CFG}}, headers=admin)
    with SessionLocal() as db: PO.sweep(db); assert not PO.may_ask(db, db.get(M.Order, test))
    assert n == [] and get(test).status == "unknown"; clear()


def test_finance_closes_only_after_two_days_and_a_late_payment_still_counts(client, admin, riya):
    young, old = order(), order(at=M.now_ms() - 2 * LINK_MS - 1); body = {"note": "checked the dashboard: no payment"}
    U = lambda o: f"/admin/money/orders/{o}/close-unknown"  # noqa: E731
    assert client.post(U(old), json=body, headers=riya).status_code == 403
    assert client.post(U(young), json=body, headers=admin).status_code == 409
    assert client.post(U(old), json=body, headers=admin).json()["status"] == "failed"
    with SessionLocal() as db: mark_paid(db, old, "razorpay"); db.commit()
    assert get(old).status == "paid"; clear()


def test_the_error_body_names_the_order_for_new_apps_and_stays_plain_for_old_ones(rzp, client, riya, admin, monkeypatch):
    from tests.test_v3 import money_on
    money_on(client, admin); clear(); sent = []; monkeypatch.setattr(httpx, "post", lambda url, **k: sent.append(url) or raiser(httpx.ReadTimeout("t"))())
    body = {"to": "u4", "amount": 5000}; a = client.post("/money/tips", json=body, headers=riya); j = a.json()
    assert sent and all("razorpay" in x and "payment_links" in x for x in sent)   # the gateway was asked (its own retries are its own matter)
    assert a.status_code == 503 and isinstance(j["detail"], str) and j["code"] == "order_unresolved" and j["orderId"] == a.headers["x-order-id"]
    assert "retry-after" not in a.headers and "maintenance" not in j["detail"].lower() and "azorpay" not in j["detail"]
    b = client.post("/money/tips", json=body, headers=riya); assert b.status_code == 409 and b.json()["orderId"] == j["orderId"]
    d = client.get(f"/me/orders/{j['orderId']}", headers=riya).json(); assert "still confirming" in d["statusNote"]
    with SessionLocal() as db: db.get(M.Order, j["orderId"]).at = M.now_ms() - 3 * LINK_MS; db.commit()
    note = client.get(f"/me/orders/{j['orderId']}", headers=riya).json()["statusNote"]; assert "couldn't confirm" in note and j["orderId"] in note and "Contact " in note
    h = client.options("/money/tips", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "idempotency-key"}).headers
    assert "idempotency-key" in h.get("access-control-allow-headers", "").lower(); clear()


# ---------- a: expiry ----------
def test_expired_only_after_the_gateway_says_so(rzp, client, riya, monkeypatch):
    clear(); state = ["open"]; monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: [{**LINK, "state": state[0]}])
    oid = order("created", ref="pl_found", pay_url="https://x/f", at=M.now_ms() - LINK_MS - PO.GRACE_MS - 1000)
    with SessionLocal() as db: PO.sweep(db)
    d = client.get(f"/me/orders/{oid}", headers=riya).json(); assert d["status"] == "pending" and not d["canRetry"]
    state[0] = "dead"
    with SessionLocal() as db:
        k = db.get(M.KV, (PO.NS, oid)); k.value = {**k.value, "next": 0}; db.commit(); PO.sweep(db)
    assert client.get(f"/me/orders/{oid}", headers=riya).json()["status"] == "expired"


# ---------- g: one request id, one order ----------
def test_same_request_id_gives_the_same_order(rzp, monkeypatch):
    clear(); n = []; tok = PO.request_key.set("tap-00000001")
    ok = lambda *a, **k: n.append(1) or R(200, {"id": f"pl_g{len(n)}", "short_url": "https://x/g"})  # noqa: E731
    try:
        a, _ = make(ok, monkeypatch); b, new = make(ok, monkeypatch)
        assert a["orderId"] == b["orderId"] and new == [] and len(n) == 1 and b["payUrl"] == "https://x/g"
        c, new = make(ok, monkeypatch, ref="prd_other"); assert c.status_code == 409 and c.code == "key_reused" and new == []
        p, new = make(ok, monkeypatch, amount=5000); assert p["orderId"] == a["orderId"] and p["amount"] == 4900 and new == []   # a price change keeps the first order
        PO.request_key.set("tap-00000002"); d, new = make(ok, monkeypatch); assert d["orderId"] == a["orderId"] and new == []      # a second phone: the page that is open (Z6)
        PO.request_key.set("short"); assert make(ok, monkeypatch)[0].status_code == 400
    finally: PO.request_key.reset(tok)


def test_double_tap_on_two_connections_makes_one_link(rzp, monkeypatch):
    clear(); gate, n, out = threading.Event(), [], []
    def post(*a, **k): n.append(1); gate.wait(5); return R(200, {"id": "pl_dt", "short_url": "https://x/d"})
    from app import resilience; resilience.reset(); monkeypatch.setattr(httpx, "post", post)
    def tap():
        PO.request_key.set("tap-double-1")
        with SessionLocal() as db:
            try: out.append(create_order(db, db.get(M.User, "usr_riya"), kind="product", ref_id="prd_zine", creator_id="u4", amount=4900, currency="INR", provider="razorpay", description="d")["orderId"])
            except Exception as e: out.append(e.headers["X-Order-Id"])
    ts = [threading.Thread(target=tap) for _ in range(2)]; [t.start() for t in ts]
    ts[0].join(1.5); gate.set(); [t.join(10) for t in ts]
    assert len(n) == 1 and len(out) == 2 and out[0] == out[1]


# ---------- webhooks never hold up the event loop ----------
def _signed(prov, oid):
    import base64, hashlib, hmac, json, time
    if prov == "razorpay":
        body = json.dumps({"event": "payment_link.paid", "payload": {"payment_link": {"entity": {"reference_id": oid}}}}).encode()
        return body, {"X-Razorpay-Signature": hmac.new(b"whsec_r", body, hashlib.sha256).hexdigest()}
    body, ts = json.dumps({"type": "PAYMENT_LINK_EVENT", "data": {"link_status": "PAID", "link_notes": {"orderId": oid}}}).encode(), str(int(time.time()))
    return body, {"X-Webhook-Timestamp": ts, "X-Webhook-Signature": base64.b64encode(hmac.new(b"whsec_c", ts.encode() + body, hashlib.sha256).digest()).decode()}


HELD, FREE = 3.0, 2.0      # the lock is held this long: a stopped loop pauses for all of it; a busy machine alone pauses it for less than FREE (GitHub, 27 Dec: 0.82 s)
def _loop_stall(make_call, release):
    """Longest pause of the event loop while the call is being handled."""
    import asyncio, time
    from app.main import app
    async def run():
        worst, done = 0.0, False
        async def tick():
            nonlocal worst
            while not done:
                t = time.monotonic(); await asyncio.sleep(0.01); worst = max(worst, time.monotonic() - t)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            tk = asyncio.create_task(tick()); await asyncio.sleep(0.05)
            threading.Timer(HELD, release).start(); r = await make_call(c); done = True; await tk
        return r, worst
    return asyncio.run(run())


@pytest.mark.parametrize("prov", ["razorpay", "cashfree"])
@pytest.mark.parametrize("slow", ["lock", "gateway"])
def test_a_waiting_webhook_does_not_stop_the_worker(client, admin, monkeypatch, prov, slow):
    cfg = CFG if prov == "razorpay" else {"appId": "a", "secretKey": "s", "webhookSecret": "whsec_c"}
    assert client.put("/admin/integrations", json={prov: cfg}, headers=admin).status_code == 200
    mod = {"razorpay": razorpay, "cashfree": cashfree}[prov]; gate, locked_during_call = threading.Event(), []
    with SessionLocal() as db:
        o = M.Order(user_id="usr_riya", kind="product", ref_id="prd_zine", creator_id="u4", amount=4900, provider=prov, provider_ref="pl_w"); db.add(o); db.commit(); oid = o.id
    def ask(cfg_, ref):
        with SessionLocal() as other:
            try: other.get(M.Order, oid, with_for_update={"nowait": True}); other.rollback()
            except Exception: locked_during_call.append(1)
        if slow == "gateway": gate.wait(5)
        return 4900
    monkeypatch.setattr(mod, "link_paid", ask if slow == "gateway" else (lambda c, r: 4900))
    holder = SessionLocal()
    if slow == "lock": holder.get(M.Order, oid, with_for_update=True)
    body, h = _signed(prov, oid)
    r, worst = _loop_stall(lambda c: c.post(f"/webhooks/{prov}", content=body, headers=h), lambda: (holder.rollback(), gate.set()))
    holder.close()
    assert r.status_code == 200 and get(oid).status == "paid" and not locked_during_call and worst < FREE, worst


def test_bad_signatures_and_replays_answer_as_before(rzp, client, monkeypatch):
    oid = order("created", ref="pl_sig"); monkeypatch.setattr(razorpay, "link_paid", lambda c, r: 4900); body, h = _signed("razorpay", oid)
    assert client.post("/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": "no"}).status_code == 401 and get(oid).status == "created"
    assert client.post("/webhooks/razorpay", content=body).status_code == 401
    assert client.post("/webhooks/razorpay", content=body, headers=h).json()["status"] == "paid" and client.post("/webhooks/razorpay", content=body, headers=h).json() == {"ok": True, "duplicate": True}


# ---------- how an order more than 24 h old ends ----------
def day_old(test_mode=True): return order("created", ref="pl_found", pay_url="https://x/f", test_mode=test_mode, at=M.now_ms() - LINK_MS - PO.GRACE_MS - 1000)
def shown(c, h, oid): return c.get(f"/me/orders/{oid}", headers=h).json()

@pytest.mark.parametrize("how", ["sweep", "customer", "staff"])
def test_old_order_the_gateway_says_dead(rzp, client, riya, admin, monkeypatch, how):
    clear(); oid = day_old(); monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: [{**LINK, "state": "dead"}]); monkeypatch.setattr(razorpay, "link_paid", lambda cfg, r: 0)
    assert shown(client, riya, oid)["status"] == "pending"
    if how == "sweep":
        with SessionLocal() as db: PO.sweep(db)
    elif how == "customer": client.post(f"/me/orders/{oid}/check", headers=riya)
    else: assert client.post(f"/admin/money/orders/{oid}/recheck", headers=admin).status_code == 409
    d = shown(client, riya, oid); assert d["status"] == "expired" and d["statusNote"] is None and not d["canRetry"]

def test_old_order_paid_by_a_late_webhook(rzp, client, riya, monkeypatch):
    oid = day_old(); monkeypatch.setattr(razorpay, "link_paid", lambda cfg, r: 4900)
    with SessionLocal() as db: confirm_and_mark(db, oid, "razorpay"); db.commit()
    assert shown(client, riya, oid)["status"] == "paid"

def test_old_order_a_late_webhook_the_gateway_denies(rzp, client, riya, monkeypatch):
    oid = day_old(); monkeypatch.setattr(razorpay, "link_paid", lambda cfg, r: 0)
    with SessionLocal() as db: confirm_and_mark(db, oid, "razorpay"); db.commit()
    assert shown(client, riya, oid)["status"] == "pending"

@pytest.mark.parametrize("state,code,end", [("paid", 200, "paid"), ("open", 409, "pending"), ("dead", 409, "expired")])
def test_old_order_staff_recheck(rzp, client, riya, admin, monkeypatch, state, code, end):
    clear(); oid = day_old(); paid = 4900 if state == "paid" else 0
    monkeypatch.setattr(razorpay, "find_links", lambda cfg, o: [{**LINK, "state": state, "paid": paid}]); monkeypatch.setattr(razorpay, "link_paid", lambda cfg, r: paid)
    assert client.post(f"/admin/money/orders/{oid}/recheck", headers=admin).status_code == code and shown(client, riya, oid)["status"] == end

def test_old_live_order_with_the_switch_off_is_never_asked_about_and_stays(rzp, client, riya, monkeypatch):
    clear(); n = []; oid = day_old(test_mode=False)
    for f in ("find_links", "link_paid"): monkeypatch.setattr(razorpay, f, lambda *a: n.append(a) or [])
    with SessionLocal() as db: PO.sweep(db)
    client.post(f"/me/orders/{oid}/check", headers=riya)
    d = shown(client, riya, oid); assert n == [] and d["status"] == "pending" and not d["canRetry"]

def test_the_words_change_after_a_day_and_promise_nothing(rzp, client, riya):
    young = order("created", ref="pl_y", pay_url="https://x/y"); old = day_old()
    assert shown(client, riya, young)["statusNote"] is None
    t = shown(client, riya, old)["statusNote"]; assert "couldn't confirm" in t and old in t and "still confirming" not in t

def test_old_order_item_bought_again_and_then_both_paid_is_reported(rzp, client, monkeypatch):
    """A link from before the 24 h end can still be paid after the person bought the item again."""
    clear(); oid = day_old(); out, new = make(lambda *a, **k: R(200, {"id": "pl_2", "short_url": "https://x/2"}), monkeypatch)
    assert out["status"] == "created"   # an old "created" order doesn't block buying again
    monkeypatch.setattr(razorpay, "link_paid", lambda cfg, r: 4900)
    with SessionLocal() as db: confirm_and_mark(db, new[0].id, "razorpay"); confirm_and_mark(db, oid, "razorpay"); db.commit()
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.like(f"{oid}%{new[0].id}%")).count() == 1


DAY, HOUR = LINK_MS, 3_600_000
def alerts(oid):
    with SessionLocal() as db: return [a.detail for a in db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid))]
def pair(kind, gap, first_paid, **kw):
    """Two orders for the same thing, `gap` apart; the first was paid `first_paid` after the second was started. The second is then paid."""
    start = M.now_ms() - HOUR; a = order("paid", ref="pl_1", kind=kind, at=start - gap, paid_at=start + first_paid, **kw.get("a", {})); b = order("created", ref="pl_2", kind=kind, at=start, **kw.get("b", {}))
    with SessionLocal() as db: mark_paid(db, b, "razorpay"); db.commit()
    assert get(b).status == "paid"; return a, b

ONCE, REPEAT = ("subscription", "membership", "coaching", "service"), ("tip", "gift", "ad_topup")
@pytest.fixture()
def quiet(client, monkeypatch):
    """Only the report is under test here: what each kind grants when paid has its own tests and needs its own rows."""
    from app import routes_money as RM, routes_advertisers as RA
    monkeypatch.setattr(RA, "on_topup_paid", lambda db, o: True)

@pytest.mark.parametrize("kind", [*ONCE, *REPEAT])
def test_old_one_confirmed_first_is_reported_for_every_kind(quiet, kind):
    a, b = pair(kind, DAY + 1, 10); d = alerts(b); assert len(d) == 1 and a in d[0] and alerts(a) == []

@pytest.mark.parametrize("kind", ONCE)
def test_the_same_day_counts_where_nobody_buys_twice(quiet, kind): a, b = pair(kind, 1000, 10); assert len(alerts(b)) == 1

@pytest.mark.parametrize("kind", REPEAT)
def test_two_open_pages_on_one_day_are_a_repeat(quiet, kind): assert alerts(pair(kind, 1000, 10)[1]) == []

@pytest.mark.parametrize("kind", [*ONCE, *REPEAT])
@pytest.mark.parametrize("gap", [HOUR, DAY + 1])
def test_bought_again_after_the_first_was_paid_is_no_report(quiet, kind, gap): assert alerts(pair(kind, gap, -1)[1]) == []   # also: a second gift an hour later

@pytest.mark.parametrize("gap,first_paid,n", [(0, 10, 0), (DAY, 0, 1), (DAY, -1, 0), (DAY - 1, 0, 0)])
def test_edges_for_a_gift(quiet, gap, first_paid, n): assert len(alerts(pair("gift", gap, first_paid)[1])) == n

@pytest.mark.parametrize("diff", [{"amount": 100}, {"note": "other"}, {"ref_id": "x"}, {"user_id": "u4"}])
def test_another_amount_note_thing_or_person_is_no_report(quiet, diff):
    start = M.now_ms() - HOUR
    with SessionLocal() as db:
        base = dict(user_id="usr_riya", kind="gift", ref_id="prd_zine", creator_id="u4", amount=4900, provider="razorpay")
        db.add(M.Order(**{**base, **diff}, status="paid", at=start - DAY - 1, paid_at=start + 10)); b = M.Order(**base, status="created", at=start); db.add(b); db.commit(); oid = b.id
        mark_paid(db, oid, "razorpay"); db.commit()
    assert alerts(oid) == []

@pytest.mark.parametrize("first_paid,n", [(-1, 0), (10, 1)])
def test_a_renewal_after_a_paid_one_is_normal_and_a_restarted_one_is_reported(quiet, first_paid, n):
    k = {"note": "renewal:sub_x"}; assert len(alerts(pair("subscription", 30 * DAY, first_paid, a=k, b=k)[1])) == n

ANSWER = {"id": "plink_1", "short_url": "u", "amount": 2900, "amount_paid": 0, "currency": "INR", "status": "created", "reference_id": "ord_1"}
@pytest.mark.parametrize("items", [[{**ANSWER, "reference_id": "ord_2"}], [ANSWER, {**ANSWER, "reference_id": "ord_2"}], [{**ANSWER, "reference_id": None}], [{k: v for k, v in ANSWER.items() if k != "reference_id"}], [{**ANSWER, "reference_id": ""}], [ANSWER, "x"], [ANSWER, None]])
def test_a_list_with_other_peoples_links_proves_nothing(monkeypatch, items):
    """Complete, readable links, but not ours: the filter wasn't applied, so "ours isn't here" and "ours is here" are both worth nothing. (Only the reference is wrong, so nothing else can be the refusal.)"""
    class A:
        status_code, text = 200, ""
        def __init__(self, i): self.i = i
        def json(self): return {"payment_links": self.i}
    monkeypatch.setattr(httpx, "get", lambda *a, **k: A([ANSWER])); assert razorpay.find_links(CFG, "ord_1") == [{"ref": "plink_1", "url": "u", "amount": 2900, "paid": 0, "currency": "INR", "state": "open"}]
    monkeypatch.setattr(httpx, "get", lambda *a, **k: A(items))
    with pytest.raises(ProviderError, match="not filtered"): razorpay.find_links(CFG, "ord_1")
