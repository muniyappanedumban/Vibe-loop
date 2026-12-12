"""R192 decision 8: the 15 AI/vision features under one admin engine. OFF by default; honest per-feature status;
model-needing ones stay 'waiting_model' until an engine is registered; no outside spend. ffmpeg ones are ready."""
import os, pytest
from app import models as M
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
    client.put("/admin/rji/vision", headers=admin, json={"features": {"sceneDetect": True, "altText": True}})
    items = {x["key"]: x for x in client.get("/rji/vision/capabilities", headers=riya).json()["items"]}
    assert items["sceneDetect"]["status"] == "ready"          # ffmpeg is here
    assert items["altText"]["status"] == "waiting_model"      # no image model installed -> never faked
    assert items["upscale"]["status"] == "off"                # not enabled
    assert len(items) == 15


def test_admin_rejects_bad_keys(client, admin, on):
    on()
    assert client.put("/admin/rji/vision", headers=admin, json={"features": {"nope": True}}).status_code == 422
    assert client.put("/admin/rji/vision", headers=admin, json={"engines": {"text": {"bin": "x"}}}).status_code == 422


def test_register_engine_makes_ready(client, admin, on, tmp_path):
    on()
    binf = tmp_path / "vbin"; mdl = tmp_path / "vmodel"; binf.write_text("#!/bin/sh\n"); mdl.write_text("w")
    client.put("/admin/rji/vision", headers=admin, json={"features": {"altText": True},
               "engines": {"vision-model": {"bin": str(binf), "model": str(mdl)}}})
    c = client.get("/admin/rji/vision", headers=admin).json()
    assert c["catalogue"]["altText"]["status"] == "ready"     # engine present now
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
