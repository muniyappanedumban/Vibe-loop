"""Simple LoopVib: where each tool is offered (Home, Tools, not listed)."""
from app.simple_places import ITEMS, DEFAULT

def put(client, h, places, was=DEFAULT, reason="simple home"): return client.put("/admin/simple/places", headers=h, json={"places": places, "was": was, "reason": reason})
def mine(client, h): return client.get("/app-config", headers=h).json()["simple"]

def test_every_item_starts_under_tools_and_only_staff_change_it(client, admin, riya):
    assert client.get("/admin/simple/places", headers=riya).status_code == 403 and put(client, riya, DEFAULT).status_code == 403
    items = client.get("/admin/simple/places", headers=admin).json()["items"]
    assert [i["id"] for i in items] == list(ITEMS) and {i["place"] for i in items} == {"tools"}
    s = mine(client, riya); on = [i["id"] for i in items if i["on"]]
    assert s["home"] is None and s["tools"] == on and "creator" in on      # an item whose switch is off is not offered

def test_one_item_on_home_hidden_leaves_the_list_and_it_is_recorded(client, admin, riya):
    new = {**DEFAULT, "creator": "home", "insights": "hidden"}
    assert put(client, admin, {**new, "lessons": "home"}).status_code == 422      # one item on Home, never two
    assert put(client, admin, {"creator": "home"}).status_code == 422 and put(client, admin, {**DEFAULT, "nosuch": "tools"}).status_code == 422
    assert put(client, admin, {**DEFAULT, "creator": "front"}).status_code == 422 and put(client, admin, new, reason="x").status_code == 422
    r = put(client, admin, new); assert r.status_code == 200, r.text
    s = mine(client, riya); assert s["home"] == "creator" and "creator" not in s["tools"] and "insights" not in s["tools"] and "lessons" in s["tools"]
    assert put(client, admin, DEFAULT).status_code == 409      # changed since the page was loaded
    assert "Creator tools: tools → home" in client.get("/admin/audit", headers=admin).text
    assert put(client, admin, DEFAULT, was=new).status_code == 200 and mine(client, riya) == {"home": None, "tools": [i for i in mine(client, riya)["tools"]]} and mine(client, riya)["home"] is None

def test_a_place_never_turns_a_feature_on(client, admin, riya):
    off = [i["id"] for i in client.get("/admin/simple/places", headers=admin).json()["items"] if not i["on"]]
    if not off: return
    assert put(client, admin, {**DEFAULT, off[0]: "home"}).status_code == 200
    s = mine(client, riya); assert s["home"] is None and off[0] not in s["tools"]
