"""R154 steps 3 to 5: area guide, alerts with a source and an end, official links, day plans from the place list. All off by default."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests.test_travel import on, KOCHI  # noqa: F401
from tests.test_trips import _trip


def test_off_by_default(client, riya):
    assert not any(BASE["features"][k] for k in ("travelGuide", "travelAlerts", "travelPlan"))
    for p in ("/travel/guide", "/travel/guide/area?area=Testpur"): assert client.get(p, headers=riya).status_code == 403
    assert client.get("/admin/travel/notes", headers=riya).status_code in (401, 403)


def test_the_guide_shows_only_open_parts(client, riya, on):
    assert {"area": "Testpur", "places": 5} in client.get("/travel/guide", headers=riya).json()["areas"]
    g = lambda **k: client.get("/travel/guide/area", params={"area": "Testpur", **k}, headers=riya)
    d = g().json(); assert {p["key"]: p["places"] for p in d["parts"]} == {"travelSights": 2, "travelStays": 2, "travelFood": 1} and d["items"][-1]["name"] == "Far Hotel" and d["about"]["text"]
    assert [i["name"] for i in g(part="travelStays").json()["items"]] == ["Sea Hotel", "Far Hotel"] and [i["name"] for i in g(q="tea").json()["items"]] == ["Tea Corner"]
    assert g(area="Nowhere").status_code == 404 and g(q="100%").json()["items"] == []
    client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelStays", "on": False})
    assert "travelStays" not in str(g().json()["parts"]) and "Sea Hotel" not in str(g().json()["items"]) and g(part="travelStays").status_code == 403
    client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelStays", "on": True})


def test_alerts_need_a_source_and_an_end(client, riya, admin, on):
    add = lambda **k: client.post("/admin/travel/notes", headers=admin, json={"sort": "alert", "title": "Heavy rain", "url": "https://mausam.imd.gov.in/", "hours": 6, "area": "Testpur", **k})
    assert add(url="").status_code == 422 and add(hours=None).status_code == 422 and add(part="x").status_code == 422
    n = add().json()["items"][0]; link = add(sort="link", title="Railway rooms", part="travelStays", area="", hours=None).json()["items"][0]
    seen = lambda a="Testpur": {x["id"] for x in client.get("/travel/guide/area", params={"area": a}, headers=riya).json()["notes"]}
    assert seen() == {n["id"], link["id"]} and {x["id"] for x in client.get("/travel/guide", headers=riya).json()["notes"]} == {link["id"]}
    with SessionLocal() as db:
        r = db.get(M.KV, ("travel", "notes")); r.value = {"items": [{**x, "until": 1} if x["id"] == n["id"] else x for x in r.value["items"]]}; db.commit()
    assert seen() == {link["id"]}                                                  # an old alert is gone by itself
    assert client.delete(f"/admin/travel/notes?id={link['id']}", headers=admin).status_code == 200 and seen() == set() and client.delete(f"/admin/travel/notes?id={link['id']}", headers=admin).status_code == 404


def test_a_day_plan_fills_only_empty_days(client, riya, on):
    t = _trip(client, riya); p = f"/addons/b7/trips/{t['id']}"; go = lambda a="Testpur": client.post(f"/travel/trips/{t['id']}/plan", headers=riya, json={"area": a})
    client.patch(p, headers=riya, json={"op": "addItem", "dayId": t["days"][0]["id"], "title": "Meet at the station"})
    assert go("Nowhere").status_code == 404
    d = go().json()["days"]; assert [i["title"] for i in d[0]["items"]] == ["Meet at the station"] and {i["title"] for i in d[1]["items"]} == {"Sunset View", "Old Museum", "Tea Corner"}
    assert [i["time"] for i in d[1]["items"]] == sorted(i["time"] for i in d[1]["items"]) and go().status_code == 409
    client.delete(p, headers=riya)


def test_every_travel_switch_works_per_section():
    from app.feature_registry import PAIRED
    from app.travel import KEYS
    assert set(KEYS) <= PAIRED      # a key that isn't there stays closed for everybody, whatever staff choose
