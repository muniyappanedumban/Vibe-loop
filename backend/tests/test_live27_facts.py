"""What the live engines of a live and of the shop are told, from the real addresses with a real live, a real store, order, helper and sale (all of it OFF as built).
Each answer is held against mobile/test/live27.server.json: the app test live27.server.test.ts draws every engine from that file, so an answer that loses a field, or a page that reads
another one, fails on one of the two sides. After a wanted change: LIVE27_WRITE=1 pytest tests/test_live27_facts.py, and look at what changed in the file."""
import json
import os
from pathlib import Path
import pytest
from sqlalchemy import delete, select, update
from app import models as M, models_shop as S, routes_live as L, shop_kinds_start
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_home_services import A, ask, at, go, home, me      # noqa: F401
from tests.test_live import on as live_on, person
from tests.test_shop_orders import buy, do, ok, photo, put, shop, x_add      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
FILE = Path(__file__).parents[2] / "mobile" / "test" / "live27.server.json"; WRITE = os.environ.get("LIVE27_WRITE") == "1"

def shape(v):
    """Names and kinds, never the values. A list is as its first one."""
    if isinstance(v, dict): return {k: shape(x) for k, x in sorted(v.items())}
    if isinstance(v, list): return [shape(v[0])] if v else []
    return "yes" if isinstance(v, bool) else "number" if isinstance(v, (int, float)) else "none" if v is None else "words"
def told(name, got, *keep):
    """The answer as the app gets it; keep: the fields the page reads, so the file stays small and says what counts."""
    cut = lambda d: {k: d[k] for k in keep} if keep else d      # noqa: E731  a missing field fails here
    got = [cut(d) for d in got] if isinstance(got, list) else cut(got)
    if WRITE: all_ = json.loads(FILE.read_text()) if FILE.exists() else {}; all_[name] = got; FILE.write_text(json.dumps(all_, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    assert shape(json.loads(FILE.read_text())[name]) == shape(got), name
    return got
def turn(monkeypatch, **k):
    from app.cache import cache
    for a, v in k.items(): monkeypatch.setitem(BASE["features"], a, v)
    cache.clear()

# ---------------------------------------------------------------- a live
ROW = ("id", "title", "mode", "host", "peakViewers")
@pytest.fixture
def stage(client, admin, riya, monkeypatch):
    """A video live of Riya, and an open voice room of another person."""
    live_on(client, admin); monkeypatch.setattr(L, "close_room", lambda *a: True)
    with SessionLocal() as db: db.execute(delete(M.LiveEvent).where(M.LiveEvent.status == "live")); db.commit()
    class X: pass
    x = X(); x.c, x.host, x.voice, x.fan, x.other = client, riya, person("usr_l27_voice"), person("usr_l27_fan"), person("usr_l27_two")
    x.live = ok(client.post("/live", headers=riya, json={"title": "Evening songs"}))["id"]; x.room = ok(client.post("/live", headers=x.voice, json={"title": "Tea and talk", "mode": "audio"}))["id"]
    yield x
    with SessionLocal() as db:
        for ns in ("live_react", "live_q", "live_mod", "live_beat"): db.execute(delete(M.KV).where(M.KV.ns == ns, M.KV.key.in_((x.live, x.room))))
        db.execute(delete(M.LiveEvent).where(M.LiveEvent.id.in_((x.live, x.room)))); db.commit()

# engines: liveDial, roomRadar
def test_live_dial_and_room_radar_hear_only_of_what_is_on_and_open_to_me(stage):
    x = stage; see = lambda h=x.fan, q="": {v["id"]: v for v in ok(x.c.get("/live" + q, headers=h))}      # noqa: E731
    ok(x.c.post(f"/live/{x.room}/viewers", headers=x.voice, json={"viewers": 12})); ok(x.c.post(f"/live/{x.live}/viewers", headers=x.host, json={"viewers": 3}))
    a = see(); assert set(a) == {x.live, x.room} and (a[x.live]["mode"], a[x.room]["mode"], a[x.room]["peakViewers"]) == ("video", "audio", 12); told("live", [a[x.live], a[x.room]], *ROW)
    with SessionLocal() as db: db.get(M.LiveEvent, x.live).audience = "followers"; db.add(M.Edge(user_id="usr_l27_voice", target="usr_l27_two", kind="block")); db.commit()
    assert set(see()) == {x.room} and set(see(x.host)) == {x.live, x.room} and see(x.other) == {}      # for followers only, and blocked: neither is a station
    ok(x.c.post(f"/live/{x.room}/end", headers=x.voice)); assert see() == {}
    with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.user_id == "usr_l27_voice", M.Edge.kind == "block")); db.commit()

