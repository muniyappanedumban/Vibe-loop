"""Refunds and disputes take the order's lock: each takes effect once, and money is never sent back twice."""
import threading
import httpx, pytest
from app import models as M, models_recon as R, ledger as L, routes_recon as RC, disputes as D, resilience
from app.db import SessionLocal
from app.providers import razorpay
from app.providers.common import ProviderError, ProviderRefused
from app.routes_money import mark_paid
from tests.turns import blocked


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
    rid = new(client, admin, oid).json()["id"]; sent = []
    def f(c, **k): sent.append(k["refund_id"]); raise err
    monkeypatch.setattr(razorpay, "refund", f); U = f"/admin/money/refunds/{rid}/send"
    assert client.post(U, headers=admin).status_code == code and rst(rid) == after and sent == [rid]
    if after == "processing":
        assert client.post(U, headers=admin).status_code == 409
        asked = lookup(monkeypatch, ProviderError("down"))   # the poll below asks the gateway: never over the network
        with SessionLocal() as db: assert any(i["kind"] == "refund_unclear" for i in RC.ledger_check(db)[1]); RC.sync_processing(db)
        assert rst(rid) == "processing" and asked == [rid] and sent == [rid]

def test_the_order_is_not_locked_while_the_gateway_is_called(client, admin, oid, cfg, monkeypatch):
    rid = new(client, admin, oid).json()["id"]
    def f(c, **k):
        with SessionLocal() as db: db.get(M.Order, oid, with_for_update={"nowait": True}); assert db.get(R.Refund, rid).status == "processing"
        return {"ref": "rfnd_1", "status": "processed"}
    monkeypatch.setattr(razorpay, "refund", f)
    assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 200 and st(oid) == "refunded"

# ---------- unclear refunds ----------
def lookup(monkeypatch, x):
    """Returns the list of refunds the gateway was asked about."""
    asked = []
    def f(cfg, **k):
        asked.append(k["refund_id"])
        if isinstance(x, Exception): raise x
        return x
    monkeypatch.setattr(razorpay, "find_refund", f); return asked
@pytest.fixture()
def unclear(client, admin, oid, cfg, monkeypatch):
    rid = new(client, admin, oid).json()["id"]
    sent = []
    def f(c, **k): sent.append(k["refund_id"]); raise ProviderError("?")
    monkeypatch.setattr(razorpay, "refund", f); assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 503 and sent == [rid]
    return rid
def fail(c, h, rid): return c.put(f"/admin/money/refunds/{rid}", json={"status": "failed"}, headers=h)
FOUND = {"ref": "rfnd_9", "amount": 10000, "status": "failed"}

@pytest.mark.parametrize("x", [ProviderError("down"), None, {**FOUND, "status": "processed"}, {**FOUND, "status": "processing"}, {**FOUND, "amount": 1}])
def test_an_unclear_refund_cannot_be_called_failed_without_proof(client, admin, oid, unclear, monkeypatch, x):
    asked = lookup(monkeypatch, x); r = fail(client, admin, unclear)
    assert asked == [unclear] and r.status_code == 409 and rst(unclear) == "processing" and new(client, admin, oid).status_code == 409   # the amount stays reserved
    assert "again" not in r.json()["detail"].lower() and "retry" not in r.json()["detail"].lower()

def test_with_proof_it_still_needs_a_second_person_who_looks_again(client, admin, unclear, monkeypatch):
    """Owner decision 47."""
    from tests.test_admin_roles import as_role
    lookup(monkeypatch, FOUND); r = fail(client, admin, unclear); assert r.status_code == 202 and rst(unclear) == "processing"
    U = lambda r: f"/admin/approvals/requests/{r.json()['request']['id']}/approve"  # noqa: E731
    assert client.post(U(r), headers=admin).status_code == 403; h = as_role(client, "finance_admin"); lookup(monkeypatch, {**FOUND, "status": "processed"})
    assert client.post(U(r), headers=h).json()["status"] == "failed" and rst(unclear) == "processing"     # the request failed, not the refund
    lookup(monkeypatch, FOUND); r = fail(client, admin, unclear)
    assert client.post(U(r), headers=h).json()["status"] == "executed" and rst(unclear) == "failed"

@pytest.mark.parametrize("status", ["processed", "failed"])
def test_a_paid_event_on_a_failed_refund_is_booked_and_reported_once(client, admin, oid, status):
    rid = new(client, admin, oid).json()["id"]; assert fail(client, admin, rid).status_code == 200 and refund_rows(oid) == 0
    for _ in range(2):
        with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": rid, "ref": "rfnd_9", "status": status}); db.commit()
    paid = status == "processed"; assert rst(rid) == status and refund_rows(oid) == int(paid) and st(oid) == ("refunded" if paid else "paid")
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="refund.failed_was_paid").count() == int(paid) == db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).count()

