"""A paid event is received once and counted once, and no database connection is held while the gateway is asked."""
import threading
import pytest
from app import db_held, models as M, pay_orders as PO, routes_money as RM
from app.db import SessionLocal
from app.providers import razorpay
from tests.test_pay_order_safety import CFG, _signed, get, order, rzp  # noqa: F401  rzp is a fixture


def send(body, h):
    with SessionLocal() as db: return RM._wh_razorpay(db, body, h["X-Razorpay-Signature"])

def marks():
    with SessionLocal() as db: return db.query(M.WebhookEvent).filter(M.WebhookEvent.provider == "razorpay").count()

def paid(oid):
    from app import ledger as L
    with SessionLocal() as db: return db.query(L.LedgerEntry).filter(L.LedgerEntry.order_id == oid).count()


def test_a_repeated_event_is_counted_once_and_asks_nobody(rzp, monkeypatch):
    oid = order("created", ref="pl_once"); asked, held = [], []; left = list(db_held.held())      # a session a test before this one left open is not ours
    def link_paid(cfg, ref): asked.append(ref); held.append([s for s in db_held.held() if not any(s is o for o in left)]); return 4900
    monkeypatch.setattr(razorpay, "link_paid", link_paid); body, h = _signed("razorpay", oid); n = marks()
    assert send(body, h)["status"] == "paid" and held == [[]]
    was = paid(oid); assert send(body, h) == {"ok": True, "duplicate": True} and len(asked) == 1 and marks() == n + 1 and paid(oid) == was


def test_two_at_once_are_counted_once(rzp, monkeypatch):
    oid = order("created", ref="pl_two"); both = threading.Barrier(2, timeout=10)
    monkeypatch.setattr(razorpay, "link_paid", lambda c, r: both.wait() is not None and 4900)      # both are asking before either has saved
    real, done = RM.mark_paid, []; monkeypatch.setattr(RM, "mark_paid", lambda *a, **k: (done.append(1), real(*a, **k))[1])
    body, h = _signed("razorpay", oid); n, out = marks(), []
    ts = [threading.Thread(target=lambda: out.append(send(body, h))) for _ in range(2)]
    for t in ts: t.start()
    for t in ts: t.join(20)
    assert sorted(bool(x.get("duplicate")) for x in out) == [False, True] and len(done) == 1 and marks() == n + 1 and get(oid).status == "paid"


def test_a_crash_between_the_answer_and_the_save_leaves_nothing_and_the_next_try_counts(rzp, monkeypatch):
    oid = order("created", ref="pl_crash"); monkeypatch.setattr(razorpay, "link_paid", lambda c, r: 4900); body, h = _signed("razorpay", oid); n = marks()
    with monkeypatch.context() as m:
        def dies(*a, **k): raise RuntimeError("the server died")
        m.setattr(PO, "apply", dies)
        with pytest.raises(RuntimeError): send(body, h)
    assert marks() == n and get(oid).status == "created"
    assert send(body, h)["status"] == "paid" and marks() == n + 1


def test_an_order_closed_while_the_gateway_was_asked_stays_closed(rzp, monkeypatch):
    oid = order("created", ref="pl_closed")
    def link_paid(cfg, ref):
        with SessionLocal() as db: db.get(M.Order, oid).status = "voided"; db.commit()
        return 4900
    monkeypatch.setattr(razorpay, "link_paid", link_paid); assert send(*_signed("razorpay", oid))["status"] == "voided"


def test_an_event_is_refused_while_the_gateway_cannot_be_asked_and_counts_when_sent_again(rzp, monkeypatch):
    import hashlib, hmac, json, time
    from fastapi import HTTPException
    from app.providers.common import ProviderError
    def event(oid, age):
        b = json.dumps({"event": "payment_link.paid", "created_at": int(time.time()) - age, "payload": {"payment_link": {"entity": {"reference_id": oid}}}}).encode()
        return b, {"X-Razorpay-Signature": hmac.new(b"whsec_r", b, hashlib.sha256).hexdigest()}
    def down(c, r): raise ProviderError("down")
    monkeypatch.setattr(razorpay, "link_paid", down); oid, n = order("created", ref="pl_down"), marks(); new = event(oid, 60)
    for _ in range(2):
        with pytest.raises(HTTPException) as e: send(*new)
        assert e.value.status_code == 503 and marks() == n and get(oid).status == "unknown"
    monkeypatch.setattr(razorpay, "link_paid", lambda c, r: 4900)
    assert send(*new)["status"] == "paid" and marks() == n + 1 and send(*new) == {"ok": True, "duplicate": True}
    # an old one is accepted, so that the webhook isn't switched off; the order waits for the re-check
    monkeypatch.setattr(razorpay, "link_paid", down); late = order("created", ref="pl_late")
    assert send(*event(late, RM.RESEND_SEC + 60))["status"] == "unknown" and marks() == n + 2
    with SessionLocal() as db:      # only then are the owners told
        told = lambda o: db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(o)).count()      # noqa: E731
        assert (told(oid), told(late)) == (0, 1)


def test_a_replay_outside_the_window_is_ignored_and_a_short_payment_never_pays(rzp, monkeypatch):
    """Launch gap: a signed Razorpay event older than 48 h changes nothing; mark_paid refuses a gateway amount below the order's."""
    import hashlib, hmac, json, time
    from app.routes_money import mark_paid
    monkeypatch.setattr(razorpay, "link_paid", lambda c, r: 4900)
    oid = order("created", ref="pl_old")
    b = json.dumps({"event": "payment_link.paid", "created_at": int(time.time()) - RM.RAZORPAY_MAX_AGE_SEC - 60, "payload": {"payment_link": {"entity": {"reference_id": oid}}}}).encode()
    assert send(b, {"X-Razorpay-Signature": hmac.new(b"whsec_r", b, hashlib.sha256).hexdigest()}) == {"ok": True, "ignored": "stale"}
    assert get(oid).status == "created"
    with SessionLocal() as db:
        o = mark_paid(db, oid, "razorpay", paid=100); db.commit(); assert o.status == "unknown"
    assert get(oid).status == "unknown"
