def test_onboarding_art(client, admin, riya):
    assert client.get("/onboarding/art", headers=riya).json() == {}
    assert client.put("/admin/onboarding/art", headers=riya, json={"welcome": {"url": "https://x.example/a.png", "alt": "Hello"}}).status_code == 403
    assert client.put("/admin/onboarding/art", headers=admin, json={"nope": {"url": "https://x.example/a.png", "alt": "Hi there"}}).status_code == 400
    assert client.put("/admin/onboarding/art", headers=admin, json={"welcome": {"url": "http://x.example/a.png", "alt": "Hi there"}}).status_code == 400
    assert client.put("/admin/onboarding/art", headers=admin, json={"welcome": {"url": "https://x.example/a.png", "alt": ""}}).status_code == 400
    assert client.put("/admin/onboarding/art", headers=admin, json={"welcome": {"url": "/media/nothere.png", "alt": "Hi there"}}).status_code == 400
    r = client.put("/admin/onboarding/art", headers=admin, json={"welcome": {"url": "https://x.example/a.png", "alt": "Friends waving"}}).json()
    assert r["art"] == {"welcome": {"url": "https://x.example/a.png", "alt": "Friends waving"}}
    assert client.get("/onboarding/art", headers=riya).json()["welcome"]["alt"] == "Friends waving"
    assert client.put("/admin/onboarding/art", headers=admin, json={"welcome": None}).json()["art"] == {}
