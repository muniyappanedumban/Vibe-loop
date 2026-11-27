"""Security alerts (repeated 2FA failures, new device) and complete data export."""
import json
from app.db import SessionLocal
from app import models as M
from app.routes_trust import export_other_tables, EXPORT_SECRET_COLS

def test_export_includes_other_tables_without_secrets(client, riya):
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "x"})
    ex = client.get("/me/export", headers=riya).json()
    other = ex["otherData"]; assert isinstance(other, dict) and len(other) >= 3, list(other)
    for rows in other.values():
        for r in rows: assert not any(any(t in k.lower() for t in EXPORT_SECRET_COLS) for k in r), r.keys()
    json.dumps(ex, default=str)  # serialisable

def test_mfa_failure_burst_alerts_owner(client):
    from app.crypto_store import encrypt
    from app import seed
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.totp_secret = encrypt("JBSWY3DPEHPK3PXP"); u.mfa_required = True; db.commit(); db.close()
    r = client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": seed.DEMO_PASSWORD}).json()
    ticket = r.get("mfaTicket") or r.get("ticket"); assert ticket, r
    for _ in range(3): assert client.post("/auth/mfa/verify", json={"ticket": ticket, "code": "000000"}).status_code in (400, 401)
    db = SessionLocal(); n = db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.title.like("Someone is trying%")).count(); db.close()
    assert n == 1
