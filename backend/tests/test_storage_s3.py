"""MEDIA_BACKEND=s3 against moto — no AWS calls. Local mode is covered by every other media test (and the first tests here).

Every test gets its own MEDIA_DIR (tmp), so parallel workers never share a sweep lock or see each other's files.
"""
import fcntl, hashlib, os, shutil, urllib.parse, pytest
from sqlalchemy import select
from tests.conftest import login, _join_background_scans
from tests.test_media_privacy import jpeg_with_exif
from tests.test_trust_safety import cfg
from tests.test_v4 import upload as resumable

moto = pytest.importorskip("moto")
from app import models as M, storage, routes_media, routes_uploads  # noqa: E402
from app.db import SessionLocal  # noqa: E402

BUCKET = "vl-test"
PDF = b"%PDF-1.4\n" + b"0" * 200


@pytest.fixture
def mdir(tmp_path, monkeypatch):
    d = tmp_path / "media"; (d / "uploads").mkdir(parents=True)
    monkeypatch.setattr(routes_media, "MEDIA_DIR", str(d)); monkeypatch.setattr(routes_uploads, "MEDIA_DIR", str(d))
    monkeypatch.setattr(routes_uploads, "PART_DIR", str(d / "uploads"))
    return d

@pytest.fixture
def s3(mdir, monkeypatch):
    for k, v in {"MEDIA_BACKEND": "s3", "S3_BUCKET": BUCKET, "S3_REGION": "ap-south-1", "AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x"}.items(): monkeypatch.setenv(k, v)
    for k in ("MEDIA_KEEP_LOCAL", "S3_VERSIONED", "S3_SYNC_MAX_MB", "MEDIA_PUBLIC_BASE", "S3_PREFIX", "S3_SSE"): monkeypatch.delenv(k, raising=False)
    with moto.mock_aws():
        storage._reset()
        storage.client().create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        yield storage.client()
    storage._reset()

def photo(client, h, data=None, public=True):
    """public: as if it was posted (these tests are about where a file lies, not who may open it; test_media_unpublished is). False: never published."""
    r = client.post("/media", headers=h, files={"file": ("p.jpg", data or jpeg_with_exif(), "image/jpeg")}); assert r.status_code == 200, r.text
    if public:
        with SessionLocal() as db: db.get(M.MediaFile, r.json()["id"]).public = True; db.commit()
    return r.json()["url"].split("/")[-1], r.json()

def media_files(mdir): return sorted(f for f in os.listdir(mdir) if routes_media.NAME_RE.match(f))
def obj(s3, name): return s3.get_object(Bucket=BUCKET, Key="media/" + name.split(".")[0])
def keys(s3): return sorted(o["Key"] for o in s3.list_objects_v2(Bucket=BUCKET).get("Contents") or [])
def query(location): return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(location).query))
def row(mid):
    with SessionLocal() as db: return db.get(M.MediaFile, mid)
def set_media(mid, **kw):
    with SessionLocal() as db:
        m = db.get(M.MediaFile, mid)
        for k, v in kw.items(): setattr(m, k, v)
        db.commit()
def grant(mid):
    """Share the file into a conversation → it becomes private (conv members / signed links only)."""
    with SessionLocal() as db:
        db.add(M.MediaGrant(media_id=mid, conv_id=db.scalars(select(M.Conv.id)).first())); db.commit()


# ---------- local mode stays local ----------
def test_local_mode_never_touches_s3(client, riya, mdir, monkeypatch):
    monkeypatch.delenv("MEDIA_BACKEND", raising=False); storage._reset()
    name, _ = photo(client, riya)
    assert media_files(mdir) == [name] and storage.sweep() is None and storage.status() == {"backend": "local", "ok": True}
    g = client.get(f"/media/{name}", follow_redirects=False); assert g.status_code == 200 and "sandbox" in g.headers["content-security-policy"]
    storage.erase([name]); assert media_files(mdir) == []
    assert storage._client is None   # no client was ever built

def test_validate_refuses_bad_settings(monkeypatch):
    monkeypatch.setenv("MEDIA_BACKEND", "aws")
    with pytest.raises(RuntimeError, match="MEDIA_BACKEND"): storage.validate()
    monkeypatch.setenv("MEDIA_BACKEND", "s3"); monkeypatch.delenv("S3_BUCKET", raising=False)
    with pytest.raises(RuntimeError, match="S3_BUCKET"): storage.validate()
    monkeypatch.setenv("S3_BUCKET", "b"); storage.validate()
    monkeypatch.setenv("MEDIA_BACKEND", " Local "); storage.validate(); assert not storage.is_s3()


