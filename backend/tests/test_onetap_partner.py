"""Owner 4 Dec: the food and ride partners (the owner's own apps) connect only through Admin -> Plugs, OFF until switched on.
A fake partner stands in for them here; nothing outside this machine is ever called."""
import hashlib, hmac, json
import httpx, pytest
from app import onetap_connect as K, crypto_store as C, models as M
from app.db import SessionLocal

BASE = "https://partner.example.in/api"


class FakePartner:
    """Checks every signature, like a real partner would, and answers from a small script."""
    def __init__(self, key="kid_1", secret="s3cret"):
        self.key, self.secret, self.seen, self.orders, self.mode = key, secret, [], {}, "ok"
    def __call__(self, req: httpx.Request) -> httpx.Response:
        body = req.content.decode()
        full = req.url.raw_path.decode()      # exactly what was sent: path, then ?query
        want = hmac.new(self.secret.encode(), f"{req.headers['X-Timestamp']}.{req.method}.{full}.{body}".encode(), hashlib.sha256).hexdigest()
        if req.headers.get("X-Key-Id") != self.key or not hmac.compare_digest(want, req.headers.get("X-Signature", "")): return httpx.Response(401)
        self.seen.append((req.method, req.url.raw_path.decode().split("?")[0], req.headers.get("Idempotency-Key")))
        p = req.url.path.removeprefix("/api")
        self.query = req.url.query.decode() if isinstance(req.url.query, bytes) else str(req.url.query)
        if p == "/v1/catalog": return httpx.Response(200, json={"items": [{"id": "idli", "name": "Idli set", "priceMinor": 6000}]})
        if p == "/v1/quote":
            if self.mode == "refuse": return httpx.Response(409, json={"code": "refused", "message": "No rides in this area now"})
            return httpx.Response(200, json={"options": [{"product": "Auto", "etaMin": 4, "priceMinor": 9000, "currency": "INR", "asOf": 1},
                                                         {"product": "Broken", "priceMinor": "a lot"}]})
        if p == "/v1/orders" and req.method == "POST":
            k = req.headers["Idempotency-Key"]; j = json.loads(body)
            if self.mode == "changed": return httpx.Response(409, json={"code": "changed", "totalMinor": 15000, "currency": "INR"})
            if self.mode == "refuse": return httpx.Response(409, json={"code": "refused", "message": "Closed now"})
            if self.mode == "down": return httpx.Response(503)
            if self.mode == "lie": return httpx.Response(200, json={"ref": "R", "state": "teleported", "totalMinor": 1, "currency": "INR"})
            self.orders.setdefault(k, {"ref": "R1", "state": "placed", "totalMinor": j["agreedTotal"], "currency": "INR", "text": "Idli set x1"})
            return httpx.Response(200, json=self.orders[k])
        if p.startswith("/v1/orders/"):
            k = p.rsplit("/", 1)[1]; return httpx.Response(200, json=self.orders[k]) if k in self.orders else httpx.Response(404)
        return httpx.Response(404)


def plug(app_name: str, **v):
    raw = {"mode": "test", "partner": "", "apiUrl": BASE, "enabled": True, **v}
    for s in ("apiKey", "apiSecret"):
        if raw.get(s): raw[s] = C.encrypt(raw[s])
    with SessionLocal() as db: db.merge(M.KV(ns="integrations", key=app_name, value=raw)); db.commit()


