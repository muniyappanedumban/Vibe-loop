"""ERASURE_HOLD: while it is on, no door erases an account; off, nothing changes."""
import pytest
from fastapi import HTTPException
from app import erasure_hold as H, models as M, routes_trust as T
from app.db import SessionLocal

@pytest.mark.parametrize("v,on", [(None, False), ("", False), (" ", False), ("0", False), (" 0 ", False), ("1", True), ("true", True), ("off", True), ("false", True)])
def test_anything_but_empty_or_zero_holds(monkeypatch, v, on):
    monkeypatch.delenv("ERASURE_HOLD", raising=False)
    if v is not None: monkeypatch.setenv("ERASURE_HOLD", v)
    assert H.held() is on

def due(uid="usr_riya"):
    with SessionLocal() as db: u = db.get(M.User, uid); u.settings = {**(u.settings or {}), "deleteAt": 1, "deleteRequestedAt": 1}; db.commit()
def state(uid="usr_riya"):
    with SessionLocal() as db: u = db.get(M.User, uid); return bool((u.settings or {}).get("deletedAt")), u.name

def test_the_hourly_job_waits_and_goes_on_after(client, monkeypatch):
    due(); before = state(); monkeypatch.setenv("ERASURE_HOLD", "1")
    with SessionLocal() as db: assert T.purge_due(db) == 0
    assert state() == before and not before[0]
    monkeypatch.setenv("ERASURE_HOLD", "0")
    with SessionLocal() as db: assert T.purge_due(db) == 1
    assert state()[0]

def test_the_last_stop_touches_nothing(client, monkeypatch):
    before = state(); monkeypatch.setenv("ERASURE_HOLD", "1")
    with SessionLocal() as db, pytest.raises(HTTPException) as e: T.purge_user(db, db.get(M.User, "usr_riya"), "x")
    assert e.value.status_code == 503 and state() == before

def test_at_once_is_scheduled_instead_and_can_be_cancelled(client, riya, monkeypatch):
    real = T.ua; monkeypatch.setattr(T, "ua", lambda db, k: 0 if k == "privacy.deletionGraceDays" else real(db, k)); monkeypatch.setenv("ERASURE_HOLD", "1")
    with SessionLocal() as db: handle = db.get(M.User, "usr_riya").handle
    r = client.post("/me/delete", json={"confirm": handle}, headers=riya); assert r.status_code == 200 and r.json()["scheduled"] is True and "deleted" not in r.json()
    with SessionLocal() as db:
        assert [e.detail for e in db.query(M.SecurityEvent).filter_by(user_id="usr_riya", kind="deletion_scheduled")] == ["waits: erasing is on hold"] and T.purge_due(db) == 0
    from tests.conftest import login
    assert client.post("/me/deletion/cancel", headers=login(client, "riya@vibeloop.app")).json()["scheduled"] is False and not state()[0]

def test_staff_are_refused_before_a_second_person_is_asked(client, monkeypatch):
    from app import privacy_act as P
    due(); monkeypatch.setattr(P, "_why_not", lambda db, r, u: None); monkeypatch.setattr(P, "_second", lambda *a, **k: pytest.fail("asked")); monkeypatch.setenv("ERASURE_HOLD", "1")
    with SessionLocal() as db:
        r = M.PrivacyRequest(user_id="usr_riya", kind="deletion", status="scheduled"); db.add(r); db.commit(); rid = r.id
        with pytest.raises(HTTPException) as e: P.act(db, rid, "fulfil", db.get(M.User, "u1"))
        assert e.value.status_code == 409
    with SessionLocal() as db: assert db.get(M.PrivacyRequest, rid).status == "scheduled"
    assert not state()[0]
