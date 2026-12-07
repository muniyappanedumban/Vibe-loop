"""R154 step 2, trips: off by default; a trip of one's own with friends who said yes; the chat's Trip Planner gets dates, places and costs; Glow and Hush apart."""
import pytest
from app import models as M, travel as T, trips as TR
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_travel import on, KOCHI  # noqa: F401


def _friends(a, b):
    with SessionLocal() as db:
        for x, y in ((a, b), (b, a)): db.merge(M.Friend(user_id=x, friend_id=y))
        db.commit()

def _trip(client, h, **k): r = client.post("/travel/trips", headers=h, json={"title": "Kochi", "days": 2, **k}); assert r.status_code == 200, r.text; return r.json()


def test_off_by_default(client, riya):
    assert BASE["features"]["travelTrips"] is False
    assert client.get("/travel/trips", headers=riya).status_code == 403 and client.post("/travel/trips", headers=riya, json={"title": "x"}).status_code == 403
    assert client.get("/travel/trips/places?q=sun", headers=riya).status_code == 403


def test_stops_with_places_dates_and_costs(client, riya, on):
    t = _trip(client, riya, starts="2027-01-30"); d1, p = t["days"][0]["id"], f"/addons/b7/trips/{t['id']}"
    assert t["starts"] == "2027-01-30" and t["convId"] == "" and client.post("/travel/trips", headers=riya, json={"title": "x", "starts": "2027-02-30"}).status_code == 422
    assert [x["id"] for x in client.get("/travel/trips/places?q=sun", headers=riya).json()] == ["n1"]
    t = client.patch(p, headers=riya, json={"op": "addItem", "dayId": d1, "place": "n1", "cost": 250}).json(); i = t["days"][0]["items"][0]
    assert i["title"] == "Sunset View" and i["cost"] == 250 and i["place"]["lat"] == 9.967
    i = client.patch(p, headers=riya, json={"op": "editItem", "itemId": i["id"], "done": True, "note": "Go early"}).json()["days"][0]["items"][0]
    assert (i["title"], i["note"], i["cost"], i["done"]) == ("Sunset View", "Go early", 250, True)
    j = client.patch(p, headers=riya, json={"op": "editItem", "itemId": i["id"], "place": None, "cost": None}).json()["days"][0]["items"][0]; assert not j["place"] and j["cost"] is None and j["done"]
    assert client.patch(p, headers=riya, json={"op": "addItem", "dayId": d1, "place": "nope"}).status_code == 404
    assert client.patch(p, headers=riya, json={"op": "dates", "starts": None}).json()["starts"] is None


