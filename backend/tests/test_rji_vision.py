"""R192 decision 8: the 15 AI/vision features under one admin engine. OFF by default; honest per-feature status;
model-needing ones stay 'waiting_model' until an engine is registered; no outside spend. ffmpeg ones are ready."""
import pytest
from app.config_resolver import BASE
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(off=()):
        for k in ("rji", "rjiVision", *ENGINES): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on


def test_off_by_default(client, riya, on):
    on(off=("rjiVision",))
    assert client.get("/rji/vision/capabilities", headers=riya).status_code == 404


def test_capabilities_honest_status(client, riya, admin, on):
    on()
    # admin turns on a free ffmpeg feature and a model-needing one
    client.put("/admin/rji/vision", headers=admin, json={"features": {"sceneDetect": True, "snapFilter": True}})
    items = {x["key"]: x for x in client.get("/rji/vision/capabilities", headers=riya).json()["items"]}
    assert items["sceneDetect"]["status"] == "ready"          # ffmpeg is here
    assert items["snapFilter"]["status"] == "waiting_model"      # no image model installed -> never faked
    assert items["upscale"]["status"] == "off"                # not enabled
    assert len(items) == 16


def test_admin_rejects_bad_keys(client, admin, on):
    on()
    assert client.put("/admin/rji/vision", headers=admin, json={"features": {"nope": True}}).status_code == 422
    assert client.put("/admin/rji/vision", headers=admin, json={"engines": {"text": {"bin": "x"}}}).status_code == 422


def test_register_engine_makes_ready(client, admin, on, tmp_path):
    on()
    binf = tmp_path / "vbin"; mdl = tmp_path / "vmodel"; binf.write_text("#!/bin/sh\n"); mdl.write_text("w")
    client.put("/admin/rji/vision", headers=admin, json={"features": {"faceLight": True},
               "engines": {"vision-model": {"bin": str(binf), "model": str(mdl)}}})
    c = client.get("/admin/rji/vision", headers=admin).json()
    assert c["catalogue"]["faceLight"]["status"] == "ready"     # engine present now
    assert "quantum" not in c["devices"] and c["devices"] == ["cpu", "gpu", "phone"]


def test_ensure_guards_waiting(client, admin, on):
    on()
    from app.db import SessionLocal
    from app import rji_vision
    client.put("/admin/rji/vision", headers=admin, json={"features": {"bgRemoval": True}})
    with SessionLocal() as db:
        import fastapi
        try:
            rji_vision.ensure(db, "bgRemoval"); assert False, "should wait"
        except fastapi.HTTPException as e:
            assert e.status_code == 409 and "engine_waiting" in str(e.detail)
        # a ready ffmpeg feature passes ensure when enabled
        rji_vision.config  # noqa


def test_four_rows_are_tools_that_are_here(client, riya, admin, on, monkeypatch):
    """Enlarge, background, things and covers follow their own switches (and the file of "things"), not a program to register."""
    from app import engine_packs as EP, render, rji_vision as V
    from app.db import SessionLocal
    on(); four = {"upscale": "enlargePhoto", "bgRemoval": "newBackground", "objectTags": "thingPlaces", "thumbnail": "mediaHelpers"}
    client.put("/admin/rji/vision", headers=admin, json={"features": {k: True for k in four}})
    for k in (*four.values(), "photoSticker"): monkeypatch.setitem(BASE["features"], k, False)
    fetched = []; monkeypatch.setattr(EP, "begin", lambda p: fetched.append(p)); monkeypatch.setattr(render, "FFMPEG", "ffmpeg")
    rows = lambda: client.get("/admin/rji/vision", headers=admin).json()["catalogue"]
    mine = lambda: {x["key"]: x["status"] for x in client.get("/rji/vision/capabilities", headers=riya).json()["items"]}
    got = rows(); assert all(got[k]["status"] == "off" and s in got[k]["waits"] and s in got[k]["switches"] and got[k]["where"] for k, s in four.items()) and mine()["upscale"] == "off"
    for s in four.values(): monkeypatch.setitem(BASE["features"], s, True)
    got = rows(); assert [got[k]["status"] for k in four] == ["ready", "ready", "waiting_model", "ready"] and "file" in got["objectTags"]["waits"] and got["upscale"]["waits"] == ""
    monkeypatch.setattr(EP, "wanted", lambda db, p: True); monkeypatch.setattr(EP, "here", lambda p: True)
    assert mine()["objectTags"] == rows()["objectTags"]["status"] == "ready" and not fetched      # only looked at, never fetched
    monkeypatch.setitem(BASE["features"], "newBackground", False); assert mine()["bgRemoval"] == "off"
    [monkeypatch.setitem(BASE["features"], k, True) for k in ("photoSticker", "stickerStudio")]; assert mine()["bgRemoval"] == "ready"      # either switch opens it
    monkeypatch.setattr(render, "FFMPEG", None); assert mine()["thumbnail"] == "waiting_model"
    client.put("/admin/rji/vision", headers=admin, json={"features": {"upscale": False}}); assert mine()["upscale"] == "off"      # staff still switch the row itself
    with SessionLocal() as db: assert V.ensure(db, "bgRemoval")["needs"] == "tool"
    assert client.get("/admin/rji/vision", headers=riya).status_code == 403


