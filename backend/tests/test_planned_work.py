"""Planned maintenance (plannedWork, OFF): the app, a part or a feature, between two times, everywhere or in some zones; back by itself."""
from app import models as M, planned_work as PW, service_status as SS
from tests.test_shop_ads import sw  # noqa: F401
URL, H = "/admin/planned-work", 3_600_000
def row(**k): now = M.now_ms(); return {"key": "w1", "what": "app", "title": "Short pause", "body": "Back soon", "startAt": now - H, "endAt": now + H, "zones": [], **k}
def put(client, h, *rows): return client.put(URL, headers=h, json=list(rows))

def test_off_changes_nothing_and_only_staff(client, admin, riya):
    assert put(client, riya, row()).status_code == 403 and client.get(URL, headers=riya).status_code == 403
    assert put(client, admin, row()).status_code == 200 and client.get(URL, headers=admin).json()["on"] is False
    assert client.get("/me", headers=riya).status_code == 200 and "plannedWork" not in client.get("/app-config", headers=riya).json()
    put(client, admin)

def test_wrong_rows_are_refused(client, admin):
    now = M.now_ms(); zone = client.get(URL, headers=admin).json()["zones"]
    for bad in (row(what="nope"), row(what="speakUp"), row(what="walkHome"), row(what="area:safe"), row(what="plannedWork"), row(endAt=now - 2 * H), row(startAt=now - 3 * H, endAt=now - H), row(endAt=now + 9 * 24 * H), row(zones=["IN-NOWHERE"]), row(title="x"), {**row(), "more": 1}):
        assert put(client, admin, bad).status_code in (400, 422), bad
    assert put(client, admin, row(), row()).status_code == 400 and client.get(URL, headers=admin).json()["items"] == [] and zone

def test_app_pauses_for_people_not_for_staff_and_comes_back(client, admin, riya, sw):      # noqa: F811
    sw("plannedWork"); assert put(client, admin, row()).status_code == 200
    r = client.get("/me", headers=riya); assert r.status_code == 503 and r.json()["detail"].startswith("Short pause. Back soon") and r.headers["retry-after"]
    assert client.get("/app-config", headers=riya).status_code == 200 and client.get("/admin/planned-work", headers=admin).status_code == 200
    SS._cache.update(at=0.0, v=None); s = client.get("/status/public").json(); assert s["overall"] == "maintenance" and [n["title"] for n in s["notices"] if n.get("planned")] == ["Short pause"]
    assert put(client, admin).status_code == 200 and client.get("/me", headers=riya).status_code == 200
    assert client.get("/status/public").json()["overall"] != "maintenance"

def test_a_feature_a_part_and_the_note_before(client, admin, riya, sw):      # noqa: F811
    sw("plannedWork"); now = M.now_ms(); sw("polls")
    assert put(client, admin, row(what="polls"), row(key="w2", what="area:day", title="My Day rests", startAt=now + H, endAt=now + 2 * H), row(key="w3", title="Far away", startAt=now + 60 * H, endAt=now + 61 * H)).status_code == 200
    c = client.get("/app-config", headers=riya).json(); assert c["featureModes"].get("polls") == "maintenance" and c["features"]["polls"] is True and c["areas"]["day"] is True
    assert [(w["title"], w["app"]) for w in c["plannedWork"]] == [("Short pause", False), ("My Day rests", False)]      # not yet the far one
    assert client.get("/me", headers=riya).status_code == 200; put(client, admin)

def test_zone_time_and_what_is_off_stays_off(monkeypatch):
    now = 10**12; cfg = {"features": {"plannedWork": True}, "areas": {}, "access": {}}; w = {**row(), "startAt": now, "endAt": now + H}
    assert PW.apply(cfg, [w], {}, "IN-SOUTH", now + H) == (cfg, {})      # over: as before
    assert "access" in PW.apply(cfg, [w], {}, "IN-SOUTH", now)[0] and PW.apply(cfg, [w], {}, "IN-SOUTH", now)[0]["access"]["maintenance"] is True
    assert PW.apply(cfg, [{**w, "zones": ["IN-NORTH"]}], {}, "IN-SOUTH", now) == (cfg, {})
    c, m = PW.apply(cfg, [{**w, "what": "polls"}, {**w, "what": "area:day"}, {**w, "what": "area:safe"}, {**w, "what": "speakUp"}], {"polls": {"mode": "off"}}, "", now)
    assert m == {"polls": {"mode": "off"}} and c["areas"] == {"day": False} and cfg == {"features": {"plannedWork": True}, "areas": {}, "access": {}}
