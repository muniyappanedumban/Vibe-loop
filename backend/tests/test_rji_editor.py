"""R192 RAJI editor catalogue: 20+ categories mapped to existing tools, honest waiting rows, script → timeline plan saved through video_edit."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES
from app.rji_editor import CATS, WAITING

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", *ENGINES, "rjiEditor", "videoTimeline"): monkeypatch.setitem(BASE["features"], k, True)

def test_catalogue_is_honest(client, riya, admin, on):
    assert len(CATS) >= 20 and WAITING <= set(CATS)
    e = client.get("/rji/studio/edits", headers=riya); assert e.status_code == 200, e.text; e = e.json()
    by = {x["id"]: x for x in e["items"]}; assert e["count"] >= 20
    assert by["lipsync"]["ready"] is False and "not available yet" in by["lipsync"]["why"] and by["script"]["ready"] and by["music"]["allowed"]
    assert by["dub"]["allowed"] is False                                                                  # plus and up
    assert client.put("/admin/rji/editor", headers=admin, json={"cats": {"music": {"on": False}, "script": {"tier": "pro"}}}).status_code == 200
    by = {x["id"]: x for x in client.get("/rji/studio/edits", headers=riya).json()["items"]}; assert by["music"]["ready"] is False and by["script"]["allowed"] is False
    assert client.post("/rji/studio/plan-edit", headers=riya, json={"script": "Namaste doston. Aaj hum LoopVib ke naye features dekhte hain. Chaliye shuru karte hain."}).status_code == 402
    assert client.put("/admin/rji/editor", headers=admin, json={"cats": {"nope": {"on": True}}}).status_code == 422
    assert client.put("/admin/rji/editor", headers=admin, json={"cats": {"music": {"on": "false"}}}).status_code == 422                 # a string is not a switch

def test_script_becomes_a_timeline_and_is_saved_on_my_video(client, riya, on):
    with SessionLocal() as db:
        db.merge(M.Post(id="vp_rji", author_id="usr_riya", kind="video", text="v", media_kind="video", media_url="/media/x.mp4")); db.commit()
        db.add(M.MediaFile(id="rjimusic1", owner_id="usr_riya", mime="audio/mpeg", size=10, kind="audio", scan_status="clean", name="bgm.mp3")); db.commit()
    body = {"script": "Namaste doston. Aaj hum LoopVib ke naye features dekhte hain. Chaliye shuru karte hain.", "durationSec": 12, "musicUrl": "/media/rjimusic1.mp3", "style": "reel"}
    r = client.post("/rji/studio/plan-edit", headers=riya, json=body); assert r.status_code == 200, r.text; p = r.json()
    caps = next(t for t in p["tracks"] if t["kind"] == "captions")["items"]; assert len(caps) == 3 and caps[0]["at"] == 0 and caps[-1]["until"] <= 12 and all(c["until"] > c["at"] for c in caps)
    assert p["lang"] == "hi-Latn" and next(t for t in p["tracks"] if t["kind"] == "music")["items"][0]["duck"] is True and len(p["shots"]) == 5
    assert client.post("/rji/studio/plan-edit", headers=riya, json={**body, "musicUrl": "/media/rjiphoto1.jpg"}).status_code == 404     # not an own audio file
    s = client.post("/rji/studio/plan-edit", headers=riya, json={**body, "postId": "vp_rji", "apply": True}); assert s.status_code == 200, s.text
    doc = client.get("/posts/vp_rji/timeline", headers=riya).json(); assert doc["version"] == 1 and {t["kind"] for t in doc["tracks"]} >= {"captions", "music"}
