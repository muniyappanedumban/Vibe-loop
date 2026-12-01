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