@pytest.mark.parametrize("x,after", [({**FOUND, "status": "processed"}, "processed"), (FOUND, "failed"), (None, "processing"), (ProviderError("down"), "processing")])
def test_sync_settles_a_lost_answer_only_from_what_the_gateway_lists(client, admin, oid, unclear, monkeypatch, x, after):
    asked = lookup(monkeypatch, x)
    with SessionLocal() as db: RC.sync_processing(db)
    assert asked == [unclear] and rst(unclear) == after and refund_rows(oid) == int(after == "processed")

def test_sync_holds_nothing_while_asking_and_keeps_what_it_settled(client, admin, cfg, monkeypatch):
    from sqlalchemy import text
    ids = []
    for i in range(3):
        with SessionLocal() as db:
            o = M.Order(user_id="usr_riya", kind="product", ref_id="prd_zine", creator_id="u4", amount=10000, provider="razorpay", provider_ref=f"pl_{i}"); db.add(o); db.commit(); mark_paid(db, o.id, "razorpay")
            r = R.Refund(order_id=o.id, amount=10000, reason="t", requested_by="@a", status="processing", provider_ref=f"rf{i}"); db.add(r); db.commit(); ids.append((r.id, o.id))
    asked, oo = [], dict(ids); rf = {f"rf{i}": rid for i, (rid, _) in enumerate(ids)}
    def status(c, ref):
        with SessionLocal() as db:
            for _, oid_ in ids: db.get(M.Order, oid_, with_for_update={"nowait": True})
            assert not db.scalar(text("select count(*) from pg_stat_activity where datname = current_database() and state like 'idle in transaction%' and pid <> pg_backend_pid()"))
        asked.append(rf[ref])
        if len(asked) == 3: raise RuntimeError("the process has a bad moment on the last one")
        return "processed"
    monkeypatch.setattr(razorpay, "refund_status", status)
    with SessionLocal() as db: out = RC.sync_processing(db)
    assert asked == sorted(oo) and out == {"checked": 3, "settled": 2, "errors": 1}
    assert [rst(x) for x in asked] == ["processed", "processed", "processing"]

def test_two_syncs_at_once_finish_and_count_once(client, admin, oid, cfg, monkeypatch):
    rid = new(client, admin, oid).json()["id"]
    with SessionLocal() as db: r = db.get(R.Refund, rid); r.status, r.provider_ref = "processing", "rf"; db.commit()
    bar = threading.Barrier(2, timeout=5); monkeypatch.setattr(razorpay, "refund_status", lambda c, ref: (bar.wait(), "processed")[1])
    def go():
        with SessionLocal() as db: return RC.sync_processing(db)
    both(go); assert rst(rid) == "processed" and refund_rows(oid) == 1 and st(oid) == "refunded"

def test_the_disputes_row_is_read_again_under_its_lock(client, admin, oid):
    """This session had read it; meanwhile somebody closed it. Under the lock it sees that, whoever asks."""
    did = client.post("/admin/money/disputes", json={"orderId": oid, "amount": 10000, "providerRef": "dp_1", "reason": "bank says"}, headers=admin).json()["id"]
    with SessionLocal() as b:
        had = D._get(b, did); assert had.value["status"] == "open"      # kept: an object nobody holds is forgotten by the session, and read anew by itself
        with SessionLocal() as a: k = D._get(a, did); k.value = {**k.value, "status": "won"}; a.commit()
        assert D._locked(b, did).value["status"] == "won"
        d = {**D._get(b, did).value, "status": "open"}; assert D.resolve(b, d, "lost", "@b")["status"] == "won"; b.rollback()
    assert st(oid) == "paid" and refund_rows(oid) == 0

class Answer:
    def __init__(self, code, j=None): self.status_code, self.j, self.text = code, j, ""
    def json(self):
        if self.j is None: raise ValueError("no json")
        return self.j
@pytest.mark.parametrize("x", [Answer(404, {}), Answer(500, {}), Answer(200, {}), Answer(200, {"payments": []}), Answer(200, {"payments": [{"status": "failed", "payment_id": "p"}]}), Answer(200, {"payments": [{"status": "captured"}]}), Answer(200), httpx.ReadTimeout("t"), httpx.ConnectError("c")], ids=["404", "500", "no payments", "empty payments", "failed payment", "captured without id", "no json", "read timeout", "connect error"])
def test_before_the_money_step_everything_is_a_clear_no(monkeypatch, x):
    """Razorpay: while the payment behind the link is looked up nothing was sent, so the refund may be sent again."""
    sent = []
    def get(*a, **k):
        if isinstance(x, Exception): raise x
        return x
    resilience.reset(); monkeypatch.setattr(resilience, "_sleep", lambda s: None); monkeypatch.setattr(httpx, "get", get); monkeypatch.setattr(httpx, "post", lambda *a, **k: sent.append(1))
    with pytest.raises(ProviderRefused): razorpay.refund({"keyId": "k", "keySecret": "s"}, link_id="l", amount=1, refund_id="rf_1")
    resilience.reset(); assert sent == []
