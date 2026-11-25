"""Add-ons batch 16 (Hush): Recipe Swap Chat, Workout Log Pair, Packing Kits, Mood Weather, Question of the Night, Lost & Found Board."""
from datetime import datetime, timezone
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app.addons.routes_addons_b16 import B16Night

def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json={"addons": {"hush": body}}, headers=admin); assert r.status_code == 200, r.text
def off(client, admin, key): cfg(client, admin, {key: False})
def group(members=("usr_riya", "u1", "u3")):
    db = SessionLocal()
    try:
        c = M.Conv(title="Flatmates", group=True, members=list(members), created_by=members[0], state={m: {} for m in members}); db.add(c); db.commit(); return c.id
    finally: db.close()
def night_tz():  # a tz offset (minutes) that makes it 22:00 local right now
    h = (22 - datetime.now(timezone.utc).hour) % 24
    return (h - 24 if h > 14 else h) * 60
def day_tz():  # a tz offset that makes it 12:00 local right now
    h = (12 - datetime.now(timezone.utc).hour) % 24
    return (h - 24 if h > 14 else h) * 60

def test_recipe_swap(client, riya, admin):
    o = u(client, "u1"); out = u(client, "u2")
    box = client.post("/addons/b4/recipes", headers=riya, json={"title": "Lemon rice", "ingredients": ["Rice", "Lemon"], "steps": ["Cook", "Mix"], "minutes": 20, "servings": 2}).json()
    r = client.post("/addons/b16/convs/cv_u1/recipes", headers=riya, json={"recipeId": box["id"], "note": "Mum's version"}); assert r.status_code == 200, r.text
    card = r.json(); assert card["fromBox"] and card["ingredients"] == ["Rice", "Lemon"] and card["mine"]
    inline = client.post("/addons/b16/convs/cv_u1/recipes", headers=o, json={"title": "Masala chai", "ingredients": ["Tea", "Milk"], "steps": ["Boil"], "minutes": 10, "servings": 2}).json()
    assert client.post("/addons/b16/convs/cv_u1/recipes", headers=o, json={"title": "X", "ingredients": [], "steps": []}).status_code == 400
    assert client.post("/addons/b16/convs/cv_u1/recipes", headers=o, json={"title": "Soup", "ingredients": ["a"], "steps": ["b"], "minutes": 0, "servings": 1}).status_code == 422
    assert client.post("/addons/b16/convs/cv_u1/recipes", headers=o, json={"recipeId": "rcp_nope"}).status_code == 404
    assert client.post(f"/addons/b16/recipes/{card['id']}/save", headers=riya).status_code == 400  # own card
    s = client.post(f"/addons/b16/recipes/{card['id']}/save", headers=o).json(); assert s["saved"] and s["saves"] == 1
    assert [x["id"] for x in client.get("/addons/b16/recipes/saved", headers=o).json()] == [card["id"]]
    assert len(client.get("/addons/b16/convs/cv_u1/recipes", headers=riya).json()) == 2
    assert client.get("/addons/b16/convs/cv_u1/recipes", headers=out).status_code == 404  # not a member
    assert client.post(f"/addons/b16/recipes/{card['id']}/save", headers=out).status_code == 404
    assert client.delete(f"/addons/b16/recipes/{inline['id']}", headers=riya).status_code == 403
    cfg(client, admin, {"recipeSwapPerDay": 2})
    assert client.post("/addons/b16/convs/cv_u1/recipes", headers=o, json={"title": "Poha", "ingredients": ["Poha"], "steps": ["Cook"], "minutes": 5, "servings": 1}).status_code == 200
    assert client.post("/addons/b16/convs/cv_u1/recipes", headers=o, json={"title": "Upma", "ingredients": ["Rava"], "steps": ["Cook"], "minutes": 5, "servings": 1}).status_code == 429
    off(client, admin, "recipeSwap"); assert client.get("/addons/b16/convs/cv_u1/recipes", headers=riya).status_code == 403
    assert client.delete(f"/addons/b16/recipes/{card['id']}", headers=riya).status_code == 403  # switch enforced on DELETE too
    assert client.post(f"/addons/b16/recipes/{card['id']}/save", headers=o).status_code == 403

