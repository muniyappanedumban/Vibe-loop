from app.db import SessionLocal
from app import models as M
from tests.test_sounds import _audio
from tests.conftest import login

DECL = {"kind": "own_work", "statement": "I recorded this beat myself at home.", "agree": True}

def reviewer(client):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "rights_reviewer"; db.commit(); email = u.email; db.close()
    return login(client, email)

def test_declare_quarantine_review_approve(client, riya):
    url = _audio("sndr1")
    assert client.post("/sounds", headers=riya, json={"mediaUrl": url, "title": "Chai Beat"}).status_code == 400  # no declaration
    assert client.post("/sounds", headers=riya, json={"mediaUrl": url, "title": "x", "declaration": {**DECL, "agree": False}}).status_code == 400
    bad = {"kind": "licensed", "licenseName": "CC BY-NC 4.0", "statement": "Found it online under CC.", "agree": True}
    assert "NonCommercial" in client.post("/sounds", headers=riya, json={"mediaUrl": url, "title": "x", "declaration": bad}).json()["detail"]
    s = client.post("/sounds", headers=riya, json={"mediaUrl": url, "title": "Chai Beat", "declaration": DECL}).json()
    assert s["status"] == "pending"
    assert s["id"] not in [x["id"] for x in client.get("/sounds", headers=riya).json()["items"]]  # quarantined
    rev = reviewer(client)
    q = client.get("/admin/rights/declarations", headers=rev).json(); d = next(x for x in q["items"] if x["soundId"] == s["id"])
    assert client.post(f"/admin/rights/declarations/{d['id']}/approve", json={}, headers=riya).status_code == 403
    assert client.post(f"/admin/rights/declarations/{d['id']}/approve", json={}, headers=rev).json()["status"] == "APPROVED"
    assert s["id"] in [x["id"] for x in client.get("/sounds", headers=riya).json()["items"]]
    db = SessionLocal(); acts = {a.action for a in db.query(M.Audit).filter(M.Audit.action.like("rights.%"))}; db.close()
    assert {"rights.declare", "rights.upload_approve"} <= acts

def test_takedown_strike_appeal_and_repeat_infringer(client, admin, riya):
    rev = reviewer(client)
    client.put("/admin/rights/settings", json={"strikeLimit": 2}, headers=admin)
    ids = []
    for i in range(2):
        s = client.post("/sounds", headers=riya, json={"mediaUrl": _audio(f"sndt{i}x"), "title": f"T{i}", "declaration": DECL}).json()
        d = next(x for x in client.get("/admin/rights/declarations", headers=rev).json()["items"] if x["soundId"] == s["id"])
        client.post(f"/admin/rights/declarations/{d['id']}/approve", json={}, headers=rev)
        assert client.post(f"/admin/rights/declarations/{d['id']}/takedown", json={"reason": "claimed by label"}, headers=rev).json()["status"] == "TAKEN_DOWN"
        ids.append((s["id"], d["id"]))
    me = client.get("/me/rights/declarations", headers=riya).json(); assert me["strikes"] == 2
    blocked = client.post("/sounds", headers=riya, json={"mediaUrl": _audio("sndt9x"), "title": "x", "declaration": DECL})
    assert blocked.status_code == 403  # repeat infringer
    assert next(u for u in client.get("/admin/rights/strikes", headers=rev).json()["users"] if u["userId"] == "usr_riya")["repeatInfringer"]
    sid, did = ids[0]
    assert client.post(f"/me/rights/declarations/{did}/appeal", json={"statement": "This is my own recording, here is the project file."}, headers=riya).json()["status"] == "APPEALED"
    assert client.post(f"/me/rights/declarations/{did}/appeal", json={"statement": "again again again"}, headers=riya).status_code == 409  # once
    client.post(f"/admin/rights/declarations/{did}/approve", json={}, headers=rev)
    assert client.get("/me/rights/declarations", headers=riya).json()["strikes"] == 1  # strike withdrawn on a successful appeal
    assert sid in [x["id"] for x in client.get("/sounds", headers=riya).json()["items"]]

def test_rbac(client, riya):
    assert client.get("/admin/rights/declarations", headers=riya).status_code == 403
    assert client.get("/admin/rights/strikes", headers=riya).status_code == 403
