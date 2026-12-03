"""What staff may do to other staff: nothing that only the owner may do (routes_security)."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login


def _set(uid, **k):
    with SessionLocal() as db:
        u = db.get(M.User, uid)
        for f, v in k.items(): setattr(u, f, v)
        db.commit(); return u.email

def _state(uid):
    with SessionLocal() as db: u = db.get(M.User, uid); return u.totp_secret, u.token_version


@pytest.mark.parametrize("what", ["2fa-reset", "sessions/revoke"])
def test_security_staff_cannot_touch_the_owner_or_other_staff(client, admin, what):
    _set("u4", role="moderator", totp_secret="kept"); h = login(client, _set("u5", role="security_admin"))
    _set("usr_admin", totp_secret="kept")
    for uid in ("usr_admin", "u4"):
        before = _state(uid)
        assert client.post(f"/admin/users/{uid}/{what}", headers=h).status_code == 403
        assert _state(uid) == before
    assert client.post(f"/admin/users/usr_riya/{what}", headers=h).status_code == 200     # what they are there for
    assert client.post(f"/admin/users/u4/{what}", headers=admin).status_code == 200       # the owner may


def test_nobody_drops_their_own_second_factor_without_a_code(client, admin):
    assert client.post("/admin/users/usr_admin/2fa-reset", headers=admin).status_code == 403


@pytest.mark.parametrize("what", ["2fa-reset", "sessions/revoke"])
def test_staff_confirm_it_is_them_first(client, admin, monkeypatch, what):
    """A stolen staff session that is older than a few minutes is not enough."""
    from app import stepup
    monkeypatch.setattr(stepup, "fresh", lambda authorization: False)
    r = client.post(f"/admin/users/usr_riya/{what}", headers=admin); assert r.status_code == 401 and "step_up_required" in r.text
