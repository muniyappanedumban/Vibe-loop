"""J1 (vibeloop9): the app's Games screen maps over every row's `modes` and `rules`; one row without them crashed it. Every row the server
sends has a non-empty list `modes` of strings and a list `rules` of strings. Retired games (owner R79: Kabaddi, Gilli-Danda) stay hidden and closed."""
from app.chat_games import RETIRED


def test_every_row_has_modes_and_rules_lists(client, riya):
    rows = client.get("/games/registry", headers=riya).json()
    assert rows and isinstance(rows, list)
    bad = [r["id"] for r in rows if not (isinstance(r.get("modes"), list) and r["modes"] and all(isinstance(m, str) for m in r["modes"])
                                      and isinstance(r.get("rules"), list) and all(isinstance(x, str) for x in r["rules"]))]
    assert not bad, f"rows the app can't map: {bad}"


def test_retired_games_stay_hidden_and_closed(client, riya):
    rows = {r["id"]: r for r in client.get("/games/registry", headers=riya).json()}
    for gid in RETIRED:
        if gid in rows: assert rows[gid]["hidden"] is True and rows[gid]["open"] is False, gid


def test_every_open_r77_game_is_built(client, riya):
    """J1v2: the app shows "Play here" only for built games; every R77 game that isn't retired is built (its screen ships)."""
    import json, pathlib
    ids = {g["id"] for g in json.loads((pathlib.Path(__file__).parents[1] / "app/data/games16.json").read_text(encoding="utf-8"))}
    rows = {r["id"]: r for r in client.get("/games/registry", headers=riya).json()}
    assert not [i for i in ids - RETIRED if rows[i].get("built") is not True], "R77 games not built"
    assert all(rows[i].get("built") is not True for i in ids & RETIRED)
