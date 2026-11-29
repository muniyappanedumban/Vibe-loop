from conftest import login
from app.config_resolver import BASE


def test_off_by_default(client, riya):
    assert client.get("/towns/regional?state=TN", headers=riya).status_code == 403


def test_regional_hoods(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "regionalCommunities", True)
    t = client.post("/towns", headers=riya, json={"name": "Dharmapuri Makers"}).json()
    closed = client.post("/towns", headers=riya, json={"name": "Secret Salem", "open": False}).json()
    other = login(client, "u4@demo.vibeloop.app")
    assert client.put(f"/towns/{t['id']}/region", headers=other, json={"state": "TN"}).status_code == 403  # not an admin
    assert client.put(f"/towns/{t['id']}/region", headers=riya, json={"state": "XX"}).status_code == 400
    assert client.put(f"/towns/{t['id']}/region", headers=riya, json={"state": "tn", "district": "Dharmapuri"}).json() == {"state": "TN", "district": "Dharmapuri"}
    client.put(f"/towns/{closed['id']}/region", headers=riya, json={"state": "TN"})
    seen = client.get("/towns/regional?state=TN", headers=other).json()
    assert [x["id"] for x in seen["towns"]] == [t["id"]]                    # closed Hood stays hidden from non-members
    assert {x["id"] for x in client.get("/towns/regional?state=TN", headers=riya).json()["towns"]} == {t["id"], closed["id"]}
    assert client.get("/towns/regional?state=TN&district=salem", headers=other).json()["towns"] == []
    assert client.get("/towns/regional?state=KA", headers=other).json()["towns"] == []
    assert client.delete(f"/towns/{t['id']}/region", headers=riya).json()["ok"]
    assert client.get("/towns/regional?state=TN", headers=other).json()["towns"] == []


def test_defaults_to_my_saved_state(client, riya, monkeypatch):
    """No ?state=: the state saved by the real profile route is used, as RegionalHoods opens the screen."""
    monkeypatch.setitem(BASE["features"], "regionalCommunities", True)
    me = login(client, "u4@demo.vibeloop.app")
    t = client.post("/towns", headers=riya, json={"name": "Mysuru Makers"}).json()
    assert client.put(f"/towns/{t['id']}/region", headers=riya, json={"state": "KA"}).status_code == 200
    assert client.patch("/me/profile", headers=me, json={"state": "KA"}).status_code == 200
    r = client.get("/towns/regional", headers=me).json()
    assert r["state"] == "KA" and t["id"] in [x["id"] for x in r["towns"]]
    assert client.patch("/me/profile", headers=me, json={"state": ""}).status_code == 200
    assert client.get("/towns/regional", headers=me).json() == {"state": None, "towns": []}
