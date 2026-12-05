"""R171 Status with a song (features.moodSong OFF): a Mood carries one active Sound; only its author sets it; gone songs stop showing."""
import pytest
from app.config_resolver import BASE
from app.cache import cache
from app.db import SessionLocal
from app import models as M
from tests.test_sounds import _audio, _no_upload_review  # noqa: F401
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "moodSong", True); cache.clear(); yield; cache.clear()


def _mood_and_sound(client, riya):
    snd = client.post("/sounds", headers=riya, json={"mediaUrl": _audio("sndms1"), "title": "Chai Beat"}).json()["id"]
    st = client.post("/status", headers=riya, json={"kind": "text", "text": "chai time"}).json()["id"]
    return st, snd


def test_off(client, riya):
    st, snd = _mood_and_sound(client, riya)
    assert client.put(f"/status/{st}/song", headers=riya, json={"soundId": snd}).status_code == 404
    assert client.put(f"/status/{st}/song", headers=riya, json={"soundId": None}).status_code == 200      # taking it off always works


def test_song_on_a_mood(client, riya, on):
    st, snd = _mood_and_sound(client, riya)
    assert client.put(f"/status/{st}/song", headers=u(client, "u1"), json={"soundId": snd}).status_code == 404      # not their Mood
    assert client.put(f"/status/{st}/song", headers=riya, json={"soundId": "snd_nope"}).status_code == 404
    r = client.put(f"/status/{st}/song", headers=riya, json={"soundId": snd}); assert r.status_code == 200 and r.json()["song"]["title"] == "Chai Beat"
    with SessionLocal() as db:
        from app.routes_chat import status_json
        assert status_json(db, db.get(M.Status, st), db.get(M.User, "usr_riya"))["song"]["id"] == snd
        from app.models_sounds import Sound
        db.get(Sound, snd).status = "hidden"; db.commit(); db.info.pop("moodsong", None)
        assert status_json(db, db.get(M.Status, st), db.get(M.User, "usr_riya"))["song"] is None      # taken down: it stops showing