# ---------- upload ----------
def test_upload_goes_to_bucket_after_strip_and_local_copy_is_removed(client, riya, s3, mdir):
    name, up = photo(client, riya)
    o = obj(s3, name); body = o["Body"].read()
    assert keys(s3) == ["media/" + up["id"]]                                  # keyed by id, no extension
    assert o["ContentType"] == "image/jpeg" and o["Metadata"] == {"name": name} and o["ServerSideEncryption"] == "AES256"
    assert b"Exif" not in body and len(body) == row(up["id"]).size          # stored AFTER the EXIF strip
    assert media_files(mdir) == []                                           # nothing left on the API disk
    g = client.get(f"/media/{name}", follow_redirects=False)
    assert g.status_code == 307 and g.headers["cache-control"] == "public, max-age=300"
    q = query(g.headers["location"])
    assert g.headers["location"].startswith(f"https://{BUCKET}.s3.ap-south-1.amazonaws.com/media/{up['id']}?")
    assert q["response-content-type"] == "image/jpeg" and q["response-cache-control"] == "public, max-age=86400" and q["X-Amz-Expires"] == "600"
    assert client.get(f"/media/{up['id']}.png", follow_redirects=False).status_code == 307   # the id is the key; the type still comes from the DB
    assert query(client.get(f"/media/{up['id']}.png", follow_redirects=False).headers["location"])["response-content-type"] == "image/jpeg"
    assert client.get("/media/doesnotexist0000.jpg", follow_redirects=False).status_code == 404

def test_cdn_base_is_ignored_for_now(client, riya, s3, monkeypatch):
    monkeypatch.setenv("MEDIA_PUBLIC_BASE", "https://cdn.example.test")
    storage.validate()   # warns, doesn't fail
    name, _ = photo(client, riya)
    assert "cdn.example.test" not in client.get(f"/media/{name}", follow_redirects=False).headers["location"]
    assert storage.status(fresh=True)["cdn"] == "not used yet"

def test_keep_local_mirrors_but_serves_from_disk(client, riya, s3, mdir, monkeypatch):
    monkeypatch.setenv("MEDIA_KEEP_LOCAL", "1")
    name, up = photo(client, riya)
    assert media_files(mdir) == [name] and storage.exists(name)
    assert client.get(f"/media/{name}", follow_redirects=False).status_code == 200
    out = storage.sweep(); assert out["present"] == 1 and out["uploaded"] == 0 and media_files(mdir) == [name]
    assert storage.sweep()["present"] == 0                                    # already verified: not checked again
    monkeypatch.setenv("MEDIA_KEEP_LOCAL", "0"); storage._mirrored.clear()    # operator turns eviction on (a restart)
    assert storage.sweep()["present"] == 1 and media_files(mdir) == []
    assert client.get(f"/media/{name}", follow_redirects=False).status_code == 307

def test_s3_down_never_fails_an_upload_and_sweep_catches_up(client, riya, admin, s3, mdir):
    def boom(*a, **k): raise ConnectionError("bucket unreachable")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(storage.client(), "upload_file", boom)
        name, up = photo(client, riya)                                        # 200: the upload itself succeeded
        assert media_files(mdir) == [name] and keys(s3) == []
        assert client.get(f"/media/{name}", follow_redirects=False).status_code == 200   # served from disk meanwhile
        out = storage.sweep(); assert out["failed"] == 1 and out["pending"] == 1 and "ConnectionError" in out["error"]
        assert media_files(mdir) == [name]                                    # never dropped while S3 hasn't got it
        st = storage.status(fresh=True); good, why = storage.healthy(st)
        assert st["ok"] and st["localFiles"] == 1 and not good and "failing" in why
        v = client.get("/admin/vitals", headers=admin).json()["media"]; assert v["ok"] is False and v["storage"]["healthy"] is False
        from app import observability as O
        assert any(a["key"] == "media_storage" and a["firing"] for a in O.alerts([], {"media": v}))
    out = storage.sweep(); assert out["uploaded"] == 1 and out["failed"] == 0 and out["pending"] == 0
    assert media_files(mdir) == [] and keys(s3) == ["media/" + up["id"]]
    assert storage.healthy(storage.status(fresh=True))[0]
    assert client.get(f"/media/{name}", follow_redirects=False).status_code == 307

