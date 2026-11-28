"""CAT10K M098/M100: autoplay, preference export, reset notifications."""
from app import catalog10k as K
from app.db import SessionLocal

def test_media_prefs_export_and_reset(client, riya):
    assert client.get("/me/media-prefs", headers=riya).json()["autoplay"] == "wifi"
    assert client.put("/me/media-prefs", headers=riya, json={"autoplay": "never"}).json()["autoplay"] == "never"
    client.put("/me/push-prefs", headers=riya, json={"social": False})
    e = client.get("/me/preferences/export", headers=riya).json()
    assert e["media"]["autoplay"] == "never" and e["notifications"]["push"]["social"] is False and "contentPreferences" in e
    r = client.post("/me/notifications/reset", headers=riya).json()
    assert r["categories"]["social"] is True and r["quietHours"] == {"on": False}
    assert client.get("/me/media-prefs", headers=riya).json()["autoplay"] == "never"   # reset doesn't touch media prefs

def test_switch_off(client, riya):
    with SessionLocal() as db:
        st = K.state(db); K.set_switch(st, "M098.A06", "glow", False); K.save(db, st); db.commit()
    assert client.put("/me/media-prefs", headers=riya, json={"autoplay": "always"}).status_code == 403
    assert client.get("/me/media-prefs", headers=riya).json()["available"]["autoplay"] is False
