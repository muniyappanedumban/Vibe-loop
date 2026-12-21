"""Comms calendar: OFF answers 404; shows a sent announcement and a promotion in range; staff only; read only."""
from app.config_resolver import BASE
from app.cache import cache


def test_comms_calendar(client, admin, monkeypatch):
    assert client.get("/admin/comms-calendar", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "commsCalendar", True); cache.clear()
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.add(M.Announcement(title="Hello Kovai", body="x", audience="all", by="t")); db.add(M.Promo(title="Pongal week", placement=["feed"])); db.commit()
    r = client.get("/admin/comms-calendar?days=14", headers=admin).json()
    kinds = {(i["kind"], i["title"]) for i in r["items"]}
    assert ("announcement", "Hello Kovai") in kinds and ("promo", "Pongal week") in kinds
    assert client.get("/admin/comms-calendar?days=500", headers=admin).status_code == 422
    from tests.conftest import login
    assert client.get("/admin/comms-calendar", headers=login(client, "riya@vibeloop.app")).status_code in (401, 403)