@pytest.fixture()
def partner(client, monkeypatch):      # client: the tables exist
    f = FakePartner(); monkeypatch.setattr(K, "_transport", httpx.MockTransport(f)); K._VERDICT.clear(); K._CLIENTS.clear()
    import socket
    monkeypatch.setattr(K, "_resolve", lambda h, *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34" if h == "partner.example.in" else "10.0.0.7", 443))])
    yield f
    with SessionLocal() as db:
        for n in ("foodOrders", "cabs"):
            r = db.get(M.KV, ("integrations", n))
            if r: db.delete(r)
        db.commit()


def test_off_by_default_and_until_every_part_is_there(partner):
    assert not K.connector("food").connected and not K.connector("ride").connected          # nothing saved: not connected
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret", enabled=False); assert not K.connector("food").connected   # saved but OFF
    plug("foodOrders", apiSecret="s3cret"); assert not K.connector("food").connected        # no key
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret", apiUrl=""); assert not K.connector("food").connected   # no address
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret"); assert K.connector("food").connected
    assert not K.connector("ride").connected                                                 # each partner on its own
    assert partner.seen == []                                                                # deciding never calls anybody


@pytest.mark.parametrize("url", ["http://partner.example.in", "https://127.0.0.1", "https://localhost/x", "https://10.0.0.5", "https://[::1]",
                                 "https://u:p@partner.example.in", "https://partner.local", "https://partner.example.in/?a=1", "partner.example.in", ""])
def test_unsafe_addresses_are_never_used(partner, url):
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret", apiUrl=url); assert not K.connector("food").connected


def test_signed_order_placed_once_and_asked_by_its_key(partner):
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret"); c = K.connector("food")
    a = c.place(key="k" * 20, user="pseudo", items=[{"id": "idli", "n": 1}], agreed_total=6000, currency="INR")
    assert (a.state, a.total_minor, a.currency, a.ref) == ("placed", 6000, "INR", "R1")
    assert partner.seen[-1] == ("POST", "/api/v1/orders", "k" * 20)                          # the key goes with it: a retry can't order twice
    assert c.ask("k" * 20).state == "placed" and c.ask("x" * 20) is None                     # unknown there: None, never invented
    assert c.catalog()[0]["id"] == "idli"


def test_a_wrong_secret_is_refused_by_the_partner(partner):
    plug("foodOrders", apiKey="kid_1", apiSecret="wrong"); c = K.connector("food")
    with pytest.raises(httpx.HTTPStatusError): c.catalog()


@pytest.mark.parametrize("mode,exc", [("refuse", K.Refused), ("changed", K.Changed), ("down", httpx.HTTPStatusError), ("lie", ValueError)])
def test_no_and_changed_and_down_and_nonsense(partner, mode, exc):
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret"); partner.mode = mode
    with pytest.raises(exc) as e: K.connector("food").place(key="k" * 20, user="p", items=[{"id": "x"}], agreed_total=6000, currency="INR")
    if mode == "changed": assert e.value.total_minor == 15000


def test_ride_quote_shows_only_readable_prices(partner):
    plug("cabs", apiKey="kid_1", apiSecret="s3cret"); q = K.connector("ride").quote((12.97, 77.59), (12.93, 77.62))
    assert q == [{"product": "Auto", "etaMin": 4, "priceMinor": 9000, "currency": "INR", "asOf": 1}]
    partner.mode = "refuse"
    with pytest.raises(K.Refused): K.connector("ride").quote((12.97, 77.59), (12.93, 77.62))


def test_through_the_app_route_when_switched_on(client, riya, partner, monkeypatch):
    from app import routes_onetap_orders as R
    monkeypatch.setattr(R, "on", lambda db, u, app: True)
    body = {"key": "q" * 20, "items": [{"id": "idli", "n": 1}], "agreedTotal": 6000, "currency": "INR"}
    r = client.post("/onetap/food/orders", headers=riya, json=body); assert r.status_code == 503 and "isn't connected yet" in r.json()["detail"]
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret")
    a = client.post("/onetap/food/orders", headers=riya, json=body).json(); b = client.post("/onetap/food/orders", headers=riya, json=body).json()
    assert a["state"] == "placed" and a["id"] == b["id"] and [s for s in partner.seen if s[0] == "POST"] == [("POST", "/api/v1/orders", "q" * 20)]


def test_the_key_is_protected_and_never_shown(client, admin):
    from app.settings_guard import PLUGS
    assert PLUGS["foodOrders"] == PLUGS["cabs"] == "security.write"
    plug("cabs", apiKey="kid_secret_1234", apiSecret="s3cret")
    v = client.get("/admin/integrations", headers=admin).json()["cabs"]
    assert "kid_secret_1234" not in json.dumps(v) and v["apiKey"].endswith("1234") and v["apiKey"].startswith("••••")
    with SessionLocal() as db: r = db.get(M.KV, ("integrations", "cabs")); db.delete(r); db.commit()


def test_no_signing_secret_means_not_connected(partner):
    plug("foodOrders", apiKey="kid_1"); assert not K.connector("food").connected          # never signs with the key it sends
    with pytest.raises(ValueError): K.Partner("food", BASE, "kid_1", "")


def test_a_name_pointing_inside_is_never_called(partner, monkeypatch):
    import socket
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret")
    for ip in ("10.0.0.7", "127.0.0.1", "169.254.169.254", "::1"):
        K._VERDICT.clear(); monkeypatch.setattr(K, "_resolve", lambda h, *a, ip=ip, **k: [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))])
        assert not K.connector("food").connected
        with pytest.raises(K.UnsafeAddress): K.Partner("food", BASE, "kid_1", "s3cret").catalog()
    assert partner.seen == []


def test_the_query_is_signed_and_the_key_is_quoted(partner):
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret"); c = K.connector("food")
    assert c.catalog(zone="TN 1&x=2")[0] == {"id": "idli", "name": "Idli set", "priceMinor": 6000}      # a changed query would fail the signature
    assert partner.query == "zone=TN+1%26x%3D2"
    assert c.ask("a/b?c") is None and partner.seen[-1][1] == "/api/v1/orders/a%2Fb%3Fc"


def test_one_client_is_reused(partner):
    plug("foodOrders", apiKey="kid_1", apiSecret="s3cret")
    assert K.connector("food").http is K.connector("food").http and len(K._CLIENTS) == 1


def test_a_resolver_hiccup_is_remembered_briefly(partner, monkeypatch):
    def down(*a, **k): raise OSError("no resolver")
    K._VERDICT.clear(); monkeypatch.setattr(K, "_resolve", down)
    assert not K.public_host("partner.example.in") and K._VERDICT["partner.example.in"][1] - K._t.time() <= 30
