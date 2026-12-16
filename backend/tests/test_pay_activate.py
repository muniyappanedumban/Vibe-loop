"""Owner, 17 Dec: keys in admin, Activate, everyone can pay. One sample payment on each of the five gateways, with made-up gateway answers: no network, no real keys."""
import uuid
import httpx, pytest
from app import models as M, pay_orders as PO, sandbox
from app.cache import cache
from app.db import SessionLocal
from app.providers import cashfree, paytm, payu, phonepe, razorpay
from tests.conftest import login
from tests.test_admin_roles import as_role
from tests.test_pay_three_gateways import Net as Three, R

KEYS = {"razorpay": {"mode": "test", "keyId": "rzp_live_a", "keySecret": "s"}, "cashfree": {"mode": "live", "appId": "app1", "secretKey": "sk"},
        "phonepe": {"mode": "live", "clientId": "cid", "clientSecret": "csec", "webhookSecret": "user1:pass1"}, "paytm": {"mode": "live", "mid": "MID1", "merchantKey": "k" * 16}, "payu": {"mode": "live", "merchantKey": "mk", "salt": "sa"}}
MODS = {"razorpay": razorpay, "cashfree": cashfree, "phonepe": phonepe, "paytm": paytm, "payu": payu}


class Links:
    """Razorpay's and Cashfree's side of a payment link."""
    HTTPError = httpx.HTTPError
    def __init__(self): self.made, self.paid, self.bad = {}, set(), False
    def post(self, url, json=None, auth=None, headers=None, timeout=None):
        if self.bad: return R({"error": {"description": "bad"}}, 401)
        if url.endswith("/payment_links"): i = f"plink_{len(self.made)}"; self.made[i] = json; return R({"id": i, "short_url": f"https://rzp.example/{i}"})
        if not (json["customer_details"].get("customer_phone") or "").isdigit(): return R({"message": "customer_phone : is missing in the request"}, 400)      # Cashfree insists
        self.made[json["link_id"]] = json; return R({"link_id": json["link_id"], "link_url": f"https://cf.example/{json['link_id']}"})
    def get(self, url, params=None, auth=None, headers=None, timeout=None):
        if self.bad: return R({"error": {"description": "bad"}}, 401)
        i = url.rsplit("/", 1)[1]
        if i == "payment_links": return R({"payment_links": [self._rz(k) for k, v in self.made.items() if v.get("reference_id") == (params or {}).get("reference_id")]})
        if i not in self.made: return R({"message": "no link"}, 404)
        if "razorpay" in url: return R(self._rz(i))
        v, ok = self.made[i], i in self.paid; return R({"link_id": i, "link_amount": v["link_amount"], "link_amount_paid": v["link_amount"] if ok else 0, "link_currency": "INR", "link_status": "PAID" if ok else "ACTIVE", "link_url": "https://cf.example/x"})
    def _rz(self, i):
        v, ok = self.made[i], i in self.paid; return {"id": i, "reference_id": v["reference_id"], "amount": v["amount"], "amount_paid": v["amount"] if ok else 0, "currency": "INR", "status": "paid" if ok else "created", "short_url": f"https://rzp.example/{i}"}


@pytest.fixture()
def gate(client, admin, monkeypatch):
    from app import resilience; resilience.reset(); phonepe._tok.clear()
    links, three = Links(), Three()
    monkeypatch.setattr(razorpay, "httpx", links); monkeypatch.setattr(cashfree, "httpx", links)
    for m in (phonepe, paytm, payu): monkeypatch.setattr(m, "httpx", three)
    monkeypatch.setattr(sandbox, "base_url", lambda: "https://api.example"); monkeypatch.setattr(sandbox, "enabled", lambda: False)      # as on the live server: no pretend page
    with SessionLocal() as db:
        kept = {k: (dict(r.value) if (r := db.get(M.KV, k)) else None) for k in (("connect", "routes"), ("config", "base"), ("money", "goLive"), ("money", "livePayments"), ("money", "recheckLive"), *(("connect", g) for g in KEYS), *(("integrations", g) for g in KEYS))}
        b = db.get(M.KV, ("config", "base")); v = dict(b.value) if b else {}; db.merge(M.KV(ns="config", key="base", value={**v, "features": {**(v.get("features") or {}), "money": False, "subscriptions": False}})); db.commit()      # as a new server: payments closed
    cache.clear(); yield links, three
    with SessionLocal() as db:
        for k, v in kept.items():
            if v is None: (r := db.get(M.KV, k)) and db.delete(r)
            else: db.merge(M.KV(ns=k[0], key=k[1], value=v))
        db.commit()
    cache.clear()


def person(client, phone="+919876543210"):
    h = login(client, "riya@vibeloop.app"); uid = client.get("/me", headers=h).json()["id"]
    with SessionLocal() as db:
        u = db.get(M.User, uid); u.phone, u.phone_verified = phone, bool(phone); p = M.Plan(name="Sample", prices={"IN": 4900}, period="month", active=True); db.add(p); db.commit(); return h, uid, p.id

def buy(client, h, plan): return client.post("/money/subscribe", json={"planId": plan}, headers={**h, "Idempotency-Key": uuid.uuid4().hex})


