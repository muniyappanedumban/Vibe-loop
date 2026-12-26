"""R123 Trust & Seals server (design .coord/R123_DESIGN_vibeloop8.md; readers vibeloop5 + vibeloop2)."""
import ast, io, os, pathlib, struct
import pytest
from sqlalchemy import select
from app import models as M, trust as T
from app.db import SessionLocal
from app.trust_models import TrustDoc, TrustConsent, TrustCheck, TrustSeal
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated", "blob_dir")

@pytest.fixture
def blob_dir(tmp_path, monkeypatch): monkeypatch.setattr(T, "BLOB_DIR", str(tmp_path / "trust_blobs"))   # never inside the code tree (vibeloop5 HIGH)

def test_no_id_blobs_in_git():
    import subprocess
    out = subprocess.run(["git", "ls-files", "trust_blobs", "backend/trust_blobs"], capture_output=True, text=True, cwd=pathlib.Path(T.__file__).parent.parent).stdout
    assert out.strip() == ""
STAFF_ID = "u2"   # made owner in `staff`: trust_docs is in no default role

def on(c, admin, **more):
    feats = {"trust": True, "trustVault": True, "realmark": True, "sealsGlow": True, "sealsHush": True, **more}
    assert c.put("/admin/config/base", headers=admin, json={"features": feats}).status_code == 200

@pytest.fixture
def staff(client):
    with SessionLocal() as db: u = db.get(M.User, STAFF_ID); keep = u.role; u.role = "owner"; db.commit()
    yield login(client, "u2@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, STAFF_ID).role = keep; db.commit()

def jpeg_with_gps() -> bytes:
    exif = b"Exif\x00\x00GPS-LAT-12.9716-LON-77.5946"
    app1 = b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif
    return b"\xff\xd8" + app1 + b"\xff\xdb\x00\x04\x00\x00" + b"\xff\xda\x00\x02" + b"IMAGEDATA" + b"\xff\xd9"

def upload(c, h, data=None, name="id.jpg"):
    return c.post("/me/trust/files", headers=h, files={"file": (name, data or jpeg_with_gps(), "image/jpeg")})

def notice(c): return c.get("/trust/seals/catalogue").json()["notice"]


def test_off_by_default_and_adults_only(client, admin, riya):
    assert client.get("/me/trust/docs", headers=riya).status_code == 404
    assert client.get("/trust/seals/catalogue").status_code == 404
    on(client, admin)
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); keep = dict(u.profile or {}); u.profile = {}; db.commit()
    try:
        r = client.get("/me/trust/docs", headers=riya); assert r.status_code == 403 and upload(client, riya).status_code == 403   # MED-2
        assert "Add your date of birth first" in r.json()["detail"]      # no dead end: the next step is said
    finally:
        with SessionLocal() as db: db.get(M.User, "usr_riya").profile = keep; db.commit()

def test_aadhaar_is_last4_only_and_no_12_digits_anywhere(client, admin, riya):
    on(client, admin)
    assert client.post("/me/trust/docs", headers=riya, json={"kind": "aadhaar", "number": "123412341234"}).status_code == 422
    assert client.post("/me/trust/docs", headers=riya, json={"kind": "aadhaar", "last4": "12345"}).status_code == 422
    assert client.post("/me/trust/docs", headers=riya, json={"kind": "voter_id", "number": "123412341234"}).status_code in (400, 422)
    assert client.post("/me/trust/docs", headers=riya, json={"kind": "aadhaar", "last4": "1234", "fields": {"name": "Riya 123412341234"}}).status_code == 422
    d = client.post("/me/trust/docs", headers=riya, json={"kind": "aadhaar", "last4": "1234", "fields": {"name": "Riya"}}).json()
    assert d["last4"] == "1234"
    with SessionLocal() as db:
        x = db.get(TrustDoc, d["id"]); assert x.number_enc is None and x.number_bidx is None
        assert all("123412341234" not in str(getattr(x, c.name)) for c in TrustDoc.__table__.columns)

