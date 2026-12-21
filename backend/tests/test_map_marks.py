"""People's map marks (features.peopleMarks OFF): add, see nearby, others confirm or deny, a denied mark hides, only the owner removes."""
from app.config_resolver import BASE


def test_marks(client, riya, monkeypatch):
    b = {"lat": 12.127, "lng": 78.158, "kind": "ramp", "note": "Ramp at the bus stand"}
    assert client.post("/map/marks", headers=riya, json=b).status_code == 404
    monkeypatch.setitem(BASE["features"], "peopleMarks", True)
    assert client.post("/map/marks", headers=riya, json={**b, "kind": "bogus"}).status_code == 400
    k = client.post("/map/marks", headers=riya, json=b).json()["key"]
    near = client.get("/map/marks?lat=12.128&lng=78.159&km=1", headers=riya).json()["marks"]
    assert [m["key"] for m in near] == [k] and near[0]["mine"] and near[0]["yes"] == 1
    assert client.get("/map/marks?lat=13.5&lng=78.159&km=1", headers=riya).json()["marks"] == []
    assert client.post(f"/map/marks/{k}/vote", headers=riya, json={"yes": False}).json() == {"yes": 0, "no": 1}
    assert client.get("/map/marks?lat=12.128&lng=78.159&km=1", headers=riya).json()["marks"] == []
    gone = client.delete(f"/map/marks/{k}", headers=riya)
    assert gone.json()["ok"] is True
