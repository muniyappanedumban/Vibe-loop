"""R186 Learn Route: saved, planner, map point and the public category names. Each has its own switch, OFF; all are asked on the server."""
from tests.test_trust_safety import cfg
from tests.test_app_family import second_staff
from tests.test_learn_route import ALL, APP, WHY, _setup, _place
from tests.test_shared_moods import _card
from tests.test_v6 import u

MORE = {**ALL, "learnRouteSaved": True, "learnRoutePlanner": True, "learnRouteMap": True, "learnRouteLanding": True}


_other = {}


def _verified(client, admin, cat, **kw):
    lid = _place(client, admin, cat, **kw); other = _other.get(id(client)) or _other.setdefault(id(client), second_staff(client))
    assert client.post(f"/admin/learn-route/listings/{lid}/verify", headers=other, json=WHY).status_code == 200
    return lid


def test_saved_needs_its_switch_and_keeps_only_what_is_still_shown(client, admin, riya):
    cats = _setup(client, admin); h = {**riya, **APP}; lid = _verified(client, admin, cats["Coaching Centres"])
    cfg(client, admin, {"features": ALL})
    assert client.get("/learn-route/saved", headers=h).status_code == 404                           # part switch off
    assert client.put(f"/learn-route/saved/{lid}", headers=h).status_code == 404
    cfg(client, admin, {"features": MORE})
    assert client.put("/learn-route/saved/lr_nothere", headers=h).status_code == 404                 # only a listing the person can see
    assert client.put(f"/learn-route/saved/{lid}", headers=h).json() == {"saved": True}
    assert client.put(f"/learn-route/saved/{lid}", headers=h).json() == {"saved": True}              # twice is once
    assert [x["id"] for x in client.get("/learn-route/saved", headers=h).json()["items"]] == [lid]
    assert client.post(f"/admin/learn-route/listings/{lid}/archive", headers=admin, json=WHY).status_code == 200
    assert client.get("/learn-route/saved", headers=h).json()["items"] == []                         # archived: drops out, no dead card
    gone = client.delete(f"/learn-route/saved/{lid}", headers=h); assert gone.json() == {"saved": False}


def test_plan_takes_places_only_and_gives_one_link_while_navigation_is_on(client, admin, riya):
    cats = _setup(client, admin); h = {**riya, **APP}
    a = _verified(client, admin, cats["Coaching Centres"]); b = _verified(client, admin, cats["Coaching Centres"], name="Second Hall", address="4 Other Road, Test Nagar, Bengaluru 560002")
    cfg(client, admin, {"features": ALL})
    assert client.get("/learn-route/plan", headers=h).status_code == 404
    cfg(client, admin, {"features": MORE})
    r = client.put("/learn-route/plan", headers=h, json={"stops": [b, a, b]}); assert r.status_code == 200, r.text
    assert [s["id"] for s in r.json()["stops"]] == [b, a]                                            # the person's order, no repeats
    assert r.json()["route"].startswith("https://www.google.com/maps/dir/?api=1&destination=12%20Test%20Road") and "waypoints=4%20Other%20Road" in r.json()["route"]
    assert "distance" not in r.text and "minutes" not in r.text                                      # nothing measured, nothing claimed
    assert client.put("/learn-route/plan", headers=h, json={"stops": ["lr_nothere"]}).status_code == 404
    assert client.put("/learn-route/plan", headers=h, json={"stops": [a] * 11}).status_code == 422
    cfg(client, admin, {"features": {**MORE, "learnRouteNavigate": False}})
    assert "route" not in client.get("/learn-route/plan", headers=h).json()                          # no link while navigation is off


def test_map_point_is_optional_inside_india_and_shown_only_while_its_switch_is_on(client, admin, riya):
    cats = _setup(client, admin); h = {**riya, **APP}; c = cats["Coaching Centres"]
    base = {"category": c, "kind": "physical", "name": "Hall", "address": "12 Test Road, Test Nagar, Bengaluru 560001", "price": "paid", "published": True, **WHY}
    assert client.post("/admin/learn-route/listings", headers=admin, json={**base, "lat": 12.97}).status_code == 400            # both or none
    assert client.post("/admin/learn-route/listings", headers=admin, json={**base, "lat": 51.5, "lng": -0.12}).status_code == 400   # not in India
    lid = _verified(client, admin, c, lat=12.9716, lng=77.5946)
    cfg(client, admin, {"features": ALL})
    assert "point" not in client.get(f"/learn-route/listings/{lid}", headers=h).json()
    cfg(client, admin, {"features": MORE})
    assert client.get(f"/learn-route/listings/{lid}", headers=h).json()["point"] == {"lat": 12.9716, "lng": 77.5946}