def test_upload_strips_gps_encrypts_and_is_own_only(client, admin, riya):
    on(client, admin)
    assert upload(client, riya, b"GIF89a....", "x.gif").status_code == 400
    assert upload(client, riya, b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024 + 1)).status_code == 413
    f = upload(client, riya).json()["fileId"]
    raw = open(T._blob_path(f), "rb").read()
    assert b"IMAGEDATA" not in raw      # encrypted before the first write (three letters like GPS can turn up in the cipher by chance)
    clear = T.C.fernet().decrypt(raw); assert b"GPS" not in clear and b"IMAGEDATA" in clear   # EXIF gone, picture kept
    other = login(client, "u3@demo.vibeloop.app")
    assert client.post("/me/trust/docs", headers=other, json={"kind": "pan", "number": "ABCDE1234F", "files": [f]}).status_code == 404   # MED-3
    d = client.post("/me/trust/docs", headers=riya, json={"kind": "pan", "number": "ABCDE1234F", "fields": {"name": "Riya"}, "files": [f]}).json()
    assert d["last4"] == "234F" and d["files"] == 1
    with SessionLocal() as db: assert db.get(TrustDoc, d["id"]).files_purge_at is not None   # MED-1: purged even if never used

def accept(c, h, uid, *ids):
    for d in c.get("/admin/trust/docs", headers=h, params={"user": uid}).json():
        if d["id"] in ids: assert c.post(f"/admin/trust/docs/{d['id']}/decide", headers=h, json={"action": "accept", "seen": d["seen"]}).status_code == 200

def test_check_consent_decide_seen_seal_and_no_staff_name(client, admin, riya, staff):
    on(client, admin, realmark=True)
    client.put("/admin/trust/rules", headers=staff, json={"seals": {"realmark": {"enabled": True}}})
    from app.perms import DEFAULT_MATRIX
    assert not any(p.startswith("trust_docs.") for ps in DEFAULT_MATRIX.values() for p in ps)   # in no default role: the owner names people
    f = upload(client, riya).json()["fileId"]
    d = client.post("/me/trust/docs", headers=riya, json={"kind": "passport", "number": "K1234567", "fields": {"name": "Riya"}, "files": [f]}).json()
    assert client.post("/me/trust/checks", headers=riya, json={"kind": "realmark", "docs": [d["id"]], "consent": False, "noticeVersion": notice(client)}).status_code == 400
    assert client.post("/me/trust/checks", headers=riya, json={"kind": "realmark", "docs": [d["id"]], "consent": True, "noticeVersion": "old"}).status_code == 409
    k = client.post("/me/trust/checks", headers=riya, json={"kind": "realmark", "docs": [d["id"]], "consent": True, "noticeVersion": notice(client)}).json()
    with SessionLocal() as db:
        c = db.scalar(select(TrustConsent).where(TrustConsent.check_id == k["id"])); assert c.notice_version == notice(client) and c.subject_ref
        assert db.get(TrustDoc, d["id"]).files_purge_at is None                  # held while the check is open
    q = client.get("/admin/trust/queue", headers=staff).json(); seen = next(x["seen"] for x in q["items"] if x["id"] == k["id"])
    assert client.post(f"/admin/trust/docs/{d['id']}/file/0", headers=staff, json={"reason": "short"}).status_code == 422
    r = client.post(f"/admin/trust/docs/{d['id']}/file/0", headers=staff, json={"reason": "Comparing the name with the profile"})
    assert r.status_code == 200 and b"IMAGEDATA" in r.content and r.headers["x-content-type-options"] == "nosniff" and "attachment" in r.headers["content-disposition"] and r.headers["cache-control"] == "no-store"
    assert client.post(f"/admin/trust/checks/{k['id']}/decide", headers=staff, json={"action": "refuse", "seen": seen}).status_code == 400
    assert client.post(f"/admin/trust/checks/{k['id']}/decide", headers=staff, json={"action": "approve", "seen": seen + 1}).status_code == 409
    assert client.post(f"/admin/trust/checks/{k['id']}/decide", headers=staff, json={"action": "approve", "seen": seen}).status_code == 409      # its paper isn't accepted yet
    accept(client, staff, "usr_riya", d["id"])
    assert client.post(f"/admin/trust/checks/{k['id']}/decide", headers=staff, json={"action": "approve", "seen": seen}).json()["status"] == "approved"
    mine = client.get("/me/trust/checks", headers=riya).json()
    assert "u2" not in str(mine) and "@u2" not in str(client.get("/notices", headers=riya).json())
    assert [s["type"] for s in client.get("/me/trust/seals", headers=riya).json()] == ["realmark"]
    with SessionLocal() as db:
        assert T.seals_for(db, ["usr_riya", "u3"], "glow") == {"usr_riya": [{"type": "realmark"}]}
        assert db.get(TrustDoc, d["id"]).files_purge_at is not None
        acts = set(db.scalars(select(M.Audit.action).where(M.Audit.detail.like(f"{d['id']}%"))))
    assert {"trust.doc.view"} <= acts
    client.put("/me/trust/seals/realmark", headers=riya, json={"showGlow": False})
    with SessionLocal() as db: assert T.seals_for(db, ["usr_riya"], "glow") == {} and T.seals_for(db, ["usr_riya"], "hush") == {"usr_riya": [{"type": "realmark"}]}