def test_big_files_are_left_for_the_sweep(client, riya, s3, mdir, monkeypatch):
    monkeypatch.setenv("S3_SYNC_MAX_MB", "0")
    name, _ = photo(client, riya)
    assert media_files(mdir) == [name] and keys(s3) == []
    assert storage.sweep()["uploaded"] == 1 and media_files(mdir) == [] and storage.exists(name)

def test_sweep_only_touches_committed_media(client, riya, s3, mdir):
    (mdir / "aaaaaaaaaaaaaaaaaaaaaaaa.jpg").write_bytes(b"upload still being processed: no row yet")
    (mdir / "render-abc123.mp4").write_bytes(b"render temp"); (mdir / "uploads" / "x.part").write_bytes(b"part")
    out = storage.sweep()
    assert out["noRow"] == 1 and out["uploaded"] == 0 and keys(s3) == []
    assert sorted(os.listdir(mdir)) == [".s3sweep.json", ".s3sweep.lock", "aaaaaaaaaaaaaaaaaaaaaaaa.jpg", "render-abc123.mp4", "uploads"]

def test_local_copy_survives_an_unverified_upload(client, riya, s3, mdir, monkeypatch):
    monkeypatch.setenv("S3_SYNC_MAX_MB", "0")
    name, _ = photo(client, riya)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(storage, "_remote_size", lambda key: 1)                    # S3 reports a different size after the upload
        out = storage.sweep(); assert out["failed"] == 1 and "local copy kept" in out["error"]
    assert media_files(mdir) == [name]

def test_one_uploader_per_file_and_one_sweeper_per_volume(client, riya, s3, mdir, monkeypatch):
    monkeypatch.setenv("S3_SYNC_MAX_MB", "0")
    name, _ = photo(client, riya); p = str(mdir / name)
    fd = os.open(p, os.O_RDONLY); fcntl.flock(fd, fcntl.LOCK_EX)              # another process is uploading this file
    try:
        assert storage.push(p, name, "image/jpeg", evict=True) == "busy"
        out = storage.sweep(); assert out["busy"] == 1 and out["pending"] == 1 and media_files(mdir) == [name]
    finally: os.close(fd)
    lock = open(mdir / ".s3sweep.lock", "a"); fcntl.flock(lock.fileno(), fcntl.LOCK_EX)   # another process is sweeping this volume
    try: assert storage.sweep() is None
    finally: lock.close()
    assert storage.sweep()["uploaded"] == 1 and storage.push(p, name, "image/jpeg", evict=True) == "gone"

def test_resumable_upload_keeps_its_name_and_complete_stays_idempotent(client, riya, s3, mdir):
    def boom(*a, **k): raise ConnectionError("down")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(storage.client(), "upload_file", boom)
        r = client.post("/uploads", headers=riya, json={"filename": "holiday.jpeg", "size": len(jpeg_with_exif()), "mime": ""}); sid = r.json()["uploadId"]
        client.put(f"/uploads/{sid}/chunk?offset=0", headers={**riya, "Content-Type": "application/octet-stream"}, content=jpeg_with_exif())
        a = client.post(f"/uploads/{sid}/complete", headers=riya); assert a.status_code == 200, a.text
    b = client.post(f"/uploads/{sid}/complete", headers=riya)                 # the phone retries: same file, no second copy
    assert b.status_code == 200 and b.json()["url"] == a.json()["url"] and a.json()["url"].endswith(".jpeg")
    name = a.json()["url"].split("/")[-1]
    assert storage.sweep()["uploaded"] == 1 and obj(s3, name)["Metadata"] == {"name": name} and media_files(mdir) == []


