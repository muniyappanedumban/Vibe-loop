"""Login safety: sessions & devices, TOTP 2FA + recovery codes, new-device events, admin switches and support tools."""
import time
import pytest
from app import models as M, routes_security as SEC
from app.routes_security import totp_at
from tests.conftest import login

def otp_login(c, ident, device="dev-a", name="Pixel 8"):
    t = c.post("/auth/otp/request", json={"identifier": ident}).json()
    return c.post("/auth/otp/verify", json={"identifier": ident, "code": t["demoCode"]}, headers={"x-device-id": device, "x-device-name": name})

def H(tok): return {"Authorization": f"Bearer {tok}"}

def code_now(secret, offset=0): return totp_at(secret, int(time.time() // 30) + offset)

def test_session_list_and_revoke(client):
    a = otp_login(client, "@riya.makes", "dev-a", "Pixel 8").json()["token"]
    b = otp_login(client, "@riya.makes", "dev-b", "Galaxy S24").json()["token"]
    items = client.get("/me/sessions", headers=H(a)).json()["items"]
    assert {i["device"] for i in items} >= {"Pixel 8", "Galaxy S24"}
    assert sum(i["current"] for i in items) == 1
    other = next(i for i in items if i["device"] == "Galaxy S24")
    assert client.delete(f"/me/sessions/{other['id']}", headers=H(a)).status_code == 200
    assert client.get("/me/2fa", headers=H(b)).status_code == 401      # revoked device is signed out
    assert client.get("/me/2fa", headers=H(a)).status_code == 200      # this device still works

def test_revoke_others_and_logout(client):
    a = otp_login(client, "@riya.makes", "dev-a").json()["token"]
    b = otp_login(client, "@riya.makes", "dev-b").json()["token"]
    assert client.post("/me/sessions/revoke-others", headers=H(a)).json()["revoked"] >= 1
    assert client.get("/me/2fa", headers=H(b)).status_code == 401
    assert client.post("/auth/logout", headers=H(a)).status_code == 200
    assert client.get("/me/2fa", headers=H(a)).status_code == 401

def test_new_device_event(client):
    a = otp_login(client, "@riya.makes", "dev-a").json()["token"]
    otp_login(client, "@riya.makes", "dev-a")          # same device: no alert
    otp_login(client, "@riya.makes", "dev-z", "Unknown phone")
    kinds = [e["kind"] for e in client.get("/me/security-events", headers=H(a)).json()["items"]]
    assert kinds.count("new_device") == 1 and "sign_in" in kinds

def test_2fa_full_flow(client):
    tok = otp_login(client, "@riya.makes").json()["token"]
    s = client.post("/me/2fa/setup", headers=H(tok)).json()
    assert s["otpauth"].startswith("otpauth://totp/")
    assert client.post("/me/2fa/enable", headers=H(tok), json={"code": "000000" if code_now(s["secret"]) != "000000" else "111111"}).status_code == 400
    r = client.post("/me/2fa/enable", headers=H(tok), json={"code": code_now(s["secret"])}).json()
    codes = r["recoveryCodes"]; assert len(codes) == 10
    # sign-in now needs the second factor: no token after the email code
    v = otp_login(client, "@riya.makes", "dev-b").json()
    assert v.get("mfaRequired") and "token" not in v
    assert client.post("/auth/mfa/verify", json={"ticket": v["mfaTicket"], "code": "123456"}).status_code == 400
    used = code_now(s["secret"], 1)      # one code, kept: asking the clock again after a 30 s step has passed gives a new, unused code
    ok = client.post("/auth/mfa/verify", json={"ticket": v["mfaTicket"], "code": used})
    assert ok.status_code == 200 and ok.json()["token"]
    # same TOTP step can't be replayed
    v2 = otp_login(client, "@riya.makes", "dev-c").json()
    assert client.post("/auth/mfa/verify", json={"ticket": v2["mfaTicket"], "code": used}).status_code == 400
    # recovery code works once
    assert client.post("/auth/mfa/verify", json={"ticket": v2["mfaTicket"], "code": codes[0]}).status_code == 200
    v3 = otp_login(client, "@riya.makes", "dev-d").json()
    assert client.post("/auth/mfa/verify", json={"ticket": v3["mfaTicket"], "code": codes[0]}).status_code == 400
    assert client.get("/me/2fa", headers=H(tok)).json()["recoveryCodesLeft"] == 9

@pytest.fixture
def clock(monkeypatch):
    """The server's 2-step clock, pinned: it moves only when a test moves it."""
    c = [59_865_208 * 30 + 5.0]; real = SEC.totp_match
    monkeypatch.setattr(SEC, "totp_match", lambda secret, code, now=None: real(secret, code, now or c[0])); return c

def at(secret, clock, offset=0): return totp_at(secret, int(clock[0] // 30) + offset)

@pytest.mark.parametrize("sec", [0, 5, 29.9])
def test_unit_a_step_is_accepted_once_and_the_next_one_is_new(client, clock, sec):
    """On a real database, since using a code up is one statement there. The same step again is refused, also later; the next step is a fresh code. Where in the step it is doesn't matter."""
    from app.crypto_store import encrypt
    from app.db import SessionLocal
    secret = SEC.new_secret(); clock[0] += sec - 5
    def ok(code):
        with SessionLocal() as db: how = SEC.check_second_factor(db, db.get(M.User, "usr_riya"), code); db.commit(); return how
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.totp_secret = encrypt(secret); db.commit()
    first = at(secret, clock); assert ok(first) == "totp" and ok(first) is None and ok(first) is None
    clock[0] += 30; assert ok(first) is None and ok(at(secret, clock)) == "totp" and ok(at(secret, clock)) is None
    ahead = at(secret, clock, 1); assert ok(ahead) == "totp" and ok(ahead) is None      # one step early is allowed, once
    clock[0] += 30; assert ok(ahead) is None and ok(at(secret, clock)) is None          # it has been used already
    clock[0] += 30; assert ok(at(secret, clock)) == "totp"

def test_2fa_replay_with_a_pinned_clock(client, clock):
    tok = otp_login(client, "@riya.makes").json()["token"]; secret = client.post("/me/2fa/setup", headers=H(tok)).json()["secret"]
    assert client.post("/me/2fa/enable", headers=H(tok), json={"code": at(secret, clock)}).status_code == 200
    verify = lambda dev, code: client.post("/auth/mfa/verify", json={"ticket": otp_login(client, "@riya.makes", dev).json()["mfaTicket"], "code": code}).status_code
    used = at(secret, clock, 1); assert verify("dev-b", used) == 200 and verify("dev-c", used) == 400
    clock[0] += 30; assert verify("dev-d", used) == 400                                  # same step again, one step later
    assert verify("dev-e", at(secret, clock, 1)) == 200                                  # the next step is a new code

def test_2fa_bad_ticket(client):
    assert client.post("/auth/mfa/verify", json={"ticket": "x" * 40, "code": "123456"}).status_code == 401

def test_admin_switch_and_reset(client, admin):
    tok = otp_login(client, "@riya.makes").json()["token"]
    s = client.post("/me/2fa/setup", headers=H(tok)).json()
    client.post("/me/2fa/enable", headers=H(tok), json={"code": code_now(s["secret"])})
    uid = client.get("/me", headers=H(tok)).json()["id"] if client.get("/me", headers=H(tok)).status_code == 200 else "usr_riya"
    info = client.get(f"/admin/users/{uid}/security", headers=admin).json()
    assert info["twoFactor"] is True and info["sessions"]
    assert client.post(f"/admin/users/{uid}/2fa-reset", headers=admin).status_code == 200
    assert client.get("/me/2fa", headers=H(tok)).status_code == 401        # reset signs the user out everywhere
    v = otp_login(client, "@riya.makes").json()
    assert "token" in v and not v.get("mfaRequired")

def test_non_staff_cannot_use_admin_tools(client, riya):
    assert client.post("/admin/users/usr_admin/2fa-reset", headers=riya).status_code == 403

def test_admin_switches_off(client, admin):
    tok = otp_login(client, "@riya.makes").json()["token"]
    s = client.post("/me/2fa/setup", headers=H(tok)).json()
    client.post("/me/2fa/enable", headers=H(tok), json={"code": code_now(s["secret"])})
    r = client.put("/admin/config/base", json={"security": {"twoFactor": False, "sessionList": False, "newDeviceAlerts": False}}, headers=admin)
    assert r.status_code == 200, r.text
    v = otp_login(client, "@riya.makes", "dev-q").json()
    assert "token" in v and not v.get("mfaRequired")                     # 2FA step skipped while switched off
    assert client.get("/me/sessions", headers=H(v["token"])).status_code == 403
    assert client.post("/me/2fa/setup", headers=H(v["token"])).status_code in (403, 409)
    kinds = [e["kind"] for e in client.get("/me/security-events", headers=H(v["token"])).json()["items"]]
    assert "new_device" not in kinds
    assert client.get("/app-config").json()["security"]["twoFactor"] is False

def test_cors_allows_device_headers(client):
    r = client.options("/auth/otp/request", headers={"Origin": "http://localhost:4175", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type,x-app-version,x-device-id,x-device-name"})
    assert r.status_code == 200, r.text


def test_2fa_new_codes_and_disable(client):
    """Regenerating recovery codes needs a second factor and kills the old set; turning 2FA off needs one too, and
    afterwards sign-in no longer asks for it."""
    tok = otp_login(client, "@riya.makes", "dev-r").json()["token"]
    s = client.post("/me/2fa/setup", headers=H(tok)).json()
    old = client.post("/me/2fa/enable", headers=H(tok), json={"code": code_now(s["secret"])}).json()["recoveryCodes"]
    assert client.post("/me/2fa/recovery-codes", headers=H(tok), json={"code": "999999"}).status_code == 400
    new = client.post("/me/2fa/recovery-codes", headers=H(tok), json={"code": old[0]}).json()["recoveryCodes"]
    assert len(new) == 10 and not set(new) & set(old)
    v = otp_login(client, "@riya.makes", "dev-s").json()
    assert client.post("/auth/mfa/verify", json={"ticket": v["mfaTicket"], "code": old[1]}).status_code == 400   # old set is dead
    assert client.post("/me/2fa/disable", headers=H(tok), json={"code": "999999"}).status_code == 400
    assert client.get("/me/2fa", headers=H(tok)).json()["enabled"] is True
    assert client.post("/me/2fa/disable", headers=H(tok), json={"code": new[0]}).json() == {"enabled": False}
    st = client.get("/me/2fa", headers=H(tok)).json(); assert st["enabled"] is False and st["recoveryCodesLeft"] == 0
    assert "token" in otp_login(client, "@riya.makes", "dev-t").json()        # no second factor asked any more
    assert client.post("/me/2fa/recovery-codes", headers=H(tok), json={"code": new[1]}).status_code == 400


def test_staff_sign_out_all_devices(client, admin):
    """Staff "sign out everywhere" ends every session of that user at once; ordinary users can't call it."""
    a = otp_login(client, "@riya.makes", "dev-x").json(); b = otp_login(client, "@riya.makes", "dev-y").json()
    uid = a["user"]["id"]
    assert client.post(f"/admin/users/{uid}/sessions/revoke", headers=H(b["token"])).status_code in (401, 403)
    assert client.post("/admin/users/usr_nobody_here/sessions/revoke", headers=admin).status_code == 404
    assert client.post(f"/admin/users/{uid}/sessions/revoke", headers=admin).json() == {"ok": True}
    for t in (a["token"], b["token"]): assert client.get("/me/2fa", headers=H(t)).status_code == 401
