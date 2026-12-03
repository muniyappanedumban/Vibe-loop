"""Erasing accounts whose deletion is due needs privacy.write, on both routes."""
import pytest
from app import perms as P, routes_trust as T
from tests.test_staff_security import staff

ROUTES = ("/admin/privacy/purge-due", "/admin/privacy/purge-due/privacy")


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("role", [r for r in P.EDITABLE_ROLES if r != "custom"])
def test_every_default_role(client, route, role, monkeypatch):
    ran = []
    monkeypatch.setattr(T, "purge_due", lambda db: ran.append(1) or 0)
    h, _ = staff(client, "u1@demo.vibeloop.app", role)
    may = "privacy.write" in P.expand_actions(set(P.DEFAULT_MATRIX[role]))
    r = client.post(route, headers=h)
    assert (r.status_code == 200) is may and bool(ran) is may, (role, r.status_code)


def test_who_that_is():
    assert {r for r, g in P.DEFAULT_MATRIX.items() if "privacy.write" in g} == {"super_admin", "security_admin", "compliance_officer"}


@pytest.mark.parametrize("route", ROUTES)
def test_owner_can_member_cannot(client, admin, riya, route):
    assert client.post(route, headers=admin).status_code == 200 and client.post(route, headers=riya).status_code == 403
