"""vlq #330: profile tagline (creator / content writer / professional / custom) + links on the public creator profile."""

def test_tagline_saved_cleaned_and_public(client, riya):
    r = client.patch("/me/profile", headers=riya, json={"tagline": "  Professional   Content Writer ", "links": ["https://vibeloop.app/riya"]})
    assert r.status_code == 200, r.text; assert r.json()["tagline"] == "Professional Content Writer"
    me = client.get("/me/profile", headers=riya).json(); assert me["tagline"] == "Professional Content Writer"
    pub = client.get(f"/users/{me['id']}/posts", headers=riya).json()["user"]
    assert pub["tagline"] == "Professional Content Writer" and pub["links"] == ["https://vibeloop.app/riya"]

def test_tagline_rejects_links_handles_and_long(client, riya):
    for t in ("Follow www.spam.com", "DM @someone", "https://x.y", "x" * 41):
        assert client.patch("/me/profile", headers=riya, json={"tagline": t}).status_code in (400, 422), t
    assert client.patch("/me/profile", headers=riya, json={"tagline": ""}).json()["tagline"] == ""
