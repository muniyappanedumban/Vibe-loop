"""EM-02-032: permanent deletes in the admin API need a fresh confirmation (step-up, scope admin_change)."""
from app import seed
from tests.test_stepup import stale
from tests.test_trust_safety import cfg


def test_admin_delete_needs_step_up(client, admin):
    client.post("/admin/pages", headers=admin, json={"slug": "temp-page", "kind": "page", "title": "Temp", "body": "x"})
    old = stale(admin)
    cfg(client, admin, {"security": {"stepUp": True}})
    r = client.delete("/admin/pages/temp-page", headers=old)
    assert r.status_code == 401 and r.json()["detail"]["scope"] == "admin_change"
    assert client.get("/admin/pages/temp-page", headers=old).status_code == 200          # reads are unaffected
    tok = client.post("/me/step-up", headers=old, json={"scope": "admin_change", "password": seed.DEMO_PASSWORD}).json()["stepUpToken"]
    assert client.delete("/admin/pages/temp-page", headers={**old, "X-Step-Up": tok}).status_code == 200
    client.post("/admin/pages", headers=admin, json={"slug": "temp-page2", "kind": "page", "title": "Temp", "body": "x"})
    assert client.delete("/admin/pages/temp-page2", headers=admin).status_code == 200    # signed in < 5 min ago


def test_off_switch_keeps_old_behaviour(client, admin):
    client.post("/admin/pages", headers=admin, json={"slug": "temp-page3", "kind": "page", "title": "Temp", "body": "x"})
    assert client.delete("/admin/pages/temp-page3", headers=stale(admin)).status_code == 200
    assert client.delete("/me/content-prefs/999999", headers=stale(admin)).status_code in (404, 405)  # not an admin path
