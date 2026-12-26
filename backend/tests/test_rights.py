from app.db import SessionLocal
from app import models as M
from app.models_sounds import Sound
from tests.conftest import login

CC0 = {"type": "sound", "title": "Morning Raga", "rightsHolder": "Asha Rao", "source": "open_license", "licenseName": "CC BY", "licenseVersion": "4.0",
       "licenseUrl": "https://creativecommons.org/licenses/by/4.0/", "permissions": {"commercial": True, "edit": True, "inApp": True, "redistribute": False},
       "attribution": "Morning Raga by Asha Rao (CC BY 4.0)", "composition": {"holder": "Asha Rao", "license": "CC BY 4.0"},
       "recording": {"holder": "Asha Rao", "license": "CC BY 4.0"}}

def staff(client, uid, role):
    db = SessionLocal(); u = db.get(M.User, uid); u.role = role; db.commit(); email = u.email; db.close()
    return login(client, email)

def _sound(sid="snd_rights1"):
    db = SessionLocal(); db.add(Sound(id=sid, title="Morning Raga", url=f"/media/{sid}.mp3", source="library", created_by="u5")); db.commit(); db.close()

def test_library_sound_hidden_until_approved(client, admin, riya):
    _sound()
    assert "snd_rights1" not in [s["id"] for s in client.get("/sounds", headers=riya).json()["items"]]  # PENDING → not selectable
    rev = staff(client, "u5", "rights_reviewer")
    a = client.post("/admin/rights/assets", json={**CC0, "refId": "snd_rights1"}, headers=admin).json()
    assert a["status"] == "PENDING_REVIEW" and a["problems"] == []
    assert client.post(f"/admin/rights/assets/{a['id']}/approve", headers=admin).status_code == 403  # filer can't approve
    ok = client.post(f"/admin/rights/assets/{a['id']}/approve", headers=rev).json(); assert ok["status"] == "APPROVED"
    assert "snd_rights1" in [s["id"] for s in client.get("/sounds", headers=riya).json()["items"]]
    assert client.post(f"/admin/rights/assets/{a['id']}/suspend", json={"reason": "takedown notice"}, headers=rev).json()["status"] == "SUSPENDED"
    assert "snd_rights1" not in [s["id"] for s in client.get("/sounds", headers=riya).json()["items"]]
    h = client.get(f"/admin/rights/assets/{a['id']}", headers=rev).json()["history"]
    assert [e["action"] for e in h] == ["create", "approve", "suspend"]
    db = SessionLocal(); assert {x.action for x in db.query(M.Audit).filter(M.Audit.action.like("rights.%"))} >= {"rights.create", "rights.approve", "rights.suspend"}; db.close()

def test_licence_rules(client, admin):
    rev = staff(client, "u5", "rights_reviewer")
    def tryit(**over):
        a = client.post("/admin/rights/assets", json={**CC0, **over}, headers=admin).json()
        r = client.post(f"/admin/rights/assets/{a['id']}/approve", headers=rev)
        return r.status_code, (r.json().get("detail") or {}).get("problems", []) if r.status_code == 400 else []
    code, p = tryit(licenseName="CC BY-NC", permissions={**CC0["permissions"], "commercial": False})
    assert code == 400 and any("NonCommercial" in x for x in p)
    code, p = tryit(licenseName="CC BY-ND", permissions={**CC0["permissions"], "edit": False})
    assert code == 400 and any("NoDerivatives" in x for x in p)
    code, p = tryit(recording=None); assert code == 400 and any("recording rights" in x for x in p)
    code, p = tryit(composition={"holder": "Big Label", "license": "CC BY-NC-SA 4.0"}); assert code == 400 and any("NonCommercial" in x for x in p)
    code, p = tryit(expiresAt=1); assert code == 400 and any("expired" in x for x in p)
    assert tryit()[0] == 200

def test_roles(client, admin):
    rev = staff(client, "u5", "rights_reviewer"); aud = staff(client, "u6", "auditor")
    assert client.get("/admin/rights/assets", headers=aud).status_code == 200          # auditor reads everything
    assert client.post("/admin/rights/assets", json=CC0, headers=aud).status_code == 403  # …and changes nothing
    assert client.get("/admin/money/orders", headers=aud).status_code == 200
    assert client.put("/admin/money/methods", json={"card": False}, headers=aud).status_code == 403
    assert client.get("/admin/money/orders", headers=rev).status_code == 403            # reviewer is scoped to rights
    db = SessionLocal(); u = db.get(M.User, "u4"); u.role = "creator"; db.commit(); email = u.email; db.close()
    assert client.get("/admin/rights/assets", headers=login(client, email)).status_code == 403

def test_backfill_is_pending_and_idempotent(client, admin):
    _sound("snd_bf1")
    client.put("/admin/media/presets", json=[{"id": "festive", "lens": "festival", "name": "Festive"}], headers=admin)
    r = client.post("/admin/rights/backfill", headers=admin).json(); assert r["filed"]["sound"] >= 1 and r["filed"]["preset"] == 1
    assert client.post("/admin/rights/backfill", headers=admin).json()["filed"] == {"sound": 0, "preset": 0}
    rows = client.get("/admin/rights/assets?q=snd_bf1", headers=admin).json()["assets"]
    assert rows[0]["status"] == "PENDING_REVIEW" and rows[0]["license"]["name"] == "unknown"
    full = client.get(f"/admin/rights/assets/{rows[0]['id']}", headers=admin).json(); assert full["problems"]  # can't be approved as is

def test_retire_from_any_state_and_only_an_edit_brings_it_back(client, admin):
    rev = staff(client, "u5", "rights_reviewer"); a = client.post("/admin/rights/assets", json={**CC0, "refId": "snd_ret"}, headers=admin).json()["id"]; go = lambda do, h=rev, **b: client.post(f"/admin/rights/assets/{a}/{do}", json=b, headers=h)
    assert go("approve").status_code == 200 and go("retire").status_code == 400 and go("retire", reason="a newer one is used").json()["status"] == "RETIRED"
    assert go("retire", reason="again, please").status_code == 409 and go("approve").status_code == 409 and client.get("/admin/rights/check?type=sound&refId=snd_ret", headers=rev).json()["usable"] is False
    assert client.put(f"/admin/rights/assets/{a}", json={**CC0, "refId": "snd_ret"}, headers=admin).json()["status"] == "PENDING_REVIEW" and client.get("/admin/rights/assets", headers=rev).json()["counts"].get("RETIRED", 0) == 0

def test_many_at_once_keep_the_second_person(client, admin):
    rev = staff(client, "u5", "rights_reviewer"); mk = lambda h, **k: client.post("/admin/rights/assets", json={**CC0, **k}, headers=h).json()["id"]
    good, own, bad = mk(admin), mk(rev), mk(admin, recording=None); r = client.post("/admin/rights/approve-many", headers=rev, json={"ids": [good, own, bad]}).json()
    assert r["approved"] == 1 and {x["id"] for x in r["left"]} == {own, bad} and client.post("/admin/rights/approve-many", headers=rev, json={"ids": []}).status_code == 422