# engines: liveDial, roomRadar
def test_the_rooms_of_a_local_group_stay_off_the_dial_and_the_radar(stage, monkeypatch):
    x = stage
    with SessionLocal() as db: v = db.get(M.LiveEvent, x.room); v.audience = "hood"; db.merge(M.KV(ns="hood_room", key=x.room, value={"town": "tw_none"})); db.commit()
    from app import hood_rooms as HR
    assert HR.HOOD == "hood" and x.room not in {v["id"] for v in ok(x.c.get("/live", headers=x.fan))}
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == "hood_room", M.KV.key == x.room)); db.commit()

# engines: crowdCharge, stageLights
def test_crowd_charge_and_stage_lights_count_each_tap_once_and_stop_with_the_live(stage):
    x = stage; at_ = f"/live/{x.live}/reactions"; tap = lambda k, h=x.fan, code=200: ok(x.c.post(at_, headers=h, json={"key": k}), code)      # noqa: E731
    assert ok(x.c.get(at_, headers=x.fan))["totals"] == dict.fromkeys(L.REACTIONS, 0) and set(L.REACTIONS) == {"heart", "fire", "laugh", "clap", "wow"}
    tap("heart"); tap("heart", x.other); tap("clap"); r = told("reactions", ok(x.c.get(at_, headers=x.host))); assert r["totals"] == {"heart": 2, "fire": 0, "laugh": 0, "clap": 1, "wow": 0}
    tap("gold", code=422); assert ok(x.c.get(f"/live/{x.room}/reactions", headers=x.fan))["totals"]["heart"] == 0      # another live has its own core
    ok(x.c.post(f"/live/{x.live}/end", headers=x.host)); tap("heart", code=410)

# engines: hotSeat
def test_hot_seat_has_the_most_wanted_first_one_voice_each_and_no_answered_one(stage):
    x = stage; q = f"/live/{x.live}/questions"; ask_ = lambda t, h: ok(x.c.post(q, headers=h, json={"text": t}))      # noqa: E731
    ask_("Which raga was that?", x.fan); ask_("Will you sing one more?", x.other); a, b = [i["id"] for i in sorted(ok(x.c.get(q, headers=x.host)), key=lambda i: i["at"])]
    up = lambda i, h: x.c.post(f"{q}/{i}/upvote", headers=h); assert up(b, x.other).status_code == 400      # noqa: E731  not one's own
    ok(up(b, x.fan)); l_ = told("questions", ok(x.c.get(q, headers=x.host)), "id", "text", "votes", "mine", "upvoted", "answered"); assert [(i["id"], i["votes"]) for i in l_] == [(b, 1), (a, 0)]
    assert next(i for i in ok(x.c.get(q, headers=x.fan)) if i["id"] == b)["upvoted"] is True; ok(up(b, x.fan)); assert all(i["votes"] == 0 for i in ok(x.c.get(q, headers=x.host)))      # a second tap takes it back
    assert x.c.post(f"{q}/{a}", headers=x.fan, json={"action": "answered"}).status_code == 403; ok(x.c.post(f"{q}/{a}", headers=x.host, json={"action": "answered"}))
    l_ = ok(x.c.get(q, headers=x.host)); assert (l_[-1]["id"], l_[-1]["answered"]) == (a, True); ok(x.c.post(f"{q}/{b}", headers=x.host, json={"action": "hide"})); assert [i["id"] for i in ok(x.c.get(q, headers=x.host))] == [a]

