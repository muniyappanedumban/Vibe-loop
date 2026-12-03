"""Two API hosts, each with its own disk: the chunks of one upload may reach either."""
import os
import pytest
from sqlalchemy import select
from tests.test_storage_s3 import mdir, s3, keys, obj  # noqa: F401
from app import models as M, routes_uploads as U, storage
from app.db import SessionLocal

DATA = b"%PDF-1.7\n" + bytes(range(256)) * 400


@pytest.fixture
def host(mdir, monkeypatch):  # noqa: F811
    def go(n):
        d = mdir / f"host{n}"; d.mkdir(exist_ok=True); monkeypatch.setattr(U, "PART_DIR", str(d)); return d
    return go

def begin(client, h, size=len(DATA)): return client.post("/uploads", headers=h, json={"filename": "a.pdf", "size": size}).json()["uploadId"]
def put(client, h, sid, a, b): return client.put(f"/uploads/{sid}/chunk?offset={a}", headers=h, content=DATA[a:b])
def rows(): 
    with SessionLocal() as db: return db.scalars(select(M.KV.key).where(M.KV.ns == U.PARTS)).all()


def test_an_upload_goes_on_and_ends_on_the_other_host(client, riya, s3, host):  # noqa: F811
    host(1); sid = begin(client, riya); assert put(client, riya, sid, 0, 50_000).json() == {"received": 50_000}
    host(2); assert put(client, riya, sid, 0, 50_000).json()["received"] == 50_000                     # sent again after a time-out: refused, and told where to go on
    assert client.get(f"/uploads/{sid}", headers=riya).json()["received"] == 50_000
    assert put(client, riya, sid, 50_000, len(DATA)).status_code == 200
    host(1); r = client.post(f"/uploads/{sid}/complete", headers=riya); assert r.status_code == 200, r.text
    assert obj(s3, r.json()["url"].split("/")[-1])["Body"].read() == DATA
    assert [k for k in keys(s3) if "/up-" in k] == [] and rows() == []                                 # no chunk stays
    assert client.post(f"/uploads/{sid}/complete", headers=riya).json()["url"] == r.json()["url"]


def test_chunks_of_unfinished_uploads_are_removed(client, riya, s3, host):  # noqa: F811
    host(1); old, gone = begin(client, riya), begin(client, riya)
    for sid in (old, gone): assert put(client, riya, sid, 0, 50_000).status_code == 200
    assert len([k for k in keys(s3) if "/up-" in k]) == 2
    with SessionLocal() as db: db.get(M.UploadSession, old).at = 1; db.delete(db.get(M.UploadSession, gone)); db.commit()      # gone: as after an account's erasure
    host(2); U.cleanup_abandoned()
    assert [k for k in keys(s3) if "/up-" in k] == [] and rows() == []


def test_files_of_a_transfer_that_still_runs_stay(client, riya, s3, host):  # noqa: F811
    host(1); waiting, running = begin(client, riya), begin(client, riya); day = 25 * 3600_000
    with SessionLocal() as db:
        for sid in (waiting, running): db.get(M.UploadSession, sid).at = M.now_ms() - day
        db.commit()
    assert put(client, riya, running, 0, 50_000).status_code == 200
    U.cleanup_abandoned(); assert all(client.get(f"/uploads/{x}", headers=riya).status_code == 200 for x in (waiting, running))
    with SessionLocal() as db: db.get(M.KV, (U.LAST, db.get(M.UploadSession, running).owner_id)).value = {"at": M.now_ms() - day}; db.commit()
    U.cleanup_abandoned(); assert all(client.get(f"/uploads/{x}", headers=riya).status_code == 404 for x in (waiting, running)) and not [k for k in keys(s3) if "/up-" in k]


def test_s3_switched_off_during_an_upload(client, riya, s3, host, monkeypatch):  # noqa: F811
    host(1); begun, new = begin(client, riya), begin(client, riya); assert put(client, riya, begun, 0, 50_000).status_code == 200
    monkeypatch.setenv("MEDIA_BACKEND", "local")
    assert put(client, riya, begun, 50_000, len(DATA)).status_code == 404 and put(client, riya, new, 0, 50_000).status_code == 200


def test_s3_refused_the_first_chunk_and_was_switched_off(client, riya, s3, host, monkeypatch):  # noqa: F811
    host(1); sid = begin(client, riya); monkeypatch.setattr(storage, "put_part", lambda *a: 1 / 0); assert put(client, riya, sid, 0, len(DATA)).status_code == 429
    monkeypatch.setenv("MEDIA_BACKEND", "local"); assert put(client, riya, sid, 0, len(DATA)).status_code == 200
    r = client.post(f"/uploads/{sid}/complete", headers=riya); assert r.status_code == 200 and r.json()["size"] == len(DATA), r.text


def test_a_bucket_that_fails_loses_nothing(client, riya, s3, host, monkeypatch):  # noqa: F811
    host(1); sid = begin(client, riya); real = storage.put_part
    monkeypatch.setattr(storage, "put_part", lambda *a: 1 / 0); assert put(client, riya, sid, 0, 50_000).status_code == 429
    assert client.get(f"/uploads/{sid}", headers=riya).json()["received"] == 0
    monkeypatch.setattr(storage, "put_part", real); assert put(client, riya, sid, 0, 50_000).status_code == 200


def test_on_local_disk_nothing_changes(client, riya, mdir, host, monkeypatch):  # noqa: F811
    monkeypatch.delenv("MEDIA_BACKEND", raising=False); d = host(1); sid = begin(client, riya)
    assert put(client, riya, sid, 0, 50_000).status_code == 200 and os.path.getsize(d / f"{sid}.part") == 50_000 and rows() == []
