"""The owner's own apps inside LoopVib, against a stand-in server: join without a password, one accept, signed messages once, links, taken apart. Nothing outside this machine is called."""
import hashlib, hmac, json, time
import httpx, pytest
from app import models as M, models_shop as S, onetap_connect as K, own_apps as OA, routes_app_family as F
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_onetap_partner import partner, plug      # noqa: F401
from tests.test_shop_orders import k, ok, shop, x_add      # noqa: F401
from tests.test_v6 import u

APP = next(iter(OA.CODE))      # the id stands in app/data/own_apps.json only (R111)

class Other:
    """The stand-in: its own accounts, one use per code, one owner per job."""
    def __init__(self): self.jobs, self.asks, self.calls, self.mode = {}, {}, [], "ok"
    def __call__(self, r: httpx.Request) -> httpx.Response:
        body = r.content.decode(); full = r.url.raw_path.decode(); who = f".{r.headers['X-Person']}.{r.headers.get('Idempotency-Key', '')}" if "X-Person" in r.headers else ""; assert hmac.compare_digest(hmac.new(b"s3cret", f"{r.headers['X-Timestamp']}.{r.method}.{full}.{body}{who}".encode(), hashlib.sha256).hexdigest(), r.headers["X-Signature"])
        p = full.removeprefix("/api"); j = json.loads(body) if body else {}; self.calls.append((r.method, p, r.headers.get("X-Person")))
        if self.mode == "down": return httpx.Response(503)
        if p == "/v1/join" and r.method == "POST": self.asks["code-12345"] = j["challenge"]; self.state = j["state"]; return httpx.Response(200, json={"url": "https://evil.example/in" if self.mode == "evil" else "https://partner.example.in/sign-in?s=1"})
        if p == "/v1/join/token":
            import base64
            want = self.asks.pop(j["code"], None); good = want == base64.urlsafe_b64encode(hashlib.sha256(j["secret"].encode()).digest()).rstrip(b"=").decode(); return httpx.Response(200, json={"token": "tok-" + "x" * 20, "person": "person-77"}) if good else httpx.Response(403)
        if p.startswith("/v1/jobs/"):
            _, _, _, ref, step = p.split("/"); v = self.jobs.setdefault(ref, {"by": None, "version": 1})
            if step == "accept" and v["by"] not in (None, "loopvib"): return httpx.Response(409, json={"code": "taken"})
            if step == "accept" and v["by"] is None: v["by"] = "loopvib"; v["version"] += 1
            elif step != "accept": v["version"] += 1
            return httpx.Response(200, json={"state": {"accept": "accepted", "refuse": "refused"}.get(step, step), "version": v["version"]})
        return httpx.Response(200, json={})

@pytest.fixture
def own(shop, partner, monkeypatch):      # noqa: F811
    d = Other(); monkeypatch.setattr(K, "_transport", httpx.MockTransport(d)); K._CLIENTS.clear(); plug("foodOrders", apiKey="kid_1", apiSecret="s3cret")
    monkeypatch.setitem(BASE["features"], OA.SWITCH, True); monkeypatch.setattr(OA, "may", lambda *a, **kw: True)
    row = {"name": "Our Food", "tagline": "Food", "enabled": True, "order": 1, "android": {"url": "https://play.google.com/store/apps/details?id=x", "enabled": True}, "ios": {"url": ""}, "web": {"url": ""}, "hosts": ["track.food.example"], "where": {"scope": "global"}}
    cfg = {**F.SEED, "apps": {"vibeloop": F.SEED["apps"]["vibeloop"], APP: row}}; monkeypatch.setattr(F, "live", lambda db: {**cfg, "shops": {}}); shop.d, shop.row = d, row; return shop

def join(x, h, **b):
    url = ok(x.c.post(f"/own-apps/{APP}/join", headers=h, json=b))["url"]; assert url.startswith("https://partner.example.in/"); return x.c.post(f"/own-apps/{APP}/joined", headers=h, json={"state": x.d.state, "code": "code-12345"})
def say(x, n=0, ago=0, **b):
    raw = json.dumps({"id": f"event-{k()}" if not n else f"event-{n:06d}", "person": "person-77", **b}); ts = str(int(time.time()) - ago); p = f"/own-apps/events/{APP}"
    return x.c.post(p, content=raw, headers={"X-Timestamp": ts, "X-Signature": hmac.new(b"s3cret", f"{ts}.POST.{p}.{raw}".encode(), hashlib.sha256).hexdigest(), "Content-Type": "application/json"})
