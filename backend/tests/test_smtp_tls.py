"""SMTP adapter ↔ Admin → Plugs "smtp": the plug stores tls as a switch (bool). It used to be read as a string, so
tls=true skipped STARTTLS (the login then went out in clear text, or the server refused it and no code was sent)."""
import pytest
from app.providers import smtp


class Recorder:
    """Stands in for smtplib.SMTP / SMTP_SSL and records what the adapter did, in order."""
    log: list = []
    def __init__(self, host, port, **kw): Recorder.log.append((type(self).__name__, host, port))
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def starttls(self, **kw): Recorder.log.append("starttls")
    def login(self, u, p): Recorder.log.append(("login", u))
    def send_message(self, m): Recorder.log.append(("send", m["To"], m["Subject"]))
class Plain(Recorder): pass
class Implicit(Recorder): pass

@pytest.fixture
def wire(monkeypatch):
    Recorder.log = []
    monkeypatch.setattr(smtp.smtplib, "SMTP", Plain); monkeypatch.setattr(smtp.smtplib, "SMTP_SSL", Implicit)
    from app import safe_links      # "smtp.test" is made up and resolves nowhere: these tests are about the TLS mode; the address check has its own (test_safe_links, test_smtp_outbound)
    monkeypatch.setattr(safe_links, "outbound_problem", lambda *a, **k: None)
    return Recorder.log

BASE = {"enabled": True, "host": "smtp.test", "port": "587", "username": "u", "password": "p", "fromEmail": "no-reply@vibeloop.test", "fromName": "VibeLoop"}


@pytest.mark.parametrize("tls,port,expect", [
    (True, "587", "starttls"), (False, "587", "none"), (True, 465, "ssl"), (False, "465", "ssl"),        # the plug's switch; 465 is always implicit TLS
    ("starttls", "587", "starttls"), ("ssl", "2465", "ssl"), ("none", "25", "none"), ("STARTTLS ", "587", "starttls"),   # env fallback spellings
    ("true", "587", "starttls"), ("false", "587", "none"), ("garbage", "587", "starttls"), (None, "587", "none")])
def test_tls_mode(tls, port, expect):
    assert smtp.tls_mode({**BASE, "tls": tls, "port": port}) == expect

def test_missing_tls_field_defaults_to_starttls():
    assert smtp.tls_mode({k: v for k, v in BASE.items()}) == "starttls"

def test_switch_on_means_starttls_before_login(wire):
    assert smtp.send_email_otp({**BASE, "tls": True}, to="a@example.com", name="A", code="123456")["ok"]
    assert wire[0] == ("Plain", "smtp.test", 587) and wire.index("starttls") < wire.index(("login", "u")) < len(wire) - 1
    assert wire[-1] == ("send", "a@example.com", "123456 is your VibeLoop code")

def test_switch_off_means_no_tls_and_465_means_implicit_tls(wire):
    assert smtp.send_email_otp({**BASE, "tls": False}, to="a@example.com", name="A", code="123456")["ok"]
    assert "starttls" not in wire and wire[0][0] == "Plain"
    wire.clear()
    assert smtp.send_email_otp({**BASE, "tls": True, "port": "465"}, to="a@example.com", name="A", code="123456")["ok"]
    assert wire[0] == ("Implicit", "smtp.test", 465) and "starttls" not in wire

def test_server_without_starttls_fails_closed(wire, monkeypatch):
    def no_tls(self, **kw): raise smtp.smtplib.SMTPNotSupportedError("STARTTLS extension not supported by server.")
    monkeypatch.setattr(Plain, "starttls", no_tls)
    r = smtp.send_email_otp({**BASE, "tls": True}, to="a@example.com", name="A", code="123456")
    assert r == {"ok": False, "message": "SMTPNotSupportedError"} and ("login", "u") not in wire and not any(isinstance(x, tuple) and x[0] == "send" for x in wire)

def test_plug_saved_in_admin_drives_a_real_otp_email(client, admin, wire):
    """End to end through the stored plug: exactly what Admin → Plugs → SMTP writes is what the adapter reads."""
    r = client.put("/admin/integrations", headers=admin, json={"smtp": {"host": "smtp.test", "port": 587, "username": "u", "password": "s3cret-pass", "fromEmail": "no-reply@vibeloop.test", "tls": True, "enabled": True}})
    assert r.status_code == 200 and r.json()["smtp"]["tls"] is True and "s3cret-pass" not in r.text
    from app.db import SessionLocal
    from app import auth_otp
    with SessionLocal() as db:
        assert smtp.tls_mode(smtp.config(db)) == "starttls"
        auth_otp.deliver(db, "email", "amma@example.com", "Amma", "654321")
    assert wire.index("starttls") < wire.index(("login", "u")) and wire[-1] == ("send", "amma@example.com", "654321 is your VibeLoop code")
    wire.clear()
    client.put("/admin/integrations", headers=admin, json={"smtp": {"enabled": False}})
    with SessionLocal() as db: assert smtp.config(db) is None                # switched off in Admin → the adapter is off


def test_admin_test_button_uses_the_same_connection_as_a_real_send(client, admin, wire, monkeypatch):
    def save(**kw): assert client.put("/admin/integrations", headers=admin, json={"smtp": {"host": "smtp.test", "fromEmail": "no-reply@vibeloop.test", "username": "u", "password": "pw", "enabled": True, **kw}}).status_code == 200
    def test(): return client.post("/admin/integrations/smtp/test", headers=admin).json()
    save(port=587, tls=True); r = test()
    assert r["ok"] and "STARTTLS" in r["message"] and "no email was sent" in r["message"] and wire == [("Plain", "smtp.test", 587), "starttls", ("login", "u")]
    wire.clear(); save(port=465, tls=True); r = test()                      # 465 used to be tried as plain SMTP + STARTTLS and always failed
    assert r["ok"] and "implicit TLS" in r["message"] and wire == [("Implicit", "smtp.test", 465), ("login", "u")]
    wire.clear(); save(port=25, tls=False); r = test()
    assert r["ok"] and "no TLS" in r["message"] and "starttls" not in wire
    def bad_login(self, u, p): raise smtp.smtplib.SMTPAuthenticationError(535, b"bad credentials")
    monkeypatch.setattr(Plain, "login", bad_login); assert test() == {"ok": False, "message": "SMTP server rejected the username/password", "configured": True, "mode": None}
    def no_tls(self, **kw): raise smtp.smtplib.SMTPNotSupportedError("no STARTTLS")
    save(port=587, tls=True); monkeypatch.setattr(Plain, "starttls", no_tls); r = test()
    assert not r["ok"] and "STARTTLS" in r["message"]


def test_msg91_from_name_and_dlt_id_are_admin_fields(client, admin):
    r = client.put("/admin/integrations", headers=admin, json={"msg91": {"emailFromName": "Shopkart", "dltTemplateId": "1207000000000000000"}})
    assert r.status_code == 200 and r.json()["msg91"]["emailFromName"] == "Shopkart" and r.json()["msg91"]["dltTemplateId"] == "1207000000000000000"
    assert client.get("/admin/integrations", headers=admin).json()["msg91"]["emailFromName"] == "Shopkart"