def test_public_names_need_the_master_and_the_landing_switch(client, admin):
    _setup(client, admin)
    assert client.get("/public/learn-route/categories").status_code == 404
    cfg(client, admin, {"features": {**ALL, "learnRouteLanding": False}}); assert client.get("/public/learn-route/categories").status_code == 404
    cfg(client, admin, {"features": MORE})
    r = client.get("/public/learn-route/categories").json()
    assert [c["name"] for c in r["items"]] == ["Coaching Centres", "Online Courses"] and set(r["items"][0]) == {"id", "name"}


def _notes(client, h, lid=None):
    return [n for n in (lambda j: j if isinstance(j, list) else j.get("items") or j.get("notices") or [])(client.get("/notices", headers=h).json()) if n.get("kind") == "learn"]


def test_a_listing_is_shared_into_a_chat_only_while_its_switch_is_on_and_the_card_is_asked_anew(client, admin, riya):
    a1 = u(client, "u1")
    cats = _setup(client, admin); lid = _verified(client, admin, cats["Coaching Centres"]); sent = {"convId": "cv_u1", "type": "learn", "id": lid, "note": "look"}
    cfg(client, admin, {"features": MORE})
    assert client.post("/bridge/share", headers=riya, json=sent).status_code == 403                                  # part switch off
    assert "share" not in client.get(f"/learn-route/listings/{lid}", headers={**riya, **APP}).json()
    cfg(client, admin, {"features": {**MORE, "learnRouteHush": True}})
    assert client.get(f"/learn-route/listings/{lid}", headers={**riya, **APP}).json()["share"] is True
    assert client.post("/bridge/share", headers=riya, json={**sent, "id": "lr_nothere"}).status_code == 404
    pending = _place(client, admin, cats["Coaching Centres"], name="Not checked yet")
    assert client.post("/bridge/share", headers=riya, json={**sent, "id": pending}).status_code == 404               # never one staff have not checked
    r = client.post("/bridge/share", headers=riya, json=sent); assert r.status_code == 200, r.text
    assert r.json()["ref"]["type"] == "learn" and r.json()["text"] == "look" and set(r.json()["ref"]) == {"type", "id", "title", "hue"}      # no address, no link
    card = lambda h: _card(client, h, r.json()["id"])
    name = r.json()["ref"]["title"]; assert card(a1)["title"] == name
    client.post(f"/admin/learn-route/listings/{lid}/archive", headers=admin, json=WHY)
    assert card(a1)["gone"] is True and name not in str(card(a1)) and card(riya)["gone"] is True                      # taken off: the name goes too


def test_people_who_saved_a_listing_hear_when_it_changes_or_goes(client, admin, riya):
    a1 = u(client, "u1")
    cats = _setup(client, admin); h = {**riya, **APP}; lid = _verified(client, admin, cats["Coaching Centres"]); other = _other[id(client)]
    cfg(client, admin, {"features": MORE}); client.put(f"/learn-route/saved/{lid}", headers=h)
    act = lambda what, who=admin: client.post(f"/admin/learn-route/listings/{lid}/{what}", headers=who, json=WHY)
    act("archive"); assert _notes(client, riya) == []                                                                 # switch off: nothing
    act("restore"); cfg(client, admin, {"features": {**MORE, "learnRouteNotify": True}}); assert act("verify", other).status_code == 200
    got = _notes(client, riya); assert len(got) == 1 and got[0]["route"] == "LearnRouteDetail" and got[0]["params"] == {"id": lid}, got
    assert _notes(client, a1) == []                                                                                   # somebody who did not save it
    act("archive"); got = _notes(client, riya)
    assert len(got) == 1 and "no longer" in got[0]["title"] and got[0]["route"] == "LearnRouteHome"                   # one line, the newest news
    client.delete(f"/learn-route/saved/{lid}", headers=h); act("restore"); act("verify", other)
    assert "no longer" in _notes(client, riya)[0]["title"]                                                            # not saved any more: not told again