@pytest.mark.parametrize("word,means", [("processed", "processed"), ("failed", "failed"), ("pending", "processing"), ("created", "processing"), ("a_new_word", "processing"), (None, "processing")])
def test_only_two_words_of_razorpay_end_a_refund(monkeypatch, word, means):
    c = {"keyId": "k", "keySecret": "s"}; resilience.reset(); monkeypatch.setattr(razorpay, "_payment_of_link", lambda *a: "pay_1"); monkeypatch.setattr(httpx, "post", lambda *a, **k: Answer(200, {"id": "rf", "status": word}))
    assert razorpay.refund(c, link_id="l", amount=1, refund_id="rf_1")["status"] == means
    monkeypatch.setattr(httpx, "get", lambda *a, **k: Answer(200, {"items": [{"id": "rf", "amount": 1, "status": word, "notes": {"refundId": "rf_1"}}]})); assert razorpay.find_refund(c, link_id="l", refund_id="rf_1")["status"] == means
    monkeypatch.setattr(httpx, "get", lambda *a, **k: Answer(200, {"status": word})); assert razorpay.refund_status(c, "rf") == means; resilience.reset()

CF = {"clientId": "a", "clientSecret": "s", "appId": "a", "secretKey": "s", "mode": "test"}
@pytest.mark.parametrize("x", [Answer(404, {}), Answer(500, {}), Answer(200, []), Answer(200, {}), Answer(200, [{"order_status": "ACTIVE", "order_id": "o"}]), Answer(200, [{"order_status": "PAID"}]), Answer(200), httpx.ReadTimeout("t")], ids=["404", "500", "empty list", "no orders", "not paid", "paid without id", "no json", "read timeout"])
def test_cashfree_before_the_money_step_everything_is_a_clear_no(monkeypatch, x):
    from app.providers import cashfree
    sent = []
    def get(*a, **k):
        if isinstance(x, Exception): raise x
        return x
    resilience.reset(); monkeypatch.setattr(resilience, "_sleep", lambda s: None); monkeypatch.setattr(httpx, "get", get); monkeypatch.setattr(httpx, "post", lambda *a, **k: sent.append(1))
    with pytest.raises(ProviderRefused): cashfree.refund(CF, link_id="l", amount=1, refund_id="rf_1")
    resilience.reset(); assert sent == []
@pytest.mark.parametrize("word,means", [("SUCCESS", "processed"), ("CANCELLED", "failed"), ("FAILED", "failed"), ("PENDING", "processing"), ("ONHOLD", "processing"), ("A_NEW_WORD", "processing"), (None, "processing")])
def test_cashfrees_words_and_only_our_own_refund(monkeypatch, word, means):
    from app.providers import cashfree
    resilience.reset(); monkeypatch.setattr(resilience, "_sleep", lambda s: None); monkeypatch.setattr(cashfree, "_order_of_link", lambda *a: "o"); x = {"refund_id": "rf_1", "cf_refund_id": "c1", "refund_amount": 1.0, "refund_status": word}
    get = lambda code, j: monkeypatch.setattr(httpx, "get", lambda *a, **k: Answer(code, j)); find = lambda: cashfree.find_refund(CF, link_id="l", refund_id="rf_1")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Answer(200, x)); assert cashfree.refund(CF, link_id="l", amount=100, refund_id="rf_1")["status"] == means
    get(200, x); assert find() == {"ref": "c1", "amount": 100, "status": means} and cashfree.refund_status(CF, link_id="l", refund_id="rf_1") == means
    get(404, {}); assert find() is None
    for code, j in ((200, {**x, "refund_id": "rf_2"}), (200, {}), (500, x)):
        get(code, j)
        with pytest.raises(ProviderError): find()
    resilience.reset()