def test_nobody_decides_their_own(client, admin, staff):
    on(client, admin)
    me = staff
    f = upload(client, me).json()["fileId"]
    d = client.post("/me/trust/docs", headers=me, json={"kind": "pan", "number": "ZZZZZ9999Z", "files": [f]}).json()
    assert client.post(f"/admin/trust/docs/{d['id']}/file/0", headers=me, json={"reason": "Looking at my own document"}).status_code == 403
    assert client.post(f"/admin/trust/docs/{d['id']}/decide", headers=me, json={"action": "accept", "seen": 1}).status_code == 403

def test_rules_guards_and_retention_needs_two_people(client, admin, staff):
    on(client, admin)
    put = lambda b: client.put("/admin/trust/rules", headers=staff, json=b)  # noqa: E731
    assert put({"rules": {"just_me": {"pan": {"glow": "needed"}}}}).status_code == 400            # just me needs nothing
    assert put({"rules": {"business": {"plan.spark": {"glow": "needed"}}}}).status_code == 400     # a paid plan is never needed
    assert put({"rules": {"business": {"pan": {"glow": "needed", "hush": "off"}}}}).status_code == 200
    assert put({"docFileKeepDays": 91}).status_code == 400 and put({"consentKeepDays": 364}).status_code == 400
    r = put({"docFileKeepDays": 60}); assert r.status_code == 202                                  # second person (makerchecker policy)
    assert client.get("/admin/trust/rules", headers=staff).json()["docFileKeepDays"] == 30

def test_require_is_the_only_rules_reader():
    root = pathlib.Path(T.__file__).parent
    for p in root.rglob("*.py"):
        if p.name == "trust.py": continue
        assert '["rules"]' not in p.read_text() or "trust" not in p.read_text().split('["rules"]')[0][-40:], p

def test_seals_for_query_count_is_fixed(client, admin):
    from sqlalchemy import event
    on(client, admin)
    with SessionLocal() as db:
        n = []
        ev = lambda *a: n.append(1)  # noqa: E731
        event.listen(db.get_bind(), "before_cursor_execute", ev)
        try:
            T.seals_for(db, ["usr_riya"], "glow"); n.clear()   # warm the switch cache
            T.seals_for(db, ["usr_riya"], "glow"); one = len(n); n.clear()
            T.seals_for(db, [f"x{i}" for i in range(50)] + ["usr_riya"], "glow"); fifty = len(n)
        finally: event.remove(db.get_bind(), "before_cursor_execute", ev)
    assert one == fifty

