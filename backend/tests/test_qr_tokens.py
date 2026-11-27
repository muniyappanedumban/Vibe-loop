"""HGV2-09 QR tokens: create, preview, join/request, limits, expiry, revoke, rotate, permissions, hashing, switch."""
from concurrent.futures import ThreadPoolExecutor
from app import routes_qr as Q
from app.db import SessionLocal
from app import models as M
from app.security import make_access


def person(uid):
    with SessionLocal() as db:
        u = db.get(M.User, uid) or M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role="user", password_hash="!x")
        db.merge(u); db.commit(); u = db.get(M.User, uid)
        return {"Authorization": f"Bearer {make_access(u)}"}


def on(c, admin, value=True):
    r = c.put("/admin/config/base", headers=admin, json={"features": {"qrTokens": value, "hoodWatch": True}}); assert r.status_code == 200, r.text

def hood(c, h):
    r = c.post("/towns", json={"name": "Chai Lovers", "open": False}, headers=h); assert r.status_code == 200, r.text; return r.json()["id"]


def test_off_by_default(client, riya):
    assert client.post("/qr", json={"kind": "join", "targetId": "x"}, headers=riya).status_code == 403


def test_join_single_use_and_hash_only(client, admin, riya):
    on(client, admin); tid = hood(client, riya)
    r = client.post("/qr", json={"kind": "join", "targetId": tid, "maxUses": 1}, headers=riya); assert r.status_code == 200, r.text
    tok = r.json()["token"]; assert r.json()["link"].endswith(tok)
    with SessionLocal() as db:   # only the hash is stored
        x = db.get(Q.QrToken, r.json()["id"]); assert x.token_hash == Q._hash(tok) and tok not in x.token_hash
    arjun = person("usr_qr_a")
    p = client.get(f"/qr/scan/{tok}", headers=arjun).json(); assert p["kind"] == "join" and p["target"]["id"] == tid and not p["alreadyMember"]
    assert client.post(f"/qr/scan/{tok}", headers=arjun).json()["joined"] is True
    assert client.post(f"/qr/scan/{tok}", headers=admin).status_code == 410   # used up
    assert client.get(f"/qr/scan/{tok}", headers=admin).status_code == 410


def test_concurrent_scans_never_exceed_limit(client, admin, riya):
    on(client, admin); tid = hood(client, riya)
    tok = client.post("/qr", json={"kind": "request", "targetId": tid, "maxUses": 1}, headers=riya).json()["token"]
    users = [person("usr_qr_b"), person("usr_qr_c")]
    with ThreadPoolExecutor(2) as ex: codes = list(ex.map(lambda h: client.post(f"/qr/scan/{tok}", headers=h).status_code, users))
    assert sorted(codes) == [200, 410]
    with SessionLocal() as db: assert db.scalar(Q.select(Q.QrToken.uses).where(Q.QrToken.token_hash == Q._hash(tok))) == 1


def test_request_revoke_rotate_expiry_and_permissions(client, admin, riya):
    on(client, admin); tid = hood(client, riya); arjun = person("usr_qr_a")
    assert client.post("/qr", json={"kind": "join", "targetId": tid}, headers=arjun).status_code == 403   # not a manager
    a = client.post("/qr", json={"kind": "request", "targetId": tid}, headers=riya).json()
    assert client.post(f"/qr/scan/{a['token']}", json={"note": "hi"}, headers=arjun).json()["requested"] is True
    rot = client.post(f"/qr/{a['id']}/rotate", headers=riya).json()
    assert client.get(f"/qr/scan/{a['token']}", headers=admin).status_code == 410            # old code revoked
    assert client.get(f"/qr/scan/{rot['token']}", headers=admin).status_code == 200
    assert client.post(f"/qr/{rot['id']}/revoke", headers=arjun).status_code == 403
    assert client.post(f"/qr/{rot['id']}/revoke", headers=riya).json()["state"] == "revoked"
    states = {x["id"]: x["state"] for x in client.get(f"/qr?targetId={tid}", headers=riya).json()}
    assert states[a["id"]] == "revoked" and states[rot["id"]] == "revoked"
    e = client.post("/qr", json={"kind": "join", "targetId": tid}, headers=riya).json()
    with SessionLocal() as db: db.get(Q.QrToken, e["id"]).expires_at = 1; db.commit()
    assert client.get(f"/qr/scan/{e['token']}", headers=admin).status_code == 410
    assert client.get("/qr/scan/not-a-real-token-xyz", headers=admin).status_code == 404


def test_rules_and_bans_still_apply(client, admin, riya):
    on(client, admin); tid = hood(client, riya); assert client.patch(f"/towns/{tid}/settings", json={"rules": "Be kind"}, headers=riya).status_code == 200
    tok = client.post("/qr", json={"kind": "join", "targetId": tid}, headers=riya).json()["token"]
    arjun = person("usr_qr_a")
    assert client.post(f"/qr/scan/{tok}", headers=arjun).status_code == 428
    assert client.post(f"/qr/scan/{tok}", json={"acceptRules": True}, headers=arjun).json()["joined"]
    assert client.post(f"/qr/scan/{tok}", json={"acceptRules": True}, headers=arjun).status_code == 409
