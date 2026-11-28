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


def test_costs_merch_credits(client, admin, riya):
    on(client, admin); adult("usr_riya")
    fan = login(client, "u4@demo.vibeloop.app")
    pay(client.post("/money/tips", json={"to": "usr_riya", "amount": 7000}, headers=fan).json()["orderId"])
    import datetime as dt
    m = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
    r = client.post("/me/earn/costs", json={"month": m, "amount": 2500, "note": "mic"}, headers=riya).json()
    assert r["revenue"] == 7000 and r["costs"] == 2500 and r["net"] == 4500
    assert client.get("/me/earn/costs?month=2026-13", headers=riya).status_code == 400
    assert client.put("/me/merch-links", json=[{"title": "Tee", "url": "http://x.in"}], headers=riya).status_code == 400
    client.put("/me/merch-links", json=[{"title": "Tee", "url": "https://shop.example.in/tee"}], headers=riya)
    assert client.post("/creators/usr_riya/merch/0/click", headers=fan).json()["url"].startswith("https://")
    assert "clicks" not in client.get("/creators/usr_riya/merch", headers=fan).json()[0]
    assert client.get("/creators/usr_riya/merch", headers=riya).json()[0]["clicks"] == 1
    other = login(client, "u5@demo.vibeloop.app")
    assert client.put("/creators/usr_riya/credits/me", json={"name": "X"}, headers=other).status_code == 403
    client.put("/creators/usr_riya/credits/me", json={"name": "Asha K"}, headers=fan)
    assert client.get("/creators/usr_riya/credits", headers=other).json()["names"] == ["Asha K"]
    client.put("/creators/usr_riya/credits/me", json={"show": False}, headers=fan)
    assert client.get("/creators/usr_riya/credits", headers=other).json()["names"] == []