def test_withdraw_and_erasure_pseudonymise_consent(client, admin, riya):
    on(client, admin)
    d = client.post("/me/trust/docs", headers=riya, json={"kind": "pan", "number": "PQRST1234U"}).json()
    k = client.post("/me/trust/checks", headers=riya, json={"kind": "maker", "docs": [d["id"]], "consent": True, "noticeVersion": notice(client)}).json()
    assert client.post(f"/me/trust/checks/{k['id']}/withdraw", headers=riya).json()["status"] == "withdrawn"
    with SessionLocal() as db:
        T.erase(db, "usr_riya"); db.commit()
        assert not db.scalars(select(TrustDoc).where(TrustDoc.user_id == "usr_riya")).all() and not db.get(M.KV, ("trust_subject", "usr_riya"))
        c = db.scalar(select(TrustConsent).where(TrustConsent.check_id == k["id"]))
        assert c and c.user_id is None and c.doc_id is None and c.keep_until and c.subject_ref and c.withdrawn_at

def test_unmasked_aadhaar_is_refused_and_deleted_at_once(client, admin, riya, staff):
    on(client, admin)
    f = upload(client, riya).json()["fileId"]
    d = client.post("/me/trust/docs", headers=riya, json={"kind": "aadhaar", "last4": "4321", "files": [f]}).json()
    assert "MASKED" in client.get("/trust/seals/catalogue").json()["aadhaarNote"]
    assert client.post(f"/admin/trust/docs/{d['id']}/decide", headers=staff, json={"action": "accept", "seen": 1, "code": "unmasked_aadhaar"}).status_code == 400
    r = client.post(f"/admin/trust/docs/{d['id']}/decide", headers=staff, json={"action": "refuse", "seen": 1, "code": "unmasked_aadhaar"}).json()
    assert r["status"] == "refused" and r["reason"].startswith("Unmasked Aadhaar") and r["files"] == 0
    assert not os.path.exists(T._blob_path(f))

def test_business_account_trust_fields_and_kind_and_badges_closed(client, admin, riya):
    from tests.test_adworks import on as ads_on, business
    ads_on(client, admin); business(client, admin, riya)
    a = client.get("/business/account", headers=riya).json()
    assert a["trustedBusiness"] is False and a["trustcheckSlab"] is None and a["advertiserKind"] is None and a["advertiserType"] in ("normal", "professional")
    assert client.put("/business/account/kind", headers=riya, json={"kind": "spy"}).status_code == 422
    assert client.put("/business/account/kind", headers=riya, json={"kind": "agency"}).json()["advertiserKind"] == "agency"
    on(client, admin)
    assert client.post("/me/badges/creator/apply", headers=riya, json={}).status_code == 409

def test_professions_and_gst_udyam_never_needed(client, admin, riya, staff):
    on(client, admin)
    assert client.get("/trust/professions", headers=riya).status_code == 404     # professionPlans OFF
    on(client, admin, professionPlans=True)
    put = lambda b: client.put("/admin/trust/rules", headers=staff, json=b)  # noqa: E731
    assert put({"rules": {"business": {"gstin": {"glow": "needed"}}}}).status_code == 400
    assert put({"rules": {"business": {"udyam": {"glow": "needed"}}}}).status_code == 400
    assert put({"professions": {"doctor": {"label": "Doctor", "enabled": True, "items": {"udyam": "needed"}}}}).status_code == 400
    assert put({"professions": {"doctor": {"label": "Doctor", "enabled": True, "items": {"professional_licence": "needed", "gstin": "optional"}},
                                "lawyer": {"label": "Lawyer", "enabled": True, "items": {"charity_reg": "off"}}}}).status_code == 200
    assert {p["id"] for p in client.get("/trust/professions", headers=riya).json()} == {"doctor", "lawyer"}
    assert client.put("/me/trust/profession", headers=riya, json={"id": "pilot"}).status_code == 404
    client.put("/me/trust/profession", headers=riya, json={"id": "lawyer"})
    assert client.get("/me/trust/profession", headers=riya).json()["items"] == []          # a doctor's certificates are never shown to a lawyer
    client.put("/me/trust/profession", headers=riya, json={"id": "doctor"})
    items = {i["item"]: i["level"] for i in client.get("/me/trust/profession", headers=riya).json()["items"]}
    assert items == {"professional_licence": "needed", "gstin": "optional"}
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        with pytest.raises(Exception): T.require_profession(db, u, "professional_licence")
        T.require_profession(db, u, "gstin")   # optional: never blocks
    # R132 screen 65: what becomes Needed later is told first and counts 7 days later
    doc = {"label": "Doctor", "enabled": True, "items": {"professional_licence": "needed", "gstin": "optional", "selfie": "needed"}}
    assert put({"professions": {"doctor": doc}}).status_code == 200 and put({"professions": {"doctor": doc}}).json()["professions"]["doctor"]["from"].keys() == {"selfie"}
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); T.require_profession(db, u, "selfie")
        with pytest.raises(Exception): T.require_profession(db, u, "professional_licence")
        T.sweep_all(db); T.sweep_all(db)
        assert db.query(M.Notice).filter_by(user_id="usr_riya", title="Your profession will need a certificate").count() == 1
        row = db.get(M.KV, ("trust", "cfg")); ps = row.value["professions"]; row.value = {**row.value, "professions": {"doctor": {**ps["doctor"], "from": {"selfie": M.now_ms() - 1}}}}; db.commit()
        with pytest.raises(Exception): T.require_profession(db, u, "selfie")
    d = client.post("/me/trust/docs", headers=riya, json={"kind": "udyam", "number": "UDYAM-TN-01-1234567"}).json(); assert d["last4"] == "4567"


