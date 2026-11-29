"""Suspending, restricting and erasing an account over HTTP while it already carries restrictions: each action changes only its own
key, nothing the server owns is lost or handed out, and the person can't use PUT /settings to undo it. (NOT YET RUN)"""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

FAR = 9_999_999_999_999
STATE = {"restrictedUntil": FAR, "guardianConsent": {"status": "pending", "codeHash": "h", "tries": 1}, "totpLastStep": 7, "_private": {"k": 1},
         "quietHours": {"on": True, "from": 22, "to": 7}, "hush": {"typingVisible": False}}


def put(uid="u1", **extra):
    with SessionLocal() as db: db.get(M.User, uid).settings = {**STATE, **extra}; db.commit()

def got(uid="u1"):
    with SessionLocal() as db: x = db.get(M.User, uid); return dict(x.settings or {}), bool(x.suspended)

def suspend(client, admin, on, uid="u1"):
    r = client.patch(f"/admin/users/{uid}", headers=admin, json={"suspended": on}); assert r.status_code == 200, r.text; return r

def flag(uid="u1"):
    with SessionLocal() as db: f = M.SpamFlag(user_id=uid, kind="test"); db.add(f); db.commit(); return f.id


def test_suspend_then_unsuspend_touch_only_suspended_at(client, admin):
    put(); r = suspend(client, admin, True); s, sus = got()
    assert sus and isinstance(s.pop("suspendedAt"), int) and s == STATE
    assert "codeHash" not in r.text and "_private" not in r.text and "totpLastStep" not in r.text
    suspend(client, admin, False); assert got() == (STATE, False)


def test_unsuspend_keeps_a_restriction_and_a_scheduled_deletion(client, admin):
    put(deleteAt=FAR, deleteRequestedAt=1); suspend(client, admin, True); suspend(client, admin, False)
    assert got() == ({**STATE, "deleteAt": FAR, "deleteRequestedAt": 1}, False)


def test_another_admin_change_leaves_settings_alone(client, admin):
    put(suspendedAt=5); assert client.patch("/admin/users/u1", headers=admin, json={"mfaRequired": True}).status_code == 200
    assert got()[0] == {**STATE, "suspendedAt": 5}


@pytest.mark.parametrize("action,want,sus", [("clear", {k: v for k, v in STATE.items() if k != "restrictedUntil"}, False),
                                             ("unrestrict", {k: v for k, v in STATE.items() if k != "restrictedUntil"}, False),
                                             ("restrict", None, False), ("suspend", None, True)])
def test_spam_desk_touches_only_its_own_key(client, admin, action, want, sus):
    put(); assert client.post(f"/admin/spam/{flag()}", headers=admin, json={"action": action}).status_code == 200
    s, is_sus = got(); assert is_sus is sus
    if action == "suspend": assert isinstance(s.pop("suspendedAt"), int); want = STATE
    if action == "restrict": assert isinstance(s["restrictedUntil"], int) and s["restrictedUntil"] != FAR; want = {**STATE, "restrictedUntil": s["restrictedUntil"]}
    assert s == want


def test_the_member_cannot_write_or_read_them(client, admin):
    h = login(client, "u1@demo.vibeloop.app"); put()
    r = client.put("/settings", headers=h, json={"restrictedUntil": 0, "suspendedAt": None, "guardianConsent": {}, "_private": {}, "totpLastStep": 0, "quietHours": {"on": False}})
    assert r.status_code == 200 and not {"restrictedUntil", "guardianConsent", "_private", "totpLastStep"} & set(r.json())
    s, _ = got(); assert s.pop("quietHours")["on"] is False and s == {k: v for k, v in STATE.items() if k != "quietHours"}


def test_delete_and_cancel_restore_exactly(client, admin):
    h = login(client, "u1@demo.vibeloop.app"); put()
    with SessionLocal() as db: handle = db.get(M.User, "u1").handle
    assert client.post("/me/delete", headers=h, json={"confirm": handle}).json()["scheduled"]
    s, _ = got(); assert s.pop("deleteAt") > s.pop("deleteRequestedAt") and s == STATE
    h = login(client, "u1@demo.vibeloop.app")
    assert client.post("/me/deletion/cancel", headers=h).json()["scheduled"] is False and got()[0] == STATE


def test_erasure_leaves_only_the_deletion_record(client, admin):
    put(deleteAt=1, deleteRequestedAt=1)
    assert client.post("/admin/privacy/purge-due", headers=admin).json()["erased"] == 1
    s, sus = got(); assert sus and set(s) == {"deletedAt", "deletedBy"}
