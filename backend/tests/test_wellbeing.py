from app import routes_wellbeing as W
from tests.conftest import login


def test_defaults_and_update(client, riya):
    assert client.get("/me/wellbeing", headers=riya).json()["dailyLimitMin"] == 0
    p = client.put("/me/wellbeing", json={"dailyLimitMin": 30, "quietMode": True, "digest": "daily", "bedtime": {"startMin": 1380, "endMin": 420}}, headers=riya).json()
    assert p["dailyLimitMin"] == 30 and p["quietMode"] and p["bedtime"] == {"startMin": 1380, "endMin": 420}
    assert client.put("/me/wellbeing", json={"clearBedtime": True}, headers=riya).json()["bedtime"] is None
    assert client.put("/me/wellbeing", json={"digest": "hourly"}, headers=riya).status_code == 422
    assert client.get("/me/wellbeing", headers=login(client, "u4@demo.vibeloop.app")).json()["dailyLimitMin"] == 0


def test_usage_and_limit(client, riya):
    client.put("/me/wellbeing", json={"dailyLimitMin": 10}, headers=riya)
    s = client.post("/me/wellbeing/usage", json={"minutes": 9}, headers=riya).json()
    assert s["minutesToday"] == 9 and not s["limitReached"] and s["nudges"]
    s = client.post("/me/wellbeing/usage", json={"minutes": 5}, headers=riya).json()
    assert s["minutesToday"] == 14 and s["limitReached"] and len(s["days"]) == 7
    assert client.post("/me/wellbeing/usage", json={"minutes": 500}, headers=riya).status_code == 422


def test_bedtime_window_wraps_midnight():
    assert W.in_window(1400, 1380, 420) and W.in_window(100, 1380, 420) and not W.in_window(600, 1380, 420)
    assert W.in_window(600, 540, 1020) and not W.in_window(1100, 540, 1020)

def test_usage_split_glow_hush(client, riya):
    client.post("/me/wellbeing/usage", headers=riya, json={"minutes": 10, "module": "glow"})
    client.post("/me/wellbeing/usage", headers=riya, json={"minutes": 5, "module": "hush"})
    s = client.post("/me/wellbeing/usage", headers=riya, json={"minutes": 2}).json()   # older app: no module
    t = s["days"][-1]
    assert t["glow"] >= 10 and t["hush"] >= 5 and t["minutes"] >= 17 and s["split"]["glow"] >= 10 and s["busiestDay"] == s["today"]
    assert len(client.get("/me/wellbeing/status?days=30", headers=riya).json()["days"]) == 30