def _add_doc(client, riya, kind="pan", number="ABCDE1234F"):
    f = upload(client, riya).json()["fileId"]
    return f, client.post("/me/trust/docs", headers=riya, json={"kind": kind, "number": number, "files": [f]}).json()["id"]

def test_the_hourly_loop_really_deletes_old_pictures(client, admin, riya):
    """Through purge_loop itself: a clean-up nobody calls deletes nothing."""
    from app import routes_trust as RT
    on(client, admin); f, d = _add_doc(client, riya)
    with SessionLocal() as db: db.get(TrustDoc, d).files_purge_at = M.now_ms() - 1; db.commit()
    class Once:
        n = 0
        def wait(self, s): self.n += 1; return self.n > 1
    RT.purge_loop(Once())
    assert not os.path.exists(T._blob_path(f))
    with SessionLocal() as db: assert db.get(TrustDoc, d).files_enc == []

def test_a_missing_folder_is_never_reported_as_deleted(client, admin, riya, monkeypatch):
    on(client, admin); f, d = _add_doc(client, riya)
    with SessionLocal() as db: db.get(TrustDoc, d).files_purge_at = M.now_ms() - 1; db.commit()
    monkeypatch.setattr(T, "BLOB_DIR", "/nowhere/trust")
    with SessionLocal() as db:
        with pytest.raises(RuntimeError): T.sweep(db)
        db.rollback()
    with SessionLocal() as db: assert len(db.get(TrustDoc, d).files_enc) == 1

def test_many_views_alarm_and_still_work(client, admin, riya, staff):
    from app.alert_sink import current_alerts
    on(client, admin); f, d = _add_doc(client, riya)
    assert client.put("/admin/trust/rules", headers=staff, json={"viewAlarmPerDay": 1}).status_code == 200
    firing = lambda: [a["firing"] for a in current_alerts(db) if a["key"] == "trust_id_views"]  # noqa: E731
    for want in (False, True, True):
        assert client.post(f"/admin/trust/docs/{d}/file/0", headers=staff, json={"reason": "Comparing the name again"}).status_code == 200
        with SessionLocal() as db: assert firing() == [want]

def test_a_seal_can_need_two_people(client, admin, riya, staff):
    """R132 screen 36: the first yes opens nothing, the same person can't give both, and a changed check starts again."""
    on(client, admin); _, d = _add_doc(client, riya)
    assert client.put("/admin/trust/rules", headers=staff, json={"seals": {"maker": {"enabled": True, "two": True}}}).status_code == 200
    k = client.post("/me/trust/checks", headers=riya, json={"kind": "maker", "docs": [d], "consent": True, "noticeVersion": notice(client)}).json()["id"]; accept(client, staff, "usr_riya", d)
    with SessionLocal() as db: u = db.get(M.User, "u3"); keep = u.role; u.role = "owner"; db.commit()
    two = login(client, "u3@demo.vibeloop.app")
    row = lambda h: next(x for x in client.get("/admin/trust/queue", headers=h).json()["items"] if x["id"] == k)  # noqa: E731
    yes = lambda h: client.post(f"/admin/trust/checks/{k}/decide", headers=h, json={"action": "approve", "seen": row(h)["seen"]})  # noqa: E731
    try:
        assert yes(staff).json()["status"] == "in_review" and row(staff)["first"] == "you" and row(two)["first"] == "other" and yes(staff).status_code == 409
        with SessionLocal() as db: db.get(TrustCheck, k).version += 1; db.commit()
        assert "first" not in row(two) and yes(two).json()["status"] == "in_review" and yes(staff).json()["status"] == "approved"
    finally:
        with SessionLocal() as db: db.get(M.User, "u3").role = keep; db.commit()