@pytest.mark.parametrize("g", list(KEYS))
def test_keys_activate_pay(client, admin, gate, g):
    links, three = gate; h, uid, plan = person(client)
    assert client.put("/admin/integrations", headers=admin, json={g: KEYS[g]}).status_code == 200
    assert buy(client, h, plan).status_code in (403, 409, 503)                                        # keys alone open nothing
    go = lambda who=admin, **k: client.post("/admin/money/activate", headers=who, json={"gateway": g, "ours": True, **k})      # noqa: E731
    assert go(h).status_code == 403 and go(as_role(client, "finance_admin")).status_code == 403
    r = go(ours=False); assert r.status_code == 409 and "own account" in r.json()["detail"]
    r = go(); assert r.status_code == 200, r.text
    d = next(x for x in r.json()["gateways"] if x["name"] == g); assert r.json()["live"] and d["active"] and d["first"]
    r = buy(client, h, plan); assert r.status_code == 200, r.text
    o = r.json(); oid = o["orderId"]; assert o["testMode"] is False and o["payUrl"].startswith("https://")
    with SessionLocal() as db: x = db.get(M.Order, oid); assert (x.provider, x.status, x.amount) == (g, "created", 4900); ref = x.provider_ref
    from app.pay_pages import sig
    back = f"/pay/back/{oid}?t={sig(oid)}"
    if g in ("razorpay", "cashfree"): assert back in str(links.made[ref])                             # the person comes back to us
    else: assert client.post(f"/pay/go/{oid}?t={sig(oid)}", follow_redirects=False).status_code in (200, 303)
    assert "Payment received" not in client.get(back).text                                           # coming back is no proof
    if g in ("razorpay", "cashfree"): links.paid.add(ref)
    else: three.paid[oid] = 4900
    assert "Payment received" in client.get(back).text                                               # without any webhook
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "paid" and db.query(M.Subscription).filter_by(order_id=oid).count() == 1
    d = client.get(f"/me/invoices/{oid}", headers=h).json(); assert (d["orderId"], d["amount"], d["status"], d["testMode"]) == (oid, 4900, "paid", False) and oid in client.get("/me/invoices", headers=h).text      # the receipt
    phone = client.get(back, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14)"}).text; assert f"loopvib://open/PaymentResult?orderId={oid}" in phone and "loopvib://" not in client.get(back).text      # back to the same payment in the app
    assert client.put("/admin/money/live", headers=as_role(client, "finance_admin"), json={"on": False}).status_code == 200
    h2, _, plan2 = person(client); assert buy(client, h2, plan2).status_code in (403, 409, 503)      # stopped at once


def test_refused_keys_and_changed_keys_open_nothing(client, admin, gate):
    links, _ = gate; h, uid, plan = person(client); client.put("/admin/integrations", headers=admin, json={"razorpay": KEYS["razorpay"]})
    act = lambda: client.post("/admin/money/activate", headers=admin, json={"gateway": "razorpay", "ours": True})      # noqa: E731
    links.bad = True; r = act(); assert r.status_code == 409 and "rejected" in r.json()["detail"] and not client.get("/admin/money/live", headers=admin).json()["live"]
    links.bad = False; assert act().status_code == 200
    client.put("/admin/integrations", headers=admin, json={"razorpay": {"webhookSecret": "new"}}); assert buy(client, h, plan).status_code == 200
    client.put("/admin/integrations", headers=admin, json={"razorpay": {"keyId": "rzp_live_other"}})       # somebody else's gateway account
    _, _, p2 = person(client); assert buy(client, h, p2).status_code == 503
    g = client.get("/admin/money/live", headers=admin).json(); assert g["gateways"][0]["newKeys"] and not g["live"]
    assert client.put("/admin/money/live", headers=admin, json={"on": True}).status_code == 409


def test_a_person_without_a_number_goes_to_the_other_gateway(client, admin, gate):
    h, uid, plan = person(client, None)
    with SessionLocal() as db: u = db.get(M.User, uid); u.profile = {k: v for k, v in (u.profile or {}).items() if k != "phone"}; db.commit()
    client.put("/admin/integrations", headers=admin, json={k: KEYS[k] for k in ("razorpay", "cashfree")})
    act = lambda g: client.post("/admin/money/activate", headers=admin, json={"gateway": g, "ours": True})      # noqa: E731
    act("cashfree"); r = buy(client, h, plan); assert r.status_code == 409 and "mobile number" in r.json()["detail"]
    act("razorpay"); act("cashfree"); assert buy(client, h, plan).status_code == 200
    with SessionLocal() as db: assert db.query(M.Order).filter_by(user_id=uid, ref_id=plan, status="created").one().provider == "razorpay"


def test_browser_closed_and_no_webhook(client, admin, gate):
    links, _ = gate; h, _, plan = person(client); client.put("/admin/integrations", headers=admin, json={"cashfree": KEYS["cashfree"]})
    client.post("/admin/money/activate", headers=admin, json={"gateway": "cashfree", "ours": True}); oid = buy(client, h, plan).json()["orderId"]
    with SessionLocal() as db: PO.early(db); assert db.get(M.Order, oid).status == "created"; db.get(M.Order, oid).at -= 4 * 60_000; db.commit()
    links.paid.add(oid)
    with SessionLocal() as db: PO.early(db); assert db.get(M.Order, oid, populate_existing=True).status == "paid"


def test_every_kind_of_payment_has_a_name_on_its_receipt():
    """A kind nobody named would read "myday" on a receipt."""
    import pathlib, re
    from app.billing_rules import ITEM_TYPES
    from app.routes_my_orders import LABEL
    made = {k for f in pathlib.Path(PO.__file__).parent.glob("*.py") for k in re.findall(r"create_order\([^)]*?kind=\"(\w+)\"", f.read_text())}
    assert len(made) >= 15 and not (made | set(ITEM_TYPES)) - set(LABEL)
