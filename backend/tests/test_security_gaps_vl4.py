"""Security/privacy gaps (vibeloop4's half, agreed with bg vibeloop2): L1484 a deepfake report reason (OFF), L1500 an under-18's
searches are not kept (as their views already aren't), so nothing profiles them."""
import pytest
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_speakup import resolve_window, HOUR


def test_deepfake_reason_is_off_until_switched_on_then_urgent_and_two_hours(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    body = {"category": "deepfake", "targetType": "none", "details": "A video with my face that I never made"}
    assert client.post("/speakup", headers=riya, json=body).status_code == 422                      # OFF: not a reason yet
    monkeypatch.setitem(BASE["features"], "reportDeepfake", True)
    r = client.post("/speakup", headers=riya, json=body)
    assert r.status_code in (200, 201), r.text
    with SessionLocal() as db:
        t = db.scalars(select(M.Ticket).where(M.Ticket.category == "deepfake").order_by(M.Ticket.at.desc())).first()
        assert t is not None and t.priority == "urgent" and resolve_window(t) == 2 * HOUR


def _teen(client, h, on: bool):
    me = client.get("/me", headers=h).json()["id"]
    with SessionLocal() as db:
        u = db.get(M.User, me); p = dict(u.profile or {})
        if on: p["teen"] = True
        else: p.pop("teen", None)
        u.profile = p; db.commit()


def test_an_under_18s_searches_are_not_kept(client, riya):
    _teen(client, riya, True)
    try:
        client.get("/search/v3", params={"q": "pulsecheck teen", "type": "all", "save": "true"}, headers=riya)
        assert all(h["q"] != "pulsecheck teen" for h in client.get("/me/search-history", headers=riya).json())
        from app.search_ux import SearchLog
        with SessionLocal() as db: assert db.scalar(select(SearchLog.id).where(SearchLog.q == "pulsecheck teen")) is None   # not in the search log either
    finally:
        _teen(client, riya, False)
    client.get("/search/v3", params={"q": "pulsecheck adult", "type": "all", "save": "true"}, headers=riya)
    assert any(h["q"] == "pulsecheck adult" for h in client.get("/me/search-history", headers=riya).json())   # adults as before