def test_a_refused_check_is_refunded_once(client, admin, riya, staff):
    from app.models_recon import Refund
    from app.price_book import OrderLine
    on(client, admin); _, d = _add_doc(client, riya)
    k = client.post("/me/trust/checks", headers=riya, json={"kind": "maker", "docs": [d], "consent": True, "noticeVersion": notice(client)}).json()["id"]
    with SessionLocal() as db:
        db.add(M.Order(id="tr_o", user_id="usr_riya", kind="service", ref_id="x", provider="razorpay", amount=14800, status="paid")); db.flush()
        db.add(OrderLine(order_id="tr_o", code="trust.seal_check.maker", name="c", unit_price=4900, qty=1, amount=4900, status="paid"))
        db.add(OrderLine(order_id="tr_o", code="trust.realmark.spark.1m.both", name="plan", unit_price=9900, qty=1, amount=9900, status="paid")); db.get(TrustCheck, k).order_id = "tr_o"; db.commit()
    assert client.post(f"/admin/trust/checks/{k}/decide", headers=staff, json={"action": "refuse", "reason": "The name differs", "seen": 1}).status_code == 200
    with SessionLocal() as db:
        T._refund_check(db, db.get(TrustCheck, k), "again"); db.commit()
        assert [(r.amount, r.status) for r in db.scalars(select(Refund).where(Refund.order_id == "tr_o"))] == [(4900, "requested")]
        db.get(TrustCheck, k).order_id = "tr_o2"; db.add(M.Order(id="tr_o2", user_id="usr_riya", kind="service", ref_id="x", provider="razorpay", amount=4900, status="paid")); db.flush()
        db.add(OrderLine(order_id="tr_o2", code="trust.seal_check.maker", name="c", unit_price=4900, qty=1, amount=4900, status="paid")); db.add(Refund(order_id="tr_o2", amount=4000, reason="finance", requested_by="f")); db.flush()
        T._refund_check(db, db.get(TrustCheck, k), "refused"); db.commit()
        assert sorted(r.amount for r in db.scalars(select(Refund).where(Refund.order_id == "tr_o2"))) == [900, 4000]      # only what is left

def test_an_approved_retention_change_keeps_rules_changed_meanwhile(client, admin, staff):
    on(client, admin)
    put = lambda b: client.put("/admin/trust/rules", headers=staff, json=b)  # noqa: E731
    assert put({"docFileKeepDays": 20, "viewAlarmPerDay": 9}).status_code == 400
    r = put({"docFileKeepDays": 20}); assert r.status_code == 202
    assert put({"rules": {"business": {"pan": {"glow": "needed"}}}}).status_code == 200
    ok = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=admin, json={}); assert ok.status_code == 200 and ok.json()["status"] == "executed", ok.text
    now = client.get("/admin/trust/rules", headers=staff).json()
    assert now["docFileKeepDays"] == 20 and now["rules"]["business"] == {"pan": {"glow": "needed"}}

def test_a_twelve_digit_bank_account_is_fine(client, admin, riya):
    on(client, admin)
    r = client.post("/me/trust/docs", headers=riya, json={"kind": "bank", "number": "123456789012", "fields": {"name": "Riya", "ifsc": "HDFC0001234"}})
    assert r.status_code == 200 and r.json()["last4"] == "9012"
    assert client.post("/me/trust/docs", headers=riya, json={"kind": "business_reg", "number": "123456789012"}).status_code == 422


