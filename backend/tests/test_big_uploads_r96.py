"""R96 (owner yes, vibeloop8): uploads above 4 GB through the admin setting limits.uploadMaxBytes (0 = OFF, default).
Over-limit refused, resume after an interruption (and a bad chunk checksum writes nothing), an admin change takes effect, final size check."""
import hashlib
from app import transfer_limits as TL

TXT = b"hello big upload\n" * 4
OCT = {"Content-Type": "application/octet-stream"}

def roomy(monkeypatch): monkeypatch.setattr(TL.shutil, "disk_usage", lambda p: type("D", (), {"free": 10**14})())
def setmax(c, admin, n, quota_gb=None):
    body = {"limits": {"uploadMaxBytes": n, **({"storageQuotaGB": quota_gb} if quota_gb else {})}}
    r = c.put("/admin/config/base", headers=admin, json=body); assert r.status_code == 200, r.text


def test_off_by_default_keeps_old_caps(client, riya, monkeypatch):
    roomy(monkeypatch)
    assert client.get("/me/transfer-limits", headers=riya).json()["fileCap"] == 1_000_000_000
    assert client.post("/uploads", headers=riya, json={"filename": "big.zip", "size": 5_000_000_000}).status_code == 413

def test_admin_max_allows_above_4gb_and_refuses_over_it(client, riya, admin, monkeypatch):
    roomy(monkeypatch); setmax(client, admin, 10_000_000_000, quota_gb=50)
    assert client.get("/me/transfer-limits", headers=riya).json()["fileCap"] == 10_000_000_000
    assert client.post("/uploads", headers=riya, json={"filename": "big.zip", "size": 6_000_000_000}).status_code == 200
    assert client.post("/uploads", headers=riya, json={"filename": "huge.zip", "size": 10_000_000_001}).status_code == 413

def test_resume_after_interruption_and_chunk_checksum(client, riya, admin, monkeypatch):
    roomy(monkeypatch)
    up = client.post("/uploads", headers=riya, json={"filename": "n.txt", "size": len(TXT), "sha256": hashlib.sha256(TXT).hexdigest()}).json()["uploadId"]
    half = len(TXT) // 2
    assert client.put(f"/uploads/{up}/chunk?offset=0", headers={**riya, **OCT}, content=TXT[:half]).json()["received"] == half
    # the network drops; the client asks where it got to and goes on from there
    assert client.get(f"/uploads/{up}", headers=riya).json()["received"] == half
    assert client.put(f"/uploads/{up}/chunk?offset=0", headers={**riya, **OCT}, content=TXT).status_code == 409     # not from the start again
    bad = client.put(f"/uploads/{up}/chunk?offset={half}", headers={**riya, **OCT, "X-Chunk-SHA256": "0" * 64}, content=TXT[half:])
    assert bad.status_code == 422 and bad.json()["received"] == half                                              # nothing written
    ok = client.put(f"/uploads/{up}/chunk?offset={half}", headers={**riya, **OCT, "X-Chunk-SHA256": hashlib.sha256(TXT[half:]).hexdigest()}, content=TXT[half:])
    assert ok.json()["received"] == len(TXT)
    assert client.post(f"/uploads/{up}/complete", headers=riya).status_code == 200

def test_admin_lowering_the_max_applies_at_completion(client, riya, admin, monkeypatch):
    roomy(monkeypatch); setmax(client, admin, 10_000_000_000, quota_gb=50)
    up = client.post("/uploads", headers=riya, json={"filename": "n.txt", "size": len(TXT)}).json()["uploadId"]
    client.put(f"/uploads/{up}/chunk?offset=0", headers={**riya, **OCT}, content=TXT)
    setmax(client, admin, 10)                                                                              # admins lower it to 10 bytes
    r = client.post(f"/uploads/{up}/complete", headers=riya); assert r.status_code == 413 and "limit" in r.json()["detail"]


def test_big_uploads_need_chunk_hashes_and_count_server_disk(client, riya, admin, monkeypatch):
    """vibeloop2 MEDs: over 4 GB every chunk carries X-Chunk-SHA256 (no whole-file pass at completion); the disk check counts
    what other open big uploads will still write; at most 2 open big uploads per person."""
    setmax(client, admin, 20_000_000_000, quota_gb=100)
    monkeypatch.setattr(TL.shutil, "disk_usage", lambda p: type("D", (), {"free": 11_000_000_000})())   # first: 11 >= 5 + 2 headroom
    up = client.post("/uploads", headers=riya, json={"filename": "a.zip", "size": 5_000_000_000}); assert up.status_code == 200, up.text
    r = client.put(f"/uploads/{up.json()['uploadId']}/chunk?offset=0", headers={**riya, **OCT}, content=b"PK\x03\x04" + b"0" * 60)
    assert r.status_code == 400 and "X-Chunk-SHA256" in r.json()["detail"]
    assert client.post("/uploads", headers=riya, json={"filename": "b.zip", "size": 5_000_000_000}).status_code == 507   # 11 GB free - 5 GB still to come < 5 GB + 2 GB headroom


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64

