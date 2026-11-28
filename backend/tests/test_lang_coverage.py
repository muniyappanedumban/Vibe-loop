from app import lang_coverage as LC

def test_register_has_22_plus_en():
    assert len(LC.REGISTER) == 23 and len(LC.CODES) == 23

def test_coverage_and_review(client, admin):
    r = client.get("/admin/languages/coverage", headers=admin); assert r.status_code == 200
    rows = {x["code"]: x for x in r.json()["rows"]}
    assert rows["en"]["status"] == "base" and rows["sat"]["status"] == "none"
    assert all(x["status"] != "reviewed" for x in rows.values())
    # partial language cannot be marked reviewed
    assert client.put("/admin/languages/sat/review", headers=admin, json={"reviewer": "A Person", "native": True}).status_code == 400
    assert client.put("/admin/languages/hi/review", headers=admin, json={"reviewer": "A Person"}).status_code == 400
    assert client.put("/admin/languages/xx/review", headers=admin, json={"reviewer": "A Person", "native": True}).status_code == 404
    # fill every string for gu, then review succeeds
    strings = {k: "x" for k in LC.ref_keys()}
    assert client.put("/admin/config/lang:gu", headers=admin, json={"languages": {"strings": strings}}).status_code == 200
    ok = client.put("/admin/languages/gu/review", headers=admin, json={"reviewer": "A Person", "native": True})
    assert ok.status_code == 200, ok.text
    rows = {x["code"]: x for x in client.get("/admin/languages/coverage", headers=admin).json()["rows"]}
    assert rows["gu"]["status"] == "reviewed" and rows["gu"]["review"]["reviewer"] == "A Person"
    assert client.delete("/admin/languages/gu/review", headers=admin).status_code == 200
    assert client.get("/admin/languages/coverage", headers=admin).json()["rows"][5]["status"] == "draft"

def test_staff_only(client, riya):
    assert client.get("/admin/languages/coverage", headers=riya).status_code in (401, 403)
