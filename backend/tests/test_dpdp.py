"""DPDP Act 2023: guardian consent for under-18s (s9), nominee (s14); IT Rules 2021 legal-order intake (36h)."""
from tests.conftest import login
from app.db import SessionLocal
from app import models as M

def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text
def make_teen(handle="@riya.makes"):
    db = SessionLocal(); u = db.query(M.User).filter_by(handle=handle).one(); p = dict(u.profile or {}); p["teen"] = True; u.profile = p; uid = u.id; db.commit(); db.close()
    return uid
POST = {"kind": "thought", "text": "hello from a teen"}

def test_guardian_consent_gate_and_email_code(client, admin, riya):
    assert client.get("/me/guardian-consent", headers=riya).json()["teen"] is False
    assert client.post("/me/guardian-consent", headers=riya, json={"name": "Amma", "email": "amma@example.com"}).status_code == 400  # adults don't need it
    uid = make_teen()
    g = client.get("/me/guardian-consent", headers=riya).json(); assert g["teen"] and g["required"] is False and g["status"] == "none"
    assert client.post("/posts", headers=riya, json=POST).status_code == 200  # switch off → no gate
    cfg(client, admin, {"safety": {"parentalConsent": True}})
    assert client.get("/me/guardian-consent", headers=riya).json()["required"] is True
    r = client.post("/posts", headers=riya, json=POST); assert r.status_code == 403 and "guardian" in r.json()["detail"]
    client.put("/settings", headers=riya, json={"guardianConsent": {"status": "granted"}})  # user-writable settings can't fake consent
    assert client.post("/posts", headers=riya, json=POST).status_code == 403
    assert client.post("/speakup", headers=riya, json={"category": "other", "details": "reporting is never blocked"}).status_code == 200
    assert client.post("/me/guardian-consent", headers=riya, json={"name": "Me", "email": "riya@vibeloop.app"}).status_code == 400  # not your own email
    r = client.post("/me/guardian-consent", headers=riya, json={"name": "Amma", "email": "amma@example.com", "relationship": "parent"}).json()
    assert r["status"] == "requested" and r["guardianEmail"] != "amma@example.com" and len(r["demoCode"]) == 6
    wrong = "000000" if r["demoCode"] != "000000" else "111111"
    assert client.post("/me/guardian-consent/verify", headers=riya, json={"code": wrong}).status_code == 400
    v = client.post("/me/guardian-consent/verify", headers=riya, json={"code": r["demoCode"]}).json()
    assert v["status"] == "granted" and v["method"] == "email_code"
    assert client.post("/posts", headers=riya, json=POST).status_code == 200
    # staff withdraw → writes paused again; staff record offline consent → unlocked
    assert client.get("/admin/guardian-consent", headers=riya).status_code == 403
    q = client.get("/admin/guardian-consent", headers=admin).json(); assert q["counts"]["granted"] == 1 and q["items"][0]["id"] == uid
    assert client.post(f"/admin/users/{uid}/guardian-consent", headers=admin, json={"action": "revoke", "note": "parent asked"}).json()["status"] == "revoked"
    assert client.post("/posts", headers=riya, json=POST).status_code == 403
    assert client.post(f"/admin/users/{uid}/guardian-consent", headers=admin, json={"action": "grant", "note": "ID checked by video call"}).json()["method"] == "staff"
    assert client.post("/posts", headers=riya, json=POST).status_code == 200
    db = SessionLocal(); n = db.query(M.Audit).filter(M.Audit.action.like("guardian.%")).count(); db.close(); assert n == 4

def test_guardian_code_tries_and_daily_cap(client, admin, riya):
    make_teen(); cfg(client, admin, {"safety": {"parentalConsent": True}})
    assert client.post("/me/guardian-consent/verify", headers=riya, json={"code": "123456"}).status_code == 400  # no code yet
    r = client.post("/me/guardian-consent", headers=riya, json={"name": "Appa", "email": "appa@example.com"}).json()
    wrong = "000000" if r["demoCode"] != "000000" else "111111"
    for _ in range(5): assert client.post("/me/guardian-consent/verify", headers=riya, json={"code": wrong}).status_code == 400
    assert "expired" in client.post("/me/guardian-consent/verify", headers=riya, json={"code": r["demoCode"]}).json()["detail"]  # locked after 5 tries
    for _ in range(4): assert client.post("/me/guardian-consent", headers=riya, json={"name": "Appa", "email": "appa@example.com"}).status_code == 200
    assert client.post("/me/guardian-consent", headers=riya, json={"name": "Appa", "email": "appa@example.com"}).status_code == 429

