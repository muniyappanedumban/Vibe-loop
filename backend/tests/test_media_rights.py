import pytest
"""§5 media downloads: switch off by default, author opt-in, watermark label, signed 5-min link, per-media
watermark-free/UHD entitlements granted only via verified payment, UHD only when a real variant exists."""
import time
from app.db import SessionLocal
from app import models as M, media_rights as MR, price_book as PB
pytestmark = pytest.mark.usefixtures("dated")   # adult-only gates ask a known age; the seed has none on purpose


def _post(media):
    db = SessionLocal(); p = M.Post(author_id="usr_riya", kind="photo", text="dl test", media=media); db.add(p); db.commit(); pid = p.id; db.close(); return pid

def _switch(client, admin, on):
    assert client.put("/admin/config/base", json={"features": {"mediaDownloads": on}}, headers=admin).status_code in (200, 201)


def test_off_by_default_and_author_opt_in(client, admin, riya):
    pid = _post([{"url": "/media/abc123.jpg", "kind": "image"}])
    assert client.get(f"/posts/{pid}/download", headers=admin).status_code == 403  # switch off
    assert client.get(f"/posts/{pid}/download-settings", headers=admin).status_code == 403
    _switch(client, admin, True)
    try:
        assert client.get(f"/posts/{pid}/download", headers=admin).status_code == 403  # author hasn't allowed
        assert client.get(f"/posts/{pid}/download-settings", headers=admin).json()["downloads"] is False
        assert client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=admin).status_code == 404  # not the author
        assert client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya).json() == {"downloads": True}
        assert client.get(f"/posts/{pid}/download-settings", headers=admin).json()["downloads"] is True
        r = client.get(f"/posts/{pid}/download", headers=admin).json()
        assert r["watermark"] and "saved by" in r["watermark"] and r["expiresIn"] == 300 and not r["burnedIn"]
        assert "sig=" in r["url"] and r["url"].startswith("/media/abc123.jpg?exp=")
        # editing the URL breaks it
        exp = int(r["url"].split("exp=")[1].split("&")[0]); sig = r["url"].split("sig=")[1]
        assert MR.dl_sig("abc123.jpg", exp) == sig and MR.dl_sig("abc123.jpg", exp + 999) != sig
        # watermark-free and UHD need entitlements; UHD only if a variant exists
        nope = client.get(f"/posts/{pid}/download?clean=1", headers=admin)
        assert nope.status_code == 402 and nope.json()["detail"]["sku"] == "downloads.watermark_free_download"
        assert client.get(f"/posts/{pid}/download?quality=uhd", headers=admin).status_code == 409
        assert client.get(f"/posts/{pid}/download?clean=1", headers=riya).json()["watermark"] is None  # author's own media
    finally:
        _switch(client, admin, False)


def test_the_app_is_told_what_can_be_saved(client, admin, riya):
    pid = _post([{"url": "https://x.y/z.jpg", "kind": "image"}, {"url": "/media/abc124.mp4", "kind": "video"}]); url = f"/posts/{pid}/download-settings"
    assert client.get(url, headers=riya).status_code == 403      # switch off
    _switch(client, admin, True)
    try:
        one = [{"item": 1, "kind": "video", "clean": False, "uhd": False, "review": False, "original": True, "edited": False}]      # the address elsewhere can't be downloaded; the number stays the one download() wants
        own = [{**one[0], "clean": True}]      # the author always gets their own file clean
        assert client.get(url, headers=riya).json() == {"mine": True, "downloads": False, "items": own, "cleanFree": False}
        assert client.get(url, headers=admin).json() == {"mine": False, "downloads": False, "items": [], "cleanFree": False}
        assert client.put(url, json={"downloads": True}, headers=riya).status_code == 200
        assert client.get(url, headers=admin).json() == {"mine": False, "downloads": True, "items": one, "cleanFree": False}
        assert client.get(f"/posts/{pid}/download?item=1", headers=admin).status_code == 200
        with SessionLocal() as db: db.get(M.Post, pid).hidden = True; db.commit()
        assert client.get(url, headers=admin).status_code == 404
    finally: _switch(client, admin, False)


def test_entitlement_granted_once_per_order(client):
    db = SessionLocal()
    try:
        for _ in range(2): MR.grant(db, "usr_admin", "x1", "p1:0", "uhd", "ord_1")
        v = db.get(M.KV, ("mediaent", "usr_admin:x1")).value
        assert v["grants"] == {"uhd": {"ord_1": []}} and v["ref"] == "p1:0"
    finally: db.rollback(); db.close()


