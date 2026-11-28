"""EM-19-024 action-level permissions: delete / approve / export are implied by area write (no change for existing roles)
and can be withheld per role by listing actions or <area>.limited."""
from app import models as M
from app.db import SessionLocal
from app.perms import expand_actions
from tests.conftest import login

def test_expand_is_backward_compatible():
    assert {"users.delete", "users.approve", "users.export"} <= expand_actions({"users.read", "users.write"})
    lim = expand_actions({"users.read", "users.write", "users.limited"})
    assert "users.delete" not in lim and "users.limited" not in lim and "users.write" in lim
    assert expand_actions({"users.write", "users.export"}) & {"users.delete", "users.approve"} == set()
    assert "audit.export" not in expand_actions({"audit.read"})

def test_limited_role_blocks_delete_and_export(client, admin):
    h = login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db:
        db.get(M.User, client.get("/me", headers=h).json()["id"]).role = "security_admin"; db.commit()
    r = client.get("/admin/roles", headers=admin).json(); assert "users.delete" in r["actions"]["permissions"]
    base = [p for p in r["matrix"]["security_admin"] if not p.endswith((".delete", ".approve", ".export"))]
    assert client.put("/admin/roles/security_admin", headers=admin, json={"perms": base + ["privacy.limited"]}).status_code == 200
    mine = client.get("/admin/me/permissions", headers=h).json()["perms"]
    assert "privacy.export" not in mine and "privacy.read" in mine
    assert client.get("/admin/privacy/users/usr_riya/export", headers=h).status_code == 403
    assert client.put("/admin/roles/security_admin", headers=admin, json={"perms": base + ["privacy.export"]}).status_code == 200
    assert client.get("/admin/privacy/users/usr_riya/export", headers=h).status_code != 403
