"""vlq #228 PRD monetisation extras: tip jar goal, pause, refund policy, fan LTV, forecast."""
from tests.conftest import login
from tests.test_earn import fake_provider, on, adult, pay  # noqa: F401  (fake_provider: autouse)


def test_jar_pause_policy_fans_forecast(client, admin, riya):
    on(client, admin); adult("usr_riya")
    fan = login(client, "u4@demo.vibeloop.app")
    assert client.put("/me/tip-jar", json={"title": "New mic", "goal": 10000}, headers=riya).json()["raised"] == 0
    pay(client.post("/money/tips", json={"to": "usr_riya", "amount": 6000}, headers=fan).json()["orderId"])
    client.post("/money/tips", json={"to": "usr_riya", "amount": 9000}, headers=fan)  # unpaid: not counted
    j = client.get("/creators/usr_riya/tip-jar", headers=fan).json()["jar"]
    assert j["raised"] == 6000 and j["percent"] == 60 and not j["reached"]
    assert client.put("/me/tip-jar", json={"title": "x", "goal": 50}, headers=riya).status_code == 422
    client.put("/me/refund-policy", json={"days": 7, "text": "Ask within a week"}, headers=riya)
    client.put("/me/monetisation/pause", json={"paused": True}, headers=riya)
    g = client.get("/creators/usr_riya/tip-jar", headers=fan).json()
    assert g["paused"] and g["jar"] is None and g["refundPolicy"]["days"] == 7
    assert client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=fan).status_code == 409
    client.put("/me/monetisation/pause", json={"paused": False}, headers=riya)
    assert client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=fan).status_code == 200
    f = client.get("/me/earn/fans", headers=riya).json()
    assert f[0]["userId"] == "u4" and f[0]["lifetime"] == 6000 and f[0]["payments"] == 1
    assert client.get("/me/earn/fans", headers=fan).json() == []       # fans list is the creator's own only
    fc = client.get("/me/earn/forecast", headers=riya).json()
    assert len(fc["history"]) == 6 and "estimate" in fc["next"]
    assert client.delete("/me/tip-jar", headers=riya).json()["ok"]
    assert client.get("/creators/usr_riya/tip-jar", headers=fan).json()["jar"] is None
