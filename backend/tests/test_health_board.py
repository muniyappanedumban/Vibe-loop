"""Next phase #19 Health board (features.healthBoard OFF): real fault counts per area and day, next to switch changes."""
from sqlalchemy import delete
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M, observability as O


def test_off_404(client, admin):
    assert client.get("/admin/health-board", headers=admin).status_code == 404


def test_counts_and_rising(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "healthBoard", True); monkeypatch.setattr(O, "recent", lambda *a, **k: [])      # errors of other tests wait in memory; the page writes them down when it is opened
    assert client.get("/admin/health-board", headers=riya).status_code == 403
    today, old = O._ist_day(), O._ist_day(M.now_ms() - 3 * 86_400_000)
    db = SessionLocal(); db.execute(delete(M.KV).where(M.KV.ns == "fault"))      # faults another test left in this database would be counted too
    db.add(M.KV(ns="fault", key="hb1", value={"module": "shop", "days": {today: 9, old: 1}, "solved": False, "severity": "high", "last": M.now_ms()}))
    db.add(M.KV(ns="fault", key="hb2", value={"module": "glow", "days": {old: 2}, "solved": True, "severity": "low", "last": M.now_ms()}))
    db.add(M.KV(ns="fault", key="hb3", value={"module": "map", "days": {"2020-01-01": 5}, "solved": False}))
    db.commit(); db.close()
    b = client.get("/admin/health-board?days=7", headers=admin).json()
    by = {x["area"]: x for x in b["areas"]}
    assert by["shop"]["total"] == 10 and by["shop"]["open"] == 1 and by["shop"]["high"] == 1 and by["shop"]["rising"] is True
    assert by["glow"]["total"] == 2 and by["glow"]["open"] == 0 and by["glow"]["rising"] is False
    assert "map" not in by and b["areas"][0]["area"] == "shop" and len(b["days"]) == 7
