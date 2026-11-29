"""EM-19-020/021: owner builds custom roles from permission groups + single permissions; holders get exactly those perms."""
from app.perms import expand_actions
from tests.conftest import login


def me(c, h): return c.get("/me", headers=h).json()

def test_custom_role_lifecycle(client, admin):
    assert "moderation" in client.get("/admin/permission-groups", headers=admin).json()["groups"]
    r = client.put("/admin/custom-roles/trust_lead", headers=admin, json={"label": "Trust lead", "groups": ["moderation"], "perms": ["audit.read"]}).json()
    assert set(r["perms"]) == {"moderation.read", "moderation.write", "audit.read"}
    assert client.put("/admin/custom-roles/Bad Name", headers=admin, json={"label": "Bad", "perms": ["audit.read"]}).status_code == 400
    assert client.put("/admin/custom-roles/x_empty", headers=admin, json={"label": "Empty"}).status_code == 400
    u1 = login(client, "u1@demo.vibeloop.app"); uid = me(client, u1)["id"]
    assert client.post(f"/admin/users/{uid}/custom-role", headers=admin, json={"name": "trust_lead"}).json()["role"] == "custom"
    h = login(client, "u1@demo.vibeloop.app")
    p = client.get("/admin/me/permissions", headers=h).json(); assert p["role"] == "custom" and set(p["perms"]) == expand_actions(set(r["perms"]))
    assert client.get("/admin/reports", headers=h).status_code == 200                 # moderation.read
    assert client.get("/admin/money/settings", headers=h).status_code == 403          # not finance
    assert client.put("/admin/custom-roles/other", headers=h, json={"label": "Other", "perms": ["audit.read"]}).status_code == 403   # owner only
    assert client.delete("/admin/custom-roles/trust_lead", headers=admin).status_code == 409   # still held
    assert client.get("/admin/custom-roles", headers=admin).json()["roles"]["trust_lead"]["holders"] == [uid]