# ---------- serving ----------
def test_private_media_signed_link_redirects_and_bearer_streams(client, riya, s3):
    name, up = photo(client, riya, public=False); grant(up["id"])
    stored = obj(s3, name)["Body"].read()
    assert client.get(f"/media/{name}", follow_redirects=False).status_code == 404                      # no proof, no file
    link = routes_media.signed_attachment({"url": f"/media/{name}"}, ttl=3600)["url"]      # a long signature (at least 15 min left): the S3 link still gets only the usual 300 s
    g = client.get(link, follow_redirects=False); q = query(g.headers["location"])
    assert g.status_code == 307 and g.headers["cache-control"] == "no-store" and q["X-Amz-Expires"] == "300" and q["response-cache-control"] == "private, max-age=3600"
    short = routes_media.signed_attachment({"url": f"/media/{name}"}, ttl=60)["url"]      # a signature with at most 75 s left: the S3 link never outlives it
    q2 = query(client.get(short, follow_redirects=False).headers["location"]); assert 1 <= int(q2["X-Amz-Expires"]) <= 75
    o = client.get(f"/media/{name}", headers=riya, follow_redirects=False)                              # owner with a bearer token: streamed by the API
    assert o.status_code == 200 and o.content == stored and o.headers["content-type"] == "image/jpeg" and "sandbox" in o.headers["content-security-policy"]
    with SessionLocal() as db:                                                                          # someone else: only if they're in that chat
        conv = db.get(M.Conv, db.scalars(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == up["id"])).first())
        member = db.scalar(select(M.User.id).where(M.User.email == "u1@demo.vibeloop.app")) in (conv.members or [])
    assert client.get(f"/media/{name}", headers=login(client, "u1@demo.vibeloop.app"), follow_redirects=False).status_code == (200 if member else 404)

def test_with_a_sign_in_a_file_is_never_a_redirect_and_comes_in_parts(client, riya, s3):
    """A player sends the sign-in with every request: on a redirect it would go to the other host, and S3 refuses a signed link that comes with one. An iPhone plays a video only in parts."""
    name, _ = photo(client, riya); stored = obj(s3, name)["Body"].read()
    assert client.get(f"/media/{name}", follow_redirects=False).status_code == 307
    whole = client.get(f"/media/{name}", headers=riya, follow_redirects=False); assert whole.status_code == 200 and whole.content == stored and whole.headers["accept-ranges"] == "bytes"
    ask = lambda r: client.get(f"/media/{name}", headers={**riya, "Range": r}, follow_redirects=False)
    p = ask("bytes=0-1"); assert p.status_code == 206 and p.content == stored[:2] and p.headers["content-range"] == f"bytes 0-1/{len(stored)}"
    assert ask("bytes=10-").content == stored[10:] and ask("bytes=-5").content == stored[-5:]
    assert ask(f"bytes={len(stored) + 5}-").status_code == 416
    for odd in ("bytes=0-1,4-5", "items=0-1", "bytes=-"): x = ask(odd); assert x.status_code == 200 and x.content == stored

def test_view_once_link_never_outlives_its_minute(client, riya, s3):
    name, up = photo(client, riya, public=False); set_media(up["id"], view_once=True)
    g = client.get(routes_media.snap_link(f"/media/{name}"), follow_redirects=False); q = query(g.headers["location"])
    assert g.status_code == 307 and int(q["X-Amz-Expires"]) <= 60 and q["response-cache-control"] == "no-store" and g.headers["cache-control"] == "no-store"
    assert client.get(f"/media/{name}", follow_redirects=False).status_code == 404

def test_documents_download_as_attachments(client, riya, s3):
    up = resumable(client, riya, "Plan (final).pdf", PDF); name = up["url"].split("/")[-1]; set_media(up["id"] if "id" in up else name.split(".")[0], public=True)
    g = client.get(f"/media/{name}", follow_redirects=False); q = query(g.headers["location"])
    assert g.status_code == 307 and q["response-content-type"] == "application/pdf" and q["response-content-disposition"] == 'attachment; filename="Plan final.pdf"'

def test_held_media_is_streamed_to_owner_and_staff_only(client, riya, admin, s3):
    cfg(client, admin, {"safety": {"scanUploads": True}})
    name, up = photo(client, riya, public=False); _join_background_scans()
    assert row(up["id"]).scan_status == "pending" and storage.exists(name)
    assert client.get(f"/media/{name}", follow_redirects=False).status_code == 404                      # held from the public: no URL at all
    for who in (riya, admin):
        r = client.get(f"/media/{name}", headers=who, follow_redirects=False)
        assert r.status_code == 200 and r.content[:3] == b"\xff\xd8\xff"                               # streamed, never redirected
    q = client.get("/admin/scan-queue", headers=admin).json()
    assert client.get(next(x for x in q if x["id"] == up["id"])["url"], headers=admin, follow_redirects=False).status_code == 200
    client.post(f"/admin/media/{up['id']}/scan", headers=admin, json={"verdict": "blocked"})
    assert client.get(f"/media/{name}", headers=riya, follow_redirects=False).status_code == 404        # blocked: gone for the owner too
    assert client.get(f"/media/{name}", headers=admin, follow_redirects=False).status_code == 200       # evidence stays for staff

