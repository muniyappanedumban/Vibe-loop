"""D3 (owner, 5 Dec): Snakes & Ladders and Moksha Patam are one game behind one switch, game_snakeladder.
The old name game_mokshapatam stays as an alias, so a setting saved under it still works. Nothing is deleted."""
from app import chat_games as G, config
from app.config_resolver import BASE


def on(monkeypatch, **f):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); from app.cache import cache; cache.clear()
    monkeypatch.setitem(BASE["features"], "chatGames", True)
    for k in ("game_snakeladder", "game_mokshapatam"): monkeypatch.setitem(BASE["features"], k, f.get(k, False))


def opened(client, h):
    return {g["id"]: g for g in client.get("/games/registry", headers=h).json()}


def test_one_switch_opens_both_names(client, riya, monkeypatch):
    on(monkeypatch, game_snakeladder=True); r = opened(client, riya)
    assert r["snakeladder"]["open"] and r["mokshapatam"]["open"]                 # a game started under either name plays


def test_the_old_name_still_counts(client, riya, monkeypatch):
    on(monkeypatch, game_mokshapatam=True); r = opened(client, riya)
    assert r["snakeladder"]["open"] and r["mokshapatam"]["open"]


def test_off_is_off(client, riya, monkeypatch):
    on(monkeypatch); r = opened(client, riya)
    assert not r["snakeladder"]["open"] and not r["mokshapatam"]["open"]


def test_one_row_shown_the_other_kept(client, riya, monkeypatch):
    on(monkeypatch, game_snakeladder=True); r = opened(client, riya)
    assert r["mokshapatam"]["hidden"] and r["mokshapatam"]["aliasOf"] == "snakeladder"     # kept, not listed twice
    assert not r["snakeladder"]["hidden"] and r["snakeladder"]["aliasOf"] is None
    assert "mokshapatam" in G.REG and "mokshapatam" in G.RULES                              # nothing deleted


def test_turning_it_off_for_myself_covers_both(client, riya, monkeypatch):
    on(monkeypatch, game_snakeladder=True)
    assert client.put("/me/games/mokshapatam", headers=riya, json={"on": False}).status_code == 200
    r = opened(client, riya); assert not r["snakeladder"]["open"] and not r["mokshapatam"]["open"]
    client.put("/me/games/snakeladder", headers=riya, json={"on": True})