def test_razorpay_lookup_matches_only_our_id(monkeypatch):
    c = {"keyId": "k", "keySecret": "s"}; monkeypatch.setattr(razorpay, "_payment_of_link", lambda *a: "pay_1"); monkeypatch.setattr(resilience, "_sleep", lambda s: None)
    class Resp:
        def __init__(self, code, j): self.status_code, self.j, self.text = code, j, ""
        def json(self): return self.j
    def go(code, j): resilience.reset(); monkeypatch.setattr(httpx, "get", lambda *a, **k: Resp(code, j)); return razorpay.find_refund(c, link_id="l", refund_id="rf_1")
    mine = {"id": "rfnd_1", "amount": 5, "status": "processed", "notes": {"refundId": "rf_1"}}
    assert go(200, {"items": [{**mine, "notes": []}, {**mine, "notes": {"refundId": "rf_2"}}]}) is None and go(200, {"items": [mine]}) == {"ref": "rfnd_1", "amount": 5, "status": "processed"}
    for bad in ((200, {}), (500, {}), (404, {}), (200, {"items": [mine, mine]}), (200, [])):
        with pytest.raises(ProviderError): go(*bad)
    resilience.reset()

def test_adapter_tells_refused_from_unclear(monkeypatch):
    c = {"keyId": "k", "keySecret": "s"}; monkeypatch.setattr(razorpay, "_payment_of_link", lambda *a: "pay_1")
    class Resp:
        def __init__(self, code): self.status_code, self.text = code, ""
        def json(self): return {}
    def go(x): resilience.reset(); monkeypatch.setattr(httpx, "post", x); razorpay.refund(c, link_id="l", amount=1, refund_id="r")
    def boom(e):
        def f(*a, **k): raise e
        return f
    for x in (boom(httpx.ConnectError("c")), *(lambda *a, _c=c_, **k: Resp(_c) for c_ in (400, 401, 403, 404, 422, 429))):
        with pytest.raises(ProviderRefused): go(x)
    for x in (boom(httpx.ReadTimeout("t")), boom(httpx.WriteError("w")), boom(httpx.RemoteProtocolError("r")), *(lambda *a, _c=c_, **k: Resp(_c) for c_ in (408, 409, 425, 302, 500, 502, 503, 504))):
        with pytest.raises(ProviderError) as e: go(x)
        assert not isinstance(e.value, ProviderRefused)
    resilience.reset()

def test_two_requests_cannot_refund_more_than_was_paid(client, admin, oid):
    assert sorted(both(lambda: new(client, admin, oid, 6000).status_code)) == [200, 400]

def test_webhook_and_manual_settlement_together_count_once(client, admin, oid):
    rid = new(client, admin, oid).json()["id"]; a, b = SessionLocal(), SessionLocal(); done = []
    rb = b.get(R.Refund, rid); RC.finalize(a, a.get(R.Refund, rid), "processed", "rf", "webhook:razorpay")
    t = threading.Thread(target=lambda: (RC.finalize(b, rb, "processed", "rf", "sync"), b.commit(), done.append(1))); t.start(); assert blocked(t) and not done
    a.commit(); t.join(10); a.close(); b.close(); assert done and st(oid) == "refunded" and refund_rows(oid) == 1
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id="usr_riya", title="Refund processed").count() == 1

def test_the_refunds_order_is_locked_and_read_after_the_lock(client, admin, oid):
    """Somebody else holds only the order: locked_refund waits, and then hands out what the other one wrote, not what this session had read before."""
    rid = new(client, admin, oid).json()["id"]; out, read = [], threading.Event()
    def go():
        with SessionLocal() as b:
            had = b.get(M.Order, oid); assert had.status == "paid"; read.set(); r, o = RC.locked_refund(b, rid); out.append((r.id, o.id, o.status))
    with SessionLocal() as a:
        a.get(M.Order, oid, with_for_update=True).status = "chargeback"; a.flush()
        t = threading.Thread(target=go); t.start()
        try: assert read.wait(10); waited = blocked(t)
        finally: a.commit()
    t.join(10); assert waited and out == [(rid, oid, "chargeback")]

@pytest.mark.parametrize("was,then", [(x, y) for x in ("processed", "failed") for y in ("processed", "failed")])
def test_a_finished_refund_is_not_settled_again_by_hand(client, admin, oid, was, then):
    rid = new(client, admin, oid).json()["id"]; p = lambda status, ref: client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": status, "providerRef": ref})
    assert p(was, "rf_first").status_code == 200 and rst(rid) == was
    def all_():
        with SessionLocal() as db: r = db.get(R.Refund, rid); return r.status, r.provider_ref, r.by if hasattr(r, "by") else None, st(oid), refund_rows(oid), db.query(M.Notice).filter_by(user_id="usr_riya").count(), db.query(M.Audit).filter(M.Audit.action.like("refund.%")).count()
    before = all_(); r = p(then, "rf_second"); assert r.status_code == 409 and "already" in r.text and all_() == before