@pytest.mark.parametrize("mode", ["local", "s3"])
def test_scanner_plug_gets_a_link_it_can_really_open(client, riya, admin, s3, monkeypatch, mode):
    """The scanner is called once the row is committed, and its link opens held media (an attachment signature can't)."""
    if mode == "local": monkeypatch.delenv("MEDIA_BACKEND")
    from app import routes_integrations as RI, routes_trust as T
    real = RI.get_config; seen = {}
    monkeypatch.setattr(RI, "get_config", lambda db, key: {"enabled": True, "url": "http://scanner.test/scan"} if key == "scanner" else real(db, key))
    from app import safe_links; monkeypatch.setattr(safe_links, "outbound_problem", lambda url, private_ok=False: None)      # scanner.test has no address: R162 would refuse the call this test is about
    class Reply:
        status_code = 200
        def json(self): return {"verdict": "clean", "labels": []}
    def post(url, json=None, headers=None, timeout=None):
        got = client.get(json["url"], follow_redirects=False)                 # what the scanner does with the link
        seen.update(status=got.status_code, body=got.content, cache=got.headers.get("cache-control"), sha=json["sha256"]); return Reply()
    monkeypatch.setattr(T.httpx, "post", post)
    scheduled = []
    class Deferred:   # record the scan the upload schedules instead of racing a background thread (deterministic under -n 4)
        def __init__(self, target=None, args=(), daemon=None, **kw): self.target, self.args = target, args
        def start(self): scheduled.append((self.target, self.args))
    import types, threading as _th
    monkeypatch.setattr(T, "threading", types.SimpleNamespace(**{**{k: getattr(_th, k) for k in dir(_th) if not k.startswith("_")}, "Thread": Deferred}))   # only routes_trust's threads; boto3's own workers stay real
    cfg(client, admin, {"safety": {"scanUploads": True}})
    data = jpeg_with_exif(); name, up = photo(client, riya, data, public=False)
    assert scheduled == [(T._scan_async, (up["id"],))]                       # exactly one scan, scheduled once the row was committed
    assert row(up["id"]).scan_status == "pending"
    scheduled[0][0](*scheduled[0][1])                                         # run it now, after the upload finished (as the thread would)
    assert seen["status"] == 200 and seen["body"][:3] == b"\xff\xd8\xff" and seen["cache"] == "no-store"
    assert seen["sha"] == hashlib.sha256(data).hexdigest()                    # hash of the ORIGINAL upload
    assert row(up["id"]).scan_status == "clean"
    forged = routes_media.signed_attachment({"url": f"/media/{name}"})["url"]
    set_media(up["id"], scan_status="pending")
    assert client.get(forged, follow_redirects=False).status_code == 404      # an ordinary signed link still can't read held media

def test_bad_signature_is_404_not_500(client, riya, mdir, monkeypatch):
    monkeypatch.delenv("MEDIA_BACKEND", raising=False)
    name, up = photo(client, riya, public=False); grant(up["id"])
    assert client.get(f"/media/{name}?exp=9999999999&sig=%C3%A9%C3%A9", follow_redirects=False).status_code == 404

def test_file_moved_to_bucket_mid_request_is_answered_from_bucket(client, riya, s3, mdir, monkeypatch):
    monkeypatch.setenv("S3_SYNC_MAX_MB", "0")
    name, _ = photo(client, riya)
    real, fired = os.path.isfile, []
    def isfile(p):                                                           # the sweep runs right after serve() saw the file on disk
        hit = real(p)
        if hit and not fired and str(p) == str(mdir / name): fired.append(1); assert storage.sweep()["uploaded"] == 1
        return hit
    monkeypatch.setattr(routes_media.os.path, "isfile", isfile)
    g = client.get(f"/media/{name}", follow_redirects=False)
    assert fired and g.status_code == 307 and media_files(mdir) == []