def test_workout_pair(client, riya, admin):
    o = u(client, "u1")
    r = client.post("/addons/b16/convs/cv_u1/workouts", headers=riya, json={"kind": "run", "minutes": 30}); assert r.status_code == 200, r.text
    client.post("/addons/b16/convs/cv_u1/workouts", headers=riya, json={"kind": "yoga", "minutes": 20})
    b = client.post("/addons/b16/convs/cv_u1/workouts", headers=o, json={"kind": "gym", "minutes": 45}).json()
    assert b["me"]["minutes"] == 45 and b["them"]["minutes"] == 50 and b["leader"] == "them" and len(b["week"]) == 7
    assert client.post("/addons/b16/convs/cv_u1/workouts", headers=o, json={"kind": "nap", "minutes": 45}).status_code == 422
    assert client.post("/addons/b16/convs/cv_u1/workouts", headers=o, json={"kind": "run", "minutes": 0}).status_code == 422
    mine = next(x for x in b["log"] if x["mine"])
    theirs = next(x for x in b["log"] if not x["mine"])
    assert client.delete(f"/addons/b16/workouts/{theirs['id']}", headers=o).status_code == 403
    assert client.delete(f"/addons/b16/workouts/{mine['id']}", headers=o).status_code == 200
    assert client.post("/addons/b16/convs/cv_weekend/workouts", headers=riya, json={"kind": "run", "minutes": 5}).status_code == 400  # group
    assert client.get("/addons/b16/convs/cv_x1/workouts", headers=riya).status_code == 403  # not friends
    assert client.get("/addons/b16/convs/cv_u1/workouts", headers=u(client, "u2")).status_code == 404
    cfg(client, admin, {"workoutNudgesPerDay": 1})
    assert client.post("/addons/b16/convs/cv_u1/workouts/nudge", headers=riya).json()["nudgesLeft"] == 0
    assert client.post("/addons/b16/convs/cv_u1/workouts/nudge", headers=riya).status_code == 429
    left = next(x for x in client.get("/addons/b16/convs/cv_u1/workouts", headers=riya).json()["log"] if x["mine"])
    off(client, admin, "workoutPair"); assert client.get("/addons/b16/convs/cv_u1/workouts", headers=riya).status_code == 403
    assert client.delete(f"/addons/b16/workouts/{left['id']}", headers=riya).status_code == 403

def test_packing_kits(client, riya, admin):
    o = u(client, "u1")
    assert client.post("/addons/b16/packing/templates", headers=riya, json={"name": "Beach", "items": ["  ", ""]}).status_code == 400
    assert client.post("/addons/b16/packing/templates", headers=riya, json={"name": "", "items": ["x"]}).status_code == 422
    t = client.post("/addons/b16/packing/templates", headers=riya, json={"name": "Beach weekend", "items": ["Sunscreen", "Towel", "Towel", "Charger"]}).json()
    assert t["items"] == ["Sunscreen", "Towel", "Charger"]
    t = client.put(f"/addons/b16/packing/templates/{t['id']}", headers=riya, json={"name": "Beach", "items": ["Sunscreen", "Towel", "Hat"]}).json(); assert t["name"] == "Beach"
    assert client.put(f"/addons/b16/packing/templates/{t['id']}", headers=o, json={"name": "Mine", "items": ["x"]}).status_code == 404  # private
    assert client.post(f"/addons/b16/packing/templates/{t['id']}/use", headers=o, json={"convId": "cv_weekend"}).status_code == 404
    assert client.post(f"/addons/b16/packing/templates/{t['id']}/use", headers=riya, json={"convId": "cv_u3x"}).status_code == 404
    p = client.post(f"/addons/b16/packing/templates/{t['id']}/use", headers=riya, json={"convId": "cv_weekend", "title": "Goa trip"}).json()
    assert p["title"] == "Goa trip" and p["total"] == 3 and p["done"] == 0
    assert client.get("/addons/b16/packing/templates", headers=riya).json()[0]["uses"] == 1
    p = client.patch(f"/addons/b16/packing/{p['id']}", headers=o, json={"toggle": p["items"][0]["id"]}).json()
    assert p["done"] == 1 and p["items"][0]["byUser"]["id"] == "u1"
    p = client.patch(f"/addons/b16/packing/{p['id']}", headers=o, json={"add": "Speaker"}).json(); assert p["total"] == 4
    assert client.patch(f"/addons/b16/packing/{p['id']}", headers=o, json={"toggle": "pi_nope"}).status_code == 404
    assert [x["id"] for x in client.get("/addons/b16/convs/cv_weekend/packing", headers=o).json()] == [p["id"]]
    assert client.patch(f"/addons/b16/packing/{p['id']}", headers=u(client, "u3"), json={"add": "x"}).status_code == 404
    assert client.delete(f"/addons/b16/packing/{p['id']}", headers=o).status_code == 403
    cfg(client, admin, {"packingKitsMax": 1})
    assert client.post("/addons/b16/packing/templates", headers=riya, json={"name": "Office", "items": ["Laptop"]}).status_code == 429
    off(client, admin, "packingKits"); assert client.get("/addons/b16/packing/templates", headers=riya).status_code == 403
    assert client.delete(f"/addons/b16/packing/{p['id']}", headers=riya).status_code == 403
    assert client.delete(f"/addons/b16/packing/templates/{t['id']}", headers=riya).status_code == 403

