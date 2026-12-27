"""The doors of the player's parts, the sound's parts and three small ones (27 Dec): each opens with its own switch only, waits for its main switch, and a wrong person is refused."""
import pytest
from app import clear_sound as CS, media_player as MP
from app.cache import cache
from app.config_resolver import BASE

F = BASE["features"]
PLAYER = {"playerWindow": "window", "playerOpenWith": "openWith", "playerNext": "next", "playerFormats": "formats", "playerTv": "tv"}
SOUND = {"clearCalls": "calls", "soundWatch": "watch", "headsetDetect": "headset", "strongClean": "strong", "noiseControl": "place"}

@pytest.fixture
def sw(client, monkeypatch):
    def go(**k):
        for a, b in k.items(): monkeypatch.setitem(F, a, b)
        cache.clear()
    return go
def cfg(c, h):
    r = c.get("/app-config", headers=h); assert r.status_code == 200, r.text[:200]; return r.json()


@pytest.mark.parametrize("key", sorted(PLAYER))
def test_a_part_of_the_player(client, riya, sw, key):
    sw(**{**{k: True for k in (MP.MAIN, *MP.PARTS.values())}, key: False}); p = cfg(client, riya)["player"]; assert p[PLAYER[key]] is False and all(p[x] for x in MP.PARTS if x != PLAYER[key])
    sw(**{key: True}); assert cfg(client, riya)["player"][PLAYER[key]] is True
    sw(playerEverywhere=False); assert not cfg(client, riya).get("player")      # nothing of it without the player itself


@pytest.mark.parametrize("key", sorted(SOUND))
def test_a_part_of_the_sound(client, riya, sw, key):
    sound = lambda: next((v for v in cfg(client, riya).values() if isinstance(v, dict) and "range" in v and "compare" in v), None)      # noqa: E731
    sw(**{**{k: True for k in (CS.MAIN, *CS.PARTS.values())}, key: False}); s = sound(); assert s[SOUND[key]] is False and all(s[x] for x in CS.PARTS if x != SOUND[key])
    sw(**{key: True}); assert sound()[SOUND[key]] is True; sw(clearSound=False); assert sound() is None


def test_saved_filters_of_the_admin_are_for_staff(client, riya, admin, sw):
    sw(adminSavedFilters=False); at = "/admin/me/permissions"; assert client.get(at, headers=admin).json()["tools"]["savedFilters"] is False
    sw(adminSavedFilters=True); assert client.get(at, headers=admin).json()["tools"]["savedFilters"] is True and client.get(at, headers=riya).status_code in (401, 403)


def test_mood_rings_show_only_moods_the_person_may_see(client, riya, sw):
    from tests.test_v6 import u
    sw(moodRing=False); assert client.get("/moods/rings", headers=riya).status_code in (403, 404)
    sw(moodRing=True); assert client.get("/moods/rings").status_code == 401
    r = client.post("/status", headers=riya, json={"kind": "text", "text": "Calm day"}); assert r.status_code == 200, r.text
    mine = client.get("/moods/rings", headers=riya).json(); assert mine and "usr_riya" in mine
    from app.db import SessionLocal
    from app import models as M
    other = u(client, "u5"); had = "usr_riya" in client.get("/moods/rings", headers=other).json()
    with SessionLocal() as db: db.merge(M.Block(user_id="usr_riya", target_id="u5") if hasattr(M, "Block") else M.Edge(user_id="usr_riya", kind="block", target="u5")); db.commit()
    cache.clear(); assert "usr_riya" not in client.get("/moods/rings", headers=other).json(), had      # blocked: her ring is gone for them


def test_drafts_faces_and_new_moods(client, riya, sw):
    sw(drafts=False, personas=False, statuses=False)
    calls = {"drafts": ("get", "/me/drafts", None), "personas": ("get", "/me/personas", None), "statuses": ("post", "/status", {"kind": "text", "text": "Calm day"})}
    go = lambda k, h: getattr(client, calls[k][0])(calls[k][1], headers=h, **({"json": calls[k][2]} if calls[k][2] else {})).status_code      # noqa: E731
    assert all(go(k, riya) in (403, 404) for k in calls)
    sw(drafts=True, personas=True, statuses=True); assert all(go(k, {}) == 401 and go(k, riya) == 200 for k in calls)


def test_own_looks(client, riya, sw):
    from tests.test_v6 import u
    aarav = u(client, "u5")
    at = "/smart-filters/mine"; piece = {"kind": "text", "value": "Rainy evening", "x": 0.5, "y": 0.5}; look = {"name": "Rain", "layers": [piece]}
    sw(smartFilters=True, sfCustomTemplates=False); assert client.get(at, headers=riya).status_code == client.post(at, headers=riya, json=look).status_code == 403
    sw(sfCustomTemplates=True); assert client.get(at).status_code == 401
    r = client.post(at, headers=riya, json=look); assert r.status_code == 200, r.text; lid = r.json()["items"][0]["id"]
    assert client.post(at, headers=riya, json={**look, "name": "rain"}).status_code == 409                       # one name, one look
    assert client.post(at, headers=riya, json={"name": "Home", "layers": [{**piece, "value": "Salem", "tag": "place"}]}).status_code == 422      # never a place
    assert client.get(at, headers=aarav).json()["items"] == [] and client.delete(f"{at}/{lid}", headers=aarav).status_code == 404      # only the person's own
    got = client.get(at, headers=riya).json()["items"]; assert [x["name"] for x in got] == ["Rain"] and got[0]["layers"][0]["value"] == "Rainy evening"
    assert client.delete(f"{at}/{lid}", headers=riya).json()["items"] == []
    sw(smartFilters=False); assert client.get(at, headers=riya).status_code == 403
