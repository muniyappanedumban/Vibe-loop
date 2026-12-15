"""PhonePe, Paytm and PayU with made-up gateway answers: no network, no real keys."""
import hashlib, json, uuid
from urllib.parse import urlencode
import httpx, pytest
from app import models as M, pay_orders as PO, pay_pages as PP, sandbox
from app.db import SessionLocal
from app.providers import paytm, payu, phonepe
from app.providers.common import ProviderError, ProviderRefused
from app.routes_money import checkout_provider, create_order, usable

KEYS = {"phonepe": {"mode": "test", "clientId": "cid", "clientSecret": "csec", "webhookSecret": "user1:pass1"},
        "paytm": {"mode": "test", "mid": "MID1", "merchantKey": "0123456789abcdef"}, "payu": {"mode": "test", "merchantKey": "mk", "salt": "sa"}}
MODS = {"phonepe": phonepe, "paytm": paytm, "payu": payu}

class R:
    def __init__(self, body, code=200): self._b, self.status_code, self.text = body, code, json.dumps(body)
    def json(self): return self._b

class Net:
    """The gateway's side. paid: {order id: paise}; calls: what was sent."""
    HTTPError = httpx.HTTPError
    def __init__(self): self.paid, self.calls, self.down, self.refunds, self.declined = {}, [], False, {}, set()
    def post(self, url, data=None, json=None, content=None, headers=None, timeout=None):
        if self.down: raise httpx.ConnectError("down")
        self.calls.append((url, data or json or content))
        if url.endswith("/oauth/token"): return R({"access_token": "tok", "expires_at": 9_999_999_999})
        if url.endswith("/checkout/v2/pay"): return R({"orderId": "OMO1", "state": "PENDING", "redirectUrl": "https://mercury.example/" + "x" * 400})
        if url.endswith("/payments/v2/refund"): self.refunds[json["merchantRefundId"]] = json; return R({"refundId": "PR1", "state": "PENDING", "amount": json["amount"]})
        if content:
            b = __import__("json").loads(content); body, sig = b["body"], b["head"]["signature"]
            assert paytm.verify(content[len('{"body":'):content.rindex(',"head":')], KEYS["paytm"]["merchantKey"], sig)
            ok = lambda s, **k: R({"body": {"resultInfo": {"resultStatus": s, "resultCode": k.pop("code", "01"), "resultMsg": s}, **k}})      # noqa: E731
            if "initiateTransaction" in url: return ok("S", txnToken="TT")
            if "order/status" in url: p = self.paid.get(body["orderId"]); return ok("TXN_SUCCESS", orderId=body["orderId"], txnId="T1", txnAmount=f"{p / 100:.2f}") if p else ok("TXN_FAILURE", orderId=body["orderId"], code="227") if body["orderId"] in self.declined else ok("NO_RECORD_FOUND")
            if "refund/apply" in url:
                if body["refId"] in self.refunds: return ok("TXN_FAILURE", code="617")
                self.refunds[body["refId"]] = body; return ok("PENDING", code="601", refundId="PT1")
            r = self.refunds.get(body["refId"]); return ok("TXN_SUCCESS", code="10", refId=body["refId"], refundId="PT1", refundAmount=r["refundAmount"]) if r else ok("TXN_FAILURE", code="631")
        c, v = data["command"], data["var1"]
        if c == "verify_payment": p = self.paid.get(v); return R({"status": 1 if p else 0, "transaction_details": {v: {"mihpayid": "403", "status": "success", "amt": f"{p / 100:.2f}"} if p else {"mihpayid": "404", "status": "failure", "amt": "49.00"} if v in self.declined else {"mihpayid": "Not Found", "status": "Not Found"}}})
        if c == "cancel_refund_transaction":
            if data["var2"] in self.refunds: return R({"status": 0, "msg": "token already used or request pending"})
            self.refunds[data["var2"]] = data; return R({"status": 1, "request_id": "77", "error_code": 102})
        return R({"status": 1, "transaction_details": {"403": {str(i): {"request_id": str(i), "token": t, "amt": d["var3"], "action": "refund", "status": "SUCCESS"} for i, (t, d) in enumerate(self.refunds.items())}}})
    def get(self, url, headers=None, timeout=None):
        if self.down: raise httpx.ConnectError("down")
        assert headers["Authorization"] == "O-Bearer tok"
        if "/refund/" in url:
            j = self.refunds.get(url.split("/")[-2]); return R({"refundId": "PR1", "originalMerchantOrderId": j["originalMerchantOrderId"], "amount": j["amount"], "state": "COMPLETED"}) if j else R({}, 404)
        oid = url.split("/order/")[1].split("/")[0]; p = self.paid.get(oid)
        if oid in self.declined: return R({"state": "FAILED", "amount": "4900"})
        return R({"state": "COMPLETED", "amount": str(p)}) if p else R({"code": "INVALID_MERCHANT_ORDER_ID"}, 400)

