"""R135 §4-6, §9/§11: one entitlement check over plans, seats and one-time grants; admin free/off; watermark never removed silently; paid HD
exports told before anything is made; separate money categories."""
import pytest
from app import models as M, entitlements as EN, studio_jobs as SJ
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()


def cfg(client, admin, body):
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    return client.put("/admin/config/base", headers=admin, json={**cur, **body})


def test_grant_is_per_order_and_a_refund_ends_it(client):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); assert not EN.has(db, u, "hd_export")
        assert EN.grant(db, u.id, "hd_export", "ord1", None, "purchase") is True and EN.grant(db, u.id, "hd_export", "ord1", None, "purchase") is False
        db.commit(); assert EN.has(db, u, "hd_export")
        EN.revoke(db, u.id, "hd_export", "other"); db.commit(); assert EN.has(db, u, "hd_export")       # another order changes nothing
        EN.revoke(db, u.id, "hd_export", "ord1"); db.commit(); assert not EN.has(db, u, "hd_export")
        EN.grant(db, u.id, "hd_export", "ord2", M.now_ms() - 1, "purchase"); db.commit(); assert not EN.has(db, u, "hd_export")   # expired
        with pytest.raises(ValueError): EN.grant(db, u.id, "nope", "o", None, "x")


def test_admin_free_and_emergency_off(client, admin):
    assert cfg(client, admin, {"entitlements": {"free": ["nope"]}}).status_code == 400
    assert cfg(client, admin, {"entitlements": {"free": ["hd_export"]}}).status_code == 200
    from app.cache import cache; cache.clear()
    with SessionLocal() as db: assert EN.has(db, db.get(M.User, "usr_riya"), "hd_export")
    assert cfg(client, admin, {"entitlements": {"free": ["hd_export"], "off": ["hd_export"]}}).status_code == 200
    cache.clear()
    with SessionLocal() as db: assert not EN.has(db, db.get(M.User, "usr_riya"), "hd_export")      # off beats free and paid


def test_a_suspended_account_has_nothing(client):
    with SessionLocal() as db:
        u = db.get(M.User, "u1"); EN.grant(db, u.id, "uhd_export", "o9", None, "admin"); u.suspended = True; db.commit()
        assert not EN.has(db, u, "uhd_export")


def test_ledger_categories_are_separate_and_fit():
    k = EN.LEDGER_KINDS
    for cat in ("user_badge", "creator_badge", "advertiser_badge", "campaign_badge", "creator_fee", "lead_fee", "install_fee", "download_fee", "hd_export", "exclusive", "studio_sub"):
        assert cat in k and len(k[cat]) <= 14
    badges = [k[c] for c in ("user_badge", "creator_badge", "advertiser_badge", "campaign_badge")]; assert len(set(badges)) == 4
    with pytest.raises(ValueError): EN.ledger_kind("misc")


def media(owner="usr_riya"):
    mid = M.nid("m")[:20].replace("_", "")
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id=owner, mime="video/mp4", size=5, kind="video", duration_sec=60, public=False)); db.commit()
    return f"/media/{mid}.mp4"


def test_export_paid_hd_and_watermark(client, riya, admin, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "studioJobs", True); cache.clear()
    job = lambda **k: client.post("/studio/jobs", headers=riya, json={"type": "export", "src": media(), "format": "mp4", **k})
    assert job(quality="720p").json()["watermark"]["mark"] == "brand"                                 # shown before the job runs
    assert job(quality="1080p").status_code == 402 and job(quality="4k").status_code == 402          # HD is part of a plan by default
    assert job(quality="720p", watermark="none").status_code == 402                                  # removal needs the entitlement
    assert job(quality="720p", watermark="custom").status_code == 402                                # custom is off by default
    with SessionLocal() as db: EN.grant(db, "usr_riya", "uhd_export", "o1", None, "purchase"); EN.grant(db, "usr_riya", "watermark_free", "o2", None, "purchase"); db.commit()
    r = job(quality="4k", watermark="none"); assert r.status_code == 200 and r.json()["watermark"]["mark"] == "none"
    assert cfg(client, admin, {"watermark": {"opacity": 5}}).status_code == 400 and cfg(client, admin, {"exports": {"hdPaid": "x"}}).status_code == 400