def test_direct_media_limits_are_admin_keys(client, riya, admin):
    """R96 (vibeloop5 sweep): POST /media sizes come from limits.photoUploadMaxMB / videoUploadMaxMB; an admin change takes effect."""
    big = PNG + b"\x00" * (2 * 1024 * 1024)
    assert client.post("/media", headers=riya, files={"file": ("a.png", big, "image/png")}).status_code != 413          # 2 MiB < 5 MiB default
    r = client.put("/admin/config/base", headers=admin, json={"limits": {"photoUploadMaxMB": 1}}); assert r.status_code == 200, r.text
    r = client.post("/media", headers=riya, files={"file": ("a.png", big, "image/png")}); assert r.status_code == 413 and "1 MB" in r.json()["detail"]

def test_open_sessions_and_transfer_files_are_admin_keys(client, riya, admin, monkeypatch):
    roomy(monkeypatch)
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "fileTransfers", True)      # Send files has its own switch, OFF
    r = client.put("/admin/config/base", headers=admin, json={"limits": {"uploadOpenSessions": 1, "transferMaxFiles": 2}}); assert r.status_code == 200, r.text
    assert client.post("/uploads", headers=riya, json={"filename": "a.txt", "size": 10}).status_code == 200
    assert client.post("/uploads", headers=riya, json={"filename": "b.txt", "size": 10}).status_code == 429
    files = [{"path": f"f{i}.txt", "size": 5} for i in range(3)]
    r = client.post("/transfers", headers=riya, json={"name": "x", "files": files}); assert r.status_code == 400 and "up to 2" in r.json()["detail"]


def test_upload_max_follows_role_plan_and_mode_layers(client, admin, monkeypatch):
    """R96 (vibeloop1's decision): base < … < role < plan < mode; nobody without a plan or mode value sees a change. A person's own layer
    may only turn things off (config_resolver.validate_layer), so it cannot raise or set a limit."""
    from app.db import SessionLocal
    from app import models as M, transfer_limits as TL
    from app.config_resolver import forget_plan
    GB = 1024 ** 3
    for key, val in (("base", 5), ("role:creator", 20), ("plan:pro_x", 30), ("mode:hush", 40)):
        r = client.put(f"/admin/config/{key}", headers=admin, json={"limits": {"uploadMaxBytes": val * GB}}); assert r.status_code == 200, (key, r.text)
    assert client.put("/admin/config/user:u3", headers=admin, json={"limits": {"uploadMaxBytes": 1}}).status_code == 400   # not a person's layer
    with SessionLocal() as db:
        db.merge(M.User(id="usr_r96c", email="r96c@t.example", handle="@r96c", name="c", role="creator", password_hash="!x"))
        db.merge(M.User(id="usr_r96p", email="r96p@t.example", handle="@r96p", name="p", role="creator", password_hash="!x")); 
        db.merge(M.User(id="usr_r96u", email="r96u@t.example", handle="@r96u", name="u", role="user", password_hash="!x")); db.flush()   # a plain member (the seed's u2 is a creator)
        db.add(M.Subscription(user_id="usr_r96p", plan_id="pro_x", status="active", renews_at=M.now_ms() + 86_400_000, order_id="t_r96")); db.commit()
        forget_plan("usr_r96p")
        cap = lambda uid, mode=None: TL.caps(db, db.get(M.User, uid), mode)["fileCap"]
        assert cap("usr_r96u") == 5 * GB, "base for everyone else"
        assert cap("usr_r96c") == 20 * GB, "role layer"
        assert cap("usr_r96p") == 30 * GB, "plan beats role"
        assert cap("usr_r96p", "hush") == 40 * GB and cap("usr_r96u", "hush") == 40 * GB, "mode beats plan and role"
        assert cap("usr_r96u", "glow") == 5 * GB, "a mode without its own layer changes nothing"
        s = db.scalar(__import__("sqlalchemy").select(M.Subscription).where(M.Subscription.order_id == "t_r96")); s.status = "cancelled"; db.commit()
        assert cap("usr_r96p") == 20 * GB, "a cancelled plan is gone at once (cache cleared on the write)"


def test_a_claimed_mode_cannot_lift_the_cap(client, admin):
    """vibeloop1 (security): the client's mode is only a claim. Unclaimed: the smaller cap. A file uploaded as "glow" (the bigger cap) and then
    sent in a Hush chat is held to the Hush cap there; the same file still fits a Glow post."""
    import pytest
    from fastapi import HTTPException
    from app.db import SessionLocal
    from app import models as M, transfer_limits as TL
    GB = 1024 ** 3
    for key, val in (("base", 5), ("mode:hush", 6), ("mode:glow", 40)):
        assert client.put(f"/admin/config/{key}", headers=admin, json={"limits": {"uploadMaxBytes": val * GB}}).status_code == 200
    with SessionLocal() as db:
        me = db.get(M.User, "u2")
        assert TL.upload_cap(db, me, None) == 6 * GB and TL.upload_cap(db, me, "glow") == 40 * GB
        big = M.MediaFile(id="mf_r96big", owner_id="u2", kind="file", size=10 * GB)
        with pytest.raises(HTTPException) as e: TL.fits_section(db, me, big, "hush")
        assert e.value.status_code == 413
        TL.fits_section(db, me, big, "glow")          # fits where it really is allowed
