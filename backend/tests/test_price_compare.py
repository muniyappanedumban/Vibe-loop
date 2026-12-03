"""R143: partner prices and reviews. Off = 404; only signed feeds; nothing stale, hidden or from a partner that is off; no money games; ride quotes are never made up."""
import hashlib, hmac, json, time
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")

def on(c, admin, **f):
    b = c.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    r = c.put("/admin/config/base", headers=admin, json={**b, "features": {**(b.get("features") or {}), "oneTap": True, "priceCompare": True, "partnerReviews": True, "reviews": True, "speakUp": True, **f}}); assert r.status_code == 200, r.text
def partner(c, admin, pid="shopa", **kw):
    r = c.put(f"/admin/compare/partners/{pid}", headers=admin, json={"name": pid.title(), "enabled": True, "hosts": [f"{pid}.in"], "rotateKey": True, **kw}); assert r.status_code == 200, r.text; return r.json().get("key")
def item(pid="shopa", **kw): return {"code": "8901234567890", "title": "Steel Water Bottle 1L", "brand": "Trail", "category": "Kitchen", "priceMinor": 49900, "url": f"https://www.{pid}.in/p/1", "specs": {"Size": "1 L"}, **kw}
def send(c, key, items, pid="shopa", ts=None, sig=None):
    raw = json.dumps({"items": items}).encode(); ts = str(ts or int(time.time())); sig = sig or hmac.new(key.encode(), ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return c.post("/partner-api/compare/feed", content=raw, headers={"X-Partner": pid, "X-Timestamp": ts, "X-Signature": sig, "Content-Type": "application/json"})
P = "/compare/products/pp_8901234567890"

def test_off_is_404_and_adults_only(client, admin, riya):
    assert client.get("/compare/products", headers=riya).status_code == 404 and client.get(P, headers=riya).status_code == 404
    on(client, admin); assert client.get("/compare/products", headers=riya).json() == {"items": [], "next": None}
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {k: v for k, v in (u.profile or {}).items() if k != "birthDate"}; db.commit()
    assert client.get("/compare/products", headers=riya).status_code == 404

def test_prices_from_two_partners(client, admin, riya):
    on(client, admin); a, b = partner(client, admin), partner(client, admin, "shopb", affTag="vl-21")
    assert send(client, a, [item()]).json() == {"accepted": 1, "refused": []}
    assert send(client, b, [item("shopb", title="RENAMED", priceMinor=45900, url="https://shopb.in/x?tag=mine&c=2", sponsored=True)], "shopb").json()["accepted"] == 1
    x = client.get("/compare/products?q=bottle", headers=riya).json()["items"]; assert len(x) == 1 and x[0]["offers"] == 2 and x[0]["lowest"] == {"priceMinor": 45900, "currency": "INR", "partner": "Shopb"}
    d = client.get(P, headers=riya).json(); assert d["title"] == "Steel Water Bottle 1L"      # the other partner can't rename it
    assert [o["partner"]["id"] for o in d["offers"]] == ["shopb", "shopa"] and d["cheapest"] == 0 and d["offers"][0]["affiliate"] and d["offers"][0]["sponsored"] and not d["offers"][1]["affiliate"]
    assert client.post(P + "/out", headers=riya, json={"partner": "shopb"}).json()["url"] == "https://shopb.in/x?c=2&tag=vl-21"
    assert client.get("/compare/products?q=%25", headers=riya).json()["items"] == []      # a % is a letter, not "everything"
    with SessionLocal() as db: rows = db.query(M.KV).filter_by(ns="compare_out").all(); assert [r.value for r in rows] == [{"n": 1}] and "riya" not in rows[0].key

def test_what_is_not_shown(client, admin, riya):
    from app.price_compare import PartnerOffer
    on(client, admin); a = partner(client, admin); send(client, a, [item()]); see = lambda: len(client.get("/compare/products", headers=riya).json()["items"]); assert see() == 1
    for path in (f"/admin/compare/offers/pp_8901234567890/shopa/hidden", "/admin/compare/products/pp_8901234567890/hidden"):
        assert client.put(path, headers=admin, json={"hidden": True, "reason": "wrong price"}).status_code == 200 and see() == 0
        assert client.put(path, headers=admin, json={"hidden": False, "reason": "right again"}).status_code == 200 and see() == 1
    partner(client, admin, enabled=False, rotateKey=False); assert see() == 0; partner(client, admin, rotateKey=False); assert see() == 1
    with SessionLocal() as db: db.query(PartnerOffer).update({"as_of": M.now_ms() - 25 * 3_600_000}); db.commit()
    assert see() == 0

def test_only_signed_fresh_feeds(client, admin, riya):
    on(client, admin); a = partner(client, admin); now = int(time.time())
    for kw in ({"sig": "0" * 64}, {"ts": now - 400}, {"pid": "nobody"}, {"pid": ""}): assert send(client, a, [item()], **kw).status_code == 401, kw
    assert send(client, a, [item(priceMinor=100)], ts=now).status_code == 200 and send(client, a, [item(priceMinor=999)], ts=now - 60).status_code == 200
    assert client.get(P, headers=riya).json()["offers"][0]["priceMinor"] == 100      # the older one came late
    old = a; partner(client, admin); assert send(client, old, [item()]).status_code == 401      # the old key ended
    assert "key" not in json.dumps(client.get("/admin/compare/partners", headers=admin).json()).replace("hasKey", "")

@pytest.mark.parametrize("bad", [{"category": "Online rummy"}, {"title": "Casino royale chips"}, {"title": "Red Wine 750ml"}, {"category": "dating"}, {"url": "https://elsewhere.in/p"}, {"url": "https://notshopa.in/p"}, {"url": "http://shopa.in/p"},
                                 {"priceMinor": 0}, {"priceMinor": "499"}, {"code": "abc"}])
def test_refused_items_do_not_stop_the_others(client, admin, bad):
    on(client, admin); a = partner(client, admin); r = send(client, a, [item(**bad), item(code="8900000000001")]).json(); assert r["accepted"] == 1 and r["refused"][0]["n"] == 0, r

def test_reviews(client, admin, riya):
    on(client, admin); send(client, partner(client, admin), [item()]); fans = [login(client, f"u{i}@demo.vibeloop.app") for i in (2, 3)]
    for h, n in ((riya, 5), (fans[0], 4)): assert client.post(P + "/reviews", headers=h, json={"rating": n, "text": "Keeps water cold"}).status_code == 200
    d = client.get(P + "/reviews", headers=riya).json(); assert d["count"] == 2 and d["avg"] is None and d["items"][0]["verifiedPurchase"] is False
    client.post(P + "/reviews", headers=fans[1], json={"rating": 3}); client.post(P + "/reviews", headers=fans[1], json={"rating": 2}); d = client.get(P + "/reviews", headers=riya).json(); assert d["count"] == 3 and d["avg"] == 3.7
    rid = next(x["id"] for x in d["items"] if x["author"]["id"] == "u2"); assert client.post(f"/compare/reviews/{rid}/report", headers=riya, json={"reason": "not about this"}).status_code == 200
    assert client.post("/compare/reviews/nope/report", headers=riya, json={"reason": "not about this"}).status_code == 404
    assert [r["type"] for r in client.get("/admin/reviews?type=partner", headers=admin).json()] == ["partner"] * 3
    assert client.delete(f"/me/reviews/{rid}", headers=fans[0]).status_code == 200 and client.get(P + "/reviews", headers=riya).json()["count"] == 2
    on(client, admin, partnerReviews=False); assert client.get(P + "/reviews", headers=riya).status_code == 404 and client.get(P, headers=riya).status_code == 200

def test_ride_quote_is_never_made_up(client, admin, riya, monkeypatch):
    from app import onetap_connect as K
    trip = {"from": {"lat": 12.12, "lng": 78.15}, "to": {"lat": 12.13, "lng": 78.2}}; ask = lambda: client.post("/onetap/ride/quote", headers=riya, json=trip)
    assert ask().status_code == 404; on(client, admin, oneTapOrders=True, oneTapRide=True); assert ask().status_code == 503
    assert client.get("/onetap/status", headers=riya).json() == {"apps": [{"app": "ride", "name": "Ride partner", "connected": False}]}      # crashed before: the name was asked as a setting that doesn't exist
    b = client.get("/admin/config/layers", headers=admin).json()["layers"]["base"]
    assert client.put("/admin/config/base", headers=admin, json={**b, "onetap": {"partners": {"ride": {"name": "Namma Auto"}}}}).status_code == 200
    assert client.get("/onetap/status", headers=riya).json()["apps"][0]["name"] == "Namma Auto"
    class C:
        connected = True
        def quote(self, **k): return [{"product": "Auto", "etaMin": 4, "priceMinor": 9000, "currency": "INR", "asOf": 1, "driver": "secret"}]
    monkeypatch.setattr(K, "connector", lambda a: C()); assert ask().json() == {"options": [{"partner": "Namma Auto", "product": "Auto", "etaMin": 4, "priceMinor": 9000, "currency": "INR", "asOf": 1}]}
    monkeypatch.setattr(C, "quote", lambda self, **k: [{"product": "Auto"}]); assert ask().status_code == 502      # an answer without a price

def test_a_site_taken_off_the_list_closes_its_links(client, admin, riya):
    on(client, admin); a = partner(client, admin); send(client, a, [item()]); assert client.post(P + "/out", headers=riya, json={"partner": "shopa"}).status_code == 200
    partner(client, admin, hosts=["newshop.in"], rotateKey=False)
    assert client.post(P + "/out", headers=riya, json={"partner": "shopa"}).status_code == 404 and client.get(P, headers=riya).json()["offers"] == [] and client.get("/compare/products", headers=riya).json()["items"] == []

def test_a_partner_takes_over_the_text_of_one_that_is_off(client, admin, riya):
    on(client, admin); a, b = partner(client, admin), partner(client, admin, "shopb"); send(client, a, [item()])
    again = lambda: send(client, b, [item("shopb", title="Right Name Bottle")], "shopb") and client.get(P, headers=riya).json()["title"]
    assert again() == "Steel Water Bottle 1L"; partner(client, admin, enabled=False, rotateKey=False); assert again() == "Right Name Bottle"

def test_a_long_feed_without_a_length_is_stopped(client):
    from app.price_compare import MAX_BYTES
    def parts():
        for _ in range(MAX_BYTES // 65536 + 2): yield b"x" * 65536
    assert client.post("/partner-api/compare/feed", content=parts()).status_code == 413
