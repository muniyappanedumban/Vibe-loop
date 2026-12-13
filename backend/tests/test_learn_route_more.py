"""R186 Learn Route: saved, planner, map point and the public category names. Each has its own switch, OFF; all are asked on the server."""
from tests.test_trust_safety import cfg
from tests.test_app_family import second_staff
from tests.test_learn_route import ALL, APP, WHY, _setup, _place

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
