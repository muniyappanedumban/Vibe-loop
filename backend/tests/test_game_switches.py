"""Every game that had no test of its own switch: closed while it is off, opens one game when it is on, and only for the people of the chat.
The four retired games stay closed whatever the switch says (owner, R79). Clear chat stands here too: it empties my copy only."""
import pytest
from app import config
from app.chat_games import REG, RETIRED
from app.config_resolver import BASE
from tests.conftest import login

OPEN = ("game_antakshari", "game_ashtachamma", "game_carrom", "game_carromtarget", "game_chowkabara", "game_colorsequence", "game_cricket", "game_dotsboxes", "game_emojimystery", "game_fivestones", "game_football",
        "game_kancha", "game_khokho", "game_lagori", "game_lattu", "game_maze", "game_nondi", "game_pallanguzhi", "game_paperboat", "game_paperplane", "game_pocketcarrom", "game_railyard", "game_reaction", "game_riddles",
        "game_schoolquiz", "game_thisorthat", "game_volleyball", "game_wordchain")
SHUT = ("game_gillidanda", "game_gillidanda2", "game_kabaddi", "game_kabaddi2")


@pytest.fixture()
def chat(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True)
    return client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]


@pytest.mark.parametrize("switch", OPEN)
def test_a_game_follows_its_own_switch(client, riya, chat, monkeypatch, switch):
    game = switch.removeprefix("game_"); new = lambda h: client.post(f"/conv/{chat}/games", headers=h, json={"game": game}); most = int(REG[game]["max"])      # noqa: E731
    row = lambda: next(x for x in client.get("/games/registry", headers=riya).json() if x["id"] == game)      # noqa: E731
    assert BASE["features"][switch] is False and new(riya).status_code == 403 and row()["open"] is False
    monkeypatch.setitem(BASE["features"], switch, True)
    friend, stranger = login(client, "u2@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    assert row()["open"] is True and new(stranger).status_code in (403, 404)                    # not their chat: no game in it
    r = new(riya); assert r.status_code == 200, r.text
    g = r.json(); gid = g["id"]; assert g["game"] == game and g["seats"] == most
    assert client.get(f"/games/{gid}", headers=stranger).status_code in (403, 404) and client.post(f"/games/{gid}/join", headers=stranger).status_code in (403, 404)
    assert client.post(f"/games/{gid}/join", headers=riya).status_code == 409                   # one seat for one person
    j = client.post(f"/games/{gid}/join", headers=friend)
    if most == 1: assert j.status_code == 409
    else: assert j.status_code == 200 and len(j.json()["players"]) == 2, j.text
    monkeypatch.setitem(BASE["features"], switch, False)
    assert client.post(f"/games/{gid}/again", headers=riya).status_code in (403, 409) and new(riya).status_code == 403      # off again: nothing new begins


@pytest.mark.parametrize("switch", SHUT)
def test_a_retired_game_stays_closed(client, riya, chat, monkeypatch, switch):
    game = switch.removeprefix("game_"); assert game in RETIRED
    monkeypatch.setitem(BASE["features"], switch, True)
    assert client.post(f"/conv/{chat}/games", headers=riya, json={"game": game}).status_code == 403


def test_clear_chat_empties_my_copy_only(client, riya, chat, monkeypatch):
    clear = lambda h: client.post(f"/conv/{chat}/clear", headers=h).status_code      # noqa: E731
    seen = lambda h: "gs-clear-me" in client.get(f"/conv/{chat}/messages", headers=h).text      # noqa: E731
    friend, stranger = login(client, "u2@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    r = client.post(f"/conv/{chat}/messages", headers=riya, json={"text": "gs-clear-me"}); assert r.status_code == 200, r.text
    monkeypatch.setitem(BASE["features"], "clearChat", False); assert clear(riya) == 404 and seen(riya)
    monkeypatch.setitem(BASE["features"], "clearChat", True); assert clear(stranger) in (403, 404) and seen(riya) and seen(friend)
    assert clear(riya) == 200 and not seen(riya) and seen(friend)