@pytest.mark.parametrize("ref", ["", "   "])
def test_paid_out_by_hand_needs_the_gateways_number(client, admin, oid, ref):
    rid = new(client, admin, oid).json()["id"]; U = f"/admin/money/refunds/{rid}"; r = client.put(U, headers=admin, json={"status": "processed", "providerRef": ref})
    assert r.status_code == 400 and "providerRef" in r.text and rst(rid) == "requested" and st(oid) == "paid" and refund_rows(oid) == 0
    assert client.put(U, headers=admin, json={"status": "processed", "providerRef": "rf_1"}).status_code == 200 and rst(rid) == "processed" and refund_rows(oid) == 1

@pytest.mark.parametrize("now", ["chargeback", "refunded", "created", "failed"])
def test_nothing_is_sent_for_an_order_that_isnt_paid(client, admin, oid, cfg, monkeypatch, now):
    """With a gateway set up, so that "not configured" can't be the refusal."""
    rid = new(client, admin, oid).json()["id"]; sent = []; monkeypatch.setattr(razorpay, "refund", lambda c, **k: sent.append(k) or {"ref": "rf", "status": "processing"})
    with SessionLocal() as db: db.get(M.Order, oid).status = now; db.commit()
    r = client.post(f"/admin/money/refunds/{rid}/send", headers=admin); assert r.status_code == 409 and f"This order is {now}" in r.text and sent == [] and rst(rid) == "requested" and st(oid) == now

@pytest.mark.parametrize("what,after", [("webhook", "processed"), ("ref", "processing")])
def test_a_refusal_after_the_webhook_changes_nothing(client, admin, oid, cfg, monkeypatch, what, after):
    """While the gateway was called its webhook came (or its number was written down); the late "refused" must not make the refund sendable again."""
    rid = new(client, admin, oid).json()["id"]; n = []
    def f(c, **k):
        n.append(1)
        with SessionLocal() as db:
            if what == "webhook": RC.on_refund_event(db, "razorpay", {"refundId": rid, "ref": "rf_1", "status": "processed"})
            else: db.get(R.Refund, rid).provider_ref = "rf_1"
            db.commit()
        raise ProviderRefused("no")
    monkeypatch.setattr(razorpay, "refund", f); U = f"/admin/money/refunds/{rid}/send"
    assert client.post(U, headers=admin).status_code == 502 and rst(rid) == after and client.post(U, headers=admin).status_code == 409 and n == [1] and refund_rows(oid) == int(what == "webhook")

@pytest.mark.parametrize("came,late", [("processed", "failed"), ("processed", "processing")])
def test_the_webhook_was_faster_than_the_answer(client, admin, oid, cfg, monkeypatch, came, late):
    """What the webhook wrote stays, its number too; the call's own late answer neither settles again nor overwrites."""
    rid = new(client, admin, oid).json()["id"]
    def f(c, **k):
        with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": rid, "ref": "rf_hook", "status": came}); db.commit()
        return {"ref": "rf_late", "status": late}
    monkeypatch.setattr(razorpay, "refund", f); r = client.post(f"/admin/money/refunds/{rid}/send", headers=admin); assert r.status_code == 200, r.text
    with SessionLocal() as db:
        x = db.get(R.Refund, rid); assert (x.status, x.provider_ref) == (came, "rf_hook") and db.query(M.Audit).filter_by(action="refund.sent").count() == 0
    assert refund_rows(oid) == int(came == "processed") and st(oid) == ("refunded" if came == "processed" else "paid")

def test_the_answer_says_paid_and_the_webhook_had_said_failed(client, admin, oid, cfg, monkeypatch):
    """The money went: it is booked, the amount isn't free for a second refund, and a person is told."""
    rid = new(client, admin, oid).json()["id"]
    def f(c, **k):
        with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": rid, "ref": "rf_hook", "status": "failed"}); db.commit()
        return {"ref": "rf_late", "status": "processed"}
    monkeypatch.setattr(razorpay, "refund", f); assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 200
    assert rst(rid) == "processed" and refund_rows(oid) == 1 and st(oid) == "refunded" and new(client, admin, oid).status_code == 409
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="refund.failed_was_paid").count() == 1 and db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).count() == 1
@pytest.mark.parametrize("answer", ["processed", "failed"])
def test_the_answer_itself_settles(client, admin, oid, cfg, monkeypatch, answer):
    rid = new(client, admin, oid).json()["id"]; monkeypatch.setattr(razorpay, "refund", lambda c, **k: {"ref": "rf_1", "status": answer})
    assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 200 and rst(rid) == answer and refund_rows(oid) == int(answer == "processed")
    assert new(client, admin, oid).status_code == (200 if answer == "failed" else 409)

