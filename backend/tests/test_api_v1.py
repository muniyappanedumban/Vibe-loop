"""/v1 aliases: same answer as the plain path, the same checks, and an API-Version header; the plain path is unchanged."""


def test_v1_is_the_same_route(client, riya):
    a = client.get("/me", headers=riya); b = client.get("/v1/me", headers=riya)
    assert a.status_code == b.status_code == 200 and a.json()["id"] == b.json()["id"]
    assert b.headers.get("api-version") == "1" and "api-version" not in a.headers


def test_v1_keeps_every_check(client):
    assert client.get("/v1/me").status_code == client.get("/me").status_code == 401
    a = client.get("/v1/admin/features").status_code; assert a == client.get("/admin/features").status_code and a != 200, a
    assert client.get("/v1x/me").status_code == 404
