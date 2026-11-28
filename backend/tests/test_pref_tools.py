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

def test_format_prefs(client, riya):
    assert client.get("/me/format-prefs", headers=riya).json()["timeFormat"] == "auto"
    r = client.put("/me/format-prefs", headers=riya, json={"timeFormat": "24h", "clipboardClearSec": 30}).json()
    assert r["timeFormat"] == "24h" and r["clipboardClearSec"] == 30
    assert client.put("/me/format-prefs", headers=riya, json={"clipboardClearSec": 7}).status_code == 422
    assert client.get("/me/preferences/export", headers=riya).json()["format"]["timeFormat"] == "24h"

def test_a11y_prefs(client, riya):
    r = client.put("/me/a11y-prefs", headers=riya, json={"voiceRate": 1.25, "captionBg": "solid"}).json()
    assert r["voiceRate"] == 1.25 and r["captionBg"] == "solid"
    assert client.put("/me/a11y-prefs", headers=riya, json={"voiceRate": 3}).status_code == 422
    assert client.get("/me/preferences/export", headers=riya).json()["accessibility"]["captionBg"] == "solid"
