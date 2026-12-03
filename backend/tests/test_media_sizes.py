"""Smaller copies of pictures (media_sizes.py): the full picture's rules, made once, gone with it."""
import os, shutil, subprocess, pytest
from tests.conftest import login
from tests.test_storage_s3 import mdir, s3, photo, grant, set_media, keys, row  # noqa: F401
from tests.test_trust_safety import cfg
from app import media_sizes as MS, storage
from app.db import SessionLocal

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")

@pytest.fixture(autouse=True)
def fresh(): MS._known.clear(); MS._on[0] = 0; yield; MS._on[0] = 0; MS._known.clear()

def made(tmp_path, size="1600x2000", ext="jpg"):
    p = tmp_path / f"x.{ext}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={size}", "-frames:v", "1", "-q:v", "2", str(p)], check=True); return p.read_bytes()
def on(client, admin): cfg(client, admin, {"features": {"mediaSizes": True}}); MS._on[0] = 0

def test_off_sends_the_full_picture(client, riya, mdir, tmp_path):
    d = made(tmp_path); name, _ = photo(client, riya, d); full = client.get(f"/media/{name}").content
    assert client.get(f"/media/{name}?w=160").content == full and not os.path.exists(mdir / ".sizes")

def test_made_once_and_deleted_with_the_picture(client, riya, admin, mdir, tmp_path, monkeypatch):
    on(client, admin); name, _ = photo(client, riya, made(tmp_path)); full = client.get(f"/media/{name}").content
    a = client.get(f"/media/{name}?w=100"); assert a.status_code == 200 and a.headers["content-type"] == "image/jpeg" and len(a.content) < len(full) / 4
    monkeypatch.setattr(MS, "_make", lambda *x: pytest.fail("made twice"))
    assert client.get(f"/media/{name}?w=160").content == a.content
    assert client.get(f"/media/{name}?w=5000").content == full                       # more than the largest size
    assert client.get(f"/media/{name.replace('.', '_160.')}").status_code == 404     # no address of its own
    storage.erase([name]); assert os.listdir(mdir / ".sizes") == []

def test_the_same_people_may_open_it(client, riya, admin, mdir, tmp_path):
    on(client, admin); name, j = photo(client, riya, made(tmp_path), public=False)
    assert client.get(f"/media/{name}?w=160", headers=riya).status_code == 200
    assert client.get(f"/media/{name}?w=160").status_code == 404
    assert client.get(f"/media/{name}?w=160", headers=login(client, "u1@demo.vibeloop.app")).status_code == 404
    set_media(j["id"], public=True, scan_status="blocked"); assert client.get(f"/media/{name}?w=160").status_code == 404

def test_no_gain_or_unreadable_sends_the_full_one_and_is_not_tried_again(client, riya, admin, mdir, tmp_path, monkeypatch):
    on(client, admin); name, _ = photo(client, riya)                                  # a tiny file FFmpeg can't read
    full = client.get(f"/media/{name}").content; assert client.get(f"/media/{name}?w=160").content == full
    monkeypatch.setattr(MS, "_make", lambda *x: pytest.fail("tried again")); assert client.get(f"/media/{name}?w=160").content == full

def test_busy_sends_the_full_one(client, riya, admin, mdir, tmp_path):
    on(client, admin); name, _ = photo(client, riya, made(tmp_path)); full = client.get(f"/media/{name}").content
    assert MS._room.acquire(blocking=False) and MS._room.acquire(blocking=False)
    try: assert client.get(f"/media/{name}?w=160").content == full
    finally: MS._room.release(); MS._room.release()
    assert len(client.get(f"/media/{name}?w=160").content) < len(full)

def test_in_the_bucket(client, riya, admin, s3, mdir, tmp_path):
    on(client, admin); name, j = photo(client, riya, made(tmp_path)); r = client.get(f"/media/{name}?w=720", follow_redirects=False)
    assert r.status_code == 307 and f"{j['id']}_720" in r.headers["location"] and keys(s3) == [f"media/{j['id']}", f"media/{j['id']}_720"]
    assert os.listdir(mdir / ".sizes") == []
    with SessionLocal() as db: storage.erase([name], db); db.commit()
    assert keys(s3) == []
