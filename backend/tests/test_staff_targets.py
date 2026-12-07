"""What staff may do to other staff: nothing that only the owner may do (routes_security)."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login


def _set(uid, **k):
    with SessionLocal() as db:
        u = db.get(M.User, uid)
        for f, v in k.items(): setattr(u, f, v)
        db.commit(); return u.email

def _state(uid):
    with SessionLocal() as db: u = db.get(M.User, uid); return u.totp_secret, u.token_version


@pytest.mark.parametrize("what", ["2fa-reset", "sessions/revoke"])
def test_security_staff_cannot_touch_the_owner_or_other_staff(client, admin, what):
    _set("u4", role="moderator", totp_secret="kept"); h = login(client, _set("u5", role="security_admin"))
    _set("usr_admin", totp_secret="kept")
    for uid in ("usr_admin", "u4"):
        before = _state(uid)
        assert client.post(f"/admin/users/{uid}/{what}", headers=h).status_code == 403
        assert _state(uid) == before
    assert client.post(f"/admin/users/usr_riya/{what}", headers=h).status_code == 200     # what they are there for
    assert client.post(f"/admin/users/u4/{what}", headers=admin).status_code == 200       # the owner may


def test_nobody_drops_their_own_second_factor_without_a_code(client, admin):
    assert client.post("/admin/users/usr_admin/2fa-reset", headers=admin).status_code == 403


@pytest.mark.parametrize("what", ["2fa-reset", "sessions/revoke"])
def test_staff_confirm_it_is_them_first(client, admin, monkeypatch, what):
    """A stolen staff session that is older than a few minutes is not enough."""
    from app import stepup
    monkeypatch.setattr(stepup, "fresh", lambda authorization: False)
    r = client.post(f"/admin/users/usr_riya/{what}", headers=admin); assert r.status_code == 401 and "step_up_required" in r.text


def _flag(uid):
    with SessionLocal() as db:
        f = M.SpamFlag(user_id=uid, kind="test", detail="x"); db.add(f); db.commit(); return f.id

def _appeal(uid):
    with SessionLocal() as db:
        a = M.Appeal(user_id=uid, kind="restrict", target="", reason="please look again"); db.add(a); db.commit(); return a.id


def test_nobody_decides_a_case_about_themselves(client, admin):
    h = login(client, _set("u5", role="moderator")); p = lambda path, b, who=h: client.post(path, headers=who, json=b).status_code
    assert p(f"/admin/spam/{_flag('u5')}", {"action": "clear"}) == 403 and p(f"/admin/appeals/{_appeal('u5')}/decide", {"decision": "reverse"}) == 403
    assert p(f"/admin/spam/{_flag('u1')}", {"action": "clear"}) == 200 and p(f"/admin/appeals/{_appeal('u1')}/decide", {"decision": "reverse"}) == 200


def test_only_the_owner_decides_about_staff(client, admin):
    _set("u4", role="analyst"); h = login(client, _set("u5", role="moderator")); p = lambda path, b, who=h: client.post(path, headers=who, json=b).status_code
    for uid in ("u4", "usr_admin"):
        assert p(f"/admin/spam/{_flag(uid)}", {"action": "suspend"}) == 403 and p(f"/admin/appeals/{_appeal(uid)}/decide", {"decision": "reverse"}) == 403
        with SessionLocal() as db: assert not db.get(M.User, uid).suspended
    assert p(f"/admin/spam/{_flag('u4')}", {"action": "restrict"}, admin) == 200


def test_finance_staff_cannot_pay_themselves(client, admin):
    h = login(client, _set("u5", role="finance_admin"))
    b = lambda uid: {"creatorId": uid, "amount": 500, "reason": "goodwill for a test", "idempotencyKey": f"self-{uid}-0001"}
    assert client.post("/admin/ledger/adjustments", headers=h, json=b("u5")).status_code == 403
    assert client.post("/admin/ledger/adjustments", headers=h, json=b("u1")).status_code in (200, 202)
    with SessionLocal() as db:
        db.add(M.Order(id="or_self", user_id="u5", kind="plan", ref_id="pl_self", amount=100, status="paid", provider="razorpay")); db.commit()
    assert client.post("/admin/money/refunds", headers=h, json={"orderId": "or_self", "reason": "changed my mind"}).status_code == 403


def test_a_child_safety_report_never_locks_the_owner_out(client, admin):
    _set("u5", role="moderator")
    with SessionLocal() as db:
        from app.child_safety import KINDS
        i = M.Incident(id="in_boss", kind=sorted(KINDS)[0], user_id="usr_admin", severity="high", title="t", detail="x"); db.add(i); db.commit()
    h = login(client, _set("u5"))
    from app.child_safety import AGENCIES
    assert client.post("/admin/child-safety/cases/in_boss/hold", headers=h, json={"reason": "evidence"}).status_code == 200
    assert client.post("/admin/child-safety/cases/in_boss/report", headers=h, json={"agency": sorted(AGENCIES)[0], "reference": "R-1234", "reason": "reported"}).status_code == 200
    with SessionLocal() as db: assert not db.get(M.User, "usr_admin").suspended


def test_no_setting_turns_off_the_second_step_of_staff(client, monkeypatch):
    from app import routes_security as S
    monkeypatch.setattr(S, "ua", lambda db, k: False if k == "security.twoFactor" else True)
    with SessionLocal() as db:
        one = lambda role: S.mfa_on(db, M.User(role=role, totp_secret="x"))
        assert one("owner") and one("moderator") and not one("creator")


WHY = {"reason": "a test of this"}

def test_settings_staff_cannot_undo_what_protects(client, admin):
    h = login(client, _set("u5", role="config_manager")); ok = lambda r: r.status_code
    assert ok(client.post("/admin/connect/emergency", headers=h, json={"on": True, **WHY})) == 200
    assert ok(client.post("/admin/connect/emergency", headers=h, json={"on": False, **WHY})) == 202      # a second person
    assert ok(client.post("/admin/connect/providers", headers=h, json={"name": "global", "label": "Any", "capability": "email", "baseUrl": "https://x.example", **WHY})) == 409
    from app import connect as C
    with SessionLocal() as db: assert "emergency" in C.allow(db, "expo")
    assert ok(client.put("/admin/connect/plugs/razorpay", headers=h, json={"enabled": False, **WHY})) == 403
    assert ok(client.put("/admin/features/holds/live", headers=h, json={"kind": "legal", **WHY})) == 200
    assert ok(client.request("DELETE", "/admin/features/holds/live", headers=h, json=WHY)) == 202
    assert ok(client.post("/admin/features/history/live/rollback", headers=h, json={"index": 0, **WHY})) == 403
    assert ok(client.put("/admin/search/restricted?module=glow", headers=admin, json={"words": ["badword", "worse"]})) == 200
    assert ok(client.put("/admin/search/restricted?module=glow", headers=h, json={"words": ["badword"]})) == 403
    assert ok(client.put("/admin/search/restricted?module=glow", headers=h, json={"words": ["badword", "worse", "third"]})) == 200


def test_a_blocklisted_file_is_never_marked_clean(client, admin):
    with SessionLocal() as db:
        db.add(M.BlockedHash(sha256="ab" * 32, label="t")); db.add(M.MediaFile(id="mf_bl", owner_id="u1", kind="image", mime="image/png", size=1, sha256="ab" * 32, scan_status="blocked")); db.commit()
    assert client.post("/admin/media/mf_bl/scan", headers=admin, json={"verdict": "clean"}).status_code == 409


def test_emergency_access_has_no_id_documents(client):
    from app import perms as P, staff_security as S
    _set("u5", role="security_admin")
    with SessionLocal() as db:
        db.add(M.KV(ns=S.BG_NS, key="u5", value={"until": M.now_ms() + 60_000})); db.commit()
        mine = P.user_perms(db, db.get(M.User, "u5")); assert "finance.write" in mine and not [p for p in mine if p.startswith("trust_docs")]


def test_only_the_owner_limits_other_security_admins(client, admin):
    _set("u4", role="super_admin"); h = login(client, _set("u5", role="security_admin")); b = {"zones": ["TN"], **WHY}
    assert client.put("/admin/staff/u4/scope", headers=h, json=b).status_code == 403 and client.put("/admin/staff/u4/scope", headers=admin, json=b).status_code == 200


def test_a_reported_staff_member_neither_reads_nor_closes_the_report(client, admin):
    h = login(client, _set("u5", role="moderator"))
    with SessionLocal() as db:
        mine = M.Ticket(code="SU-ME", reporter_id="usr_riya", category="harassment", target_type="user", target_id="u5", details="secret words")
        law = M.Ticket(code="SU-LAW", reporter_id="u5", category="legal_order", target_type="user", target_id="usr_riya", details="order")
        rep = M.Report(reporter_id="usr_riya", target="u5", reason="spam"); db.add_all([mine, law, rep]); db.commit(); t, l, r = mine.id, law.id, rep.id
    assert client.get(f"/admin/speakup/{t}", headers=h).status_code == 404 and "secret words" not in client.get("/admin/speakup", headers=h).text
    for b in ({"status": "closed"}, {"note": "nothing here"}): assert client.patch(f"/admin/speakup/{t}", headers=h, json=b).status_code == 403
    assert client.patch(f"/admin/reports/{r}", headers=h, json={"status": "approved", "reasonCode": "ok"}).status_code == 403
    with SessionLocal() as db:
        s = M.Spark(author_id="u5", hue=1, text="hi"); db.add(s); db.flush(); more = M.Report(reporter_id="usr_riya", target=f"spark:{s.id}", reason="spam"); db.add(more); db.add(bare := M.Report(reporter_id="usr_riya", target=s.id, reason="spam")); db.commit(); m, b = more.id, bare.id
    assert b not in client.get("/admin/reports", headers=h).text and client.patch(f"/admin/reports/{b}", headers=h, json={"status": "approved", "reasonCode": "ok"}).status_code == 403
    seen = client.get("/admin/reports", headers=h).text; assert m not in seen and m in client.get("/admin/reports", headers=admin).text
    assert r not in seen and r in client.get("/admin/reports", headers=admin).text
    h = login(client, _set("u5", role="support"))      # deciding Speak Up needs support.write, which moderators no longer have
    assert client.patch(f"/admin/speakup/{l}", headers=h, json={"note": "working on it"}).status_code == 200      # a court order they filed
    assert client.get(f"/admin/speakup/{t}", headers=admin).status_code == 200


def test_staff_of_one_state_change_no_records_elsewhere(client):
    h = login(client, _set("u5", role="super_admin")); _set("usr_riya", state="KA"); f = _flag("usr_riya")
    with SessionLocal() as db: db.merge(M.KV(ns="staff_scope", key="u5", value={"modules": [], "zones": ["TN"]})); db.commit()
    say = lambda: str(client.post(f"/admin/spam/{f}", headers=h, json={"action": "dismiss"}).json().get("detail"))  # noqa: E731
    assert "this person's state" in say()
    _set("usr_riya", state="TN"); assert "this person's state" not in say()


def test_asking_for_fewer_checks_needs_more_than_settings(client, admin):
    h = login(client, _set("u5", role="config_manager")); put = lambda who, lv: client.put("/admin/trust/rules", headers=who, json={"activities": {a: {"glow": lv}}}).status_code  # noqa: E731
    from app.trust import ACTIVITIES
    a = next(k for k, v in ACTIVITIES.items() if v[1] is not None)
    assert put(h, "needed") == 200 and put(h, "off") == 403 and put(admin, "off") == 200


def test_staff_never_review_their_own_gif_theme_or_job(client):
    from app.gif_library import NS
    h = login(client, _set("u5", role="super_admin"))
    with SessionLocal() as db:
        for ns, key in ((NS, "gown"), ("themes", "OWNTHEME01")): db.merge(M.KV(ns=ns, key=key, value={"owner": "u5", "shared": "pending"}))
        db.commit()
    for path, b in (("/admin/gifs/gown/review", {"approve": True}), ("/admin/themes/owntheme01/unhide", None)): assert client.post(path, headers=h, json=b).status_code == 403


def test_a_new_handle_does_not_make_a_second_reviewer(client):
    from app.rights import AssetRightsEvent, MediaAsset
    h = login(client, _set("u5", role="super_admin"))
    with SessionLocal() as db:
        x = MediaAsset(type="sound", created_by="usr_admin", created_handle="@admin", title="t", rights_holder="h", source="x", license_name="l", status="PENDING_REVIEW"); db.add(x); db.flush()
        db.add(AssetRightsEvent(asset_id=x.id, action="create", by="@before", detail={})); db.add(M.HandleChange(user_id="u5", old="@before", new="@after")); db.commit(); i = x.id
    r = client.post(f"/admin/rights/assets/{i}/approve", headers=h, json={}); assert r.status_code == 403 and "Another" in r.text


def test_settings_staff_read_settings_only(client, admin):
    with SessionLocal() as db: db.merge(M.KV(ns="duress", key="usr_riya", value={"hash": "secret-hash"})); db.commit()
    h = login(client, _set("u5", role="config_manager"))
    for who in (h, admin): r = client.get("/admin/kv/duress", headers=who); assert r.status_code == 403 and "secret-hash" not in r.text
    for ns in ("kill", "settings", "emoji", "feature"): assert client.get(f"/admin/kv/{ns}", headers=h).status_code == 200      # what the admin pages read


def test_private_pages_need_more_than_reading_and_are_logged(client):
    pages = ["/admin/addons/b9/confessions", "/admin/addons/b3/ask", "/admin/addons/b15/cards", "/admin/cheers/reports", "/admin/guardian-consent", "/admin/speakup", "/admin/child-safety/cases", "/admin/users/usr_riya/nominee"]
    h = login(client, _set("u5", role="read_only"))
    for p in pages: assert client.get(p, headers=h).status_code == 403, p
    assert client.get("/admin/payouts", headers=h).status_code == 403 and client.get("/admin/reports", headers=h).status_code == 200
    h = login(client, _set("u5", role="super_admin"))
    for p in pages: assert client.get(p, headers=h).status_code == 200, p
    with SessionLocal() as db: assert {a.detail for a in db.query(M.Audit).filter(M.Audit.action == "staff.private_read")} >= set(pages)


def test_contacts_and_one_persons_money_are_masked_for_who_only_reads(client, admin):
    h = login(client, _set("u5", role="analyst"))
    mail = client.get("/admin/users/usr_riya", headers=admin).json()["email"]
    for p in ("/admin/users?q=riya", "/admin/search?q=riya", "/admin/users/usr_riya"): r = client.get(p, headers=h); assert r.status_code == 200 and mail not in r.text, p
    assert client.get(f"/admin/users?q={mail[:9]}", headers=admin).json() and not [x for x in client.get(f"/admin/users?q={mail[4:9]}", headers=h).json() if mail[4:9] not in (x["handle"] + x["name"]).lower()]      # not letter by letter
    assert mail in client.get("/admin/users?q=riya", headers=admin).text and client.get("/admin/search?q=a", headers=h).json()["audit"] == []
    for p in ("/admin/money/orders", "/admin/payouts", "/admin/advertisers", "/admin/ledger", "/admin/subscriptions"): assert client.get(p, headers=h).status_code == 403, p
    with SessionLocal() as db: db.add(M.Report(reporter_id="u1", target="usr_riya", reason="spam")); db.commit()
    assert all(x["reporter"] is None for x in client.get("/admin/reports", headers=h).json()) and any(x["reporter"] == "u1" for x in client.get("/admin/reports", headers=admin).json())


def test_a_reports_own_page_is_private_and_not_for_who_was_reported(client):
    """The page comes with the report desk: the rule is there before it."""
    from fastapi import HTTPException
    from app import staff_security as S
    uid = "u5"; _set(uid, role="moderator")
    with SessionLocal() as db:
        me = db.get(M.User, uid); db.add(M.Report(id="rep_own", reporter_id="usr_riya", target=uid, reason="spam")); db.commit()
        assert S.reported(db, "/admin/reports/rep_own", {"rid": "rep_own"}) == S.reported(db, "/admin/case-files/report/rep_own/a.jpg", {"cid": "rep_own", "name": "a.jpg"}) == (None, uid) and S.reported(db, "/admin/reports/none", {"rid": "none"}) == (None, None)
        me.role = "read_only"
        for p in ("/admin/reports/rep_own", "/admin/case-files/report/rep_own/a.jpg"):
            with pytest.raises(HTTPException): S.private_read(db, me, p)
        S.private_read(db, me, "/admin/reports")      # the list stays
        db.rollback()