@pytest.mark.parametrize("was", ["requested", "processing", "failed"])
def test_another_gateways_event_settles_nothing(client, admin, oid, was):
    rid = new(client, admin, oid).json()["id"]; ev = {"refundId": rid, "ref": "rf_x", "status": "processed"}
    with SessionLocal() as db: db.get(R.Refund, rid).status = was; db.commit()
    with SessionLocal() as db: assert RC.on_refund_event(db, "cashfree", ev) is None; db.commit()
    assert rst(rid) == was and refund_rows(oid) == 0 and st(oid) == "paid"
    with SessionLocal() as db: assert RC.on_refund_event(db, "razorpay", ev) is not None; db.commit()
    assert rst(rid) == "processed" and refund_rows(oid) == 1

def alerts(oid):
    with SessionLocal() as db: return db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).count()
def again(client, admin, oid, rid, ref):
    with SessionLocal() as db: r = db.get(R.Refund, rid); assert (r.status, r.provider_ref, r.processed_by, r.processed_at) == ("processing", ref, None, None)
    assert new(client, admin, oid).status_code == 409 and client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 409 and alerts(oid) == 1 and refund_rows(oid) == 0
@pytest.mark.parametrize("end", ["processed", "failed"])
def test_on_its_way_after_the_webhook_said_failed_is_held_again(client, admin, oid, cfg, monkeypatch, end):
    rid = new(client, admin, oid).json()["id"]
    def f(c, **k):
        with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": rid, "ref": "rf_hook", "status": "failed"}); db.commit()
        return {"ref": "rf_call", "status": "processing"}
    monkeypatch.setattr(razorpay, "refund", f); assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 200; again(client, admin, oid, rid, "rf_call")
    lookup(monkeypatch, None); r = fail(client, admin, rid); assert r.status_code == 409 and rst(rid) == "processing"      # nobody calls it failed alone
    asked = []; monkeypatch.setattr(razorpay, "refund_status", lambda c, ref: asked.append(ref) or end)
    with SessionLocal() as db: RC.sync_processing(db)
    assert asked == ["rf_call"] and rst(rid) == end and refund_rows(oid) == int(end == "processed") and new(client, admin, oid).status_code == (409 if end == "processed" else 200)
@pytest.mark.parametrize("had", ["rf_1", None])
def test_also_when_the_look_up_says_on_its_way(client, admin, oid, cfg, monkeypatch, had):
    """While the poll asked, the webhook said failed."""
    rid = new(client, admin, oid).json()["id"]
    with SessionLocal() as db: r = db.get(R.Refund, rid); r.status, r.provider_ref = "processing", had; db.commit()
    def event():
        with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": rid, "ref": "rf_1", "status": "failed"}); db.commit()
    monkeypatch.setattr(razorpay, "refund_status", lambda c, ref: event() or "processing"); monkeypatch.setattr(razorpay, "find_refund", lambda cfg, **k: event() or {"ref": "rf_1", "amount": 10000, "status": "processing"})
    with SessionLocal() as db: RC.sync_processing(db)
    again(client, admin, oid, rid, "rf_1")
def test_a_look_up_that_finds_none_says_nothing(client, admin, oid, cfg, monkeypatch, unclear):
    def none(cfg, **k):
        with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": unclear, "ref": "rf_1", "status": "failed"}); db.commit()
    monkeypatch.setattr(razorpay, "find_refund", none)
    with SessionLocal() as db: RC.sync_processing(db)
    assert rst(unclear) == "failed" and alerts(oid) == 0
def unsettled_(client, admin, oid, monkeypatch, then=None):
    """A refund that the webhook called failed and the call's answer says is on its way. `then` happens in between."""
    rid = new(client, admin, oid).json()["id"]
    def f(c, **k):
        hook_(rid, "failed"); out = then() if then else None; monkeypatch.setattr(razorpay, "refund", lambda c, **k: {"ref": "rf_2", "status": "processed"}); return out or {"ref": "rf_call", "status": "processing"}
    monkeypatch.setattr(razorpay, "refund", f); assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 200; return rid
def hook_(rid, status):
    with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": rid, "ref": "rf_hook", "status": status}); db.commit()
def test_the_old_failed_event_once_more_frees_nothing(client, admin, oid, cfg, monkeypatch):
    rid = unsettled_(client, admin, oid, monkeypatch); hook_(rid, "failed"); again(client, admin, oid, rid, "rf_call")
    hook_(rid, "processed"); assert rst(rid) == "processed" and refund_rows(oid) == 1
