"""A dish on a video, the event plan and a trip with friends: OFF by default, only the app's own address, only people of the chat, no money."""
import pytest
from app import models as M, own_plans as OP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_onetap_partner import partner      # noqa: F401
from tests.test_own_apps import own      # noqa: F401
from tests.test_shop_orders import ok, shop      # noqa: F401
from tests.town_kit import ADMIN, MEM, OUT, OWNER, heads, people
URL = "https://track.food.example/dish/1"


def _on(mp, *keys):
    from app.cache import cache
    for k in keys: mp.setitem(BASE["features"], k, True)
    cache.clear()

def test_each_part_has_its_own_switch():
    assert {OP.DISH, OP.EVENT, OP.TRIP} == {"ownFoodVideo", "ownEventPlan", "ownTrip"} and not any(BASE["features"][k] for k in (OP.DISH, OP.EVENT, OP.TRIP))


def test_a_dish_only_from_the_apps_own_address(own, monkeypatch):      # noqa: F811
    x = own
    with SessionLocal() as db: sid = db.scalar(__import__("sqlalchemy").select(M.User.id).where(M.User.email == "riya@vibeloop.app")); db.add(M.Post(id="p_dish1", author_id=sid, kind="thought", text="Dum biryani")); db.commit()
    from tests.conftest import login
    me = login(x.c, "riya@vibeloop.app"); b = {"title": "Chicken dum biryani", "price": 24000, "url": URL}
    assert x.c.put("/posts/p_dish1/dish", headers=me, json=b).status_code == 404      # OFF
    _on(monkeypatch, OP.DISH); assert x.c.put("/posts/p_dish1/dish", headers=me, json={**b, "url": "https://evil.example/d"}).status_code == 400
    assert x.c.put("/posts/p_dish1/dish", headers=x.other, json=b).status_code == 404
    assert x.c.put("/posts/p_dish1/dish", headers=me, json={**b, "title": "Call 9876543210 for biryani"}).status_code in (400, 422)      # public words: no phone numbers, links or abuse
    assert ok(x.c.put("/posts/p_dish1/dish", headers=me, json=b))["dish"]["appName"] == "Our Food" and ok(x.c.get("/posts/p_dish1/dish", headers=x.buyer))["dish"]["price"] == 24000
    with SessionLocal() as db: p = db.get(M.Post, "p_dish1"); p.canvas = {"dish": {**b, "app": OP.WAY["food"], "url": "https://evil.example/d"}}; db.commit()
    assert ok(x.c.get("/posts/p_dish1/dish", headers=x.buyer))["dish"] is None      # a made-up post can't send anybody elsewhere
    monkeypatch.setitem(BASE["features"], OP.DISH, False); from app.cache import cache; cache.clear()
    left = ok(x.c.delete("/posts/p_dish1/dish", headers=me)); assert left["dish"] is None


def test_the_event_plan(client, monkeypatch):
    ids = people("evp"); h = heads(client, ids)
    with SessionLocal() as db: db.add(M.Conv(id="cv_evp", group=True, title="Friends", members=[ids[OWNER], ids[ADMIN], ids[MEM]])); db.commit()
    _on(monkeypatch, "ownApps"); r = client.post("/addons/b6/convs/cv_evp/plans", headers=h[OWNER], json={"title": "Meena's birthday", "place": "Salem", "startsAt": M.now_ms() + 86_400_000}); assert r.status_code == 200, r.text
    pid = r.json()["id"]; url = f"/own-plans/{pid}"; assert client.get(url, headers=h[OWNER]).status_code == 404
    _on(monkeypatch, OP.EVENT); assert client.get(url, headers=h[OUT]).status_code in (403, 404)
    assert client.post(f"/addons/b6/plans/{pid}/rsvp", headers=h[ADMIN], json={"answer": "yes"}).status_code == 200
    v = client.put(url, headers=h[OWNER], json={"rides": True, "each": 20000}).json(); assert (len(v["coming"]), v["waiting"], v["rides"], v["each"]) == (2, 1, True, 20000) and client.put(url, headers=h[MEM], json={"each": 1}).status_code == 403
    a = client.post(f"{url}/food", headers=h[ADMIN], json={"title": "Biryani party pack", "place": "Salem Biryani House", "price": 240000}).json()["food"][0]; b = next(f for f in client.post(f"{url}/food", headers=h[OWNER], json={"title": "8 pizzas"}).json()["food"] if f["title"] == "8 pizzas")
    for who in (OWNER, ADMIN): v = client.put(f"{url}/me", headers=h[who], json={"food": b["id"], "paid": True}).json()
    assert v["food"][0]["id"] == b["id"] and v["food"][0]["votes"] == 2 and v["paid"] == 2 and v["iPaid"]
    assert client.put(f"{url}/me", headers=h[MEM], json={"food": "nothing"}).status_code == 404; gone = client.delete(f"{url}/food/{a['id']}", headers=h[MEM]); assert gone.status_code == 404
    gone = client.delete(f"{url}/food/{a['id']}", headers=h[ADMIN]); assert gone.status_code == 200
    with SessionLocal() as db: w = db.get(M.User, ids[ADMIN]); w.suspended = True; db.commit()
    v = client.get(url, headers=h[OWNER]).json(); assert len(v["coming"]) == 1 and v["paid"] == 2      # a stopped person isn't named; the counts stay
    with SessionLocal() as db: w = db.get(M.User, ids[ADMIN]); w.suspended = False; db.commit()
    with SessionLocal() as db: OP.forget_person(db, ids[OWNER]); db.commit(); assert db.get(M.KV, ("ownplan", pid)).value["food"][0]["by"] is None
    gone = client.delete(f"/addons/b6/plans/{pid}", headers=h[OWNER]); assert gone.status_code == 200
    with SessionLocal() as db: assert not db.get(M.KV, ("ownplan", pid)) and not db.get(M.KV, ("ownplanme", f"{pid}:{ids[ADMIN]}"))


def test_a_stop_can_be_a_ride_or_food(client, riya, monkeypatch):
    from tests.conftest import login
    from app import travel as T
    monkeypatch.setattr(T, "may", lambda *a, **k: True); monkeypatch.setattr(T, "_need", lambda *a, **k: None)
    t = client.post("/travel/trips", headers=riya, json={"title": "Yercaud trip", "days": 1}).json(); day = t["days"][0]["id"]; at = f"/addons/b7/trips/{t['id']}"; b = {"op": "addItem", "dayId": day, "title": "Cab to the hills", "time": "06:30", "way": "ride"}
    assert client.patch(at, headers=riya, json=b).status_code == 404
    _on(monkeypatch, "ownApps", OP.TRIP); r = client.patch(at, headers=riya, json=b); assert r.status_code == 200, r.text
    i = r.json()["days"][0]["items"][0]; assert i["way"] == "ride" and client.patch(at, headers=riya, json={"op": "editItem", "itemId": i["id"], "way": ""}).json()["days"][0]["items"][0]["way"] is None
    assert login and client.patch(at, headers=riya, json={**b, "way": "plane"}).status_code == 422
