"""India-only §03: polygon + radius zones, India-only bounds, overlap warnings with priority, preview, versions, rollback."""
from tests.conftest import login
DH = {"name": "Dharmapuri town", "type": "radius", "centre": [12.13, 78.16], "km": 5, "priority": 80, "state": "TN", "reason": "town zone"}
TN = {"name": "North TN box", "type": "polygon", "polygon": [[11.5, 77.5], [11.5, 79.0], [13.0, 79.0], [13.0, 77.5]], "priority": 20, "reason": "region"}

def test_shapes_preview_overlap_versions(client, admin, riya):
    assert client.put("/admin/zone-shapes/dpi", headers=riya, json=DH).status_code == 403
    assert client.put("/admin/zone-shapes/lon", headers=admin, json={**DH, "centre": [51.5, -0.1]}).status_code == 400   # India only
    assert client.put("/admin/zone-shapes/flat", headers=admin, json={**TN, "polygon": [[12, 78], [12, 78], [12, 78]]}).status_code == 400
    r1 = client.put("/admin/zone-shapes/dpi", headers=admin, json=DH).json(); assert r1["version"] == 1
    r2 = client.put("/admin/zone-shapes/ntn", headers=admin, json=TN).json()
    assert r2["overlaps"] == [{"a": "dpi", "b": "ntn", "winner": "dpi"}]                      # warned, priority decides
    p = client.post("/admin/zone-shapes/preview", headers=admin, json={"lat": 12.131, "lng": 78.161}).json()
    assert [z["key"] for z in p["zones"]] == ["dpi", "ntn"] and p["strictResult"] == "dpi"
    out = client.post("/admin/zone-shapes/preview", headers=admin, json={"lat": 28.6, "lng": 77.2}).json()
    assert out["zones"] == [] and out["strictResult"] is None                                  # outside every zone → fail closed
    client.delete("/admin/zone-shapes/dpi?reason=remove", headers=admin)
    assert "dpi" not in client.get("/admin/zone-shapes", headers=admin).json()["shapes"]
    v = client.get("/admin/zone-shapes/versions", headers=admin).json(); assert v["current"] == 3 and len(v["items"]) == 3
    back = client.post("/admin/zone-shapes/rollback/2", headers=admin, json={"reason": "undo delete"}).json()
    assert set(back["shapes"]) == {"dpi", "ntn"} and back["version"] == 4
