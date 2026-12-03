"""EM-20-018 account-takeover detection: distributed guessing pauses password sign-in for that account and alerts the owner;
credential stuffing from one network is refused; a sign-in after failures from a new device is flagged."""
import itertools
from app import ato, models as M
from app import ratelimit as RL
from app.db import SessionLocal
from app.seed import DEMO_PASSWORD

EMAIL = "riya@vibeloop.app"

import pytest

@pytest.fixture(autouse=True)
def _clean_ato_state():
    """ATO counters live in process memory without Redis: clear them after each test so other tests' sign-ins aren't flagged."""
    ato.reset(); yield; ato.reset()

def as_ip(monkeypatch, ips):
    it = itertools.cycle(ips)
    monkeypatch.setattr(RL, "client_ip", lambda req: next(it))

def wrong(client, ident=EMAIL): return client.post("/auth/login", json={"email": ident, "password": "not-the-password"})


def test_distributed_guessing_pauses_account(client, monkeypatch):
    ato.reset(); as_ip(monkeypatch, ["1.1.1.1", "2.2.2.2", "3.3.3.3"])
    for _ in range(ato.ACCOUNT_FAILS):
        RL.limiter.reset(); assert wrong(client).status_code == 401
    RL.limiter.reset()
    r = client.post("/auth/login", json={"email": EMAIL, "password": DEMO_PASSWORD})
    assert r.status_code == 429                                                        # even the right password waits
    with SessionLocal() as db:
        for u in db.query(M.User).filter_by(email=EMAIL):   # every account behind that email is told
            assert db.query(M.SecurityEvent).filter_by(user_id=u.id, kind="password_guessing").count() == 1
            assert db.query(M.Notice).filter_by(user_id=u.id).filter(M.Notice.title.like("Someone is trying%")).count() == 1
    assert client.post("/auth/login", json={"email": "admin@vibeloop.app", "password": DEMO_PASSWORD}).status_code == 200   # others unaffected

def test_same_network_failures_dont_lock_account(client, monkeypatch):
    ato.reset(); as_ip(monkeypatch, ["9.9.9.9"])
    for _ in range(ato.ACCOUNT_FAILS):
        RL.limiter.reset(); wrong(client)
    RL.limiter.reset()
    assert client.post("/auth/login", json={"email": EMAIL, "password": DEMO_PASSWORD}).status_code == 200   # rate limit handles a single network

def test_credential_stuffing_blocks_the_network(client, monkeypatch):
    ato.reset(); as_ip(monkeypatch, ["5.5.5.5"])
    for i in range(ato.STUFF_IDENTS):
        RL.limiter.reset(); wrong(client, f"victim{i}@example.com")
    RL.limiter.reset()
    assert client.post("/auth/login", json={"email": EMAIL, "password": DEMO_PASSWORD}).status_code == 429
    as_ip(monkeypatch, ["6.6.6.6"])
    assert client.post("/auth/login", json={"email": EMAIL, "password": DEMO_PASSWORD}).status_code == 200    # other networks fine

def test_a_busy_shared_network_is_not_stuffing(client, monkeypatch):
    """Thousands of people behind one mobile address: as many mistype as before, but others get in."""
    ato.reset(); as_ip(monkeypatch, ["5.5.5.5"]); monkeypatch.setattr(ato, "STUFF_IDENTS", 10)
    for i in range(3): ato._add("g:5.5.5.5", f"usr_{i}")
    for i in range(11):
        RL.limiter.reset(); assert wrong(client, f"person{i}@example.com").status_code == 401
    RL.limiter.reset(); assert client.post("/auth/login", json={"email": EMAIL, "password": DEMO_PASSWORD}).status_code == 200
    for i in range(11, 18):      # 18 wrong accounts beside 4 right ones: that is guessing again
        RL.limiter.reset(); wrong(client, f"person{i}@example.com")
    RL.limiter.reset(); assert client.post("/auth/login", json={"email": EMAIL, "password": DEMO_PASSWORD}).status_code == 429

def test_new_device_after_failures_is_flagged(client, monkeypatch):
    ato.reset(); as_ip(monkeypatch, ["7.7.7.7"])
    for _ in range(3):
        RL.limiter.reset(); wrong(client)
    RL.limiter.reset()
    r = client.post("/auth/login", headers={"x-device-id": "dev-new-attacker", "x-device-name": "Unknown phone"}, json={"email": EMAIL, "password": DEMO_PASSWORD})
    assert r.status_code == 200
    with SessionLocal() as db:
        assert db.query(M.SecurityEvent).filter_by(user_id=r.json()["user"]["id"], kind="suspicious_sign_in").count() == 1
