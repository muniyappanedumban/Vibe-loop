"""Curated #016: staff link blocklist — normalised, versioned, audited; readable by signed-in users only."""


def test_blocklist_roundtrip(client, admin, riya):
    assert client.get("/safety/link-blocklist", headers=riya).json() == {"blockedDomains": [], "version": 0}
    r = client.put("/admin/safety/link-blocklist", headers=admin, json={"blockedDomains": ["https://Evil.Example/x", "bad.in", "nodot", "bad.in"], "reason": "scam wave"}).json()
    assert r == {"blockedDomains": ["bad.in", "evil.example"], "version": 1}
    assert client.get("/safety/link-blocklist", headers=riya).json()["version"] == 1
    assert client.put("/admin/safety/link-blocklist", headers=riya, json={"blockedDomains": [], "reason": "nope"}).status_code == 403
    assert client.get("/safety/link-blocklist").status_code == 401
    put = lambda was: client.put("/admin/safety/link-blocklist", headers=admin, json={"blockedDomains": ["bad.in"], "reason": "test", "was": was}).status_code  # noqa: E731
    assert put(0) == 409 and put(1) == 200      # somebody else saved in between: nothing is overwritten
