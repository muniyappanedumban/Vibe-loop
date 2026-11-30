"""Sign-up bot check: off by default; when on, register/signup need a solved, unexpired, single-use challenge and an empty honeypot."""
import hashlib, itertools
from app.botcheck import leading_zero_bits
from tests.test_trust_safety import cfg


def solve(ch):
    for n in itertools.count():
        if leading_zero_bits(hashlib.sha256(f"{ch['salt']}:{n}".encode()).digest()) >= ch["bits"]: return {**{k: ch[k] for k in ("id", "salt", "bits", "exp", "sig")}, "nonce": str(n)}

def reg(client, handle, **kw):
    return client.post("/auth/register", json={"handle": handle, "name": "Test", "email": f"{handle}@example.com", "birthDate": "1995-05-05", **kw})

def on(client, admin, bits=12): cfg(client, admin, {"security": {"signupBotCheck": True, "signupPowBits": bits}})


def test_off_by_default(client):
    assert client.get("/auth/challenge").json()["required"] is False
    assert reg(client, "nobot1").status_code == 200

def test_on_requires_solved_single_use_challenge(client, admin):
    on(client, admin)
    assert reg(client, "nobot2").status_code == 400                                     # no challenge
    ch = client.get("/auth/challenge").json(); assert ch["required"] and ch["bits"] == 12
    bad = {**solve(ch), "nonce": "x"}
    if leading_zero_bits(hashlib.sha256(f"{ch['salt']}:x".encode()).digest()) < 12: assert reg(client, "nobot3", bot=bad).status_code == 400
    good = solve(ch)
    assert reg(client, "human1", bot=good).status_code == 200
    assert reg(client, "human2", bot=good).status_code == 400                           # reused
    ch2 = client.get("/auth/challenge").json(); s2 = solve(ch2)
    assert reg(client, "human3", bot={**s2, "bits": 4}).status_code == 400             # tampered difficulty breaks the signature
    assert reg(client, "human3", bot=s2, website="http://spam").status_code == 400     # honeypot
    ch3 = client.get("/auth/challenge").json()
    r = client.post("/auth/register", json={"handle": "human4", "name": "T", "email": "x@mailinator.com", "birthDate": "1995-05-05", "bot": solve(ch3)})
    assert r.status_code == 400 and "permanent email" in r.json()["detail"]
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "auth.bot_refused").count() >= 4

def test_password_signup_is_covered_too(client, admin):
    on(client, admin)
    body = {"email": "pw1@example.com", "birthDate": "1995-05-05", "password": "Correct-horse-9", "name": "P", "handle": "pwuser1"}
    assert client.post("/auth/signup", json=body).status_code == 400
    assert client.post("/auth/signup", json={**body, "bot": solve(client.get("/auth/challenge").json())}).status_code == 200