@pytest.mark.parametrize("mark,line", [(True, False), (False, True)])
def test_what_holds_it_is_the_mark_and_no_audit_row(client, admin, oid, cfg, monkeypatch, mark, line):
    """The audit log is append-only, so nothing is taken out of it: the mark without a line holds, a line without the mark holds nothing."""
    rid = new(client, admin, oid).json()["id"]
    with SessionLocal() as db:
        r = db.get(R.Refund, rid); r.status, r.provider_ref = "processing", "rf_call"
        if mark: db.add(M.KV(ns=RC.HELD, key=rid, value={"at": 1, "by": "t"}))
        if line: RC.audit(db, "t", "refund.held_again", f"{rid} ref rf_call")
        db.commit()
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "refund.held_again").count() == int(line) and RC._held_again(db, rid) is mark
    hook_(rid, "failed"); assert rst(rid) == ("processing" if mark else "failed")
    if mark: lookup(monkeypatch, {**FOUND, "status": "failed"}); r = fail(client, admin, rid); assert r.status_code == 202 and rst(rid) == "processing"
def test_without_the_mark_the_lines_hold_nothing(client, admin, oid, cfg, monkeypatch):
    """The real way there; then only the mark is taken away, the audit line of it stays."""
    rid = unsettled_(client, admin, oid, monkeypatch)
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "refund.held_again", M.Audit.detail.startswith(rid + " ")).count() == 1; db.delete(db.get(M.KV, (RC.HELD, rid))); db.commit()
    hook_(rid, "failed"); assert rst(rid) == "failed"
@pytest.mark.parametrize("second", ["requested", "processed"])
def test_held_again_beside_a_second_one(client, admin, oid, cfg, monkeypatch, second):
    """Meanwhile a second refund was asked for, or paid out by hand: nothing more is free and nothing more is sent."""
    ids = []
    def then():
        ids.append(new(client, admin, oid).json()["id"])
        if second == "processed": assert client.put(f"/admin/money/refunds/{ids[0]}", headers=admin, json={"status": "processed", "providerRef": "rf_b"}).status_code == 200
    rid = unsettled_(client, admin, oid, monkeypatch, then); assert rst(rid) == "processing" and rst(ids[0]) == second and new(client, admin, oid).status_code == 409
    r = client.post(f"/admin/money/refunds/{ids[0]}/send", headers=admin); assert r.status_code == 409 and rst(ids[0]) == second
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.contains(ids[0])).count() == 1
    hook_(rid, "processed"); assert rst(rid) == "processed" and refund_rows(oid) == 1 and new(client, admin, oid).status_code == 409
    with SessionLocal() as db: assert -sum(e.gross for e in db.query(L.LedgerEntry).filter_by(order_id=oid, kind="refund", account="platform")) == 10000
    assert alerts(oid) >= (2 if second == "processed" else 1)

def test_the_second_was_already_on_its_way(client, admin, oid, cfg, monkeypatch):
    """The other order: the second is sent BEFORE the first is held again. Both are known, nobody sends a third, and it is told."""
    ids = []
    def then(): ids.append(new(client, admin, oid).json()["id"]); monkeypatch.setattr(razorpay, "refund", lambda c, **k: {"ref": "rf_b", "status": "processing"}); assert client.post(f"/admin/money/refunds/{ids[0]}/send", headers=admin).status_code == 200
    rid = unsettled_(client, admin, oid, monkeypatch, then); assert rst(rid) == rst(ids[0]) == "processing" and new(client, admin, oid).status_code == 409 and alerts(oid) == 1
    for x in (rid, ids[0]): hook_(x, "processed")
    assert refund_rows(oid) == 1 and st(oid) == "refunded" and alerts(oid) >= 2

def test_the_first_turns_out_paid_after_a_second_was_sent(client, admin, oid, cfg):
    """Both went: both are recorded, the owners are told, and the books never take back more than the sale."""
    a = new(client, admin, oid).json()["id"]; U = f"/admin/money/refunds/{a}"; assert client.put(U, headers=admin, json={"status": "failed"}).status_code == 200
    b = new(client, admin, oid).json()["id"]; assert client.put(f"/admin/money/refunds/{b}", headers=admin, json={"status": "processed", "providerRef": "rf_b"}).status_code == 200 and st(oid) == "refunded"
    with SessionLocal() as db: before = sum(e.net for e in db.query(L.LedgerEntry).filter_by(order_id=oid))
    with SessionLocal() as db: RC.on_refund_event(db, "razorpay", {"refundId": a, "ref": "rf_a", "status": "processed"}); db.commit()
    with SessionLocal() as db:
        E = db.query(L.LedgerEntry).filter_by(order_id=oid).all(); assert RC.refunded_sum(db, oid) == 20000 and sum(e.net for e in E) == before and -sum(e.gross for e in E if e.kind == "refund" and e.account == "platform") == 10000
    assert (rst(a), rst(b), st(oid)) == ("processed", "processed", "refunded") and alerts(oid) >= 2 and new(client, admin, oid).status_code == 409

