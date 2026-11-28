"""§5 media downloads: switch off by default, author opt-in, watermark label, signed 5-min link, per-media
watermark-free/UHD entitlements granted only via verified payment, UHD only when a real variant exists."""
import time
from app.db import SessionLocal
from app import models as M, media_rights as MR, price_book as PB


def _post(media):
    db = SessionLocal(); p = M.Post(author_id="usr_riya", kind="photo", text="dl test", media=media); db.add(p); db.commit(); pid = p.id; db.close(); return pid

def _switch(client, admin, on):
    assert client.put("/admin/config/base", json={"features": {"mediaDownloads": on}}, headers=admin).status_code in (200, 201)


def test_off_by_default_and_author_opt_in(client, admin, riya):
    pid = _post([{"url": "/media/abc123.jpg", "kind": "image"}])
    assert client.get(f"/posts/{pid}/download", headers=admin).status_code == 403  # switch off
    _switch(client, admin, True)
    try:
        assert client.get(f"/posts/{pid}/download", headers=admin).status_code == 403  # author hasn't allowed
        assert client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=admin).status_code == 404  # not the author
        assert client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya).json() == {"downloads": True}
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


def test_entitlement_granted_once_per_order():
    pid = _post([{"url": "/media/x1.jpg", "uhd": "/media/x1u.jpg"}])
    db = SessionLocal()
    MR.grant(db, "usr_admin", f"{pid}:0", "uhd", "ord_1"); MR.grant(db, "usr_admin", f"{pid}:0", "uhd", "ord_1"); db.commit()
    v = db.get(M.KV, ("mediaent", f"usr_admin:{pid}:0")).value
    assert v["uhd"] and v["orders"] == ["ord_1"] and not v.get("clean")
    db.close()


def test_download_skus_proposed_off_and_need_ref(client, admin, riya):
    codes = [PB.code_of(s, n) for s, _, n, *_ in PB.SEED if s == "downloads"]
    assert set(codes) == set(MR.SKU.values()) and PB.status_of("downloads") == "proposed"
    assert client.put(f"/admin/prices/{codes[0]}", json={"active": True}, headers=admin).status_code == 409
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": codes[0], "ref": "p1:0"}]}).status_code == 400  # not live


def test_clean_sku_blocked_until_burned_in_and_ref_checked(client, admin, riya, monkeypatch):
    from app import watermark as WM
    assert WM.BURNED_IN is True        # vlq #339: media_variants burns the label in; per item, downloads refuse clean until the copy exists
    import pytest
    from fastapi import HTTPException
    monkeypatch.setattr(WM, "BURNED_IN", False)   # the gate still holds on a server without burned-in variants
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
