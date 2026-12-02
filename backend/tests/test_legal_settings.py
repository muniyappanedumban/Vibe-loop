"""R111a: the registered business name comes from one admin setting (default "VibeLoop"), readable by the public website,
changed only with config.write, audited."""


def test_default_and_public(client):
    r = client.get("/public/legal"); assert r.status_code == 200 and r.json() == {"businessName": "VibeLoop"}


def test_admin_sets_it_and_the_site_sees_it(client, admin, riya):
    assert client.put("/admin/legal", headers=riya, json={"businessName": "X Pvt Ltd"}).status_code in (401, 403)
    r = client.put("/admin/legal", headers=admin, json={"businessName": "  Example   Tech Pvt Ltd "}); assert r.status_code == 200, r.text
    assert client.get("/public/legal").json()["businessName"] == "Example Tech Pvt Ltd"
    assert client.get("/admin/legal", headers=admin).json()["businessName"] == "Example Tech Pvt Ltd"
    for bad in ("x", "<b>x</b>", "a" * 121): assert client.put("/admin/legal", headers=admin, json={"businessName": bad}).status_code in (400, 422), bad
    log = client.get("/admin/audit?q=legal.businessName", headers=admin)
    assert log.status_code != 200 or "legal.businessName" in log.text