# ---------- erasure ----------
def purge(handle_headers, client):
    from app.routes_trust import purge_user
    with SessionLocal() as db:
        u = db.get(M.User, client.get("/me", headers=handle_headers).json()["id"]); purge_user(db, u, "test"); db.commit()

def test_erasure_removes_objects_and_local_files(client, riya, s3, mdir, monkeypatch):
    a, _ = photo(client, riya); other, _ = photo(client, login(client, "u1@demo.vibeloop.app"))   # both already in the bucket
    monkeypatch.setenv("S3_SYNC_MAX_MB", "0"); b, _ = photo(client, riya)     # this one is still on disk only
    assert len(keys(s3)) == 2 and media_files(mdir) == [b]
    purge(riya, client)
    assert keys(s3) == ["media/" + other.split(".")[0]] and media_files(mdir) == []
    with SessionLocal() as db: assert db.scalar(select(M.KV).where(M.KV.ns == storage.DELETE_NS)) is None

def test_failed_s3_delete_is_queued_and_retried(client, riya, s3, mdir):
    name, up = photo(client, riya)
    def boom(*a, **k): raise ConnectionError("down")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(storage.client(), "delete_objects", boom)
        purge(riya, client)
        assert storage.exists(name) and storage.pending_deletes() == 1         # not lost: queued in the same transaction
        assert storage.sweep()["deleted"] == 0 and storage.pending_deletes() == 1
    assert storage.sweep()["deleted"] == 1 and not storage.exists(name) and storage.pending_deletes() == 0

def test_erase_while_an_upload_is_in_flight_deletes_again_later(client, riya, s3, mdir, monkeypatch):
    monkeypatch.setenv("S3_SYNC_MAX_MB", "0")
    name, up = photo(client, riya); p = str(mdir / name)
    fd = os.open(p, os.O_RDONLY); fcntl.flock(fd, fcntl.LOCK_EX)              # the sweep is uploading it right now
    try:
        with SessionLocal() as db: storage.erase([name], db); db.commit()
        assert media_files(mdir) == [] and storage.pending_deletes() == 1
        s3.put_object(Bucket=BUCKET, Key="media/" + up["id"], Body=b"the in-flight upload finishing after the delete")
    finally: os.close(fd)
    assert storage.retry_deletes() == 0 and storage.exists(name)              # waits: the upload may not have finished yet
    monkeypatch.setattr(storage, "BUSY_DELETE_DELAY_MS", 0)
    assert storage.retry_deletes() == 1 and not storage.exists(name) and storage.pending_deletes() == 0

def test_versioned_bucket_erasure_removes_every_version(client, riya, s3, mdir, monkeypatch):
    s3.put_bucket_versioning(Bucket=BUCKET, VersioningConfiguration={"Status": "Enabled"}); monkeypatch.setenv("S3_VERSIONED", "1")
    name, up = photo(client, riya)
    s3.put_object(Bucket=BUCKET, Key="media/" + up["id"], Body=b"second version")
    assert len(s3.list_object_versions(Bucket=BUCKET)["Versions"]) == 2
    storage.erase([name])
    v = s3.list_object_versions(Bucket=BUCKET); assert not v.get("Versions") and not v.get("DeleteMarkers")


# ---------- jobs ----------
def test_job_temp_copy_is_a_link_while_local_and_a_download_after(client, riya, s3, mdir, monkeypatch):
    from app import render
    monkeypatch.setenv("S3_SYNC_MAX_MB", "0")
    name, _ = photo(client, riya)
    t1 = render.path_of(f"/media/{name}"); assert t1 == str(mdir / name)       # still on disk: the real file
    link = storage.fetch_temp(name); assert os.path.samefile(link, mdir / name) and os.path.dirname(link) == str(mdir / ".s3tmp")
    storage.sweep(); assert media_files(mdir) == [] and os.path.getsize(link) > 0   # the sweep removed the original; the job's copy lives on
    t2 = render.path_of(f"/media/{name}"); assert t2 and t2 != link and open(t2, "rb").read() == open(link, "rb").read()
    render.release(t2); render.release(link); assert os.listdir(mdir / ".s3tmp") == []
    keep = mdir / "keep.jpg"; keep.write_bytes(b"x"); render.release(str(keep)); assert keep.exists()   # never removes a real file
    assert render.path_of("/media/missing000000.jpg") is None and os.listdir(mdir / ".s3tmp") == []

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_render_end_to_end_in_s3_mode(client, riya, s3, mdir, tmp_path):
    from tests.test_render import clip, video_post
    from app import render
    p, src = video_post(client, riya, clip(tmp_path), {"trimStart": 1, "trimEnd": 3, "speed": 2})
    assert media_files(mdir) == [] and storage.exists(src.split("/")[-1])      # the source is only in the bucket
    assert render.run_pending() >= 1
    job = client.get(f"/posts/{p['id']}/render", headers=riya).json(); assert job["status"] == "done", job
    with SessionLocal() as db: post = db.get(M.Post, p["id"]); out, poster = post.media_url, post.media[0]["poster"]
    assert out != src and storage.exists(out.split("/")[-1]) and storage.exists(poster.split("/")[-1])
    assert media_files(mdir) == [] and os.listdir(mdir / ".s3tmp") == []      # outputs moved to the bucket, temp copies gone
    assert [f for f in os.listdir(mdir) if f.startswith("render-")] == []
    g = client.get(out, follow_redirects=False); assert g.status_code == 307 and query(g.headers["location"])["response-content-type"] == "video/mp4"