@pytest.fixture()
def net(client, admin, monkeypatch):
    from app import resilience; resilience.reset(); phonepe._tok.clear()
    n = Net(); [monkeypatch.setattr(m, "httpx", n) for m in MODS.values()]; monkeypatch.setattr(sandbox, "base_url", lambda: "https://api.example")
    assert client.put("/admin/integrations", headers=admin, json=KEYS).status_code == 200
    with SessionLocal() as db: was = db.get(M.KV, ("connect", "routes")); was = dict(was.value) if was else None
    yield n
    with SessionLocal() as db:
        k = db.get(M.KV, ("connect", "routes"))
        if was is not None: db.merge(M.KV(ns="connect", key="routes", value=was))
        elif k: db.delete(k)
        db.commit()
    for p in KEYS: client.put("/admin/integrations", headers=admin, json={p: {f: "" for f in KEYS[p] if f != "mode"}})

def choose(p):
    with SessionLocal() as db: db.merge(M.KV(ns="connect", key="routes", value={"payments": {"primary": p, "fallback": None}})); db.commit()

def order(p, age=0, test=True):
    oid = "ord_" + uuid.uuid4().hex[:12]
    with SessionLocal() as db:
        db.add(M.Order(id=oid, user_id="usr_riya", kind="product", ref_id="p", amount=4900, currency="INR", provider=p, status="created", test_mode=test, at=M.now_ms() - age)); db.flush()
        o = db.get(M.Order, oid); l = PP.link(oid); o.provider_ref, o.pay_url = l["ref"], l["url"]; db.commit()
    return oid, l["url"].replace("https://api.example", "")

def status(oid):
    with SessionLocal() as db: return db.get(M.Order, oid).status

def event(client, p, oid, good=True):
    if p == "phonepe": return client.post("/webhooks/phonepe", json={"event": "checkout.order.completed", "payload": {"merchantOrderId": oid, "state": "COMPLETED"}}, headers={"Authorization": hashlib.sha256(b"user1:pass1" if good else b"x:y").hexdigest()})
    if p == "paytm":
        f = {"MID": "MID1", "ORDERID": oid, "STATUS": "TXN_SUCCESS", "TXNAMOUNT": "49.00"}; f["CHECKSUMHASH"] = paytm.sign(paytm.form_text(f), KEYS["paytm"]["merchantKey"] if good else "x" * 16, "salt")
    else:
        f = {"key": "mk", "txnid": oid, "status": "success", "amount": "49.00", "productinfo": "LoopVib", "firstname": "R", "email": "r@example.com"}
        f["hash"] = hashlib.sha512(f"{'sa' if good else 'no'}|success|||||||||||r@example.com|R|LoopVib|49.00|{oid}|mk".encode()).hexdigest()
    return client.post(f"/webhooks/{p}", content=urlencode(f), headers={"Content-Type": "application/x-www-form-urlencoded"})

@pytest.mark.parametrize("p", list(KEYS))
def test_stored_keys_alone_start_nothing(net, p):
    with SessionLocal() as db: assert not usable(db, p) and checkout_provider(db) not in KEYS
    choose(p)
    with SessionLocal() as db: assert usable(db, p) and checkout_provider(db) == p

def test_no_payments_stops_them_too(client, net, monkeypatch):
    choose("phonepe"); _, url = order("phonepe"); monkeypatch.setenv("NO_PAYMENTS", "1")
    with SessionLocal() as db, pytest.raises(Exception): create_order(db, db.get(M.User, "usr_riya"), kind="product", ref_id="p", creator_id=None, amount=4900, currency="INR", provider="phonepe", description="d")
    client.post(url); assert not net.calls

