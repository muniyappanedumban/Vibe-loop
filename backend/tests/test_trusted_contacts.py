"""Trusted contacts (features.trustedContacts OFF): only mutual followers; staff ask; answers recorded; nothing unlocks by itself."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def _mutual(a, b):
    db = SessionLocal()
    for x, y in ((a, b), (b, a)): db.merge(M.Edge(user_id=x, kind="follow", target=y))
    db.commit(); db.close()


def test_trusted_flow(client, riya, admin, monkeypatch):
    assert client.get("/me/trusted-contacts", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "trustedContacts", True)
    db = SessionLocal(); db.query(M.Edge).filter(M.Edge.kind == "follow", ((M.Edge.user_id == "usr_riya") & (M.Edge.target == "usr_admin")) | ((M.Edge.user_id == "usr_admin") & (M.Edge.target == "usr_riya"))).delete(synchronize_session=False); db.commit(); db.close()
    assert client.put("/me/trusted-contacts", headers=riya, json={"ids": ["usr_admin"]}).status_code == 400
    _mutual("usr_riya", "usr_admin")
    assert [c["id"] for c in client.put("/me/trusted-contacts", headers=riya, json={"ids": ["usr_admin", "usr_riya"]}).json()["contacts"]] == ["usr_admin"]
    assert client.post("/admin/recovery/usr_riya/ask-trusted", headers=riya, json={}).status_code in (401, 403)
    rid = client.post("/admin/recovery/usr_riya/ask-trusted", headers=admin, json={"note": "lost phone"}).json()["rid"]
    asks = client.get("/me/vouch-asks", headers=admin).json()["asks"]
    assert rid in [a["rid"] for a in asks]
    assert client.post(f"/me/vouch-asks/{rid}", headers=admin, json={"yes": True}).json()["ok"]
    v = client.get("/admin/recovery/usr_riya/vouches", headers=admin).json()["asks"]
    assert any(x["rid"] == rid and x["yes"] == 1 for x in v)
    assert client.post(f"/me/vouch-asks/{rid}", headers=riya, json={"yes": True}).status_code == 404
