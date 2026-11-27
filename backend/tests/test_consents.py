from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_consent_flow_reconsent_and_export(client, admin, riya):
    me = client.get("/me/consents", headers=riya).json(); assert set(me["needsConsent"]) == {"terms", "privacy"}
    v = client.get("/legal/versions").json()
    assert client.post("/me/consents", json={"document": "terms", "version": "old", "accepted": True}, headers=riya).status_code == 409
    for d in ("terms", "privacy"): client.post("/me/consents", json={"document": d, "version": v[d], "accepted": True}, headers=riya)
    assert client.get("/me/consents", headers=riya).json()["needsConsent"] == []
    client.put("/admin/legal/versions", json={"privacy": "2027-01-01"}, headers=admin)  # new policy → asked again
    assert client.get("/me/consents", headers=riya).json()["needsConsent"] == ["privacy"]
    client.post("/me/consents", json={"document": "marketing", "version": v["marketing"], "accepted": True}, headers=riya)
    client.post("/me/consents", json={"document": "marketing", "version": v["marketing"], "accepted": False}, headers=riya)  # withdraw
    assert client.get("/me/consents", headers=riya).json()["documents"]["marketing"]["accepted"] is False
    exp = client.get("/me/export", headers=riya).json(); assert len(exp["consents"]) == 4
    h = client.get("/admin/privacy/consents?userId=usr_riya", headers=admin).json(); assert [x["accepted"] for x in h["history"]][-1] is False
    st = client.get("/admin/privacy/consents/stats", headers=admin).json(); assert st["versions"]["privacy"] == "2027-01-01"
    db = SessionLocal(); acts = {a.action for a in db.query(M.Audit).filter(M.Audit.action.like("consent.%") | M.Audit.action.like("legal.%"))}; db.close()
    assert {"consent.accept", "consent.withdraw", "legal.versions"} <= acts

def test_rbac(client, riya):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "marketing_admin"; db.commit(); email = u.email; db.close()
    h = login(client, email)
    for hd in (h, riya):
        assert client.get("/admin/privacy/consents?userId=usr_riya", headers=hd).status_code == 403
        assert client.put("/admin/legal/versions", json={"terms": "x"}, headers=hd).status_code == 403