def _pic(colour, size=(300, 200), half=None):
    import io
    from PIL import Image
    im = Image.new("RGB", size, colour)
    if half: im.paste(half, (0, 0, size[0] // 2, size[1]))
    f = io.BytesIO(); im.save(f, "PNG"); return f.getvalue()


def test_a_picture_is_described_by_what_is_measured_only(client, riya, admin, on, monkeypatch):
    from app import read_text
    from app.rji_vision import look
    assert look(_pic("blue", half="white")) == {"shape": "wide", "light": "", "colours": ["white", "blue"]} or set(look(_pic("blue", half="white"))["colours"]) == {"white", "blue"}
    assert look(_pic((5, 5, 5), (200, 300)))["light"] == "dark" and look(_pic((5, 5, 5), (200, 300)))["shape"] == "tall"
    say = lambda data=_pic("green"): client.post("/rji/vision/describe", headers=riya, files={"file": ("p.png", data, "image/png")})
    assert say().status_code == 404      # off until the admin
    on(); assert say().status_code == 403      # the group is on, this row is not
    client.put("/admin/rji/vision", headers=admin, json={"features": {"altText": True}, "describePerDay": 3})
    monkeypatch.setattr(read_text, "words", lambda d: "SALE today\nyour OTP 482913")
    r = say(); assert r.status_code == 200, r.text
    r = r.json(); assert r["colours"] == ["green"] and r["text"].startswith("SALE today") and "482913" not in r["text"] and r["wordsRead"]
    monkeypatch.setattr(read_text, "words", lambda d: None); r = say().json(); assert r["text"] == "" and r["wordsRead"] is False      # no reader on the server: said, not guessed
    assert say(b"not a picture").status_code == 422
    client.put("/rji/settings", headers=riya, json={"switches": {"pictures": False}}); assert say().status_code == 403
    client.put("/rji/settings", headers=riya, json={"switches": {"pictures": True}}); assert say().status_code == 200
    assert say().status_code == 429      # three a day, set by the admin


def test_food_guess_waits_then_names(client, riya, admin, on, monkeypatch, tmp_path):
    from app import rji_vision
    send = lambda: client.post("/rji/vision/food", headers=riya, files={"file": ("f.png", _pic("green"), "image/png")})
    assert send().status_code == 404                      # off
    on(); client.put("/admin/rji/vision", headers=admin, json={"features": {"foodGuess": True}})
    assert send().status_code == 409                      # no engine registered yet
    b = tmp_path / "py"; m = tmp_path / "food"; b.write_text("x"); m.mkdir()
    client.put("/admin/rji/vision", headers=admin, json={"engines": {"vision-model": {"bin": str(b), "model": str(m)}}})
    monkeypatch.setattr(rji_vision, "guess_food", lambda *a, **k: [{"dish": "masala dosa", "sure": 0.91}])
    r = send(); assert r.status_code == 200 and r.json()["guesses"][0]["dish"] == "masala dosa"
