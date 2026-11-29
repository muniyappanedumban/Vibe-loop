"""EM-02-031: scheduled feature switches — on/off in a window, per zone, validated, shown in /app-config."""
from app import models as M
from app import feature_schedule as FS


def test_schedule_window_zone_and_validation(client, admin, riya):
    now = M.now_ms(); h = 3_600_000
    assert client.put("/admin/feature-schedules", headers=riya, json=[]).status_code == 403
    assert client.put("/admin/feature-schedules", headers=admin, json=[{"key": "x", "feature": "noSuchThing", "on": False, "startAt": now}]).status_code == 400
    assert client.put("/admin/feature-schedules", headers=admin, json=[{"key": "x", "feature": "polls", "on": False, "startAt": now, "endAt": now - 1}]).status_code == 400
    ok = [{"key": "polls-off", "feature": "polls", "on": False, "startAt": now - h, "endAt": now + h, "note": "maintenance"}]
    assert client.put("/admin/feature-schedules", headers=admin, json=ok).status_code == 200
    cfg = client.get("/app-config").json()
    assert cfg["features"]["polls"] is False and cfg["scheduledFeatures"][0]["feature"] == "polls"
    base = {"features": {"polls": True}}
    assert FS.apply(base, ok, "IN-SOUTH", now + 2 * h) is base                       # ended → layered value back
    zoned = [{**ok[0], "zones": ["IN-NORTH"]}]
    assert FS.apply(base, zoned, "IN-SOUTH", now)["features"]["polls"] is True
    assert FS.apply(base, zoned, "IN-NORTH", now)["features"]["polls"] is False
    assert base == {"features": {"polls": True}}                                       # cached config never mutated