@pytest.mark.parametrize("p", list(KEYS))
def test_the_page_opens_the_gateway_and_only_the_gateway_says_paid(client, net, p):
    choose(p)
    with SessionLocal() as db: db.get(M.User, "usr_riya").email = "riya@example.com"; db.commit()
    oid, url = order(p); assert len("https://api.example" + url) <= 300
    assert client.get(url.split("?")[0] + "?t=bad").status_code == 404
    assert "₹49.00" in client.get(url).text and not net.calls
    r = client.post(url, follow_redirects=False)
    if p == "phonepe": assert r.status_code == 303 and r.headers["location"].startswith("https://mercury.example/") and net.calls[-1][1]["amount"] == 4900; n = len(net.calls); client.post(url, follow_redirects=False); assert len(net.calls) == n      # the same page again, not a second one
    if p == "paytm": assert "showPaymentPage" in r.text and 'value="TT"' in r.text
    if p == "payu": assert "https://test.payu.in/_payment" in r.text and hashlib.sha512(f"mk|{oid}|49.00|LoopVib|{_first()}|riya@example.com|||||||||||sa".encode()).hexdigest() in r.text
    back = url.replace("/go/", "/back/")
    assert "checking" in client.post(back).text and status(oid) == "created"
    net.paid[oid] = 4900
    assert event(client, p, oid, good=False).status_code == 401 and status(oid) == "created"
    assert event(client, p, oid).json()["status"] == "paid" and status(oid) == "paid"
    assert event(client, p, oid).json()["duplicate"]
    assert "Payment received" in client.get(back).text and "Already paid" in client.get(url).text

def _first():
    with SessionLocal() as db: return payu._plain(db.get(M.User, "usr_riya").name, 60, "Customer")

@pytest.mark.parametrize("p", list(KEYS))
def test_a_signed_event_for_an_unpaid_or_wrong_amount_never_pays(client, net, p):
    oid, _ = order(p); assert event(client, p, oid).status_code == 200 and status(oid) == "created"
    oid, _ = order(p); net.paid[oid] = 100; event(client, p, oid); assert status(oid) == "unknown"
    oid, _ = order(p); net.down = True; event(client, p, oid); assert status(oid) == "unknown"

@pytest.mark.parametrize("p", list(KEYS))
def test_an_unopened_order_ends_only_when_no_page_can_be_open(client, net, p):
    from app.money_limits import link_ttl_ms
    with SessionLocal() as db: ttl = link_ttl_ms(db)
    for age, want in ((0, "open"), (ttl + 60_000, "open"), (ttl + PO.OWN_PAGE_MS + 60_000, "dead")):
        oid, url = order(p, age)
        with SessionLocal() as db: assert PO.ask(db, db.get(M.Order, oid), by_order=True)["state"] == want
        assert client.get(url).status_code == (200 if not age else 409)
    oid, _ = order(p, test=False)
    with SessionLocal() as db: assert PO.ask(db, db.get(M.Order, oid))["state"] == "down"      # live order, test keys

@pytest.mark.parametrize("p", list(KEYS))
def test_refunds_are_sent_once_and_can_be_found(net, p):
    m, cfg = MODS[p], KEYS[p]; a = dict(link_id="ord_a", refund_id="rfd_" + "a" * 24)
    if p != "phonepe":
        with pytest.raises(ProviderRefused): m.refund(cfg, amount=1000, **a)      # nothing was paid: nothing is sent
    net.paid["ord_a"] = 4900; assert m.find_refund(cfg, **a) is None and m.refund_status(cfg, **a) == "processing"
    assert m.refund(cfg, amount=1000, **a)["status"] == "processing"
    f = m.find_refund(cfg, **a); assert f["amount"] == 1000 and f["status"] == "processed" == m.refund_status(cfg, **a)
    if p != "phonepe":
        with pytest.raises(ProviderError) as e: m.refund(cfg, amount=1000, **a)
        assert not isinstance(e.value, ProviderRefused)      # "already asked for" is never "no refund"

@pytest.mark.parametrize("p", list(KEYS))
def test_connection_check_and_admin_page(client, admin, net, p):
    assert client.post(f"/admin/integrations/{p}/test", headers=admin).json()["ok"]
    net.down = True; phonepe._tok.clear(); assert not client.post(f"/admin/integrations/{p}/test", headers=admin).json()["ok"]
    text = client.get("/admin/integrations", headers=admin).text; assert not any(s in text for s in ("csec", "pass1", "0123456789abcdef"))

@pytest.mark.parametrize("p", list(KEYS))
def test_a_declined_payment_never_pays(client, net, p):
    oid, _ = order(p); net.declined.add(oid); event(client, p, oid); assert status(oid) != "paid"

@pytest.mark.parametrize("p", list(KEYS))
def test_a_full_refund_then_nothing_is_left(net, p):
    m, cfg = MODS[p], KEYS[p]; a = dict(link_id="ord_f", refund_id="rfd_" + "f" * 24); net.paid["ord_f"] = 4900
    m.refund(cfg, amount=4900, **a); f = m.find_refund(cfg, **a); assert f["amount"] == 4900 and f["status"] == "processed"
