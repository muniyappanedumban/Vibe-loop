"""Next phase #41 Abuse radar (features.abuseRadar OFF): reports on public posts with a place, by zone, inside zone heat."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M, zone_heat as Z

ZS = {"chennai": {"name": "Chennai", "shapes": [{"type": "circle", "lat": 13.08, "lng": 80.27, "km": 10}]}}


def test_radar_kinds_only_when_on(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "zoneHeat", True)
    assert "reports" not in {k["id"] for k in client.get("/admin/heat/kinds", headers=admin).json()}
    assert client.get("/admin/heat?kind=reports", headers=admin).status_code == 422
    monkeypatch.setitem(BASE["features"], "abuseRadar", True)
    assert "reports" in {k["id"] for k in client.get("/admin/heat/kinds", headers=admin).json()}


def test_counts_public_posts_with_a_place_only(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "zoneHeat", True); monkeypatch.setattr(Z.R, "zones", lambda db: ZS)
    monkeypatch.setitem(BASE["features"], "abuseRadar", True)
    pub = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Marina", "place": "Marina Beach, Chennai", "lat": 13.08, "lng": 80.27}).json()["id"]
    priv = client.post("/posts", headers=riya, json={"kind": "thought", "text": "home", "place": "Home, Chennai", "lat": 13.08, "lng": 80.27, "audience": "circle"}).json()["id"]
    db = SessionLocal()
    for i in range(6): db.add(M.Report(reporter_id="u3", target=pub if i % 2 else f"post:{pub}", reason="Spam"))
    for _ in range(6): db.add(M.Report(reporter_id="u3", target=priv, reason="Spam"))
    db.add(M.Report(reporter_id="u3", target="msg:m1", reason="Spam")); db.commit(); db.close()
    h = client.get("/admin/heat?kind=reports&span=day", headers=admin).json()
    assert h["name"] == "Reports on public posts"
    assert [c.get("count") for c in h["cells"] if c["zone"] == "chennai"] == [6]
    assert "reporter" not in str(h)
