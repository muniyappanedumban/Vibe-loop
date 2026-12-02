"""R113: users' email and phone encrypted at rest with a keyed blind index; lookups work the same with the index ON or OFF; the backfill is
resumable; erasure leaves no real contact in any column; the plain columns are never dropped by code."""
import json
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M, pii
from tests.conftest import login


def _base(client, admin, on: bool):
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**b, "features": {**(b.get("features") or {}), "piiEncrypted": on}}).status_code == 200
    if on: assert client.post("/admin/security/pii/verify", headers=admin, json={"on": True}).status_code == 200


def test_every_write_stores_ciphertext_and_index(client):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.email = "Riya.Test@Example.com "; u.phone = "+919876543210"; db.commit()
        u = db.get(M.User, "usr_riya")
        assert u.email_enc.startswith("enc:") and "example" not in u.email_enc.lower() and "9876543210" not in (u.phone_enc or "")
        assert u.email_bidx == pii.bidx("email", "riya.test@example.com") and len(u.email_bidx) == 64
        assert u.phone_bidx == pii.bidx("phone", "+91 98765 43210")
        from app.crypto_store import decrypt
        assert decrypt(u.email_enc) == u.email and decrypt(u.phone_enc) == "+919876543210"


def test_index_is_keyed_and_domain_separated(monkeypatch):
    import app.config as C
    a = pii.bidx("email", "x@y.in"); monkeypatch.setattr(C, "PII_INDEX_KEY", "another-key-" + "z" * 30)
    assert pii.bidx("email", "x@y.in") != a                       # without the key nobody can compute it
    assert pii.bidx("phone", "x@y.in") != pii.bidx("email", "x@y.in") and pii.bidx("email", "") is None


def test_login_and_lookups_same_with_index_on_and_off(client, admin):
    from app.seed import DEMO_PASSWORD
    for on in (False, True):
        _base(client, admin, on)
        with SessionLocal() as db: assert pii.on(db) is on
        r = client.post("/auth/login", json={"email": "RIYA@vibeloop.app", "password": DEMO_PASSWORD})
        assert r.status_code == 200, (on, r.text)
        found = client.get("/admin/users?q=riya@vibeloop.app", headers=admin).json()
        assert any(x.get("handle") for x in (found if isinstance(found, list) else found.get("items", found.get("users", [])))), on


def test_backfill_fills_old_rows_and_is_resumable(client, admin):
    from sqlalchemy import update
    with SessionLocal() as db:      # rows written before R113: no ciphertext, no index (bulk SQL skips the ORM hook)
        db.execute(update(M.User).values(email_enc=None, email_bidx=None, phone_enc=None, phone_bidx=None)); db.commit()
    s = client.get("/admin/security/pii", headers=admin).json(); assert s["emailMissing"] > 0
    assert client.get("/admin/security/pii", headers=login(client, "riya@vibeloop.app")).status_code == 403
    r = client.post("/admin/security/pii?wait=true", headers=admin).json(); assert r["state"] == "done" and r["rows"] > 0
    s = client.get("/admin/security/pii", headers=admin).json(); assert s["emailMissing"] == 0 and s["phoneMissing"] == 0
    assert client.post("/admin/security/pii?wait=true", headers=admin).json()["rows"] == 0       # again: nothing left, nothing rewritten


def test_erasure_leaves_no_real_contact(client):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.phone = "+919812345678"; db.commit()
        from app.routes_trust import purge_user
        purge_user(db, db.get(M.User, "usr_riya"), "system"); db.commit()
        u = db.get(M.User, "usr_riya")
        assert u.phone is None and u.phone_enc is None and u.phone_bidx is None and u.email.endswith("@invalid")
        assert u.email_bidx == pii.bidx("email", u.email)       # the index follows the emptied value, never the old address


def test_no_lookup_on_the_plain_columns_outside_pii():
    """Every email/phone match goes through pii.email_is / phone_is / admin_match (one place to switch to the index)."""
    import pathlib, re
    bad = []
    for f in pathlib.Path(__file__).resolve().parents[1].joinpath("app").rglob("*.py"):
        if f.name == "pii.py": continue
        for i, line in enumerate(f.read_text().splitlines(), 1):
            if re.search(r"M\.User\.(email|phone)\s*(==|\.ilike|\.like|\.in_)", line): bad.append(f"{f.name}:{i}")
    assert bad == []


def test_one_phone_one_account_also_by_the_index(client, admin):
    """vibeloop2 MED-1: phone uniqueness holds on the blind index too (partial UNIQUE), so it survives the plain column being emptied."""
    import pytest
    from sqlalchemy.exc import IntegrityError
    with SessionLocal() as db:
        db.get(M.User, "usr_riya").phone = "+919800000001"; db.commit()
        u2 = db.scalar(select(M.User).where(M.User.id != "usr_riya", M.User.phone.is_(None)).limit(1))
        u2.phone = "+91 98000 00001"           # same number, other spacing: same index
        with pytest.raises(IntegrityError): db.commit()
        db.rollback()
    _base(client, admin, True)
    with SessionLocal() as db:
        from app.auth_otp import phone_taken
        assert phone_taken(db, "+919800000001").id == "usr_riya"     # found through the index with the flag ON


def test_switch_takes_effect_only_after_the_owner_verifies_full_coverage(client, admin):
    """vibeloop2 MED: turning piiEncrypted on early must not make un-backfilled people unfindable."""
    from sqlalchemy import update
    with SessionLocal() as db: db.execute(update(M.User).where(M.User.id == "usr_riya").values(email_bidx=None, email_enc=None)); db.commit()
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    client.put("/admin/config/base", headers=admin, json={**b, "features": {**(b.get("features") or {}), "piiEncrypted": True}})
    with SessionLocal() as db: assert pii.on(db) is False                                    # switch on, not verified: plain lookups
    assert client.post("/admin/security/pii/verify", headers=admin, json={"on": True}).status_code == 409   # one row missing
    assert client.post("/admin/security/pii/verify", headers=login(client, "riya@vibeloop.app"), json={"on": True}).status_code == 403
    client.post("/admin/security/pii?wait=true", headers=admin)
    assert client.post("/admin/security/pii/verify", headers=admin, json={"on": True}).status_code == 200
    with SessionLocal() as db: assert pii.on(db) is True
    from app.seed import DEMO_PASSWORD
    assert client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": DEMO_PASSWORD}).status_code == 200


def test_coverage_reports_addresses_that_differ_only_in_case(client, admin):
    """PII LOW-1: two accounts on Riya@x.in and riya@x.in share one index; the owner sees the count before verifying."""
    from app.db import SessionLocal
    from app import pii, models as M
    with SessionLocal() as db:
        base = pii.coverage(db)["emailCaseSplits"]
        for i, e in enumerate(["Case.Split@Example.in", "case.split@example.in", "solo.case@example.in"]):
            db.add(M.User(id=f"cs{i}", handle=f"casesplit{i}", name="c", email=e, password_hash="x"))
        db.commit()
        assert pii.coverage(db)["emailCaseSplits"] == base + 1