def test_mood_weather(client, riya, admin):
    cid = group(); o = u(client, "u1")
    r = client.put(f"/addons/b16/convs/{cid}/weather", headers=riya, json={"sky": "sunny", "note": "Promotion!"}); assert r.status_code == 200, r.text
    d = client.put(f"/addons/b16/convs/{cid}/weather", headers=o, json={"sky": "rainy"}).json()
    assert d["reported"] == 2 and d["forecast"] == "cloudy" and d["mine"]["sky"] == "rainy" and len(d["week"]) == 7
    d = client.put(f"/addons/b16/convs/{cid}/weather", headers=o, json={"sky": "partly"}).json(); assert d["reported"] == 2  # update, not duplicate
    assert client.put(f"/addons/b16/convs/{cid}/weather", headers=o, json={"sky": "foggy"}).status_code == 422
    assert client.get("/addons/b16/convs/cv_u1/weather", headers=riya).status_code == 400  # group chats only
    assert client.get(f"/addons/b16/convs/{cid}/weather", headers=u(client, "u2")).status_code == 404
    d = client.delete(f"/addons/b16/convs/{cid}/weather", headers=o).json(); assert d["reported"] == 1 and d["mine"] is None
    off(client, admin, "moodWeather"); assert client.get(f"/addons/b16/convs/{cid}/weather", headers=riya).status_code == 403
    assert client.delete(f"/addons/b16/convs/{cid}/weather", headers=riya).status_code == 403

def test_question_of_the_night(client, riya, admin):
    o = u(client, "u1"); tz = night_tz()
    day = client.get(f"/addons/b16/convs/cv_u1/night?tz={day_tz()}", headers=riya).json(); assert not day["open"] and day["tonight"] is None
    assert client.post("/addons/b16/convs/cv_u1/night", headers=riya, json={"text": "hi", "tz": day_tz()}).status_code == 409
    n = client.get(f"/addons/b16/convs/cv_u1/night?tz={tz}", headers=riya).json(); assert n["open"] and n["tonight"]["question"]
    assert client.get(f"/addons/b16/convs/cv_u1/night?tz={tz}", headers=o).json()["tonight"]["id"] == n["tonight"]["id"]  # same question for both
    a = client.post("/addons/b16/convs/cv_u1/night", headers=riya, json={"text": "Learning to swim", "tz": tz}).json()
    assert a["answered"] and not a["revealed"] and a["theirs"] is None
    peek = client.get(f"/addons/b16/convs/cv_u1/night?tz={tz}", headers=o).json()["tonight"]; assert peek["theyAnswered"] and peek["theirs"] is None  # hidden until both
    b = client.post("/addons/b16/convs/cv_u1/night", headers=o, json={"text": "Our Goa trip", "tz": tz}).json()
    assert b["revealed"] and b["theirs"] == "Learning to swim" and b["mine"] == "Our Goa trip"
    assert client.post("/addons/b16/convs/cv_u1/night", headers=riya, json={"text": "edit", "tz": tz}).status_code == 409
    assert client.post("/addons/b16/convs/cv_u1/night", headers=riya, json={"text": "", "tz": tz}).status_code == 422
    assert client.get(f"/addons/b16/convs/cv_weekend/night?tz={tz}", headers=riya).status_code == 400
    assert client.get(f"/addons/b16/convs/cv_u1/night?tz={tz}", headers=u(client, "u2")).status_code == 404
    db = SessionLocal()
    try: assert db.query(B16Night).filter_by(conv_id="cv_u1").count() == 1
    finally: db.close()
    assert client.post("/admin/addons/b16/night-questions", headers=riya, json={"text": "What made you laugh today?"}).status_code == 403
    q = client.post("/admin/addons/b16/night-questions", headers=admin, json={"text": "What made you laugh today?"}).json()
    assert client.post("/admin/addons/b16/night-questions", headers=admin, json={"text": "What made you laugh today?"}).status_code == 409
    assert client.delete(f"/admin/addons/b16/night-questions/{q['id']}", headers=admin).status_code == 200
    off(client, admin, "nightQuestion"); assert client.get(f"/addons/b16/convs/cv_u1/night?tz={tz}", headers=riya).status_code == 403

