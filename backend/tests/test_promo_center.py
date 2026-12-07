"""Promotion Centre (PROMO-3): announcement display rules + acknowledgements, kill switch, format switches."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login

DEV = "device-aaaa-1111"


def staff(client, uid, role):
    db = SessionLocal(); u = db.get(M.User, uid); u.role = role; db.commit(); email = u.email; db.close()
    return login(client, email)

def _ann(client, admin, title="Update"):
    return client.post("/admin/announcements", json={"title": title, "body": "Body text"}, headers=admin).json()["id"]

def gated(client, h, **rules):
    r = client.post("/admin/announcements/gated", json={"title": "Policy update", "body": "We changed the rules", "triggers": ["launch"], **rules}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["id"]

def pend(client, h, trigger="launch", dev=DEV):
    return [x["id"] for x in client.get(f"/announcements/pending?trigger={trigger}&deviceId={dev}", headers=h).json()]

def ack(client, h, aid, action="ack", version=1, dev=DEV):
    return client.post(f"/announcements/{aid}/ack", json={"version": version, "deviceId": dev, "action": action}, headers=h).json()

def place(uid, state="", **profile):
    db = SessionLocal(); u = db.get(M.User, uid); u.state = state; u.profile = {**(u.profile or {}), "country": None, "teen": False, **profile}; db.commit(); db.close()


def test_rules_ack_once_and_versions(client, admin, riya):
    a = _ann(client, admin)
    r = client.put(f"/admin/announcements/{a}/rules", json={"requireAck": True, "once": "account", "triggers": ["launch", "home"]}, headers=admin).json(); assert r["version"] == 1
    assert pend(client, riya) == [a] and pend(client, riya, "home") == [a] and pend(client, riya, "login") == []
    assert ack(client, riya, a, "dismiss")["counted"]
    assert pend(client, riya) == [a]  # requireAck: dismiss isn't enough
    for _ in range(2): assert ack(client, riya, a)["ok"]  # idempotent
    assert pend(client, riya, dev="other-device-1") == []  # once per account
    client.put(f"/admin/announcements/{a}/rules", json={"requireAck": True, "once": "account", "triggers": ["launch"]}, headers=admin)  # edit → v2 → shown again
    assert client.get(f"/announcements/pending?trigger=launch&deviceId={DEV}", headers=riya).json()[0]["version"] == 2
    st = client.get(f"/admin/announcements/{a}/acks", headers=admin).json(); assert any(x["action"] == "ack" and x["accounts"] == 1 for x in st)
    d = gated(client, admin, once="device")
    ack(client, riya, d, "dismiss")
    assert d not in pend(client, riya) and d in pend(client, riya, dev="other-device-1")  # once per device: the second device still shows it
    assert ack(client, riya, a, version=9).get("detail") == "Unknown version"

def test_gated_has_no_broadcast_text_edits_reversion_and_list(client, admin, riya):
    db = SessionLocal(); n0 = db.query(M.Notice).count(); db.close()
    g = gated(client, admin, requireAck=True)
    db = SessionLocal(); assert db.query(M.Notice).count() == n0; db.close()  # unlike the Megaphone, nothing is sent to everyone
    assert pend(client, riya) == [g] and ack(client, riya, g)["counted"] and pend(client, riya) == []
    bad = client.post("/admin/announcements/gated", json={"title": "Banner", "body": "x", "display": "banner", "requireAck": True}, headers=admin)
    assert bad.status_code == 400 and "banner" in bad.json()["detail"].lower()
    assert client.post("/admin/announcements/gated", json={"title": "Link", "body": "x", "cta": {"label": "Open", "deepLink": "javascript:alert(1)"}}, headers=admin).status_code == 422
    r = client.put(f"/admin/announcements/{g}/rules", json={"title": "Policy update (corrected)", "requireAck": True, "triggers": ["launch"]}, headers=admin).json()
    assert r["version"] == 2
    p = client.get(f"/announcements/pending?trigger=launch&deviceId={DEV}", headers=riya).json()[0]
    assert p["title"] == "Policy update (corrected)" and p["version"] == 2  # corrected text is shown, and acknowledged, again
    row = next(x for x in client.get("/admin/announcements/rules", headers=admin).json() if x["id"] == g)
    assert row["broadcast"] is False and row["rules"]["version"] == 2 and row["acks"] == {}  # nobody has acknowledged v2 yet
    ack(client, riya, g, version=2)
    row = next(x for x in client.get("/admin/announcements/rules", headers=admin).json() if x["id"] == g)
    assert row["acks"]["ack"] == {"accounts": 1, "devices": 1}
    db = SessionLocal(); acts = {x.action for x in db.query(M.Audit).filter(M.Audit.action.like("announcement.%"))}; db.close()
    assert {"announcement.gated", "announcement.rules"} <= acts

def test_location_loose_strict_and_teens(client, admin, riya):
    place("usr_riya", "TN"); place("u4", "KA"); place("u6", "")
    ka, unknown = login(client, "u4@demo.vibeloop.app"), login(client, "u6@demo.vibeloop.app")
    g = gated(client, admin, segment={"states": ["tn"]})
    assert g in pend(client, riya) and g not in pend(client, ka)
    assert g in pend(client, unknown)  # not strict: someone whose state we don't know still gets it
    assert client.put(f"/admin/announcements/{g}/rules", json={"triggers": ["launch"], "segment": {"states": ["TN"]}, "strictZone": True}, headers=admin).json()["strictZone"]
    assert g in pend(client, riya) and g not in pend(client, ka) and g not in pend(client, unknown)  # strict: unknown location is never shown
    c = gated(client, admin, segment={"countries": ["IN"]}, strictZone=True)
    assert c not in pend(client, riya)
    place("usr_riya", "TN", country="in"); assert c in pend(client, riya)
    t = gated(client, admin, segment={"includeTeens": False})
    place("u6", "", teen=True); assert t not in pend(client, unknown) and t in pend(client, riya)
    assert client.post("/admin/announcements/gated", json={"title": "Bad", "body": "x", "segment": {"states": ["Tamil Nadu"]}}, headers=admin).status_code == 422

def test_security_announcements_need_security_write(client, admin, riya):
    content = staff(client, "u5", "marketing_admin")  # content.write, no security.write
    secstaff = staff(client, "u6", "security_admin")  # security.write, no content.write
    assert client.post("/admin/announcements/gated", json={"title": "Fake alert", "body": "x", "priority": "security"}, headers=content).status_code == 403
    s = gated(client, secstaff, priority="security")
    assert client.post("/admin/announcements/gated", json={"title": "Sale!", "body": "x"}, headers=secstaff).status_code == 403  # security staff: security only
    # content staff can't edit, downgrade or switch off a security announcement
    for body in ({"priority": "official"}, {"priority": "security", "active": False}, {"active": False}, {"priority": "security", "title": "Changed"}):
        assert client.put(f"/admin/announcements/{s}/rules", json=body, headers=content).status_code == 403, body
    assert s in pend(client, riya)
    o = gated(client, content)
    assert client.put(f"/admin/announcements/{o}/rules", json={"priority": "security"}, headers=content).status_code == 403  # can't promote to security either
    assert client.put(f"/admin/announcements/{s}/rules", json={"priority": "security", "active": False}, headers=secstaff).status_code == 200
    assert s not in pend(client, riya)
    assert client.get("/admin/announcements/rules", headers=riya).status_code == 403
    sup = staff(client, "u4", "support")  # content.read only
    assert client.get("/admin/announcements/rules", headers=sup).status_code == 200
    assert client.put(f"/admin/announcements/{o}/rules", json={"active": False}, headers=sup).status_code == 403
    assert client.put("/admin/announcements/an_nope/rules", json={"active": False}, headers=staff(client, "u3", "analyst")).status_code == 403  # no id probing

def test_acks_count_only_for_announcements_the_person_could_see(client, admin, riya):
    place("usr_riya", "TN")
    hidden = gated(client, admin, segment={"states": ["KA"]})
    assert ack(client, riya, hidden) == {"ok": True, "counted": False}
    g = gated(client, admin)
    got = [ack(client, riya, g, dev=f"device-{i:04d}")["counted"] for i in range(34)]
    assert got == [True] * 30 + [False] * 4  # one account can't mint unlimited devices
    st = client.get(f"/admin/announcements/{g}/acks", headers=admin).json()
    assert st == [{"version": 1, "action": "ack", "accounts": 1, "devices": 30}]
    client.put(f"/admin/announcements/{g}/rules", json={"active": False}, headers=admin)
    assert ack(client, riya, g, version=2)["counted"] is False  # switched off
    assert client.post("/announcements/an_nope/ack", json={"version": 1, "deviceId": DEV, "action": "ack"}, headers=riya).status_code == 404
    assert client.post(f"/announcements/{g}/ack", json={"version": 1, "deviceId": DEV, "action": "ack"}).status_code == 401

def test_kill_switch_spares_security(client, admin, riya):
    off = _ann(client, admin, "Official"); sec = _ann(client, admin, "Security")
    client.put(f"/admin/announcements/{off}/rules", json={"triggers": ["launch"]}, headers=admin)
    client.put(f"/admin/announcements/{sec}/rules", json={"triggers": ["launch"], "priority": "security"}, headers=admin)
    assert client.post("/admin/promotions/kill", headers=admin).json()["killedAt"]
    assert pend(client, riya) == [sec]
    assert client.get("/app-config").json()["promotions"]["killedAt"]
    assert client.get("/promos").json() == []
    assert client.get("/ads/slot?place=feed", headers=riya).json() == {"ad": None, "slab": None}
    assert ack(client, riya, off, "dismiss")["counted"]  # an ack that arrives after the stop still counts (they had seen it)
    client.post("/admin/promotions/unkill", headers=admin)
    assert pend(client, riya) == [sec]  # …so the official one isn't shown again
    off2 = gated(client, admin)
    assert pend(client, riya) == [sec, off2]  # security first
    db = SessionLocal(); assert db.query(M.Audit).filter_by(action="promotions.kill").count() == 1; db.close()

def test_settings_caps_formats_and_rbac(client, admin, riya):
    assert client.put("/admin/promotions/settings", json={"maxNonSkipSec": 15}, headers=admin).status_code == 400
    assert client.put("/admin/promotions/settings", json={"nonSkipDailyCap": 5}, headers=admin).status_code == 400
    assert client.put("/admin/promotions/settings", json={"formats": {"qr": False}}, headers=admin).status_code == 400  # only formats that exist
    assert client.put("/admin/promotions/settings", json={"killedAt": None}, headers=admin).status_code == 400  # the kill switch has its own endpoints
    s = client.put("/admin/promotions/settings", json={"nonSkippable": True, "formats": {"popup": False, "carousel": False}}, headers=admin).json()
    assert s["nonSkippable"] and s["formats"]["popup"] is False and s["formats"]["toast"] is True and "carousel" in s["adFormats"]
    cfg = client.get("/app-config").json()["promotions"]
    assert cfg["formats"]["popup"] is False and cfg["nonSkippable"] is True and cfg["maxNonSkipSec"] == 6 and "nonSkipDailyCap" not in cfg
    sup = staff(client, "u5", "support")
    assert client.post("/admin/promotions/kill", headers=sup).status_code == 403
    assert client.post("/admin/promotions/kill", headers=riya).status_code == 403
    assert client.get("/admin/promotions/settings", headers=sup).status_code == 403
    ops = staff(client, "u6", "ops_admin")  # ops.write may press the emergency stop, but not resume or change settings
    assert client.post("/admin/promotions/kill", headers=ops).json()["killedAt"]
    assert client.post("/admin/promotions/unkill", headers=ops).status_code == 403
    db = SessionLocal(); acts = {x.action for x in db.query(M.Audit).filter(M.Audit.action.like("promotions.%"))}; db.close()
    assert {"promotions.settings", "promotions.kill"} <= acts

def test_loosening_a_safety_policy_needs_a_second_person(client, admin):
    fin = staff(client, "u5", "finance_admin")
    assert client.put("/admin/approvals/settings", json={"enabled": True, "commissionRules": False}, headers=admin).status_code == 200
    k = client.post("/admin/promotions/kill", headers=admin); assert k.status_code == 200 and k.json()["killedAt"]  # the emergency stop never waits
    r = client.post("/admin/promotions/unkill", headers=admin)
    assert r.status_code == 202 and r.json()["request"]["action"] == "policy"
    assert client.get("/admin/promotions/settings", headers=admin).json()["killedAt"]  # still stopped
    rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=admin).status_code == 403  # not your own
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=fin).json()["status"] == "executed"
    assert client.get("/admin/promotions/settings", headers=admin).json()["killedAt"] is None
    assert client.put("/admin/promotions/settings", json={"nonSkippable": True}, headers=admin).status_code == 202
    assert client.get("/admin/promotions/settings", headers=admin).json()["nonSkippable"] is False
    assert client.put("/admin/promotions/settings", json={"formats": {"popup": False}}, headers=admin).status_code == 200  # tightening is immediate
    for body in ({"enforce": False}, {"uploadReview": False}, {"platformCommercial": False}):  # media-rights policy: the same rule
        x = client.put("/admin/rights/settings", json=body, headers=admin)
        assert x.status_code == 202 and x.json()["request"]["action"] == "policy", body


def test_announcement_district_pin(client, admin, riya):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.state = "TN"; u.profile = {**(u.profile or {}), "district": "Coimbatore", "pin": "641001"}; db.commit()
    near = gated(client, admin, segment={"districts": ["TN:Coimbatore"]})
    far = gated(client, admin, segment={"pins": ["600001"]})
    ids = pend(client, riya)
    assert near in ids and far not in ids
    assert client.post("/admin/announcements/gated", json={"title": "Bad", "body": "x", "segment": {"pins": ["12"]}}, headers=admin).status_code == 422


def test_a_quarterly_reminder_comes_back_after_three_months(client, admin, riya):
    """IT Rules since 20 Feb 2026: people are reminded of the rules every 3 months. It shows with promotions stopped too (security priority)."""
    from app.announce_rules import AnnouncementAck, QUARTER
    g = gated(client, admin, priority="security", requireAck=True, once="quarter")
    def age():
        with SessionLocal() as db:
            for x in db.query(AnnouncementAck).filter_by(announcement_id=g): x.at -= QUARTER
            db.commit()
    for _ in range(2):      # the second time too: the same acknowledgement gets its new time
        assert g in pend(client, riya) and ack(client, riya, g)["counted"] and g not in pend(client, riya)
        age()
    assert g in pend(client, riya)
    with SessionLocal() as db: assert db.query(AnnouncementAck).filter_by(announcement_id=g).count() == 1


def test_the_reminder_is_corrected_and_turned_off_the_way_the_admin_page_does_it(client, admin, riya):
    """The page sends back the rules it was given with one change: the others stay as they were."""
    g = gated(client, admin, priority="security", requireAck=True, once="quarter", segment={"states": ["TN"], "includeTeens": False})
    row = lambda: next(x for x in client.get("/admin/announcements/rules", headers=admin).json() if x["id"] == g)  # noqa: E731
    keep = lambda r: {k: v for k, v in r.items() if k not in ("version", "active", "by", "at")}  # noqa: E731
    was = row()["rules"]
    assert client.put(f"/admin/announcements/{g}/rules", json={**was, "body": "Corrected text"}, headers=admin).status_code == 200
    assert row()["body"] == "Corrected text" and row()["rules"]["active"] and keep(row()["rules"]) == keep(was)
    assert client.put(f"/admin/announcements/{g}/rules", json={**row()["rules"], "active": False}, headers=admin).status_code == 200
    assert not row()["rules"]["active"] and keep(row()["rules"]) == keep(was) and g not in pend(client, riya)