def test_seals_show_on_profile_search_posts_and_chats_and_only_then(client, admin, riya):
    v = login(client, "u4@demo.vibeloop.app")
    with SessionLocal() as db:
        for t in ("realmark", "trusted_business"): db.merge(TrustSeal(user_id="usr_riya", type=t, scope="both", from_at=M.now_ms()))
        db.commit()
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "sealhello"}).json()["id"]
    assert client.post("/conv", headers=v, json={"members": ["usr_riya"]}).status_code == 200
    def seen():      # profile, the person in search, the author of a post, a chat in the list, a person looked up in Hush
        s = client.get("/search?q=sealhello", headers=v).json(); p = client.get("/search?q=riya", headers=v).json()["people"]
        chat = [m for c in client.get("/conv", headers=v).json() if not c["group"] for m in c["members"] if m["id"] == "usr_riya"]
        who = [client.get("/users/usr_riya/posts", headers=v).json()["user"], next(x for x in p if x["id"] == "usr_riya"),
               next(x["authors"]["usr_riya"] for x in s["posts"] if x["id"] == pid), chat[0], client.get("/users/lookup", params={"handle": client.get("/me", headers=riya).json()["handle"]}, headers=v).json()]
        return [sorted(x["type"] for x in w.get("seals", [])) for w in who]
    assert seen() == [[]] * 5                                                          # every switch OFF
    on(client, admin)
    assert client.put("/admin/trust/rules", headers=admin, json={"seals": {"realmark": {"enabled": True}, "trusted_business": {"enabled": True, "ads": True}}}).status_code == 200
    assert seen() == [["realmark", "trusted_business"]] * 5
    with SessionLocal() as db: assert T.ad_seals(db, "usr_riya", "glow") == [{"type": "trusted_business"}]      # on ads: only the types the admin allows there


def test_activities_ask_only_when_needed(client, admin, riya, staff, dated):
    put = lambda b: client.put("/admin/trust/rules", headers=staff, json={"activities": b})  # noqa: E731
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        for a in T.ACTIVITIES:      # trust OFF and every level off: nothing is asked (18+ content is refused always)
            if a != "adult_content": T.start_activity(db, u, a)
        with pytest.raises(Exception): T.start_activity(db, u, "adult_content")
    on(client, admin, jobs=True)
    assert put({"adult_content": {"glow": "optional"}}).status_code == 400 and put({"gaming": {"glow": "needed"}}).status_code == 400
    job = lambda: client.post("/jobs", headers=riya, json={"title": "Weekend cook", "open": True})  # noqa: E731
    assert job().status_code == 200                                                      # optional and off never block
    assert put({"job_poster": {"glow": "needed"}}).status_code == 200
    r = job(); assert r.status_code == 403 and r.json()["detail"]["activity"] == "job_poster" and r.json()["detail"]["missing"] == [["pan", "business_reg", "trusted_business"]]
    with SessionLocal() as db: db.add(TrustDoc(user_id="usr_riya", kind="pan", status="accepted", valid_until=M.now_ms() - 1)); db.commit()
    assert job().status_code == 403                                                      # expired
    with SessionLocal() as db: db.scalar(select(TrustDoc).where(TrustDoc.user_id == "usr_riya", TrustDoc.kind == "pan")).valid_until = None; db.commit()
    assert job().status_code == 200
    a = client.get("/trust/activities", headers=riya).json(); assert [(x["id"], x["level"], x["have"]) for x in a] == [("job_poster", "needed", True)]
    assert client.get("/admin/trust/rules", headers=staff).json()["activities"]["seller"] == {"glow": "off", "hush": "off"}

def test_a_verified_payout_identity_counts_as_pan_and_bank(client, admin, riya, staff):
    from app.payouts import CreatorKyc
    on(client, admin); assert client.put("/admin/trust/rules", headers=staff, json={"activities": {"creator_payouts": {"hush": "needed"}}}).status_code == 200
    def go():
        with SessionLocal() as db: T.start_activity(db, db.get(M.User, "usr_riya"), "creator_payouts")
    with pytest.raises(Exception): go()
    with SessionLocal() as db: db.merge(CreatorKyc(**{next(iter(CreatorKyc.__table__.primary_key)).name: "usr_riya"}, legal_name="Riya", pan_enc="enc:x", bank_enc="enc:x", status="verified")); db.commit()
    go()


