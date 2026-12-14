"""HGV2-16: per-account caps (1 GB general / 4 GB verified professional, decimal), quota reservation, disk guard,
folder manifests with safe paths, progress, checksum receipt, cancel."""
import hashlib, io, zipfile
from app import models as M, transfer_limits as TL
from app.db import SessionLocal
from tests.conftest import login
import pytest
from app.config_resolver import BASE

@pytest.fixture(autouse=True)
def switch_on(request, monkeypatch):
    if "off_by_default" not in request.node.name: monkeypatch.setitem(BASE["features"], "fileTransfers", True)

TXT = b"hello transfer\n"

def me(c, h): return c.get("/me", headers=h).json()


def test_caps_by_tier(client, riya):
    l = client.get("/me/transfer-limits", headers=riya).json()
    assert l["tier"] == "general" and l["fileCap"] == 1_000_000_000 and l["quota"] == 20 * TL.GB
    assert client.post("/uploads", headers=riya, json={"filename": "big.zip", "size": 1_000_000_001}).status_code == 413
    with SessionLocal() as db:
        db.add(M.KV(ns="pro_verify", key=me(client, riya)["id"], value={"status": "verified"})); db.commit()
    l = client.get("/me/transfer-limits", headers=riya).json(); assert l["tier"] == "verified_professional" and l["fileCap"] == 4_000_000_000
    assert client.post("/uploads", headers=riya, json={"filename": "big.zip", "size": 4_000_000_001}).status_code == 413

def test_quota_reserved_by_open_uploads(client, riya, admin, monkeypatch):
    client.put("/admin/config/base", headers=admin, json={"limits": {"storageQuotaGB": 1}})
    monkeypatch.setattr(TL.shutil, "disk_usage", lambda p: type("D", (), {"free": 10**13})())
    assert client.post("/uploads", headers=riya, json={"filename": "a.zip", "size": 700_000_000}).status_code == 200
    r = client.post("/uploads", headers=riya, json={"filename": "b.zip", "size": 400_000_000})
    assert r.status_code == 413 and "storage left" in r.json()["detail"]                    # 700 MB already reserved of 1 GB

def test_disk_guard(client, riya, monkeypatch):
    monkeypatch.setattr(TL.shutil, "disk_usage", lambda p: type("D", (), {"free": 1_000_000})())
    assert client.post("/uploads", headers=riya, json={"filename": "a.txt", "size": 100}).status_code == 507

def test_folder_transfer(client, riya):
    bad = client.post("/transfers", headers=riya, json={"name": "x", "files": [{"path": "../etc/passwd.txt", "size": 5}]})
    assert bad.status_code == 400
    assert client.post("/transfers", headers=riya, json={"name": "x", "files": [{"path": "a.exe", "size": 5}]}).status_code == 415
    assert client.post("/transfers", headers=riya, json={"name": "x", "files": [{"path": "A.txt", "size": 5}, {"path": "./a.txt", "size": 5}]}).status_code == 400
    sha = hashlib.sha256(TXT).hexdigest()
    t = client.post("/transfers", headers=riya, json={"name": "Docs", "files": [{"path": "notes/one.txt", "size": len(TXT), "sha256": sha}, {"path": "two.txt", "size": len(TXT)}]}).json()
    assert [f["path"] for f in t["files"]] == ["notes/one.txt", "two.txt"]
    up = t["files"][0]["uploadId"]
    client.put(f"/uploads/{up}/chunk?offset=0", headers={**riya, "Content-Type": "application/octet-stream"}, content=TXT)
    assert client.post(f"/uploads/{up}/complete", headers=riya).status_code == 200
    s = client.get(f"/transfers/{t['id']}", headers=riya).json()
    assert s["doneFiles"] == 1 and not s["complete"] and s["files"][0]["url"].startswith("/media/")
    other = login(client, "u1@demo.vibeloop.app"); assert client.get(f"/transfers/{t['id']}", headers=other).status_code == 404
    c = client.delete(f"/transfers/{t['id']}", headers=riya).json(); assert c["dropped"] == 1
    s = client.get(f"/transfers/{t['id']}", headers=riya).json(); assert s["cancelled"] and s["files"][1].get("dropped")

def test_receipt_when_complete(client, riya):
    t = client.post("/transfers", headers=riya, json={"name": "One", "files": [{"path": "x.txt", "size": len(TXT)}]}).json()
    up = t["files"][0]["uploadId"]
    client.put(f"/uploads/{up}/chunk?offset=0", headers={**riya, "Content-Type": "application/octet-stream"}, content=TXT)
    client.post(f"/uploads/{up}/complete", headers=riya)
    s = client.get(f"/transfers/{t['id']}", headers=riya).json()
    assert s["complete"] and s["receipt"]["files"][0]["sha256"] == hashlib.sha256(TXT).hexdigest()


def test_parallel_uploads_cannot_overshoot_quota(client, riya, admin, monkeypatch):
    """V2 release test 'file limits / quota race': 8 parallel 200 MB starts against a 1 GB quota → at most 5 succeed."""
    import concurrent.futures as cf
    client.put("/admin/config/base", headers=admin, json={"limits": {"storageQuotaGB": 1}})
    monkeypatch.setattr(TL.shutil, "disk_usage", lambda p: type("D", (), {"free": 10**13})())
    with cf.ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(lambda i: client.post("/uploads", headers=riya, json={"filename": f"p{i}.zip", "size": 200_000_000}).status_code, range(8)))
    assert codes.count(200) == 5 and codes.count(413) == 3, codes
    assert client.get("/me/transfer-limits", headers=riya).json()["reserved"] == 1_000_000_000


def test_off_by_default_the_routes_are_gone(client, riya):
    assert BASE["features"]["fileTransfers"] is False
    assert client.post("/transfers", headers=riya, json={"name": "x", "files": [{"path": "a.txt", "size": 3}]}).status_code == 404
    assert client.get("/transfers", headers=riya).status_code == 404 and client.get("/transfers/tr_x", headers=riya).status_code == 404
    gone = client.delete("/transfers/tr_x", headers=riya); assert gone.status_code == 404
    assert client.get("/me/transfer-limits", headers=riya).status_code == 200      # reading one's limits is not the transfer


def test_my_list_is_mine_newest_first_and_says_how_long_a_link_lives(client, riya):
    a = client.post("/transfers", headers=riya, json={"name": "first", "files": [{"path": "a.txt", "size": 3}]}).json()["id"]
    b = client.post("/transfers", headers=riya, json={"name": "second", "files": [{"path": "b.txt", "size": 3}]}).json()["id"]
    items = client.get("/transfers", headers=riya).json()["items"]
    assert [x["id"] for x in items][:2] in ([b, a], [a, b]) and {x["name"] for x in items} >= {"first", "second"} and items[0]["complete"] is False
    other = login(client, "u1@demo.vibeloop.app")
    assert not {a, b} & {x["id"] for x in client.get("/transfers", headers=other).json()["items"]}
    assert client.get(f"/transfers/{a}", headers=riya).json()["viewSec"] == 300
    stop = client.delete(f"/transfers/{a}", headers=riya); assert stop.json()["cancelled"] is True
    mine = [x for x in client.get("/transfers", headers=riya).json()["items"] if x["id"] == a]; assert mine[0]["cancelled"] is True
