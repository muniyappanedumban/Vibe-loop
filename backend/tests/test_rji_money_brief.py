"""RAJI money brief: OFF answers 404; read only (no recon run written, nothing changed); zero on an empty day; staff only."""
from sqlalchemy import func, select
from app.config_resolver import BASE
from app.cache import cache


def test_money_brief(client, admin, riya, monkeypatch):
    from app.db import SessionLocal
    db = SessionLocal()
    assert client.get("/admin/raji/money-brief", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "rajiMoneyBrief", True); monkeypatch.setitem(BASE["features"], "rji", True); cache.clear()
    from app.models_recon import Refund
    before = db.scalar(select(func.count()).select_from(Refund))
    r = client.get("/admin/raji/money-brief?hours=24", headers=admin); assert r.status_code == 200, r.text
    b = r.json(); assert b["readOnly"] and b["paid"] == {"count": 0, "paise": 0} and b["refunded"]["count"] == 0 and "orders paid" in b["say"]
    assert "AI" not in b["say"].split()
    assert db.scalar(select(func.count()).select_from(Refund)) == before
    assert client.get("/admin/raji/money-brief?hours=999", headers=admin).status_code == 422
    assert client.get("/admin/raji/money-brief", headers=riya).status_code in (401, 403)
    db.close()