def job(ref, state="new", version=1, **f): return {"type": "job", "job": {"ref": ref, "side": "store", "kind": "order", "state": state, "version": version, "title": "2 idli", "total": 9000, "lines": [{"name": "Idli", "qty": 2}], **f}}
def store_jobs(x, **q): return ok(x.c.get("/own-jobs", headers=x.seller, params={"side": "store", "storeId": x.sid, **q}))["items"]

def test_off_and_unsigned_is_closed(client, riya):
    assert client.get("/own-apps", headers=riya).status_code == 404 and client.post("/onetap/links", headers=riya, json={"app": APP, "url": "https://track.food.example/s/1"}).status_code == 404
    assert client.post(f"/own-apps/events/{APP}", json={}).status_code == 401 and client.post("/own-apps/events/other", json={}).status_code == 401

def test_choice_and_links(own):
    x = own; i = ok(x.c.get("/own-apps", headers=x.buyer))["items"]; assert [(a["id"], a["on"], a["canJoin"], a["joined"]) for a in i] == [(APP, True, True, "no")] and i[0]["stores"]["ios"] is None
    assert ok(x.c.put(f"/own-apps/{APP}", headers=x.buyer, json={"on": False}))["items"][0]["on"] is False and ok(x.c.get("/own-apps", headers=x.other))["items"][0]["on"] is True
    x.row["where"] = {"scope": "regions", "states": ["ZZ"], "cities": []}; a = ok(x.c.put(f"/own-apps/{APP}", headers=x.buyer, json={"tell": True}))["items"][0]; assert a["here"] is False and a["link"] is None and a["tell"] and not a["canJoin"]
    with SessionLocal() as db: assert OA.sweep(db)["told"] == 0; x.row["where"] = {"scope": "global"}; assert OA.sweep(db)["told"] == 1 and OA.sweep(db)["told"] == 0
    for bad in ("https://evil.example/s/1", "http://track.food.example/s/1", "https://track.food.example.evil.example/s", "https://a@track.food.example/s"): assert x.c.post("/onetap/links", headers=x.buyer, json={"app": APP, "url": bad}).status_code == 422, bad
    o = ok(x.c.post("/onetap/links", headers=x.buyer, json={"app": APP, "url": "https://track.food.example/s/1"})); assert o["url"].endswith("/s/1") and ok(x.c.post("/onetap/links", headers=x.buyer, json={"app": APP, "url": "https://track.food.example/s/1"}))["id"] == o["id"]
    no = x.c.delete(f"/onetap/orders/{o['id']}", headers=x.other); assert o["id"] in [r["id"] for r in ok(x.c.get("/onetap/orders", headers=x.buyer))["items"]] and no.status_code == 404; ok(x.c.delete(f"/onetap/orders/{o['id']}", headers=x.buyer)); assert x.d.calls == []      # a link is never fetched

def test_join_without_a_password_and_apart(own):
    x = own; x.d.mode = "evil"; assert x.c.post(f"/own-apps/{APP}/join", headers=x.buyer, json={}).status_code == 502; x.d.mode = "ok"
    ok(x.c.post(f"/own-apps/{APP}/join", headers=x.buyer, json={})); assert x.c.post(f"/own-apps/{APP}/joined", headers=x.buyer, json={"state": "w" * 30, "code": "code-12345"}).status_code == 409 and x.c.post(f"/own-apps/{APP}/joined", headers=x.other, json={"state": x.d.state, "code": "code-12345"}).status_code == 409
    assert join(x, x.buyer).status_code == 200 and x.c.post(f"/own-apps/{APP}/joined", headers=x.buyer, json={"state": x.d.state, "code": "code-12345"}).status_code == 409      # one use
    assert join(x, x.other).status_code == 409      # that account belongs to somebody already
    with SessionLocal() as db: r = db.query(S.ShopOwnLink).filter_by(app=APP, state="yes").one(); assert "tok-" not in r.token_enc and "person-77" not in (r.person_hash or "")
    o = {"type": "order", "order": {"ref": "D-5", "state": "on_the_way", "totalMinor": 24000, "text": "Biryani"}}; ok(say(x, **o)); ok(say(x, **{**o, "order": {**o["order"], "state": "placed"}}))
    mine = [r for r in ok(x.c.get("/onetap/orders", headers=x.buyer))["items"] if r["ref"] == "D-5"]; assert len(mine) == 1 and mine[0]["state"] == "on_the_way" and mine[0]["total"] == 24000
    ok(x.c.delete(f"/own-apps/{APP}/join", headers=x.buyer)); assert x.d.calls[-1][:2] == ("DELETE", "/v1/join") and [r for r in ok(x.c.get("/onetap/orders", headers=x.buyer))["items"] if r["ref"] == "D-5"] == []
    assert say(x, **o).json()["known"] is False