@pytest.mark.parametrize("held", [True, False])
def test_a_failed_event_changes_no_paid_refund(client, admin, oid, held):
    rid = new(client, admin, oid).json()["id"]; assert client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "processed", "providerRef": "rf_1"}).status_code == 200
    with SessionLocal() as db:
        if held: db.merge(M.KV(ns=RC.HELD, key=rid, value={})); db.commit()
    hook_(rid, "failed"); assert rst(rid) == "processed" and refund_rows(oid) == 1 and st(oid) == "refunded" and alerts(oid) == 0 and new(client, admin, oid).status_code == 409
@pytest.mark.parametrize("to", ["failed", "processed", "requested"])
@pytest.mark.parametrize("says", ["processing", "processed", "failed"])
def test_the_poll_asks_only_about_what_is_on_its_way_now(client, admin, oid, cfg, monkeypatch, to, says):
    """The list was read, and before its turn came somebody settled it: the gateway isn't asked and nothing is held again or booked."""
    a, b = sorted(new(client, admin, oid, 4000).json()["id"] for _ in range(2))
    with SessionLocal() as db:
        for i in (a, b): x = db.get(R.Refund, i); x.status, x.provider_ref = "processing", "rf_" + i
        db.commit()
    asked = []
    def status(c, ref):
        asked.append(ref)
        with SessionLocal() as db: db.get(R.Refund, b).status = to; db.commit()
        return says if len(asked) > 1 else "processing"
    monkeypatch.setattr(razorpay, "refund_status", status); before = refund_rows(oid)
    with SessionLocal() as db: RC.sync_processing(db)
    assert asked == ["rf_" + a] and rst(b) == to and refund_rows(oid) == before and alerts(oid) == 0

@pytest.mark.parametrize("newer", ["rf_newer", None])
def test_the_poll_writes_the_number_once(client, admin, oid, unclear, monkeypatch, newer):
    """The gateway knows it and it is on its way: the number is kept, but never over one that was written down while the poll asked."""
    def f(cfg, **k):
        with SessionLocal() as db: db.get(R.Refund, unclear).provider_ref = newer; db.commit()
        return {"ref": "rf_poll", "amount": 10000, "status": "processing"}
    monkeypatch.setattr(razorpay, "find_refund", f)
    with SessionLocal() as db: RC.sync_processing(db)
    with SessionLocal() as db: r = db.get(R.Refund, unclear); assert (r.status, r.provider_ref) == ("processing", newer or "rf_poll")

def test_the_look_up_holds_no_transaction_while_asking(client, unclear, monkeypatch):
    with SessionLocal() as db:
        seen = []; monkeypatch.setattr(razorpay, "find_refund", lambda cfg, **k: seen.append(db.in_transaction()) or None)
        assert RC._look_up(db, db.get(R.Refund, unclear)) is None and seen == [False]
@pytest.mark.parametrize("err", [KeyError("x"), TypeError("x"), ValueError("x"), AttributeError("x")])
def test_an_unreadable_look_up_is_not_a_no(client, unclear, monkeypatch, err):
    """"The gateway lists none" and "its answer can't be read" are two things: the second is an error."""
    lookup(monkeypatch, err)
    with SessionLocal() as db, pytest.raises(ProviderError, match="unreadable"): RC._look_up(db, db.get(R.Refund, unclear))

def test_a_refund_never_overwrites_a_chargeback_and_is_flagged(client, admin, oid):
    rid = new(client, admin, oid).json()["id"]
    with SessionLocal() as db: db.get(M.Order, oid).status = "chargeback"; db.commit()
    assert client.post(f"/admin/money/refunds/{rid}/send", headers=admin).status_code == 409
    with SessionLocal() as db: RC.finalize(db, db.get(R.Refund, rid), "processed", "rf", "webhook:razorpay"); db.commit()
    assert st(oid) == "chargeback"
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "order.unknown_alert", M.Audit.detail.startswith(oid)).count() == 1

def test_two_people_closing_one_dispute_differently_the_first_wins(client, admin, oid):
    did = client.post("/admin/money/disputes", json={"orderId": oid, "amount": 10000, "providerRef": "dp_1", "reason": "bank says"}, headers=admin).json()["id"]
    a, b = SessionLocal(), SessionLocal(); done = []; ra = D._get(a, did); had = D._get(b, did); db_ = dict(had.value)
    ra.value = D.resolve(a, dict(ra.value), "won", "@a"); a.flush()
    t = threading.Thread(target=lambda: (D._save(b, D.resolve(b, db_, "lost", "@b")), b.commit(), done.append(1))); t.start(); assert blocked(t) and not done
    a.commit(); t.join(10); a.close(); b.close()
    with SessionLocal() as db: assert D._get(db, did).value["status"] == "won"
    assert done and st(oid) == "paid" and refund_rows(oid) == 0
