"""Sign in from a signed-in device: rotating device code + approve-by-push; SMTP email adapter."""
from app import models as M


def _handle(client, h): return client.get("/me", headers=h).json()["handle"]


def test_device_code_login_single_use_and_alert(client, riya):
    h = _handle(client, riya)
    c = client.post("/me/device-code", headers=riya).json(); assert len(c["code"]) == 6 and c["expiresIn"] == 60
    new = {"x-device-id": "dev-newphone-1", "x-device-name": "Pixel 9"}
    r = client.post("/auth/device-code", headers=new, json={"handle": h, "code": c["code"]}); assert r.status_code == 200, r.text
    assert r.json().get("token") or r.json().get("mfaTicket") or r.json().get("ticket")
    assert client.post("/auth/device-code", headers=new, json={"handle": h, "code": c["code"]}).status_code == 400   # single use
    ev = client.get("/me/security-events", headers=riya).json()
    assert any(e.get("kind") == "new_device" for e in (ev.get("items", ev) if isinstance(ev, dict) else ev))


def test_new_code_supersedes_old_and_unknown_handle_same_error(client, riya):
    h = _handle(client, riya)
    a = client.post("/me/device-code", headers=riya).json()["code"]; b = client.post("/me/device-code", headers=riya).json()["code"]
    if a != b: assert client.post("/auth/device-code", json={"handle": h, "code": a}).status_code == 400
    x = client.post("/auth/device-code", json={"handle": "@nobody_here_zz", "code": "123456"})
    assert x.status_code == 400 and x.json()["detail"] == "Invalid or expired code"


def test_lockout_after_5_wrong_even_across_new_codes(client, riya):
    h = _handle(client, riya)
    for i in range(5):
        c = client.post("/me/device-code", headers=riya).json()["code"]
        wrong = "000000" if c != "000000" else "111111"
        assert client.post("/auth/device-code", json={"handle": h, "code": wrong}).status_code in (400, 429)
    c = client.post("/me/device-code", headers=riya).json()["code"]
    assert client.post("/auth/device-code", json={"handle": h, "code": c}).status_code == 429


def test_approve_by_push_flow(client, riya):
    h = _handle(client, riya)
    rq = client.post("/auth/device-approve", headers={"x-device-name": "Galaxy S25"}, json={"handle": h}).json()
    assert client.post("/auth/device-approve/poll", json={"requestId": rq["requestId"], "secret": rq["secret"]}).json()["status"] == "pending"
    items = client.get("/me/device-approvals", headers=riya).json()["items"]; assert items[0]["device"] == "Galaxy S25"
    assert client.post("/auth/device-approve/poll", json={"requestId": rq["requestId"], "secret": "x" * 32}).status_code == 400   # wrong secret
    assert client.post(f"/me/device-approvals/{rq['requestId']}", headers=riya, json={"approve": True}).json()["status"] == "approved"
    p = client.post("/auth/device-approve/poll", json={"requestId": rq["requestId"], "secret": rq["secret"]}).json(); assert p["status"] == "approved"
    assert client.post("/auth/device-approve/poll", json={"requestId": rq["requestId"], "secret": rq["secret"]}).json()["status"] == "expired"  # single use


def test_deny_and_unknown_handle_never_approves(client, riya, admin):
    h = _handle(client, riya)
    rq = client.post("/auth/device-approve", json={"handle": h}).json()
    assert client.post(f"/me/device-approvals/{rq['requestId']}", headers=admin, json={"approve": True}).status_code == 404   # not your request
    client.post(f"/me/device-approvals/{rq['requestId']}", headers=riya, json={"approve": False})
    assert client.post("/auth/device-approve/poll", json={"requestId": rq["requestId"], "secret": rq["secret"]}).json()["status"] == "denied"
    fake = client.post("/auth/device-approve", json={"handle": "@nobody_here_zz"}).json()
    assert set(fake) == set(rq)
    assert client.post("/auth/device-approve/poll", json={"requestId": fake["requestId"], "secret": fake["secret"]}).json()["status"] == "pending"


def test_smtp_adapter(monkeypatch):
    from app.providers import smtp
    import app.safe_links as SL
    monkeypatch.setattr(SL, "outbound_problem", lambda url, private_ok=False: None)   # the host check looks the name up (DNS): this test is about the adapter, not the lookup (CI has no smtp.test)
    sent = []
    class FakeSMTP:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def starttls(self, **k): sent.append("tls")
        def login(self, u, p): sent.append(("login", u))
        def send_message(self, m): sent.append(m)
    monkeypatch.setattr(smtp.smtplib, "SMTP", FakeSMTP)
    cfg = {"enabled": True, "host": "smtp.test", "port": 587, "username": "u", "password": "p", "fromEmail": "no-reply@vibeloop.test", "fromName": "VibeLoop", "tls": "starttls"}
    assert smtp.send_email_otp(cfg, to="a@example.com", name="A", code="123456")["ok"]
    m = sent[-1]; assert sent[0] == "tls" and ("login", "u") in sent and "123456" in m["Subject"] and m["To"] == "a@example.com" and "no-reply@vibeloop.test" in m["From"]


def test_smtp_config_plug_wins_over_env(monkeypatch):
    from app.providers import smtp
    import app.routes_integrations as RI
    monkeypatch.setenv("SMTP_HOST", "env.test"); monkeypatch.setenv("SMTP_FROM", "e@x.test")
    monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": False, "host": "plug.test", "fromEmail": "p@x.test"})
    assert smtp.config(None) is None                      # plug exists but disabled → off (env ignored)
    monkeypatch.setattr(RI, "get_config", lambda db, k: {"enabled": True, "host": "plug.test", "fromEmail": "p@x.test"})
    assert smtp.config(None)["host"] == "plug.test"
    monkeypatch.setattr(RI, "get_config", lambda db, k: None)
    assert smtp.config(None)["host"] == "env.test"        # no plug at all → dev fallback


def test_smtp_host_that_cannot_be_found_is_refused(monkeypatch):
    """The host check still runs for every send (L1524): an address that doesn't resolve is refused, never sent."""
    from app.providers import smtp
    cfg = {"enabled": True, "host": "no-such-host.invalid", "port": 587, "fromEmail": "no-reply@vibeloop.test", "tls": "starttls"}
    r = smtp.send_email_otp(cfg, to="a@example.com", name="A", code="123456")
    assert r["ok"] is False
