"""R167.14 VibeRooms: an admin list of themes; a group admin applies one and its rules land in the group's own settings. OFF by default."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v5 import set_features

THEME = {"id": "study-hall", "name": "Study hall", "mark": "VL_SEARCH_SEARCH_TOPICS", "colours": {"bg": "#101820", "fg": "#F2AA4C"},
         "rules": {"slowModeSec": 30, "onlyAdminsPost": False, "voiceRoom": True, "stage": True}}


def test_admin_themes_then_a_group_admin_applies_one(client, riya, admin):
    with SessionLocal() as db:
        if not db.get(M.Conv, "cv_vr"): db.add(M.Conv(id="cv_vr", title="Room", group=True, members=["usr_riya", "u1"], created_by="usr_riya"))
        db.commit()
    assert client.put("/admin/vibe-rooms/themes", headers=riya, json={"items": [THEME]}).status_code == 403
    assert client.put("/admin/vibe-rooms/themes", headers=admin, json={"items": [{**THEME, "rules": {"slowModeSec": 7}}]}).status_code == 400
    assert client.put("/admin/vibe-rooms/themes", headers=admin, json={"items": [THEME]}).status_code == 200
    assert client.put("/conv/cv_vr/theme", headers=riya, json={"theme": "study-hall"}).status_code == 404      # OFF
    set_features(client, admin, vibeRooms=True)
    try:
        u1 = login(client, "u1@demo.vibeloop.app")
        assert client.put("/conv/cv_vr/theme", headers=u1, json={"theme": "study-hall"}).status_code == 403      # members can't
        assert client.put("/conv/cv_vr/theme", headers=riya, json={"theme": "nope"}).status_code == 404
        r = client.put("/conv/cv_vr/theme", headers=riya, json={"theme": "study-hall"}).json()
        assert r["applied"]["slowModeSec"] == 30 and r["applied"]["stageDefault"] is True and r["applied"]["voiceRoom"] is None      # voice rooms off: untouched
        g = client.get("/conv/cv_vr/group", headers=u1).json(); assert g["theme"] == "study-hall" and g["slowModeSec"] == 30
        assert client.get("/vibe-rooms/themes", headers=u1).json()["items"][0]["mark"] == "VL_SEARCH_SEARCH_TOPICS"
        assert client.put("/conv/cv_vr/theme", headers=riya, json={"theme": None}).json() == {"theme": None}
    finally:
        set_features(client, admin, vibeRooms=False)
        with SessionLocal() as db:
            if (r := db.get(M.KV, ("vibeRooms", "themes"))): db.delete(r)
            db.commit()