def test_an_old_badge_never_brings_back_a_seal(client, admin, riya):
    """vibeloop5: hidden by the person, removed by staff, or ended: the badge on the profile must not show it again."""
    on(client, admin); assert client.put("/admin/trust/rules", headers=admin, json={"seals": {"trusted_business": {"enabled": True}}}).status_code == 200
    def shows(**kw):
        with SessionLocal() as db:
            if kw: db.merge(TrustSeal(user_id="usr_riya", type="trusted_business", scope="both", from_at=M.now_ms(), **{"show_glow": True, "status": "active", "until": None, **kw}))
            u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "badges": ["business"]}; db.commit(); return T.seals_for(db, ["usr_riya"], "glow").get("usr_riya", [])
    assert shows() == [{"type": "trusted_business", "from": "badge"}]                     # no seal of that type: the badge still counts
    for kw in ({"show_glow": False}, {"status": "revoked"}, {"status": "lapsed"}, {"until": M.now_ms() - 1}): assert shows(**kw) == [], kw
    assert shows(show_glow=True) == [{"type": "trusted_business"}]


def test_the_number_index_has_its_own_key_and_prefix(monkeypatch):
    from app import config
    a = T._bidx("pan", "ABCDE1234F"); assert a == T._bidx("pan", "abcde1234f") != T._bidx("gstin", "ABCDE1234F") and T._bidx("aadhaar", "x") is None
    monkeypatch.setattr(config, "PII_INDEX_KEY", "another-key-entirely-0123456789abcdef"); assert T._bidx("pan", "ABCDE1234F") != a

def test_a_small_shop_proves_itself_with_two_pictures(client, admin, riya):
    """R132 screen 8: the shop and a bill or bank statement; no number is asked."""
    on(client, admin); a, b = (upload(client, riya).json()["fileId"] for _ in range(2))
    add = lambda *f: client.post("/me/trust/docs", headers=riya, json={"kind": "shop_proof", "fields": {"legalName": "Dosa Corner"}, "files": list(f)})
    assert add().status_code == add(a).status_code == add(a, a).status_code == 400
    r = add(a, b); assert r.status_code == 200 and r.json()["files"] == 2 and r.json()["last4"] is None

def test_staff_see_every_mark_and_its_state_in_one_list(client, admin, riya, staff):
    now = M.now_ms(); day = 86_400_000
    with SessionLocal() as db:
        for t, st, until in (("maker", "active", now + 200 * day), ("pro", "active", now + 5 * day), ("seva", "lapsed", now - 90 * day), ("inner_circle", "revoked", None)):
            db.merge(TrustSeal(user_id="usr_riya", type=t, status=st, until=until, revoked_reason="Wrong papers" if st == "revoked" else ""))
        db.commit(); T.extend_seal(db, "usr_riya", "seva", 1, "ord_mark_1", "basic"); db.commit()
        db.get(TrustSeal, ("usr_riya", "seva")).until = now - 60 * day; db.commit()      # paid once, and that time is over
    got = lambda show: {x["type"]: x for x in client.get(f"/admin/trust/seals?show={show}", headers=staff).json()["items"] if x["userId"] == "usr_riya"}
    al = got("all")
    assert {t: al[t]["state"] for t in ("maker", "pro", "seva", "inner_circle")} == {"maker": "on", "pro": "soon", "seva": "ended", "inner_circle": "taken"}
    assert al["seva"]["paid"] and not al["maker"]["paid"] and al["inner_circle"]["reason"] == "Wrong papers" and al["maker"]["checkId"] is None      # the check it came from: staff can look at it again
    assert "pro" in got("soon") and "maker" not in got("soon") and "maker" in got("on") and "seva" in got("ended") and set(got("taken")) == {"inner_circle"}
    assert client.get("/admin/trust/seals", headers=riya).status_code in (401, 403)