# engines: streetStage
def test_street_stage_tells_the_real_live_and_its_number(stage, monkeypatch):
    x = stage; turn(monkeypatch, streetStage=True)
    with SessionLocal() as db:
        db.merge(M.Town(id="tw_l27", name="Mylapore", owner_id="usr_riya", invite_code="l27town")); db.flush()
        for i in ("usr_riya", "usr_l27_fan"): db.merge(M.TownMember(town_id="tw_l27", user_id=i))
        db.commit()
    try:
        ok(x.c.post(f"/live/{x.live}/street", headers=x.host, json={"townId": "tw_l27"})); ok(x.c.post(f"/live/{x.live}/reactions", headers=x.fan, json={"key": "heart"}))
        s = told("street", ok(x.c.get("/live/street", headers=x.fan))["shows"]); assert [(i["id"], i["hood"], i["lights"], i["mine"]) for i in s] == [(x.live, "Mylapore", 1, False)] and ok(x.c.get("/live/street", headers=x.other))["shows"] == []
        ok(x.c.post(f"/live/{x.live}/end", headers=x.host)); assert ok(x.c.get("/live/street", headers=x.fan))["shows"] == []
    finally:
        with SessionLocal() as db: db.execute(delete(M.TownMember).where(M.TownMember.town_id == "tw_l27")); db.execute(delete(M.Town).where(M.Town.id == "tw_l27")); db.commit()

# engines: dropCurtain
def test_drop_curtain_waits_for_the_host_and_never_opens_by_the_clock(stage, monkeypatch):
    x = stage; turn(monkeypatch, scheduledLive=True); ok(x.c.post(f"/live/{x.live}/end", headers=x.host)); now = M.now_ms()
    v = ok(x.c.post("/live/scheduled", headers=x.host, json={"title": "Morning ragas", "at": now + 3_600_000}))["id"]; see = lambda: ok(x.c.get(f"/live/scheduled/{v}", headers=x.fan))      # noqa: E731
    try:
        ok(x.c.post(f"/live/scheduled/{v}/remind", headers=x.fan)); s = told("curtainLive", see(), "id", "title", "at", "startedAt", "reminders", "state", "now"); assert (s["state"], s["reminders"]) == ("planned", 1)
        with SessionLocal() as db: db.get(M.LiveEvent, v).at = now - 20 * 60_000; db.commit()
        assert see()["state"] == "late"; ok(x.c.post(f"/live/scheduled/{v}/start", headers=x.host)); assert see()["state"] == "live"
        ok(x.c.post(f"/live/{v}/end", headers=x.host)); assert see()["state"] == "over"
    finally:
        with SessionLocal() as db: db.execute(delete(M.LiveEvent).where(M.LiveEvent.id == v)); db.commit()

# ---------------------------------------------------------------- the shop
CARD = ("id", "name", "price", "picture", "stars", "reviews", "km", "kind", "storeOpen", "stock", "store", "veg")
@pytest.fixture
def kinds(shop):      # noqa: F811
    """The kinds of products, as the admin starts them; gone again afterwards, other tests count them."""
    with SessionLocal() as db: was = set(db.scalars(select(S.ShopKind.id))); shop_kinds_start.start(db); db.commit()
    yield
    with SessionLocal() as db: db.execute(update(S.ShopItem).where(S.ShopItem.kind_id.is_not(None), S.ShopItem.kind_id.not_in(was)).values(kind_id=None)); db.execute(delete(S.ShopKind).where(S.ShopKind.id.not_in(was))); db.commit()
def is_a(pid, kind, *facts):
    with SessionLocal() as db: i = db.get(S.ShopItem, pid); i.kind_id = kind; i.details = [{"name": n, "value": v} for n, v in facts]; db.commit()

# engines: dropCurtain
def test_drop_curtain_of_a_sale_has_the_numbers_of_its_room(shop, monkeypatch):      # noqa: F811
    x = shop; turn(monkeypatch, shopFlash=True, fairQueue=True); at_ = f"/shop/stores/{x.sid}/products/{x.dal}"; now = M.now_ms()
    ok(x.c.put(f"{at_}/flash", headers=x.seller, json={"price": 5000, "from": now + 1_800_000, "until": now + 3_600_000, "pieces": 5})); ok(x.c.put(f"{at_}/room", headers=x.seller, json={"on": True}))
    with SessionLocal() as db: db.get(M.User, "u1").created_at = now - 90 * 86_400_000; db.commit()
    ok(x.c.post(f"/shop/products/{x.dal}/room", headers=x.buyer)); r = told("curtainSale", ok(x.c.get(f"/shop/products/{x.dal}/room", headers=x.buyer)), "open", "from", "until", "left", "waiting", "price", "now", "state", "turnUntil")
    assert (r["open"], r["left"], r["waiting"], r["state"], r["price"]) == (True, 5, 1, "wait", 5000)

