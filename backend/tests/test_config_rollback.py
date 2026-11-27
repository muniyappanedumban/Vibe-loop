"""EM-24-010 configuration rollback: every layer change is versioned (before/after/who); rollback restores a version,
re-validates it, and is itself a new version; history is staff-only."""

def test_history_and_rollback(client, admin, riya):
    put = lambda body: client.put("/admin/config/base", headers=admin, json=body)
    base = client.get("/admin/config/layers", headers=admin).json()["layers"]["base"]
    v1 = put(base).json()["version"]
    changed = {**base, "limits": {**(base.get("limits") or {}), "maxDrafts": 7}}
    v2 = put(changed).json()["version"]
    h = client.get("/admin/config/base/history", headers=admin).json()["items"]
    assert [x["v"] for x in h[:2]] == [v2, v1] and h[0]["after"]["limits"]["maxDrafts"] == 7 and h[0]["by"]
    assert client.get("/admin/config/base/history", headers=riya).status_code == 403
    r = client.post("/admin/config/base/rollback", headers=admin, json={"toVersion": v1, "reason": "bad draft limit"}).json()
    assert r["restoredFrom"] == v1 and r["version"] > v2
    now = client.get("/admin/config/layers", headers=admin).json()["layers"]["base"]
    assert (now.get("limits") or {}).get("maxDrafts") == (base.get("limits") or {}).get("maxDrafts")
    assert client.get("/admin/config/base/history", headers=admin).json()["items"][0]["why"].startswith(f"rollback to v{v1}")
    assert client.post("/admin/config/base/rollback", headers=admin, json={"toVersion": 999999, "reason": "nope"}).status_code == 404

def test_layer_delete_is_versioned_and_restorable(client, admin):
    v = client.put("/admin/config/country:IN", headers=admin, json={"limits": {"maxDrafts": 9}}).json()["version"]
    client.delete("/admin/config/country:IN", headers=admin)
    assert "country:IN" not in client.get("/admin/config/layers", headers=admin).json()["layers"]
    client.post("/admin/config/country:IN/rollback", headers=admin, json={"toVersion": v, "reason": "deleted by mistake"})
    assert client.get("/admin/config/layers", headers=admin).json()["layers"]["country:IN"] == {"limits": {"maxDrafts": 9}}
