"""EM-19-031: changing roles, custom roles, staff scope or starting break-glass needs a fresh identity check when step-up is on."""
from app import seed
from tests.test_stepup import stale
from tests.test_trust_safety import cfg

def test_role_and_scope_changes_need_step_up(client, admin):
    cfg(client, admin, {"security": {"stepUp": True}})
    old = stale(admin)
    r = client.put("/admin/roles/support", headers=old, json={"perms": ["support.read"]})
    assert r.status_code == 401 and r.json()["detail"]["scope"] == "admin_change"
    assert client.put("/admin/staff/usr_riya/scope", headers=old, json={"modules": ["hush"], "zones": []}).status_code == 401
    tok = client.post("/me/step-up", headers=old, json={"scope": "admin_change", "password": seed.DEMO_PASSWORD}).json()["stepUpToken"]
    assert client.put("/admin/roles/support", headers={**old, "X-Step-Up": tok}, json={"perms": ["support.read"]}).status_code == 200
    assert client.put("/admin/roles/support", headers=admin, json={"perms": ["support.read", "support.write"]}).status_code == 200   # fresh sign-in counts
