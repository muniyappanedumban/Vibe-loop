"""R162 (owner, 4 Dec): security, encryption and network. What the check found and fixed: addresses staff type in never reach this
machine or the cloud's metadata address, identity papers survive a key rotation, a Cashfree event is known by what it signs."""
import socket
import pytest
from app import safe_links as S


@pytest.fixture
def dns(monkeypatch):
    table = {}
    def fake(host, *a, **k):
        if host not in table: raise socket.gaierror("no such name")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0)) for ip in table[host]]
    monkeypatch.setattr(socket, "getaddrinfo", fake); return table

def test_outbound_never_reaches_inside(dns):
    dns.update({"hooks.example.com": ["93.184.216.34"], "sneaky.example.com": ["169.254.169.254"], "lan.example.com": ["10.0.0.5"], "both.example.com": ["93.184.216.34", "127.0.0.1"]})
    assert S.outbound_problem("https://hooks.example.com/x") is None
    for u in ("https://sneaky.example.com/", "https://127.0.0.1/", "https://[::1]/", "https://both.example.com/", "https://lan.example.com/", "https://u:p@hooks.example.com/", "https://nowhere.example.com/"):
        assert S.outbound_problem(u), u
    assert S.outbound_problem("https://lan.example.com/", private_ok=True) is None      # our own scanner or LiveKit on the private network
    assert S.outbound_problem("https://sneaky.example.com/", private_ok=True) and S.outbound_problem("smtp.lan.example.com") 

def test_alert_webhook_inside_is_refused(client, admin, dns):
    dns["sneaky.example.com"] = ["169.254.169.254"]
    r = client.put("/admin/ops/alert-sink", headers=admin, json={"webhookUrl": "https://sneaky.example.com/hook"}); assert r.status_code == 400 and "inside" in r.text

def test_identity_papers_survive_a_key_rotation(monkeypatch, tmp_path):
    from cryptography.fernet import Fernet
    from app import crypto_store as C, key_rotation as K, trust
    old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    monkeypatch.setattr(trust, "BLOB_DIR", str(tmp_path))
    try:
        monkeypatch.setenv("MASTER_KEY", old); monkeypatch.delenv("MASTER_KEY_PREVIOUS", raising=False); C.reset()
        (tmp_path / "paper1").write_bytes(C.fernet().encrypt(b"PAN card"))
        monkeypatch.setenv("MASTER_KEY", new); monkeypatch.setenv("MASTER_KEY_PREVIOUS", old); C.reset()
        st = {"unreadable": 0, "rotated": 0}; K._files(st); assert st["files"] == 1 and st["unreadable"] == 0
        monkeypatch.delenv("MASTER_KEY_PREVIOUS"); C.reset()
        assert C.fernet().decrypt((tmp_path / "paper1").read_bytes()) == b"PAN card"      # readable with the new key alone
    finally: monkeypatch.undo(); C.reset()


def test_per_address_limit_is_off_until_set_and_answers_429(client, admin, monkeypatch):
    from app import middleware as MW
    from app.ratelimit import limiter
    assert client.get("/app-config").status_code == 200      # 0 = off, the default: nothing changes today
    monkeypatch.setattr(MW.AddressLimitMiddleware, "most", lambda self: 3); monkeypatch.setattr(MW, "time_due", lambda at: True); limiter.reset()
    codes = [client.get("/app-config").status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and codes[3] == 429 and client.get("/app-config").headers.get("retry-after")
    assert client.post("/webhooks/razorpay", content=b"{}").status_code != 429      # payment webhooks are never counted
    limiter.reset()

def test_daily_sms_total(client, monkeypatch):
    import pytest
    from fastapi import HTTPException
    from app import auth_otp, user_app
    from app.db import SessionLocal
    from app.ratelimit import limiter
    limiter.reset()
    with SessionLocal() as db:
        auth_otp.sms_total(db); limiter.reset()      # the default total is 3000 (owner 14 Dec): one SMS is far below it
        monkeypatch.setattr(user_app, "setting", lambda db, path, *a, **k: 2 if path == "limits.smsPerDayTotal" else None)
        auth_otp.sms_total(db); auth_otp.sms_total(db)
        with pytest.raises(HTTPException) as e: auth_otp.sms_total(db)
        assert e.value.status_code == 429
    limiter.reset()


def test_a_keyed_value_survives_a_new_hmac_root(monkeypatch):
    """R162 (vibeloop1): HMAC_ROOT_KEY can change without breaking what was stored with the old one; upgraded at the next correct use."""
    from app import config, hmac_keys as H
    old, new = "o" * 40, "n" * 40
    monkeypatch.setattr(config, "HMAC_ROOT_KEY", old); monkeypatch.setattr(config, "HMAC_ROOT_KEY_PREVIOUS", "")
    stored = H.macs("two-step-pin", b"482913")[0]
    monkeypatch.setattr(config, "HMAC_ROOT_KEY", new)
    assert H.verify_rotating("two-step-pin", b"482913", lambda m: m == stored) == (False, False)      # without the previous key: gone
    monkeypatch.setattr(config, "HMAC_ROOT_KEY_PREVIOUS", old)
    assert H.verify_rotating("two-step-pin", b"482913", lambda m: m == stored) == (True, True)        # matches, and asks to be stored again
    assert H.verify_rotating("two-step-pin", b"111111", lambda m: m == stored) == (False, False)
    again = H.macs("two-step-pin", b"482913")[0]
    monkeypatch.setattr(config, "HMAC_ROOT_KEY_PREVIOUS", "")
    assert H.verify_rotating("two-step-pin", b"482913", lambda m: m == again) == (True, False)       # after the upgrade the old key can go
    env = {**{k: "k" * 40 + k for k in config.PROD_REQUIRED}, "HMAC_ROOT_KEY": "x" * 40}
    assert not [p for p in config.production_problems({**env, "HMAC_ROOT_KEY_PREVIOUS": "y" * 40}) if "PREVIOUS" in p]
    assert [p for p in config.production_problems({**env, "HMAC_ROOT_KEY_PREVIOUS": "x" * 40}) if "PREVIOUS" in p]      # the same key twice is no rotation
