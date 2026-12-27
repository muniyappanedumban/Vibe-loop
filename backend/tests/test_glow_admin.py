"""Glow gaps batch 4 (glow_admin.py): ranking simulator, usage per creator, product experiments. All OFF."""
import pytest
from app import glow_admin as G, ranking as RK

@pytest.fixture
def on(client, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    for k in G.SWITCHES: monkeypatch.setitem(G.BASE["features"], k, True)

def test_all_off_by_default(client, admin, riya):
    assert {"creatorCosts", "productExperiments", "rankingSimulator"} <= set(G.SWITCHES)
    for k in G.SWITCHES: assert G.BASE["features"][k] is False
    assert client.post("/admin/ranking/simulate", headers=admin, json={"weights": {"recency": 2}}).status_code == 404
    assert client.get("/me/experiments", headers=riya).json() == {}

def test_simulator_saves_nothing(on, client, admin, riya):
    r = client.post("/admin/ranking/simulate", headers=admin, json={"weights": {"recency": 0, "engagement": 3}})
    assert r.status_code == 200, r.text; d = r.json(); assert d["saved"] is False and d["weights"]["recency"] == 0
    assert client.get("/admin/ranking/config", headers=admin).json()["current"]["weights"]["recency"] == RK.DEFAULTS["weights"]["recency"]      # not saved
    assert client.post("/admin/ranking/simulate", headers=admin, json={"weights": {"made_up": 1}}).status_code == 422
    assert client.post("/admin/ranking/simulate", headers=riya, json={"weights": {"recency": 1}}).status_code in (401, 403)

def test_creator_usage(on, client, admin):
    r = client.get("/admin/costs/creators?month=2026-12", headers=admin); assert r.status_code == 200, r.text
    assert "no rupee" in r.json()["note"] and client.get("/admin/costs/creators?month=2026-13", headers=admin).status_code == 422

def test_experiments(on, client, admin, riya):
    e = {"key": "feed-card", "name": "Feed card", "variants": ["a", "b"], "percent": 100, "status": "running"}
    assert client.put("/admin/experiments", headers=admin, json=e).status_code == 200
    mine = client.get("/me/experiments", headers=riya).json(); assert mine["feed-card"] in ("a", "b")
    assert client.get("/me/experiments", headers=riya).json() == mine                      # stable
    assert client.delete("/admin/experiments/feed-card", headers=admin).status_code == 409   # running
    assert client.put("/admin/experiments", headers=admin, json={**e, "status": "stopped"}).status_code == 200
    assert client.put("/admin/experiments", headers=admin, json={**e, "status": "running"}).status_code == 409
    assert client.get("/me/experiments", headers=riya).json() == {}
    assert client.delete("/admin/experiments/feed-card", headers=admin).status_code == 200
    assert G.variant("k", "u", ["a"], 0) is None and sum(G.variant("k", f"u{i}", ["a", "b"], 50) is not None for i in range(1000)) in range(400, 600)

def test_satisfaction_is_read_with_the_weights_being_ranked(on, client):
    from app.db import SessionLocal
    from app import glow_creator as GC
    calls = []
    with SessionLocal() as db:
        real = GC.satisfaction; GC.satisfaction = lambda db, ids: calls.append(1) or {}
        try:
            RK.engagement_counts(db, ["p1"]); assert calls == []                       # stored weight 0: not read
            RK.engagement_counts(db, ["p1"], {"weights": {"satisfaction": 1.0}}); assert calls == [1]   # a simulated weight is used
        finally: GC.satisfaction = real