# engines: shopAisle, productDuel, livingWindow
def test_shop_aisle_two_in_the_ring_and_the_window_show_what_the_store_sells(shop):      # noqa: F811
    x = shop; h = ok(x.c.get("/shop/home", headers=x.buyer)); assert {p["id"] for p in h["near"]} == {x.rice, x.dal} and {x.rice, x.dal} <= {p["id"] for p in h["picks"]}; told("cards", sorted(h["near"], key=lambda p: p["name"]), *CARD)
    a, b = (ok(x.c.get(f"/shop/products/{i}", headers=x.buyer)) for i in (x.rice, x.dal)); assert (a["price"], b["price"], a["km"]) == (5000, 8000, b["km"]) and a["km"] is not None and a["reviews"] == 0
    w = ok(x.c.get(f"/shop/search?store={x.sid}&limit=60", headers=x.buyer))["items"]; assert {p["id"] for p in w} == {x.rice, x.dal}; told("store", ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer)), "id", "name", "open")
    ok(x.c.post(f"/shop/stores/{x.sid}/pause", headers=x.seller)); assert all(p["storeOpen"] is False for p in ok(x.c.get("/shop/home", headers=x.buyer))["near"]) and ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer))["open"] is False

# engines: cartBeat
def test_cart_beat_plays_what_is_in_the_cart(shop):      # noqa: F811
    x = shop; ok(put(x, x.rice, 2)); ok(put(x, x.dal, 1)); c = ok(x.c.get("/shop/cart", headers=x.buyer)); lines = told("cart", c["parts"][0]["lines"], "productId", "name", "qty", "picture"); assert {(i["productId"], i["qty"]) for i in lines} == {(x.rice, 2), (x.dal, 1)}
    assert ok(x.c.get("/shop/cart", headers=x.other))["parts"] == []

# engines: doorClock, warmClock
def test_door_clock_and_warm_clock_follow_the_marks_of_the_store(shop, monkeypatch):      # noqa: F811
    x = shop; turn(monkeypatch, warmClock=True); ok(put(x, x.rice, 1)); o = buy(x); p = o["parts"][0]["id"]; see = lambda: next(q for i in ok(x.c.get("/shop/orders?show=coming", headers=x.buyer))["items"] if i["id"] == o["id"] for q in i["parts"])      # noqa: E731
    assert [s["state"] for s in see()["steps"]] == ["placed"]; do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); q = see()
    assert [s["state"] for s in q["steps"]] == ["placed", "accepted", "packed"] and all(s["at"] for s in q["steps"]); told("orderPart", {**q, "times": q.get("times"), "collect": q.get("collect")}, "id", "state", "steps", "service", "times", "collect")
    assert x.c.get(f"/shop/orders/{o['id']}", headers=x.other).status_code == 404

# engines: surpriseDish, kitchenCity
def test_surprise_dish_and_kitchen_city_know_only_open_kitchens_near(shop, kinds, monkeypatch):      # noqa: F811
    x = shop; turn(monkeypatch, shopNear=True, shopDrivers=True, shopLiveMap=True); is_a(x.dal, "meals")
    f = lambda kind: [p["id"] for p in ok(x.c.get(f"/shop/search?kind={kind}&km=10&stock=true", headers=x.buyer))["items"]]; assert f("meals") == [x.dal] and x.rice not in f("food")      # noqa: E731
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); was, s.kind = s.kind, "kitchen"; db.commit()
    n = ok(x.c.get("/shop/near?km=10", headers=x.buyer))["items"]; assert [(s["id"], s["kind"], s["open"]) for s in n] == [(x.sid, "kitchen", True)]; told("near", n, "id", "name", "kind", "open", "lat", "lng", "km")
    t = ok(x.c.get("/shop/live?km=10", headers=x.buyer))["stores"]; assert [s["id"] for s in t] == [x.sid] and t[0]["minutes"] is None      # too few orders: no usual minutes are made up
    with SessionLocal() as db: db.get(S.ShopStore, x.sid).kind = was; db.commit()

