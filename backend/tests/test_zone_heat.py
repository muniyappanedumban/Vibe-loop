"""Zone heat, order zones, balancing suggestions, Lift zones as service areas and driver order (vibeloop6, 20 Dec; zoneHeat, liftPriority OFF)."""
from types import SimpleNamespace as NS
from app.db import SessionLocal
from app import models as M, zone_heat as Z, map_guard as G, lift_rides as LR, shop_base as B

ZS = {"chennai": {"name": "Chennai", "shapes": [{"type": "circle", "lat": 13.08, "lng": 80.27, "km": 10}]},
      "tnagar": {"name": "T Nagar", "shapes": [{"type": "circle", "lat": 13.04, "lng": 80.23, "km": 2}]}}


def test_off_404(client, admin):
    assert client.get("/admin/heat", headers=admin).status_code == 404
    assert client.get("/admin/heat/balance", headers=admin).status_code == 404


def test_zone_of_smallest_wins(monkeypatch):
    monkeypatch.setattr(Z.R, "zones", lambda db: ZS); db = SessionLocal()
    assert Z.zone_of(db, 13.04, 80.23) == "tnagar" and Z.zone_of(db, 13.10, 80.28) == "chennai"
    assert Z.zone_of(db, 28.6, 77.2) is None and Z.zone_of(db, 51.5, 0.1) is None and Z.zone_of(db, None, None) is None
    db.close()


def test_heat_counts_hides_few_and_keeps_zone(client, admin, monkeypatch):
    monkeypatch.setattr(Z, "on", lambda db: True); monkeypatch.setattr(Z.R, "zones", lambda db: ZS)
    rows = [(f"o{i}", 13.10, 80.28) for i in range(6)] + [("t1", 13.04, 80.23), (None, 28.61, 77.21)]
    monkeypatch.setattr(Z, "_rows", lambda db, kind, since: rows)
    h = client.get("/admin/heat?kind=shop_jobs&span=day", headers=admin).json()
    by = {c["zone"] or "sq": c for c in h["cells"]}
    assert by["chennai"]["count"] == 6 and by["tnagar"] == {"zone": "tnagar", "name": "T Nagar", "few": True} and by["sq"]["few"] and "lat" in by["sq"] and h["asOf"]
    db = SessionLocal(); assert db.get(M.KV, ("order_zone", "o1")).value["zone"] == "chennai"; db.close()
    monkeypatch.setattr(Z.R, "zones", lambda db: {"other": ZS["chennai"]})      # a zone drawn later never moves an old order
    assert {c["zone"] for c in client.get("/admin/heat?kind=shop_jobs&span=day", headers=admin).json()["cells"]} >= {"chennai"}
    assert client.get("/admin/heat?kind=nope", headers=admin).status_code == 422
    assert client.get("/admin/heat?span=year", headers=admin).status_code == 422


def test_balance_suggests_only(client, admin, monkeypatch):
    monkeypatch.setattr(Z, "on", lambda db: True); monkeypatch.setattr(Z.R, "zones", lambda db: ZS)
    data = {"lift_unmet": [(f"u{i}", 13.04, 80.23) for i in range(5)], "drivers_on": [(None, 13.12, 80.29)] * 5}
    monkeypatch.setattr(Z, "_rows", lambda db, kind, since: data.get(kind, []))
    s = client.get("/admin/heat/balance", headers=admin).json()
    assert s["suggestions"][0]["name"] == "T Nagar" and s["suggestions"][0]["unmet"] == 5 and s["suggestions"][0]["nearby"] == ["Chennai"] and "Suggestions only" in s["note"]


def test_lift_service_area_by_zones(monkeypatch):
    monkeypatch.setattr(Z.R, "zones", lambda db: ZS); db = SessionLocal()
    assert G.inside(db, 28.6, 77.2)      # nothing set: no limit
    from app.kvutil import kv_put
    kv_put(db, G.NS, G.KEY, {"areas": [], "useZones": True}); db.commit()
    assert G.inside(db, 13.05, 80.24) and not G.inside(db, 28.6, 77.2)
    kv_put(db, G.NS, G.KEY, {"areas": [{"name": "Delhi", "lat": 28.6, "lng": 77.2, "km": 5, "on": True}], "useZones": True}); db.commit()
    assert G.inside(db, 28.6, 77.2) and G.inside(db, 13.05, 80.24); db.close()


def test_driver_order_by_stars(monkeypatch):
    db = SessionLocal(); d1, d2 = NS(user_id="near"), NS(user_id="good")
    rows = [(1000, d1, None), (1400, d2, None)]
    assert LR.priority(db, rows) == rows      # switch off or weight 0: nearest first
    monkeypatch.setattr("app.realtime.feature", lambda db, u, k, *a: k == "liftPriority")
    real = B.setting; monkeypatch.setattr(B, "setting", lambda db, n: {"liftPrioStarM": 300, "liftPrioLeast": 1}.get(n) if n.startswith("liftPrio") else real(db, n))
    class R:
        def __init__(self, x): self.x = x
        def __iter__(self): return iter(self.x)
    monkeypatch.setattr(db, "execute", lambda q: R([("good", 5.0, 9), ("near", 3.0, 9)]))
    assert [r[1].user_id for r in LR.priority(db, rows)] == ["good", "near"]      # 1400 - 600 < 1000
    db.close()
