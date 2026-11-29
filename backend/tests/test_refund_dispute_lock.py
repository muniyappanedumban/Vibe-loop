"""Refunds and disputes take the order's lock: each takes effect once, and money is never sent back twice."""
import threading
import httpx, pytest
from app import models as M, models_recon as R, ledger as L, routes_recon as RC, disputes as D, resilience
from app.db import SessionLocal
from app.providers import razorpay
from app.providers.common import ProviderError, ProviderRefused
from app.routes_money import mark_paid


@pytest.fixture()
def oid(client):
    with SessionLocal() as db:
        o = M.Order(user_id="usr_riya", kind="product", ref_id="prd_zine", creator_id="u4", amount=10000, provider="razorpay", provider_ref="pl_1"); db.add(o); db.commit()
        mark_paid(db, o.id, "razorpay"); db.commit(); return o.id
@pytest.fixture()
def cfg(client, admin): client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s"}}, headers=admin)
def new(c, h, oid, amount=10000): return c.post("/admin/money/refunds", json={"orderId": oid, "amount": amount, "reason": "test"}, headers=h)
def st(oid):
    with SessionLocal() as db: return db.get(M.Order, oid).status
def rst(rid):
    with SessionLocal() as db: return db.get(R.Refund, rid).status
def both(f, g=None):
    out = []; ts = [threading.Thread(target=lambda h=h: out.append(h())) for h in (f, g or f)]; [t.start() for t in ts]; [t.join(20) for t in ts]; return out
def refund_rows(oid):
    with SessionLocal() as db: return db.query(L.LedgerEntry).filter_by(order_id=oid, kind="refund", account="platform").count()


def test_two_clicks_send_one_refund(client, admin, oid, cfg, monkeypatch):
    rid = new(client, admin, oid).json()["id"]; n, gate = [], threading.Event()
    def slow(c, **k): n.append(1); gate.wait(3); return {"ref": "rfnd_1", "status": "processing"}
    monkeypatch.setattr(razorpay, "refund", slow); threading.Timer(1.5, gate.set).start()
    out = both(lambda: client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code)
    assert len(n) == 1 and sorted(out) == [200, 409]

@pytest.mark.parametrize("err,code,after", [(ProviderRefused("no"), 502, "requested"), (ProviderError("?"), 503, "processing"), (RuntimeError("x"), 503, "processing")])
def test_an_unclear_answer_is_never_sent_again(client, admin, oid, cfg, monkeypatch, err, code, after):
    rid = new(client, admin, oid).json()["id"]
    def f(c, **k): raise err
    monkeypatch.setattr(razorpay, "refund", f); U = f"/admin/money/refunds/{rid}/send"
    assert client.post(U, headers=admin).status_code == code and rst(rid) == after
    if after == "processing":
        assert client.post(U, headers=admin).status_code == 409
        with SessionLocal() as db: assert any(i["kind"] == "refund_unclear" for i in RC.ledger_check(db)[1]); RC.sync_processing(db)
        assert rst(rid) == "processing"

def test_the_order_is_not_locked_while_the_gateway_is_called(client, admin, oid, cfg, monkeypatch):
    rid = new(client, admin, oid).json()["id"]
    def f(c, **k):
        with SessionLocal() as db: db.get(M.Order, oid, with_for_update={"nowait": True}); assert db.get(R.Refund, rid).status == "processing"
        return {"ref": "rfnd_1", "status": "processed"}
    monkeypatch.setattr(razorpay, "refund", f)
    assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 200 and st(oid) == "refunded"

def test_adapter_tells_refused_from_unclear(monkeypatch):
    c = {"keyId": "k", "keySecret": "s"}; monkeypatch.setattr(razorpay, "_payment_of_link", lambda *a: "pay_1")
    class Resp:
        def __init__(self, code): self.status_code, self.text = code, ""
        def json(self): return {}
    def go(x): resilience.reset(); monkeypatch.setattr(httpx, "post", x); razorpay.refund(c, link_id="l", amount=1, refund_id="r")
    def boom(e):
        def f(*a, **k): raise e
        return f
    for x in (boom(httpx.ConnectError("c")), lambda *a, **k: Resp(400)):
        with pytest.raises(ProviderRefused): go(x)
    for x in (boom(httpx.ReadTimeout("t")), lambda *a, **k: Resp(500)):
        with pytest.raises(ProviderError) as e: go(x)
        assert not isinstance(e.value, ProviderRefused)
    resilience.reset()

def test_two_requests_cannot_refund_more_than_was_paid(client, admin, oid):
    assert sorted(both(lambda: new(client, admin, oid, 6000).status_code)) == [200, 400]

def test_webhook_and_manual_settlement_together_count_once(client, admin, oid):
    rid = new(client, admin, oid).json()["id"]; a, b = SessionLocal(), SessionLocal(); done = []
    rb = b.get(R.Refund, rid); RC.finalize(a, a.get(R.Refund, rid), "processed", "rf", "webhook:razorpay")
    t = threading.Thread(target=lambda: (RC.finalize(b, rb, "processed", "rf", "sync"), b.commit(), done.append(1))); t.start(); t.join(1); assert not done
    a.commit(); t.join(10); a.close(); b.close(); assert done and st(oid) == "refunded" and refund_rows(oid) == 1
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id="usr_riya", title="Refund processed").count() == 1

def test_a_refund_never_overwrites_a_chargeback_and_is_flagged(client, admin, oid):
    rid = new(client, admin, oid).json()["id"]
    with SessionLocal() as db: db.get(M.Order, oid).status = "chargeback"; db.commit()
    assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 409
    with SessionLocal() as db: RC.finalize(db, db.get(R.Refund, rid), "processed", "rf", "webhook:razorpay"); db.commit()
    assert st(oid) == "chargeback"
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).count() == 1

def test_two_people_closing_one_dispute_differently_the_first_wins(client, admin, oid):
    did = client.post("/admin/money/disputes", json={"orderId": oid, "amount": 10000, "providerRef": "dp_1", "reason": "bank says"}, headers=admin).json()["id"]
    a, b = SessionLocal(), SessionLocal(); done = []; ra = D._get(a, did); db_ = dict(D._get(b, did).value)
    ra.value = D.resolve(a, dict(ra.value), "won", "@a"); a.flush()
    t = threading.Thread(target=lambda: (D._save(b, D.resolve(b, db_, "lost", "@b")), b.commit(), done.append(1))); t.start(); t.join(1); assert not done
    a.commit(); t.join(10); a.close(); b.close()
    with SessionLocal() as db: assert D._get(db, did).value["status"] == "won"
    assert done and st(oid) == "paid" and refund_rows(oid) == 0