def test_download_skus_proposed_off_and_need_ref(client, admin, riya):
    codes = [PB.code_of(s, n) for s, _, n, *_ in PB.SEED if s == "downloads"]
    assert set(codes) == set(MR.SKU.values()) and PB.status_of("downloads") == "proposed"
    assert client.put(f"/admin/prices/{codes[0]}", json={"active": True}, headers=admin).status_code == 409
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": codes[0], "ref": "p1:0"}]}).status_code == 400  # not live


def test_clean_sku_blocked_until_burned_in_and_ref_checked(client, admin, riya):
    from app import watermark as WM
    assert WM.burned_in() is False
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e: PB.check_live("downloads", "downloads.watermark_free_download", 500, True)
    assert "burned-in" in str(e.value.detail)
    pid = _post([{"url": "/media/q1.jpg"}])
    from sqlalchemy import select
    db = SessionLocal()
    try:
        u = db.scalar(select(M.User).where(M.User.email == "admin@vibeloop.app"))
        assert not MR.ref_ok(db, u, f"{pid}:0")  # downloads not allowed by the author
        db.merge(M.KV(ns="mediadl", key=pid, value={"downloads": True})); db.commit()
        assert MR.ref_ok(db, u, f"{pid}:0") and not MR.ref_ok(db, u, f"{pid}:5") and not MR.ref_ok(db, u, "nope:0")
        assert not MR.ref_ok(db, db.get(M.User, "usr_riya"), f"{pid}:0")  # own media needs no unlock
    finally:
        db.rollback(); db.close()


def test_watermark_free_follows_the_burned_in_switch(client, monkeypatch):
    """burned_in() is the global burnedWatermark switch: off → the clean SKU is refused; on → that check passes (payments still decide)."""
    from app import watermark as WM, config_resolver as R
    from app.cache import cache
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setitem(R.BASE["features"], "burnedWatermark", False); cache.clear()
    assert WM.burned_in() is False
    monkeypatch.setitem(R.BASE["features"], "burnedWatermark", True); cache.clear()
    assert WM.burned_in() is False                       # it depends on mediaDownloads, off here
    monkeypatch.setitem(R.BASE["features"], "mediaDownloads", True); cache.clear()
    assert WM.burned_in() is True


def test_watermark_free_stays_closed_when_anyone_is_left_out(client, monkeypatch):
    """vibeloop4 FIX 1: wm_copy burns per downloader, so ON for everyone except one region, person or hold still leaves label-only files."""
    from app import watermark as WM, config_resolver as R, models as M
    from app.cache import cache
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in WM.KEYS: monkeypatch.setitem(R.BASE["features"], k, True)
    cache.clear(); assert WM.burned_in() is True
    import pytest
    from fastapi import HTTPException
    for ns, key, value in (("config", "city:salem", {"features": {"burnedWatermark": False}}), ("config_user", "usr_riya", {"features": {"mediaDownloads": False}}),
                           ("appcfg", "featureHolds", {"burnedWatermark": {"kind": "legal"}})):
        with SessionLocal() as db:
            old = db.get(M.KV, (ns, key)); keep = dict(old.value) if old else None
            db.merge(M.KV(ns=ns, key=key, value=value)); db.commit(); cache.clear()
            try:
                assert WM.burned_in(db) is False, (ns, key)
                with pytest.raises(HTTPException): PB.check_live("downloads", "downloads.watermark_free_download", 500, True)
            finally:
                if keep is None: db.delete(db.get(M.KV, (ns, key)))
                else: db.merge(M.KV(ns=ns, key=key, value=keep))
                db.commit(); cache.clear()


def test_watermark_free_refused_for_an_author_whose_mark_is_none(client, monkeypatch):
    """vibeloop4 LOW: with the author's mark "none" the free download is already plain, so a watermark-free unlock would sell nothing."""
    from sqlalchemy import select
    from app import config_resolver as R
    from app.cache import cache
    pid = _post([{"url": "/media/q2.jpg"}])
    db = SessionLocal()
    try:
        db.merge(M.KV(ns="mediadl", key=pid, value={"downloads": True})); db.commit()
        u = db.scalar(select(M.User).where(M.User.email == "admin@vibeloop.app"))
        assert MR.ref_ok(db, u, f"{pid}:0", MR.SKU["clean"]) and MR.ref_ok(db, u, f"{pid}:0", MR.SKU["uhd"])
        monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["watermark"], "brand", False); cache.clear(); db.info.clear()
        assert not MR.ref_ok(db, u, f"{pid}:0", MR.SKU["clean"]) and not MR.ref_ok(db, u, f"{pid}:0", MR.SKU["repost"])
        assert MR.ref_ok(db, u, f"{pid}:0", MR.SKU["uhd"])          # a bigger file is still something new
    finally: db.close(); cache.clear()
