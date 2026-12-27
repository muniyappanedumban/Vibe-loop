"""Switches of the shop, each by itself: off and all the others on, it is closed; on, it works once; a person it isn't for is refused."""
import pytest
from app import models as M, shop_base as B, shop_guides as SG
from app.config_resolver import BASE
from tests.test_shop_orders import buy, do as step, k, ok, put, shop      # noqa: F401
NOBODY = {"Authorization": "Bearer nobody"}
MORE = ("shopKitchen", "shopRaji", "shopWishes")      # what some of them stand on

is_ = lambda *codes: lambda r: r.status_code in codes      # noqa: E731
OK, GONE = is_(200), is_(404)
def store(method, path, body=None, **n): return lambda x, h: x.c.request(method, f"/shop/stores/{x.sid}/{path.format(x=x)}", headers=h, **({"json": body(x) if callable(body) else body} if body is not None else {}))
def mine(method, path, body=None): return lambda x, h: x.c.request(method, path, headers=h, **({"json": body(x) if callable(body) else body} if body is not None else {}))
def order(x, h): return x.c.get(f"/shop/orders/{x.o['id']}", headers=h)
def later(x, h):
    ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.dal}", headers=x.seller, json={"offeredLater": True})); ok(put(x, x.dal, 1)); at = M.now_ms() + 6 * B.HOUR; c = x.c.get(f"/shop/cart?later={at}", headers=h).json()
    return x.c.post("/shop/orders", headers=h, json={"key": k(), "payWay": "cash", "mark": c["mark"], "laterAt": at})
def missing(x, h):
    if x.n == 0: step(x, x.pid, "accept")
    return x.c.post(f"/shop/stores/{x.sid}/orders/{x.pid}/lines/{x.o['parts'][0]['lines'][0]['id']}/missing", headers=h, json={})
def first(x, h):
    if x.n == 0: step(x, x.pid, "accept")
    return x.c.post(f"/shop/stores/{x.sid}/kitchen/first", headers=h, json={"partId": x.pid, "first": True})
def making(x, h):
    if x.n == 0: step(x, x.pid, "accept"); ok(x.c.post(f"/shop/stores/{x.sid}/kitchen", headers=x.seller, json={"partId": x.pid, "do": "start", "minutes": 20}))
    return order(x, h)
