"""Hide my network address in calls (features.callRelay, OFF): only relay servers, and never quietly a direct connection."""


def test_call_relay(client, admin, riya, monkeypatch):
    ice = lambda: client.get("/rtc/ice", headers=riya)  # noqa: E731
    assert client.patch("/me/hush-settings", headers=riya, json={"hideCallAddress": True}).json()["settings"]["hideCallAddress"] is True
    assert client.patch("/me/hush-settings", headers=riya, json={"hideCallAddress": "x"}).status_code == 422
    r = ice().json(); assert "policy" not in r and r["iceServers"]                      # the switch is off: as before
    assert client.put("/admin/config/base", headers=admin, json={"features": {"callRelay": True}}).status_code == 200
    try:
        assert ice().status_code == 409                                                 # no relay set up: said, not ignored
        monkeypatch.setattr("app.routes_integrations.get_config", lambda db, k: {"urls": "turn:relay.test:3478,stun:relay.test:3478", "sharedSecret": "s"} if k == "turn" else None)
        r = ice().json(); assert r["policy"] == "relay" and [s["urls"] for s in r["iceServers"]] == [["turn:relay.test:3478"]] and r["iceServers"][0]["credential"]
        client.patch("/me/hush-settings", headers=riya, json={"hideCallAddress": False})
        r = ice().json(); assert "policy" not in r and len(r["iceServers"]) == 2
    finally: client.put("/admin/config/base", headers=admin, json={"features": {"callRelay": False}})
