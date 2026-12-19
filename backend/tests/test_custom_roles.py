"""EM-19-020/021: owner builds custom roles from permission groups + single permissions; holders get exactly those perms."""
from app.perms import expand_actions
from tests.conftest import login


def me(c, h): return c.get("/me", headers=h).json()

def test_custom_role_lifecycle(client, admin):
    assert "moderation" in client.get("/admin/permission-groups", headers=admin).json()["groups"]
    r = client.put("/admin/custom-roles/trust_lead", headers=admin, json={"label": "Trust lead", "groups": ["moderation"], "perms": ["audit.read"]}).json()
    assert set(r["perms"]) == {"moderation.read", "moderation.write", "audit.read"}
    g = client.get("/admin/permission-groups", headers=admin).json()["groups"]; assert "staff_people.write" in g["hr"] and not {"finance.read", "finance.write"} & set(g["hr"])
    d = set(client.put("/admin/custom-roles/dept_lead", headers=admin, json={"label": "Department manager", "groups": ["department_manager"]}).json()["perms"])
    from app.perms import expand_actions; d = expand_actions(d); assert "staff_people.approve" in d and "staff_people.delete" not in d; assert client.delete("/admin/custom-roles/dept_lead", headers=admin).status_code == 200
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

def test_moving_someone_off_an_own_role_frees_it(client, admin):
    assert client.put("/admin/custom-roles/short_lead", headers=admin, json={"label": "Short lead", "perms": ["audit.read"]}).status_code == 200
    uid = me(client, login(client, "u2@demo.vibeloop.app"))["id"]
    assert client.post(f"/admin/users/{uid}/custom-role", headers=admin, json={"name": "short_lead"}).status_code == 200
    got = client.get("/admin/custom-roles", headers=admin).json()["roles"]["short_lead"]; assert got["holders"] == [uid] and uid in got["handles"]
    assert client.patch(f"/admin/users/{uid}", headers=admin, json={"role": "fan"}).status_code == 200
    assert client.get("/admin/custom-roles", headers=admin).json()["roles"]["short_lead"]["holders"] == []
    assert client.delete("/admin/custom-roles/short_lead", headers=admin).status_code == 200      # was 409 for ever
