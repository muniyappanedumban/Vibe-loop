"""Festival savings goal: OFF by default; a tracker of the person's own numbers, seen only by them."""
from tests.conftest import login
from tests.test_trust_safety import cfg


def test_goal_tracker(client, admin, riya):
    assert client.get("/me/savings-goals", headers=riya).status_code == 404
    cfg(client, admin, {"features": {"festivalSavings": True}})
    g = client.post("/me/savings-goals", headers=riya, json={"name": "Diwali", "festival": "Diwali", "target": 500000}).json()["items"][0]
    assert g["saved"] == 0 and g["left"] == 500000
    r = client.put(f"/me/savings-goals/{g['id']}", headers=riya, json={"saved": 125000}).json()["items"][0]
    assert r["pct"] == 25 and r["left"] == 375000
    other = login(client, "u1@demo.vibeloop.app")
    assert client.get("/me/savings-goals", headers=other).json()["items"] == []
    assert client.put(f"/me/savings-goals/{g['id']}", headers=other, json={"saved": 1}).status_code == 404
    gone = client.delete(f"/me/savings-goals/{g['id']}", headers=riya)
    assert gone.json()["items"] == []


def test_seller_league(client, admin, riya):
    assert client.get("/glow/league/sellers?state=TN", headers=riya).status_code == 404
    cfg(client, admin, {"features": {"sellerLeague": True}})
    r = client.get("/glow/league/sellers?state=TN", headers=riya)
    assert r.status_code == 200 and r.json()["state"] == "TN" and r.json()["days"] == 7
    assert client.get("/glow/league/sellers?state=ZZ", headers=riya).status_code == 400
