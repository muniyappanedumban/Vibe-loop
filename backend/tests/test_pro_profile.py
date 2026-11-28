"""HGV2-03 professional profile: adults only, own-upload portfolio/evidence, visibility, verification desk, can_apply gate."""
from app import models as M
from app.db import SessionLocal
from app.routes_pro_profile import can_apply
from tests.conftest import login
from tests.test_dpdp import make_teen
from tests.test_v4 import upload

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
BODY = {"headline": "Android developer", "skills": ["Kotlin", "kotlin ", "React Native"], "openToWork": True, "jobApplicationsOptIn": True,
        "experience": [{"title": "Developer", "org": "Dendo", "start": "2023-01", "current": True}], "workModes": ["remote"]}

def me(client, h): return client.get("/me", headers=h).json()


def test_create_view_and_apply_gate(client, riya):
    assert client.get("/me/pro-profile", headers=riya).json()["exists"] is False
    p = client.put("/me/pro-profile", headers=riya, json=BODY).json()["profile"]
    assert p["skills"] == ["Kotlin", "React Native"] and p["verified"] is False and p["jobApplicationsOptIn"]
    other = login(client, "u1@demo.vibeloop.app")
    v = client.get(f"/users/{me(client, riya)['handle']}/pro-profile", headers=other).json()
    assert v["headline"] == "Android developer" and "jobApplicationsOptIn" not in v
    with SessionLocal() as db: assert can_apply(db, db.get(M.User, me(client, riya)["id"]))
    client.put("/me/pro-profile", headers=riya, json={**BODY, "visibility": "private"})
    assert client.get(f"/users/{me(client, riya)['handle']}/pro-profile", headers=other).status_code == 404

def test_validation(client, riya):
    assert client.put("/me/pro-profile", headers=riya, json={**BODY, "experience": [{"title": "x", "start": "2024-05", "end": "2023-01"}]}).status_code == 400
    assert client.put("/me/pro-profile", headers=riya, json={**BODY, "workModes": ["beach"]}).status_code == 400
    other_file = upload(client, login(client, "u1@demo.vibeloop.app"), "a.png", PNG)["url"]
    assert client.put("/me/pro-profile", headers=riya, json={**BODY, "portfolio": [{"title": "x", "mediaUrl": other_file}]}).status_code == 400

def test_teens_cannot(client, riya):
    make_teen()
    assert client.put("/me/pro-profile", headers=riya, json=BODY).status_code == 403
    assert client.get("/me/pro-profile", headers=riya).json()["eligible"] is False

def test_verification_desk(client, riya, admin):
    assert client.post("/me/pro-profile/verify", headers=riya, json={"kind": "document", "note": "Offer letter from Dendo attached"}).status_code == 400   # no profile yet
    client.put("/me/pro-profile", headers=riya, json=BODY)
    ev = upload(client, riya, "letter.png", PNG)["url"]
    r = client.post("/me/pro-profile/verify", headers=riya, json={"kind": "document", "note": "Offer letter from Dendo attached", "evidence": [ev]})
    assert r.status_code == 200 and r.json()["profile"]["verification"]["status"] == "pending"
    assert client.post("/me/pro-profile/verify", headers=riya, json={"kind": "document", "note": "again please review"}).status_code == 409
    assert client.get("/admin/pro-verifications", headers=riya).status_code == 403
    q = client.get("/admin/pro-verifications", headers=admin).json()["items"]; assert q and q[0]["handle"] == me(client, riya)["handle"]
    assert client.post(f"/admin/pro-verifications/{me(client, riya)['id']}", headers=admin, json={"decision": "verified", "note": "letter checked"}).status_code == 200
    assert client.get("/me/pro-profile", headers=riya).json()["profile"]["verified"] is True
    assert client.post(f"/admin/pro-verifications/{me(client, riya)['id']}", headers=admin, json={"decision": "verified", "note": "again"}).status_code == 404
    client.delete("/me/pro-profile", headers=riya)
    assert client.get("/me/pro-profile", headers=riya).json()["exists"] is False


def test_publication_approval(client, riya, admin):
    from tests.test_trust_safety import cfg
    cfg(client, admin, {"safety": {"proPublishApproval": True}})
    client.put("/me/pro-profile", headers=riya, json=BODY)
    h = me(client, riya)["handle"]; other = login(client, "u1@demo.vibeloop.app")
    assert client.get(f"/users/{h}/pro-profile", headers=other).status_code == 404          # pending: hidden from others
    assert client.get(f"/users/{h}/pro-profile", headers=riya).status_code == 200          # owner still sees it
    q = client.get("/admin/pro-publications", headers=admin).json()["items"]; uid = me(client, riya)["id"]
    assert any(x["userId"] == uid for x in q)
    assert client.get("/admin/pro-publications", headers=other).status_code in (401, 403)
    r = client.post(f"/admin/pro-publications/{uid}", headers=admin, json={"decision": "published", "note": "looks fine"}); assert r.status_code == 200
    assert client.get(f"/users/{h}/pro-profile", headers=other).status_code == 200
    assert client.post(f"/admin/pro-publications/{uid}", headers=admin, json={"decision": "published", "note": "again"}).status_code == 409


def test_regional_availability(client, riya, admin):
    from tests.test_trust_safety import cfg
    cfg(client, admin, {"access": {"proProfiles": False}})
    r = client.put("/me/pro-profile", headers=riya, json=BODY); assert r.status_code == 403
    cfg(client, admin, {"access": {"proProfiles": True}})
    assert client.put("/me/pro-profile", headers=riya, json=BODY).status_code == 200
