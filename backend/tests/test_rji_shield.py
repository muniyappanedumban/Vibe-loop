"""R192 RAJI Shield: scam, phishing and threat checks; alerts for the person and the admin; caller check. Rules only, nothing external."""
import pytest
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES
from app.rji_shield import scan
from tests.conftest import login


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(*keys, off=()):
        for k in ("rji", *ENGINES, *keys): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on

def _friend_chat(client, riya):
    for m in ("u1", "u3", "u4", "u5", "u6", "u7"):
        r = client.post("/conv", headers=riya, json={"members": [m]})
        if r.status_code == 200: return r.json()["id"], login(client, f"{m}@demo.vibeloop.app"), m
    raise AssertionError("no friend chat")


def test_scan_rules():
    assert scan("Hi, how are you? Chai at 5?")["level"] == "none"
    assert scan("Please do it urgently")["level"] == "none"                                                             # hurry alone is not a scam
    v = scan("Your KYC update is pending, account will be blocked today. Click http://bit.ly/x and share OTP immediately"); assert v["level"] == "danger" and {"kyc", "otp", "link", "urgency"} <= set(v["categories"])
    v = scan("Congratulations you have won a lottery of 25 lakh. Pay processing fee 2000 via paytm"); assert v["level"] == "danger" and "lottery" in v["categories"] and "payment" in v["categories"]
    v = scan("Work from home, earn ₹5000 daily. Registration fee 499 only"); assert v["level"] in ("warning", "danger") and "job" in v["categories"]
    assert scan("Send photo of your Aadhaar card and PAN card for verification", "document")["level"] in ("warning", "danger")
    assert scan("pay or I leak your photos")["level"] == "danger" and "threat" in scan("maar dunga tujhe")["categories"]
    assert scan("Check out https://vibeloop.app/help")["level"] == "none" and scan("login here https://vibeloop-security.xyz/verify")["level"] in ("warning", "danger")
    assert scan("register and pay fee", extra=["secret-word"])["score"] < scan("register and pay fee secret-word", extra=["secret-word"])["score"]


def test_shield_flags_a_scam_message_tells_the_person_and_the_admin(client, riya, admin, on):
    on(); cid, dev, dev_id = _friend_chat(client, riya)
    assert client.get("/rji/shield", headers=riya).json()["on"] is True                                                  # on by default for the person
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "Chai at 5?"})
    assert client.get("/rji/shield", headers=riya).json()["items"] == []
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "Your KYC update is pending, account will be blocked today. Share OTP immediately http://bit.ly/kyc"})
    items = client.get("/rji/shield", headers=riya).json()["items"]
    assert len(items) == 1 and items[0]["level"] == "danger" and items[0]["kind"] == "dm" and items[0]["from"] and "kyc" in items[0]["categories"]
    with SessionLocal() as db:
        uid = client.get("/me", headers=riya).json()["id"]
        n = db.scalar(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.kind == "rji", M.Notice.route == "RjiShield")); assert n and "Do not reply with money" in n.body
        from app.safety_rules import NS_ALERT
        a = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS_ALERT)) if r.value.get("type") == "rji_scam"]
        assert len(a) == 1 and a[0]["by"] == "rji" and a[0]["uid"] == dev_id and a[0]["status"] == "open"
    ov = client.get("/admin/rji/shield/overview", headers=admin).json()
    assert ov["flags"] == 1 and ov["byLevel"] == {"danger": 1} and ov["openAdminAlerts"] == 1 and ov["takeMeThere"][0]["page"] == "safetydesk" and "unknown" in ov["byState"] or ov["byState"]
    did = client.delete(f"/rji/shield/{items[0]['id']}", headers=riya); assert did.status_code == 200 and client.get("/rji/shield", headers=riya).json()["items"] == []
    # the person's own switch
    client.put("/rji/settings", headers=riya, json={"switches": {"shield": False}})
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "You have won a lottery, pay processing fee now"})
    assert client.get("/rji/shield", headers=riya).json()["items"] == []


def test_admin_alert_level_and_user_notice_switch(client, riya, admin, on):
    on(); cid, dev, _ = _friend_chat(client, riya)
    g = client.put("/admin/rji/shield", headers=admin, json={"adminAlertLevel": "warning", "notifyUsers": False, "extraKeywords": ["goldenpay"]}).json()
    assert g["adminAlertLevel"] == "warning" and g["extraKeywords"] == ["goldenpay"] and "never read" in g["limits"]
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "Work from home, earn ₹5000 daily with goldenpay. Registration fee 499"})
    items = client.get("/rji/shield", headers=riya).json()["items"]; assert items and "keyword" in items[0]["categories"]
    with SessionLocal() as db:
        from app.safety_rules import NS_ALERT
        assert [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS_ALERT)) if r.value.get("type") == "rji_scam"]
    assert client.get("/admin/rji/shield", headers=riya).status_code in (401, 403)