# ---------- operator tool ----------
def test_tool_copies_before_the_switch_then_restores_for_rollback(client, riya, s3, mdir, monkeypatch, capsys):
    from app import media_to_s3 as tool
    monkeypatch.setenv("MEDIA_BACKEND", "local")                              # the copy is made BEFORE switching the backend
    up = resumable(client, riya, "holiday.jpeg", jpeg_with_exif()); name = up["url"].split("/")[-1]; set_media(name.split(".")[0], public=True)
    (mdir / "bbbbbbbbbbbbbbbbbbbbbbbb.jpg").write_bytes(b"no row")
    original = (mdir / name).read_bytes()
    assert tool.main(["--dry-run"]) == 0 and keys(s3) == [] and "would copy " + name in capsys.readouterr().out
    assert tool.main([]) == 0 and "uploaded 1" in capsys.readouterr().out and keys(s3) == ["media/" + name.split(".")[0]]
    assert tool.main([]) == 0 and "present 1" in (o := capsys.readouterr().out) and "noRow 1" in o
    assert media_files(mdir) == sorted(["bbbbbbbbbbbbbbbbbbbbbbbb.jpg", name])  # a plain copy removes nothing
    assert tool.main(["--delete-local"]) == 0 and "deletedLocal 1" in capsys.readouterr().out
    assert media_files(mdir) == ["bbbbbbbbbbbbbbbbbbbbbbbb.jpg"]                # verified in S3 first; the row-less file is never touched
    assert tool.main(["--restore", "--dry-run"]) == 0 and media_files(mdir) == ["bbbbbbbbbbbbbbbbbbbbbbbb.jpg"]
    assert tool.main(["--restore"]) == 0 and "restored 1" in capsys.readouterr().out
    assert (mdir / name).read_bytes() == original and name.endswith(".jpeg")   # original name back, extension included
    assert tool.main(["--restore"]) == 0 and "present 1" in capsys.readouterr().out
    assert client.get(f"/media/{name}", follow_redirects=False).status_code == 200   # local mode serves it again

def test_tool_preflight(s3, mdir, monkeypatch, capsys):
    from app import media_to_s3 as tool
    import requests
    class Got:
        def __init__(self, r): self.status, self._b = r.status_code, r.content
        def read(self): return self._b
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(tool.urllib.request, "urlopen", lambda u, timeout=None: Got(requests.get(u)))   # moto answers requests, not urllib
    assert tool.main(["--check"]) == 0
    out = capsys.readouterr().out; assert "PREFLIGHT PASSED" in out and "FAIL" not in out and keys(s3) == []   # the probe is gone
    s3.put_bucket_versioning(Bucket=BUCKET, VersioningConfiguration={"Status": "Enabled"})
    assert tool.main(["--check"]) == 1 and "set S3_VERSIONED=1" in capsys.readouterr().out   # erasure would leave versions behind
    monkeypatch.setenv("S3_VERSIONED", "1")
    assert tool.main(["--check"]) == 0
    v = s3.list_object_versions(Bucket=BUCKET); assert not v.get("Versions") and not v.get("DeleteMarkers")   # both probes fully gone
    monkeypatch.setenv("S3_BUCKET", "no-such-bucket")
    assert tool.main(["--check"]) == 1 and "FAIL" in capsys.readouterr().out