def test_lost_and_found(client, riya, admin):
    o = u(client, "u1")
    x = client.post("/addons/b16/convs/cv_weekend/lost", headers=riya, json={"kind": "lost", "item": "Blue umbrella", "place": "Cafe"}); assert x.status_code == 200, x.text
    x = x.json(); assert x["mine"] and not x["resolved"]
    assert client.post("/addons/b16/convs/cv_weekend/lost", headers=riya, json={"kind": "stolen", "item": "Bike"}).status_code == 422
    assert client.post("/addons/b16/convs/cv_u1/lost", headers=riya, json={"kind": "lost", "item": "Keys"}).status_code == 400  # group only
    assert client.post(f"/addons/b16/lost/{x['id']}/seen", headers=riya).status_code == 400
    s = client.post(f"/addons/b16/lost/{x['id']}/seen", headers=o).json(); assert s["iSaw"] and len(s["seen"]) == 1
    assert client.post(f"/addons/b16/lost/{x['id']}/resolve", headers=o, json={}).status_code == 403
    assert client.post(f"/addons/b16/lost/{x['id']}/seen", headers=u(client, "u2")).status_code == 404
    r = client.post(f"/addons/b16/lost/{x['id']}/resolve", headers=riya, json={"note": "Ankit had it"}).json(); assert r["resolved"] and r["resolution"] == "Ankit had it"
    assert client.post(f"/addons/b16/lost/{x['id']}/resolve", headers=riya, json={}).status_code == 409
    assert client.get("/addons/b16/convs/cv_weekend/lost", headers=o).json() == []
    assert [i["id"] for i in client.get("/addons/b16/convs/cv_weekend/lost?status=resolved", headers=o).json()] == [x["id"]]
    assert client.delete(f"/addons/b16/lost/{x['id']}", headers=o).status_code == 403
    cfg(client, admin, {"lostFoundOpenMax": 1})
    assert client.post("/addons/b16/convs/cv_weekend/lost", headers=riya, json={"kind": "found", "item": "Black wallet"}).status_code == 200
    assert client.post("/addons/b16/convs/cv_weekend/lost", headers=riya, json={"kind": "found", "item": "Red scarf"}).status_code == 429
    assert client.delete(f"/admin/addons/b16/lost/{x['id']}", headers=riya).status_code == 403
    assert client.delete(f"/admin/addons/b16/lost/{x['id']}", headers=admin).status_code == 200
    open_ = client.get("/addons/b16/convs/cv_weekend/lost", headers=riya).json()[0]
    off(client, admin, "lostFound"); assert client.get("/addons/b16/convs/cv_weekend/lost", headers=riya).status_code == 403
    assert client.delete(f"/addons/b16/lost/{open_['id']}", headers=riya).status_code == 403
    assert client.post(f"/addons/b16/lost/{open_['id']}/resolve", headers=riya, json={}).status_code == 403

def test_admin_overview_b16(client, admin, riya):
    r = client.get("/admin/addons/b16", headers=admin).json()
    assert r["module"] == "hush" and r["title"] and len(r["items"]) == 6 and all(i["on"] for i in r["items"])
    assert {i["flag"] for i in r["items"]} == {"addons.hush.recipeSwap", "addons.hush.workoutPair", "addons.hush.packingKits", "addons.hush.moodWeather", "addons.hush.nightQuestion", "addons.hush.lostFound"}
    assert client.get("/admin/addons/b16", headers=riya).status_code == 403
