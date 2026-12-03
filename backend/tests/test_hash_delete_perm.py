"""Removing a blocklisted file hash needs security.write and a reason."""
import pytest
from app import models as M, perms as P
from app.db import SessionLocal
from tests.test_staff_security import staff

H = "ab" * 32


@pytest.fixture
def listed(client):
    with SessionLocal() as db: db.merge(M.BlockedHash(sha256=H, label="vendor list 7", added_by="@mod")); db.commit()


def there():
    with SessionLocal() as db: return db.get(M.BlockedHash, H) is not None


@pytest.mark.parametrize("role", [r for r in P.EDITABLE_ROLES if r != "custom"])
def test_every_default_role(client, listed, role):
    g = P.expand_actions(set(P.DEFAULT_MATRIX[role])); may = {"security.write", "security.delete"} <= g
    h, _ = staff(client, "u1@demo.vibeloop.app", role)
    r = client.delete(f"/admin/hash-blocklist/{H}?reason=added by mistake", headers=h)
    assert (r.status_code == 200) is may and there() is (not may), (role, r.status_code)


def test_who_that_is():
    assert {r for r, g in P.DEFAULT_MATRIX.items() if "security.write" in g} == {"super_admin", "security_admin"}


@pytest.mark.parametrize("q", ["", "?reason=", "?reason=oops", "?reason=%20%20%20%20%20%20"])
def test_needs_a_reason(client, admin, listed, q):
    assert client.delete(f"/admin/hash-blocklist/{H}{q}", headers=admin).status_code == 422 and there()


def test_audit_keeps_what_was_removed_and_why(client, admin, listed):
    assert client.delete(f"/admin/hash-blocklist/{H}?reason=wrong file", headers=admin).status_code == 200
    with SessionLocal() as db:
        d = db.query(M.Audit).filter_by(action="media.hash_remove").order_by(M.Audit.id.desc()).first().detail
    assert H in d and "vendor list 7" in d and "wrong file" in d
    assert client.delete(f"/admin/hash-blocklist/{H}?reason=wrong file", headers=admin).status_code == 404


def test_moderators_can_still_add(client):
    h, _ = staff(client, "u1@demo.vibeloop.app", "moderator")
    assert client.post("/admin/hash-blocklist", headers=h, json={"sha256": "cd" * 32, "label": "x"}).status_code == 200
