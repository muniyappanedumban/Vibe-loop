"""R125 look suggestions: at most two of our existing looks, from the clip's light and colour; OFF behind autoLook, for the job and for taking one."""
from app import config
from app.config_resolver import BASE
from app.video_ops import look_of, means, look_cmd


def test_rules_pick_existing_looks_with_a_reason():
    assert look_of(60, 50, 128, 128) == [{"lens": "neon", "why": "dark"}]
    assert look_of(200, 20, 128, 128) == [{"lens": "natural", "why": "bright"}, {"lens": "cinematic", "why": "muted"}]
    assert look_of(120, 50, 110, 140) == [{"lens": "warm", "why": "warm"}]
    assert look_of(120, 50, 140, 110) == [{"lens": "cool", "why": "cool"}]
    assert look_of(120, 50, 128, 130) == [{"lens": "portrait", "why": "balanced"}]
    assert len(look_of(50, 10, 100, 150)) == 2                                    # never more than two


def test_signalstats_are_averaged_and_missing_numbers_are_neutral():
    out = "lavfi.signalstats.YAVG=100\nlavfi.signalstats.SATAVG=20\nlavfi.signalstats.YAVG=60\nlavfi.signalstats.UAVG=120\nlavfi.signalstats.VAVG=136"
    assert means(out) == (80.0, 20.0, 120.0, 136.0) and means("") == (128.0, 40.0, 128.0, 128.0)
    assert "-an" in look_cmd("ffmpeg", "x.mp4") and any("signalstats" in a for a in look_cmd("ffmpeg", "x.mp4"))


def test_off_for_the_job_and_for_taking_a_look(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert BASE["features"]["autoLook"] is False
    with SessionLocal() as db:
        db.merge(M.Post(id="lk_1", author_id="usr_riya", kind="video", text="v", media_kind="video", media_url="/media/x.mp4", lens="warm",
                        edit={"recipe": {"look": "warm", "strength": 0.6}})); db.commit()
    monkeypatch.setitem(BASE["features"], "videoTimeline", True); monkeypatch.setitem(BASE["features"], "autoEdits", True)
    assert client.post("/posts/lk_1/suggest", headers=riya, json={"kind": "look"}).status_code == 403
    assert client.patch("/posts/lk_1", headers=riya, json={"lens": "cool"}).status_code == 403
    monkeypatch.setitem(BASE["features"], "autoLook", True)
    assert client.patch("/posts/lk_1", headers=riya, json={"lens": "Cool!"}).status_code == 422          # only a plain look name
    assert client.patch("/posts/lk_1", headers=riya, json={"lens": "madeup"}).status_code == 400         # only a look the apps can draw (v2common.LENS_KEYS)
    assert client.patch("/posts/lk_1", headers=riya, json={"lens": "cool"}).status_code == 200
    with SessionLocal() as db:
        p = db.get(M.Post, "lk_1"); assert p.lens == "cool" and p.edit["recipe"] == {"look": "cool", "strength": 0.6}   # the recipe follows the lens
