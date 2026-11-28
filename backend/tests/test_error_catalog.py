"""CAT10K M089.A10: errors carry a stable code; detail text unchanged; catalogue endpoint lists codes."""
def test_codes(client, riya):
    r = client.get("/me"); assert r.status_code == 401 and r.json()["code"] == "auth_required" and r.json()["detail"]
    r = client.get("/posts/does-not-exist-xyz", headers=riya); assert r.status_code in (404, 405) and "code" in r.json()
    r = client.put("/me/media-prefs", headers=riya, json={"autoplay": "sometimes"}); assert r.status_code == 422 and r.json()["code"] == "invalid"
    codes = {x["code"] for x in client.get("/errors/catalog").json()["items"]}
    assert {"auth_required", "feature_off", "rate_limited", "step_up_required"} <= codes
