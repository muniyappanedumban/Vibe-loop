"""R51 games desk (vibeloop5): every game switch game_<id> is a known feature key, so its mode can be set (on / read only / maintenance
/ off, with platforms: games guard no money, privacy or safety) and a hold placed, like any other switch."""
def test_a_game_switch_takes_a_mode_and_a_hold(client, admin):
    R = {"reason": "R51 games desk test"}
    r = client.put("/admin/features/modes/game_tictactoe", headers=admin, json={"mode": "maintenance", "platforms": ["android"], **R}); assert r.status_code == 200, r.text
    assert client.get("/admin/features/modes", headers=admin).json()["game_tictactoe"]["mode"] == "maintenance"
    assert client.put("/admin/features/holds/game_tictactoe", headers=admin, json={"kind": "safety", **R}).status_code == 200
    assert client.put("/admin/features/modes/game_nosuchgame", headers=admin, json={"mode": "off", **R}).status_code == 404
    assert client.put("/admin/features/modes/game_Bad-Key", headers=admin, json={"mode": "off", **R}).status_code == 404
