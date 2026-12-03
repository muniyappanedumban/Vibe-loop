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
