"""proofKeeper, safeWord, fakeSignals: OFF = 404; own pictures only; SOS reaches trusted contacts once per 10 min; facts for staff."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def test_proof_sos_signals(client, riya, admin, monkeypatch):
    rid = client.post("/reports", headers=riya, json={"target": "usr_admin", "reason": "Spam"}).json()["id"]
    assert client.post(f"/reports/{rid}/shots", headers=riya, json={"media": ["m1"]}).status_code == 404
    assert client.post("/me/sos", headers=riya, json={}).status_code == 404
    for k in ("proofKeeper", "trustedContacts", "safeWord", "fakeSignals"): monkeypatch.setitem(BASE["features"], k, True)
    db = SessionLocal()
    db.merge(M.MediaFile(id="mf_proof1", owner_id="usr_riya", mime="image/jpeg", size=10, kind="image")); db.merge(M.MediaFile(id="mf_other", owner_id="usr_admin", mime="image/jpeg", size=10, kind="image"))
    db.merge(M.KV(ns="trusted", key="usr_riya", value={"ids": ["usr_admin"]})); db.query(M.KV).filter(M.KV.ns == "sos").delete(); db.commit(); db.close()
    assert client.post(f"/reports/{rid}/shots", headers=riya, json={"media": ["mf_other"]}).status_code == 400
    assert client.post(f"/reports/{rid}/shots", headers=riya, json={"media": ["mf_proof1"]}).json()["media"] == ["mf_proof1"]
    g = client.get(f"/admin/reports/{rid}/shots", headers=admin); assert g.json().get("media") == ["mf_proof1"], g.text
    assert client.post("/me/sos", headers=riya, json={"note": "help"}).json()["sent"] == 1
    assert client.post("/me/sos", headers=riya, json={}).json()["again"] is True
    s = client.get("/admin/accounts/usr_riya/signals", headers=admin).json()
    assert {f["fact"] for f in s["facts"]} >= {"No posts", "Open reports"} and "note" in s
    assert client.get("/admin/accounts/usr_riya/signals", headers=riya).status_code in (401, 403)