has = lambda key: (lambda r: r.status_code == 200 and key in r.json()["parts"][0], lambda r: r.status_code == 200 and key not in r.json()["parts"][0])      # noqa: E731
TRY = lambda x: {"productIds": [x.rice], "day": "2099-01-01", "slot": "evening"}      # noqa: E731
part = lambda p: mine("PUT", "/shop/me", {"parts": {p: True}})      # noqa: E731
# switch: (what is done, who does it, works, closed, what the wrong person tries, who that is)
CASES = {
    "shopKhata": (store("POST", "khata", lambda x: {"buyer": x.me, "amount": 5_000}), "seller", OK, GONE, store("GET", "khata"), "buyer"),
    "shopBottles": (store("POST", "bottles", lambda x: {"buyer": x.me, "amount": 2}), "seller", OK, GONE, store("GET", "bottles"), "buyer"),
    "shopPool": (store("POST", "pool", {"pin": "560001"}), "buyer", OK, GONE, store("POST", "pool", {"pin": "560001"}), None),
    "storeTryHome": (store("POST", "try", TRY), "buyer", OK, GONE, store("POST", "try/none/answer", {"yes": True}), "other"),
    "storeLive": (store("PUT", "live-hour", lambda x: {"at": M.now_ms() + B.HOUR, "minutes": 30, "title": "New rice"}), "seller", OK, GONE, store("PUT", "live-hour", lambda x: {"at": M.now_ms() + B.HOUR, "minutes": 30, "title": "Not mine"}), "buyer"),
    "passportQuest": (mine("GET", "/shop/me/quest"), "buyer", OK, GONE, mine("GET", "/shop/me/quest"), None),
    "shopLooks": (mine("POST", "/shop/me/looks", lambda x: {"name": "Dinner", "productIds": [x.rice, x.dal]}), "buyer", OK, GONE, mine("GET", "/shop/me/looks"), None),
    "shopGames": (part("games"), "buyer", OK, GONE, part("games"), None),
    "shopVideos": (part("videos"), "buyer", OK, GONE, part("videos"), None),
    "shopPicture": (mine("GET", "/shop/picture"), "buyer", lambda r: r.json()["picture"]["image"] == "p.jpg", lambda r: r.json() == {"picture": None}, mine("GET", "/shop/picture"), None),
    "shopVoice": (mine("POST", "/shop/help/voice", {"url": "clip"}), "buyer", OK, GONE, mine("POST", "/shop/help/voice", {"url": "clip"}), None),
    "shopIfMissing": (store("GET", "slots"), "buyer", OK, GONE, store("GET", "slots"), None),
    "shopLater": (later, "buyer", OK, GONE, order, "other"),
    "shopRefundSteps": (order, "buyer", *has("refunds"), order, "other"),
    "shopDishTimes": (store("PUT", "products/{x.dal}/more", {"makeMin": 40}), "seller", OK, GONE, store("PUT", "products/{x.dal}/more", {"makeMin": 1}), "buyer"),
    "shopEditions": (store("PUT", "products/{x.dal}/more", {"pieces": 100}), "seller", OK, GONE, store("PUT", "products/{x.dal}/more", {"pieces": 1}), "buyer"),
    "shopBigOrders": (store("PUT", "kitchen/limits", {"bigFrom": 10, "bigHours": 24}), "seller", OK, GONE, store("PUT", "kitchen/limits", {"bigFrom": 5}), "buyer"),
    "shopCookFirst": (first, "seller", OK, GONE, first, "buyer"),
    "shopCookSteps": (making, "buyer", *has("making"), order, "other"),
    "shopLogo": (store("GET", "names?words=Selvi"), "seller", OK, GONE, store("GET", "names?words=Selvi"), "buyer"),
    "shopPhotos": (store("POST", "photos/sort", lambda x: {"urls": [x.pic]}), "seller", OK, GONE, store("POST", "photos/sort", lambda x: {"urls": [x.pic]}), "buyer"),
    "shopFunnel": (store("GET", "funnel"), "seller", OK, GONE, store("GET", "funnel"), "buyer"),
    "shopSales": (store("GET", "sales"), "seller", OK, GONE, store("GET", "sales"), "buyer"),
    "quickStore": (missing, "seller", OK, GONE, missing, "buyer"),
}

@pytest.mark.parametrize("key", CASES)
def test_closed_when_off_works_when_on_and_not_for_the_wrong_person(shop, monkeypatch, key):      # noqa: F811
    from app.cache import cache
    x = shop; do, who, works, closed, wrong, stranger = CASES[key]; head = lambda n: getattr(x, n) if n else NOBODY      # noqa: E731
    if key != "shopLater": assert BASE["features"][key] is False      # the shipped default; the shop fixture turns shopLater on
    for f in {*CASES, *MORE}: monkeypatch.setitem(BASE["features"], f, True)
    monkeypatch.setattr("app.speech.clip_to_text", lambda *a, **q: ("", "en")); box = SG._box; monkeypatch.setattr(SG, "_box", lambda db: {**box(db), "picture": {"image": "p.jpg"}})
    def put_(v): monkeypatch.setitem(BASE["features"], key, v); cache.clear()
    cache.clear(); x.me = ok(x.c.get("/me", headers=x.buyer))["id"]; ok(put(x, x.dal, 1)); x.o = buy(x); x.pid = x.o["parts"][0]["id"]; x.n = 0
    put_(False); r = do(x, head(who)); assert closed(r), (key, r.status_code, r.text[:300])
    put_(True); x.n = 1; r = do(x, head(who)); assert works(r), (key, r.status_code, r.text[:300])
    r = wrong(x, head(stranger)); assert r.status_code in (401, 403, 404), (key, r.status_code, r.text[:300])
