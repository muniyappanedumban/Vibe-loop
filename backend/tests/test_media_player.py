"""The media player everywhere: OFF = today's app, parts need their main switches, the admin's limits, RAJI only offers."""
import pytest
from app import config, media_player as MP
from app.config_resolver import BASE

STD = MP.Limits().model_dump()

def switch(m, *keys):
    from app.cache import cache
    m.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in keys: m.setitem(BASE["features"], k, True)
    cache.clear()

def mine(client, h): return client.get("/app-config", headers=h).json()["player"]
def put(client, h, new, was=STD, reason="player limits"): return client.put("/admin/player/limits", headers=h, json={"limits": new, "was": was, "reason": reason})

def test_off_by_default_and_parts_wait_for_their_main_switch(client, riya, monkeypatch):
    assert all(BASE["features"][k] is False for k in (MP.MAIN, *MP.PARTS.values())) and mine(client, riya) is None
    switch(monkeypatch, "playerBackground", "playerCalls"); assert mine(client, riya) is None
    switch(monkeypatch, MP.MAIN); assert mine(client, riya) is None      # the player alone is today's player
    switch(monkeypatch, "playerEverywhere"); p = mine(client, riya)
    assert p["background"] is True and p["calls"] is True and p["window"] is False and p["limits"] == STD

def test_videos_clean_picture_needs_the_player(client, riya, monkeypatch):
    switch(monkeypatch, "videosClean", "videosTapPause"); assert mine(client, riya) is None
    switch(monkeypatch, MP.MAIN, "playerEverywhere"); p = mine(client, riya); assert p["clean"] is True and p["tapPause"] is True and p["limits"]["hideSec"] == 2

def test_the_limits_are_checked_and_recorded(client, admin, riya):
    assert client.get("/admin/player/limits", headers=riya).status_code == 403 and put(client, riya, STD).status_code == 403
    new = {"maxHeight": 720, "resumeDays": 30, "hideSec": 3}
    assert put(client, admin, {**STD, "hideSec": 0}).status_code == 422 and put(client, admin, {**STD, "hideSec": 11}).status_code == 422
    assert put(client, admin, {**STD, "maxHeight": 999}).status_code == 422 and put(client, admin, new, reason="x").status_code == 422
    assert put(client, admin, new).status_code == 200 and "maxHeight: 1080 → 720" in client.get("/admin/audit", headers=admin).text
    assert put(client, admin, STD).status_code == 409 and put(client, admin, STD, was=new).status_code == 200
    assert MP._read({"maxHeight": 5}) == MP._read(None) == STD

def test_raji_offers_only_with_every_switch(client, riya, monkeypatch):
    from app import models as M
    from app.db import SessionLocal
    def ask(t):
        with SessionLocal() as db: return MP.raji_ask(db, db.get(M.User, "usr_riya"), t)      # a session remembers the switches it read
    assert ask("more bass") is None
    switch(monkeypatch, MP.MAIN, "playerEverywhere"); assert ask("more bass") is None
    switch(monkeypatch, "playerRaji")
    assert ask("more bass")["player"] == {"tone": "bass"} and ask("stop after 30 minutes")["player"] == {"stopIn": 30}
    assert [ask(t)["player"]["do"] for t in ("open player settings", "show the equalizer", "download this video", "mute the video", "unmute my movie", "make the picture brighter")] == ["settings", "sound", "save", "mute", "unmute", "brighter"]
    assert all(ask(t)["player"] == {"do": "settings"} for t in ("hide the buttons on videos", "keep the buttons while a video"))
    assert ask("carry on my movie")["player"] == {"do": "resume"} and ask("what is a movie") is None and ask("more bass " * 20) is None

def test_party_by_plan_is_off_and_a_plan_key():
    import json, pathlib
    from app.entitlements import keys
    assert BASE["features"]["partyPlan"] is False and "watch_party" in keys()
    assert "partyPlan" in json.loads((pathlib.Path(MP.__file__).parent / "data" / "switch_lines.json").read_text())