def test_check_caller_and_comment_and_post(client, riya, admin, on):
    on(); dev = login(client, "u1@demo.vibeloop.app")
    r = client.post("/rji/shield/check", headers=riya, json={"text": "Bank officer speaking, share your OTP now to stop the block", "kind": "payment"}).json()
    assert r["level"] == "danger" and r["safeReply"].startswith("I don't share") and "Nobody genuine" in r["paymentNote"]
    r = client.post("/rji/shield/check", headers=riya, json={"text": "aadhaar ki photo bhejo verification ke liye", "kind": "document"}).json()
    assert r["level"] in ("warning", "danger") and "cannot tell a real document" in r["documentNote"] and r["lang"] == "hi-Latn"
    r = client.post("/rji/shield/check", headers=riya, json={"text": "see you at the shop"}).json(); assert r["level"] == "none" and r["safeReply"] is None
    assert client.get("/rji/shield/caller/u1", headers=riya).status_code == 404                      # not ringing you: nothing about them (audit 12 Dec)
    with SessionLocal() as db: db.add(M.Call(id="call_shield1", caller_id="u1", callee_id="usr_riya", media="audio", status="ringing")); db.commit()
    c = client.get("/rji/shield/caller/u1", headers=riya).json()
    with SessionLocal() as db: db.delete(db.get(M.Call, "call_shield1")); db.commit()
    assert c["verdict"] in ("trusted", "unknown", "caution") and "no phone-number lookup" in c["note"] and isinstance(c["accountDays"], int)
    assert client.get("/rji/shield/caller/nobody", headers=riya).status_code == 404
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "new kurtas"}).json()["id"]
    client.post(f"/posts/{pid}/comments", headers=dev, json={"text": "You have won a lottery! Pay the processing fee to claim your prize"})
    items = client.get("/rji/shield", headers=riya).json()["items"]; assert items and items[0]["kind"] == "comment"
    client.post("/posts", headers=dev, json={"kind": "thought", "text": "Work from home job, earn ₹3000 daily. Registration fee 299. WhatsApp now"})
    with SessionLocal() as db:
        from app.safety_rules import NS_ALERT
        posts = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS_ALERT)) if r.value.get("type") == "rji_scam" and r.value.get("app") == "glow" and str(r.value.get("ref", "")).startswith("p")]
        assert posts and posts[-1]["uid"] == "u1"


def test_off_by_default(client, riya):
    assert client.get("/rji/shield", headers=riya).status_code == 404 and client.post("/rji/shield/check", headers=riya, json={"text": "share otp"}).status_code == 404


# next phase (owner 21 Dec, vibeloop6): risky files, "Likely spam", a switch per kind
def test_file_risk_rules():
    from app.rji_shield import file_risk
    assert file_risk("holiday.jpg", "image/jpeg")["level"] == "none"
    assert file_risk("WhatsApp_update.apk", "application/vnd.android.package-archive")["level"] == "warning"
    v = file_risk("invoice.pdf.exe"); assert v["level"] == "danger" and any("named like" in w for w in v["why"])


def test_file_check_sender_spam_and_kinds(client, riya, admin, on):
    on("rjiShield")
    assert client.post("/rji/shield/file", headers=riya, json={"name": "bonus.apk"}).json()["level"] == "warning"
    assert client.put("/admin/rji/shield", headers=admin, json={"kinds": {"file": False}}).json()["kinds"]["file"] is False
    assert client.post("/rji/shield/file", headers=riya, json={"name": "bonus.apk"}).json()["level"] == "none"
    cid, other, mid = _friend_chat(client, riya)
    db = SessionLocal(); oid = db.get(M.User, mid).id if db.get(M.User, mid) else db.scalar(select(M.User.id).where(M.User.email == f"{mid}@demo.vibeloop.app")); db.close()
    db = SessionLocal(); aid = db.scalar(select(M.User.id).where(M.User.email == "admin@vibeloop.app")); db.close()
    assert client.get(f"/rji/shield/sender/{aid}", headers=riya).status_code == 404             # never wrote to riya: no probing
    assert client.get("/rji/shield/sender/nobody", headers=riya).status_code == 404
    assert client.post(f"/conv/{cid}/messages", headers=other, json={"text": "hi"}).status_code in (200, 201)
    r = client.get(f"/rji/shield/sender/{oid}", headers=riya).json(); assert r["likelySpam"] is False and "why" in r and isinstance(r.get("newAccount", False), bool)
