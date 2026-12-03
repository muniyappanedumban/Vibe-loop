"""EM-24-010 / EM-25-026: config layer history and rollback (including undoing a rollback and restoring a deleted layer)."""

def flags(c, h, key="base"): return c.get("/admin/config/layers", headers=h).json()["layers"].get(key)

def test_history_and_rollback(client, admin, riya):
    original = flags(client, admin)
    client.put("/admin/config/base", headers=admin, json={"features": {"polls": False}})
    v_off = client.get("/admin/config/base/history", headers=admin).json()[0]["version"]
    client.put("/admin/config/base", headers=admin, json={"features": {"polls": True, "sendLater": False}})
    h = client.get("/admin/config/base/history", headers=admin).json()
    assert [x["action"] for x in h[:2]] == ["put", "put"] and h[0]["before"]["features"] == {"polls": False}
    v_latest = h[0]["version"]
    r = client.post(f"/admin/config/base/rollback/{v_latest}", headers=admin).json(); assert r["ok"]
    assert flags(client, admin)["features"] == {"polls": False}                              # back to the state before the latest change
    assert client.get("/app-config", headers=riya).json()["features"]["polls"] is False      # users get it
    last = client.get("/admin/config/base/history", headers=admin).json()[0]
    assert last["action"] == f"rollback of v{v_latest}"
    client.post(f"/admin/config/base/rollback/{last['version']}", headers=admin)            # a rollback can be undone
    assert flags(client, admin)["features"] == {"polls": True, "sendLater": False}
    assert client.post("/admin/config/base/rollback/999999", headers=admin).status_code == 404
    assert client.post(f"/admin/config/base/rollback/{v_off}", headers=riya).status_code == 403
    assert client.get("/admin/config/base/history", headers=riya).status_code == 403
    client.put("/admin/config/base", headers=admin, json=original or {})        # leave base as we found it

def test_restore_deleted_layer(client, admin):
    client.put("/admin/config/slab:qz_rollback", headers=admin, json={"modules": {"chat": False}})
    client.delete("/admin/config/slab:qz_rollback", headers=admin)
    assert flags(client, admin, "slab:qz_rollback") is None
    v = client.get("/admin/config/slab:qz_rollback/history", headers=admin).json()[0]["version"]
    client.post(f"/admin/config/slab:qz_rollback/rollback/{v}", headers=admin)
    assert flags(client, admin, "slab:qz_rollback") == {"modules": {"chat": False}}
    client.delete("/admin/config/slab:qz_rollback", headers=admin)                    # clean up for other tests

def test_history_hides_secrets_in_old_copies(client, admin):
    """R67: a copy saved before a value was kept out of the settings must not show it now. Switches and the app's own words stay readable."""
    from app.db import SessionLocal
    from app import models as M
    old = {"rtc": {"iceServers": [{"urls": ["turn:x"], "credential": "s3cret-turn"}]}, "features": {"accessToken": True}, "x": {"apiKey": "k-123", "client_secret": ["k-456"], "secretKey": "k-789", "publicKey": "pk-1"},
           "languages": {"strings": {"password": "Password"}}}
    with SessionLocal() as db:
        db.merge(M.KV(ns="config_hist", key="slab:qy_hist:1", value={"layer": "slab:qy_hist", "version": 1, "action": "put", "before": None, "after": old, "by": "@t", "at": 1})); db.commit()
    try:
        r = client.get("/admin/config/slab:qy_hist/history", headers=admin); x = r.json()[0]["after"]
        assert not any(s in r.text for s in ("s3cret-turn", "k-123", "k-456", "k-789")) and x["rtc"]["iceServers"][0]["urls"] == ["turn:x"] and x["x"]["publicKey"] == "pk-1"
        assert x["features"]["accessToken"] is True and x["languages"]["strings"]["password"] == "Password" and r.json()[0]["before"] is None
        with SessionLocal() as db: assert db.get(M.KV, ("config_hist", "slab:qy_hist:1")).value["after"] == old      # a rollback still has all of it
    finally:
        with SessionLocal() as db: db.delete(db.get(M.KV, ("config_hist", "slab:qy_hist:1"))); db.commit()