def test_one_place_accepts(own):
    x = own; assert x.c.post(f"/own-apps/{APP}/join", headers=x.other, json={"as": "store", "storeId": x.sid}).status_code == 404; ok(join(x, x.seller, **{"as": "store", "storeId": x.sid}))
    assert say(x, ago=400, **job("A")).status_code == 401; ok(say(x, 1, **job("A"))); assert ok(say(x, 1, **job("A")))["again"]; ok(say(x, **job("B")))
    a, b = (next(j for j in store_jobs(x) if j["number"] == n) for n in "AB"); assert a["source"] == APP and a["sourceName"] == "Our Food" and a["next"] == ["accept", "refuse"]; go = lambda j, s, h=None: x.c.post(f"/own-jobs/{j['id']}/{s}", headers=h or x.seller, json={})  # noqa: E731
    assert go(a, "accept", x.buyer).status_code == 404 and go(a, "ready").status_code == 409
    x.d.mode = "down"; assert go(a, "accept").status_code == 502; assert next(j for j in store_jobs(x) if j["number"] == "A")["state"] == "asking" and go(a, "refuse").status_code == 409; x.d.mode = "ok"
    assert ok(go(a, "accept"))["state"] == "accepted" and ok(go(a, "accept"))["state"] == "accepted" and x.d.jobs["A"]["version"] == 2
    x.d.jobs["B"] = {"by": APP, "version": 2}; r = go(b, "accept"); assert r.status_code == 409 and r.json()["detail"]["code"] == "taken" and [j["number"] for j in store_jobs(x)] == ["A"] and [j["state"] for j in store_jobs(x, over=True)] == ["elsewhere"]
    ok(say(x, **job("A", "new", 1))); assert store_jobs(x)[0]["state"] == "accepted"; ok(say(x, **job("A", "cancelled", 9))); assert store_jobs(x) == [] and go(a, "ready").status_code == 409
    ok(say(x, **job("C", side="driver"))); assert ok(x.c.get("/own-jobs?side=driver", headers=x.seller))["items"] == []      # joined as a store only
    p = x_add(x, "Vada", 1000, stock=3, sku="V1"); left = lambda: next(i for i in ok(x.c.get(f"/shop/stores/{x.sid}/stock", headers=x.seller))["items"] if i["productId"] == p)["free"]  # noqa: E731
    v = {"lines": [{"name": "Vada", "qty": 2, "sku": "V1"}, {"name": "Tea", "qty": 1, "sku": "none"}]}; ok(say(x, **job("V", **v))); assert left() == 3; ok(go(next(j for j in store_jobs(x) if j["number"] == "V"), "accept")); assert left() == 1      # one shelf
    ok(say(x, **job("V", "ready", 5, **v))); assert left() == 1; ok(say(x, **job("V", "cancelled", 6, **v))); ok(say(x, **job("V", "cancelled", 7, **v))); assert left() == 3
    n = {"lines": [{"name": "Vada", "qty": 9, "sku": "V1"}]}; ok(say(x, **job("W", **n))); ok(say(x, **job("W", "accepted", 2, **n))); assert left() == 0      # more than the shelf: counted to nothing, the store is told
    ok(say(x, type="left")); assert ok(x.c.get("/own-apps", headers=x.seller))["items"][0]["joined"] == "no" and store_jobs(x, over=True) == []

def test_a_driver_who_switches_it_off_gets_no_new_jobs(own):
    """The running one stays, and on again brings new ones."""
    x = own; ok(join(x, x.other, **{"as": "driver"})); mine = lambda: [j["number"] for j in ok(x.c.get("/own-jobs?side=driver", headers=x.other))["items"]]; put = lambda v: ok(x.c.put(f"/own-apps/{APP}", headers=x.other, json={"on": v}))  # noqa: E731
    ok(say(x, **job("R1", side="driver"))); ok(x.c.post(f"/own-jobs/{ok(x.c.get('/own-jobs?side=driver', headers=x.other))['items'][0]['id']}/accept", headers=x.other)); ok(say(x, **job("R2", side="driver"))); assert mine() == ["R2", "R1"]
    put(False); ok(say(x, **job("R3", side="driver"))); assert mine() == ["R1"]; put(True); ok(say(x, **job("R4", side="driver"))); assert mine() == ["R4", "R2", "R1"]
