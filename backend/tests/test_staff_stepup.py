"""EM-19-031: changing roles, custom roles, staff scope or starting break-glass needs a fresh identity check when step-up is on."""
import pytest
from app import seed
from tests.test_admin_roles import as_role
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

@pytest.mark.parametrize("body", [{"razorpay": {"webhookSecret": "mine"}}, {"cashfreePayouts": {"clientId": "x"}}, {"smtp": {"host": "mail.example.test"}}, {"googleSignIn": {"clientIds": "x"}}, {"maps": {"key": "k"}, "razorpay": {"mode": "live"}}])
def test_config_staff_cannot_change_payment_or_sign_in_keys(client, admin, body):
    h = as_role(client, "ops_admin"); r = client.put("/admin/integrations", headers=h, json=body)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "protected_key", r.text
    v = client.get("/admin/integrations", headers=admin).json()
    assert v["smtp"]["host"] != "mail.example.test" and v["razorpay"]["mode"] == "test" and v["googleSignIn"]["clientIds"] != "x" and v["cashfreePayouts"]["clientId"] != "x"

def test_config_staff_still_save_other_keys_and_send_back_what_they_loaded(client, admin):
    h = as_role(client, "ops_admin"); v = client.get("/admin/integrations", headers=h).json()
    assert client.put("/admin/integrations", headers=h, json={"maps": {"provider": "mapbox"}, "razorpay": {k: v["razorpay"][k] for k in ("mode", "keyId")}}).status_code == 200
    client.put("/admin/integrations", headers=admin, json={"maps": {"provider": "google"}})

def test_the_owner_confirms_before_a_payment_key_changes(client, admin):
    cfg(client, admin, {"security": {"stepUp": True}})
    try:
        r = client.put("/admin/integrations", headers=stale(admin), json={"razorpay": {"keyId": "rzp_test_later"}})
        assert r.status_code == 401 and r.json()["detail"]["code"] == "step_up_required"
    finally: cfg(client, admin, {"security": {"stepUp": False}})
