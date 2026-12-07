"""Granular admin roles: per-role permission checks, owner-only matrix editing, switch fallback."""
import pytest
from app import seed
from app import models as M
from app.db import SessionLocal
from app.perms import EDITABLE_ROLES, DEFAULT_MATRIX, expand_actions
from tests.conftest import login

def as_role(client, role):
    db = SessionLocal()
    u = db.get(M.User, "u5"); u.role = role; db.commit(); email = u.email; db.close()
    return login(client, email)

from app.staff_security import PEOPLES_MONEY
# endpoint, method, permission it needs
CHECKS = [("/admin/users", "get", "users.read"), ("/admin/reports", "get", "moderation.read"), ("/admin/payouts", "get", "payouts.read"),
          ("/admin/audit", "get", "audit.read"), ("/admin/privacy", "get", "privacy.read"), ("/admin/announcements", "get", "content.read"),
          ("/admin/config/layers", "get", "config.read")]

@pytest.mark.parametrize("role", EDITABLE_ROLES)
def test_role_matrix_enforced(client, role):
    h = as_role(client, role)
    assert client.get("/admin/overview", headers=h).status_code == 200
    mine = client.get("/admin/me/permissions", headers=h).json()
    assert mine["role"] == role and set(mine["perms"]) == expand_actions(set(DEFAULT_MATRIX[role]))
    for path, _, need in CHECKS:
        r = client.get(path, headers=h)
        own = role == "analyst" and PEOPLES_MONEY.fullmatch(path)      # analysts see totals, not one person's money, whatever the matrix says
        assert (r.status_code == 200) == (need in expand_actions(set(DEFAULT_MATRIX[role])) and not own), (role, path, r.status_code, r.text)
    # nobody but the owner edits the matrix
    assert client.put("/admin/roles/support", headers=h, json={"perms": []}).status_code == 403

def test_non_staff_blocked(client, riya):
    assert client.get("/admin/overview", headers=riya).status_code == 403
    assert client.get("/admin/me/permissions", headers=riya).status_code == 403

def test_owner_edits_matrix(client, admin):
    m = client.get("/admin/roles", headers=admin).json()
    assert m["editable"] and "moderator" in m["roles"] and "finance.write" in m["permissions"]
    assert client.put("/admin/roles/owner", headers=admin, json={"perms": []}).status_code == 400
    assert client.put("/admin/roles/support", headers=admin, json={"perms": ["nope.read"]}).status_code == 400
    assert client.put("/admin/roles/support", headers=admin, json={"perms": ["payouts.read"]}).json()["perms"] == ["payouts.read"]
    h = as_role(client, "support")
    assert client.get("/admin/payouts", headers=h).status_code == 200
    assert client.get("/admin/users", headers=h).status_code == 403
    assert client.post("/admin/roles/support/reset", headers=admin).status_code == 200
    assert client.get("/admin/users", headers=h).status_code == 200

def test_write_vs_read(client):
    h = as_role(client, "analyst")  # moderation.read only
    assert client.get("/admin/reports", headers=h).status_code == 200
    assert client.patch("/admin/reports/x", headers=h, json={"status": "removed", "reasonCode": "spam"}).status_code == 403

def test_staff_role_grants_owner_only(client, admin):
    h = as_role(client, "security_admin")  # has users.write
    assert client.patch("/admin/users/u4", headers=h, json={"role": "moderator"}).status_code == 403
    assert client.patch("/admin/users/usr_admin", headers=h, json={"suspended": True}).status_code == 403
    assert client.patch("/admin/users/u4", headers=admin, json={"role": "moderator"}).json()["role"] == "moderator"
    assert client.put("/admin/kv/roles/Moderator", headers=admin, json={"perms": []}).status_code == 400

def test_switch_off_owner_only(client, admin):
    h = as_role(client, "super_admin")
    assert client.get("/admin/users", headers=h).status_code == 200
    r = client.put("/admin/config/base", headers=admin, json={"security": {"granularRoles": False}})
    assert r.status_code == 200, r.text
    assert client.get("/admin/users", headers=h).status_code == 403
    assert client.get("/admin/users", headers=admin).status_code == 200