# engines: clothTouch, fitFilm, jewelLight
def test_cloth_and_jewel_say_what_the_store_wrote(shop, kinds):      # noqa: F811
    x = shop; is_a(x.dal, "fashion.saris", ("Cloth", "Pure silk")); is_a(x.rice, "jewellery", ("Stone", "Ruby"), ("Stone size", "4 mm"), ("Metal", "Gold")); d = lambda i: ok(x.c.get(f"/shop/products/{i}", headers=x.buyer))      # noqa: E731
    c, j = d(x.dal), d(x.rice); assert c["kind"] == "fashion.saris" and c["details"] == [{"name": "Cloth", "value": "Pure silk"}] and j["kind"] == "jewellery" and len(j["details"]) == 3; keep = ("id", "name", "kind", "price", "details", "pictures"); told("cloth", c, *keep); told("jewel", j, *keep)

# engines: pauseShop
def test_pause_and_look_shows_the_tagged_products_that_are_still_sold(shop, monkeypatch):      # noqa: F811
    x = shop; turn(monkeypatch, shopPosts=True, shoppingTags=True, pauseShop=True); pid = ok(x.c.post("/posts", headers=x.seller, json={"kind": "thought", "text": "From our kitchen"}))["id"]; at_ = f"/posts/{pid}/products"
    ok(x.c.put(at_, headers=x.seller, json={"productIds": [x.rice, x.dal]})); l_ = ok(x.c.get(at_, headers=x.buyer))["products"]; assert {p["id"] for p in l_} == {x.rice, x.dal}; told("tags", sorted(l_, key=lambda p: p["price"]["amount"]), "id", "shop", "title", "price", "picture", "store", "stock")
    with SessionLocal() as db: db.get(S.ShopStore, x.sid).state = "closed"; db.commit()
    assert ok(x.c.get(at_, headers=x.buyer))["products"] == [] and x.c.post(f"{at_}/{x.rice}/open", headers=x.buyer).status_code == 404

# engines: groupStreet
def test_street_deal_lights_a_window_for_each_real_person(shop, monkeypatch):      # noqa: F811
    x = shop; turn(monkeypatch, groupBuy=True); at_ = f"/shop/stores/{x.sid}/group-buys"; g = ok(x.c.post(at_, headers=x.buyer, json={"productId": x.rice, "need": 3, "hours": 24, "key": "l27-group-1"})); ok(x.c.post(f"{at_}/{g['id']}/join", headers=x.other, json={"qty": 1}))
    r = told("groupBuys", ok(x.c.get(at_, headers=x.buyer))["items"]); assert (r[0]["need"], r[0]["have"], r[0]["mine"]) == (3, 2, 1)

# ---------------------------------------------------------------- the helper at home
# engines: pointRoom, doorEye
def test_point_at_the_trouble_and_the_door_eye_know_the_real_visit(client, riya, me, home):      # noqa: F811
    told("homeKinds", [k for k in ok(client.get("/home/start", headers=me))["kinds"] if k["id"] in ("cleaning", "garden")], "id", "name")
    i = ask(client, me, at(9)).json()["id"]; see = lambda: ok(client.get(f"/home/bookings/{i}", headers=me)); assert (see()["state"], see()["step"]) == ("asked", None)      # noqa: E731
    ok(go(client, riya, i, "yes")); assert see()["step"] is None; ok(go(client, riya, i, "way")); v = see(); assert v["step"] == "way" and v["times"]["way"] and v["store"]["name"] == "Meena"; told("visit", v, "state", "step", "store", "times", "about", "delay")
    ok(go(client, riya, i, "here")); assert see()["step"] == "here" and client.get(f"/home/bookings/{i}", headers=person("usr_l27_fan")).status_code == 404
