"""L1672/L1674/L1675: creator numbers are real counts, say when they were counted (asOf; cached up to 10 min) and how (method)."""
import time
from app.config_resolver import BASE


def test_insights_and_growth_say_when_they_were_counted(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorAnalytics", True)
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "as of when?"}).json()["id"]
    t = int(time.time() * 1000)
    ins = client.get(f"/posts/{pid}/insights", headers=riya).json()
    assert abs(ins["asOf"] - t) < 60_000 and "coarse" in ins["method"]
    g = client.get("/me/growth?days=7", headers=riya).json()
    assert abs(g["asOf"] - t) < 60_000
    assert "estimat" not in str(ins).lower()      # L1672: no estimated reach anywhere in a post's numbers