def test_only_friends_who_said_yes(client, riya, on):
    f, g = login(client, "u4@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app"); t = _trip(client, riya); tid = t["id"]; one = f"/travel/trips/{tid}"; ppl = one + "/people"
    with SessionLocal() as db:
        for x in db.query(M.Friend).filter(M.Friend.user_id.in_(("usr_riya", "u4", "u5"))): db.delete(x)
        db.commit()
    assert client.post(ppl, headers=riya, json={"userId": "u4"}).status_code == 409                      # not a friend
    _friends("usr_riya", "u4"); _friends("usr_riya", "u5")
    for u in ("u4", "u5"): assert client.post(ppl, headers=riya, json={"userId": u}).status_code == 200
    assert client.get(one, headers=f).status_code == 404 and [x["id"] for x in client.get("/travel/trips", headers=f).json()["asked"]] == [tid]      # asked is not in yet
    assert client.post(one + "/answer", headers=f, json={"yes": True}).status_code == 200 and client.post(one + "/answer", headers=g, json={"yes": False}).status_code == 200
    assert client.get(one, headers=f).json()["mine"] is False and client.get(one, headers=g).status_code == 404
    assert client.post(ppl, headers=riya, json={"userId": "u5"}).status_code == 409                      # a no stays a no
    assert client.post(ppl, headers=f, json={"userId": "u5"}).status_code == 404                         # only the maker asks
    assert client.patch(f"/addons/b7/trips/{tid}", headers=f, json={"op": "addDay"}).status_code == 200 and client.delete(f"/addons/b7/trips/{tid}", headers=f).status_code == 403
    assert client.patch(f"/addons/b7/trips/{tid}", headers=g, json={"op": "addDay"}).status_code == 404
    def asked():
        with SessionLocal() as db: return db.query(M.Notice).filter(M.Notice.user_id == "u4", M.Notice.title.contains("asks you to join a trip")).count()
    n = asked(); assert client.delete(f"{ppl}/u4", headers=riya).status_code == 200 and client.get(one, headers=f).status_code == 404
    assert client.post(ppl, headers=riya, json={"userId": "u4"}).status_code == 200 and asked() == n      # asked again, told once
    assert client.post(one + "/answer", headers=f, json={"yes": True}).status_code == 200
    gone = lambda: client.get(one, headers=f).status_code == 404 and tid not in str(client.get("/travel/trips", headers=riya).json()["asked"]) and not any(x["id"] == tid for x in (client.get("/travel/trips", headers=f).json().get("items") or []))      # noqa: E731
    with SessionLocal() as db: db.query(M.Friend).filter(M.Friend.user_id.in_(("usr_riya", "u4")), M.Friend.friend_id.in_(("usr_riya", "u4"))).delete(); db.commit()
    assert gone(); _friends("usr_riya", "u4"); assert client.get(one, headers=f).status_code == 200      # not friends any more: closed until they are again
    with SessionLocal() as db: db.add(M.Edge(user_id="u4", target="usr_riya", kind="block")); db.commit()
    assert client.get(one, headers=f).status_code == 404 and tid not in str(client.get("/travel/trips", headers=riya).json()["asked"])
    with SessionLocal() as db: db.query(M.Edge).filter_by(user_id="u4", target="usr_riya", kind="block").delete(); db.commit()
    assert client.delete(f"{ppl}/u4", headers=f).status_code == 200 and client.get(one, headers=f).status_code == 404


def test_admin_then_the_person_and_taking_away_always_works(client, riya, admin, on):
    t = _trip(client, riya); p = f"/addons/b7/trips/{t['id']}"
    client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelTrips", "on": False})
    assert client.patch(p, headers=riya, json={"op": "addDay"}).status_code == 403 and client.get("/travel/trips", headers=riya).json()["open"] is False
    client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelTrips", "on": True})
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelTrips", "on": False}).status_code == 200
    try: assert client.patch(p, headers=riya, json={"op": "addDay"}).status_code == 403 and client.delete(p, headers=riya).status_code == 200
    finally: client.put("/admin/travel/switch", headers=admin, json={"key": "travelTrips", "on": True})


def test_a_chats_trip_stays_in_the_chat(client, riya, on):
    with SessionLocal() as db:
        c = M.Conv(title="Gang", group=True, members=["usr_riya", "u4"]); db.add(c); db.commit(); cid = c.id
    t = client.post(f"/addons/b7/convs/{cid}/trips", headers=riya, json={"title": "Hampi", "days": 1}).json(); tid = t["id"]
    assert client.patch(f"/addons/b7/trips/{tid}", headers=riya, json={"op": "dates", "starts": "2027-03-01"}).json()["starts"] == "2027-03-01"
    assert client.get(f"/travel/trips/{tid}", headers=riya).status_code == 404 and tid not in client.get("/travel/trips", headers=riya).text if client.get("/travel/trips", headers=riya).status_code == 200 else True
    client.put("/travel/me", headers=riya, json={"side": "hush", "key": "travelTrips", "on": False})
    assert client.patch(f"/addons/b7/trips/{tid}", headers=riya, json={"op": "dates", "starts": "2027-03-02"}).status_code == 403
    assert client.patch(f"/addons/b7/trips/{tid}", headers=riya, json={"op": "addDay"}).status_code == 200                     # the Trip Planner itself is as before
    client.put("/travel/me", headers=riya, json={"side": "hush", "key": "travelTrips", "on": True})
    with SessionLocal() as db:
        x = db.get(TR.B7Trip, tid); assert TR.may_see(db, db.get(M.User, "u4"), x) and not TR.may_see(db, db.get(M.User, "u5"), x)