def test_guardian_wrong_codes_capped_across_resends_and_parallel(client, admin, riya):
    """Resends reset per-code tries but not the 24 h wrong-code cap; parallel guesses are serialised by a row lock."""
    import concurrent.futures as cf
    make_teen(); cfg(client, admin, {"safety": {"parentalConsent": True}})
    r = client.post("/me/guardian-consent", headers=riya, json={"name": "Appa", "email": "appa@example.com"}).json()
    wrong = "000000" if r["demoCode"] != "000000" else "111111"
    with cf.ThreadPoolExecutor(8) as ex: codes = list(ex.map(lambda _: client.post("/me/guardian-consent/verify", headers=riya, json={"code": wrong}).status_code, range(8)))
    assert codes.count(400) == 8
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        uid = client.get("/me", headers=riya).json()["id"]; g = db.get(M.KV, ("guardian", uid)).value
        assert g["tries"] == 5 and len(g["fails"]) == 5   # no lost updates: exactly 5 counted, the rest refused as expired
    r = client.post("/me/guardian-consent", headers=riya, json={"name": "Appa", "email": "appa@example.com"}).json()
    wrong = "000000" if r["demoCode"] != "000000" else "111111"
    for _ in range(5): assert client.post("/me/guardian-consent/verify", headers=riya, json={"code": wrong}).status_code == 400
    r = client.post("/me/guardian-consent", headers=riya, json={"name": "Appa", "email": "appa@example.com"}).json()
    assert client.post("/me/guardian-consent/verify", headers=riya, json={"code": r["demoCode"]}).status_code == 429   # 10 wrong today, even the right code waits

def test_nominee(client, admin, riya):
    assert client.get("/me/nominee", headers=riya).json() == {"enabled": True, "nominee": None}
    assert client.put("/me/nominee", headers=riya, json={"name": "A", "relationship": "sister", "contact": "x@example.com"}).status_code == 422
    n = client.put("/me/nominee", headers=riya, json={"name": "Anu", "relationship": "sister", "contact": "anu@example.com"}).json()
    assert n["nominee"]["name"] == "Anu"
    uid = client.get("/me", headers=riya).json()["id"]
    assert client.get(f"/admin/users/{uid}/nominee", headers=admin).json()["nominee"]["contact"] == "anu@example.com"
    assert client.get(f"/admin/users/{uid}/nominee", headers=riya).status_code == 403
    assert client.delete("/me/nominee", headers=riya).json()["nominee"] is None
    cfg(client, admin, {"privacy": {"nominee": False}})
    assert client.put("/me/nominee", headers=riya, json={"name": "Anu", "relationship": "sister", "contact": "anu@example.com"}).status_code == 403

def test_legal_order_intake(client, admin, riya):
    body = {"authority": "MeitY s69A", "reference": "BLK/2026/41", "orderDate": "2026-11-20", "targetType": "post", "targetId": "p5", "details": "Block this post"}
    assert client.post("/admin/speakup/legal-order", headers=riya, json=body).status_code == 403
    t = client.post("/admin/speakup/legal-order", headers=admin, json=body).json()
    assert t["category"] == "legal_order" and t["priority"] == "urgent" and t["status"] == "reviewing" and t["sla"]["windowHours"] == 3   # IT (Amendment) Rules 2026
    assert t["sla"]["ackAt"] and not t["sla"]["ackOverdue"] and "BLK/2026/41" in t["details"]
    assert any(x["id"] == t["id"] for x in client.get("/admin/speakup?category=legal_order", headers=admin).json()["items"])
    r = client.patch(f"/admin/speakup/{t['id']}", headers=admin, json={"action": "remove_content", "note": "complied"}).json()
    assert r["status"] == "actioned" and r["target"]["hidden"] is True
    assert client.post("/speakup", headers=riya, json={"category": "legal_order", "details": "x"}).status_code == 422  # users can't file orders

def test_erasure_and_export_cover_analytics(client, admin, riya):
    from app.routes_trust import purge_user
    from app import activity; activity.reset_memo()  # per-process "already touched today" memo survives the per-test DB reset
    me = client.get("/me", headers=riya).json()["id"]
    assert client.get("/search/v2?q=chai&save=1", headers=riya).status_code == 200
    assert client.post("/me/wellbeing/usage", headers=riya, json={"minutes": 5}).status_code == 200
    assert client.post("/posts/p5/view", headers=riya, json={"watchMs": 3000, "completed": True, "source": "feed"}).status_code == 200
    ex = client.get("/me/export", headers=riya).json()["activity"]
    assert ex["usageMinutes"][0]["minutes"] == 5 and ex["activeDays"] and any(v["postId"] == "p5" for v in ex["postViews"])
    assert any(h["q"] == "chai" for h in ex["searchHistory"])
    from sqlalchemy import text
    db = SessionLocal(); purge_user(db, db.get(M.User, me), "test"); db.commit()
    left = {t: db.execute(text(f"SELECT count(*) FROM {t} WHERE {c} = :u"), {"u": me}).scalar() for t, c in
            [("active_days", "user_id"), ("post_views", "viewer_id"), ("usage_days", "user_id"), ("search_history", "user_id"), ("security_events", "user_id")]}
    db.close(); assert left == {k: 0 for k in left}, left
