"""R71: a removed photo that comes back a little changed is held for staff; another photo isn't."""
import shutil, subprocess
import pytest
from app import models as M, near_copies as N
from app.db import SessionLocal
from tests.test_v5 import set_features

needs = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no ffmpeg")
def pic(path, src="mandelbrot=size=640x480:rate=1", vf="null", *more): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-vf", vf, "-frames:v", "1", *more, str(path)], check=True); return path
OTHER = "testsrc2=size=640x480:rate=1"


@needs
def test_a_changed_copy_looks_the_same_and_another_picture_doesnt(tmp_path):
    old = [(q, "sha", "x") for p in N.looks(str(pic(tmp_path / "a.png")), "image") for q in p]; assert len(old) == 2
    for vf in ("scale=200:150", "hflip", "eq=brightness=0.08:contrast=1.2", "drawbox=x=20:y=400:w=200:h=40:color=white:t=fill", "hue=s=0"):
        assert N.match(N.looks(str(pic(tmp_path / "b.jpg", vf=vf)), "image"), old), vf
    assert N.match(N.looks(str(pic(tmp_path / "c.png", OTHER)), "image"), old) is None


@needs
def test_plain_and_broken_files_are_not_compared(tmp_path):
    assert N.looks(str(pic(tmp_path / "a.png", "color=c=gray:size=200x200")), "image") == [] and N.look(b"1") is None
    (tmp_path / "x.png").write_bytes(b"not a picture"); assert N.looks(str(tmp_path / "x.png"), "image") == []


@needs
def test_a_video_made_smaller_is_found(tmp_path):
    for n, size in (("a", "640x480"), ("b", "320x240")): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"mandelbrot=size={size}:rate=10", "-t", "5", str(tmp_path / f"{n}.mp4")], check=True)
    old = [(q, "sha", "x") for p in N.looks(str(tmp_path / "a.mp4"), "video") for q in p]; assert old and N.match(N.looks(str(tmp_path / "b.mp4"), "video"), old)


@needs
def test_held_for_staff_and_forgotten(client, admin, riya, tmp_path, monkeypatch):
    monkeypatch.setattr(N._pool, "submit", lambda fn, *a: fn(*a)); N.forget_cache()
    up = lambda p: client.post("/media", files={"file": (p.name, p.read_bytes())}, headers=riya).json()   # noqa: E731
    def held(i):
        with SessionLocal() as db: m = db.get(M.MediaFile, i); return m.scan_status == "pending" and N.held(db, i)
    bad = up(pic(tmp_path / "a.png")); r = client.post(f"/admin/media/{bad['id']}/scan", headers=admin, json={"verdict": "blocked", "addToBlocklist": True, "label": "rules"}); assert r.status_code == 200, r.text
    small = pic(tmp_path / "b.png", vf="scale=300:225"); assert not held(up(small)["id"])       # switched off
    set_features(client, admin, nearCopies=True); N.forget_cache(); again = up(small)["id"]; assert held(again) and not held(up(pic(tmp_path / "c.png", OTHER))["id"])
    assert next(x for x in client.get("/admin/scan-queue", headers=admin).json() if x["id"] == again)["looksLike"] == "rules"
    assert "rules" not in str([x for x in client.get("/me/standing", headers=riya).json()["heldMedia"] if x["id"] == again])      # the uploader isn't told what it looks like
    with SessionLocal() as db: assert not db.query(M.SpamFlag).filter_by(kind="near_copy").count()      # a wrong match costs nobody anything
    assert client.post(f"/admin/media/{again}/scan", headers=admin, json={"verdict": "clean"}).json()["status"] == "clean"      # staff decide
    with SessionLocal() as db: sha = db.query(M.KV).filter_by(ns=N.NS).one().key
    assert client.delete(f"/admin/hash-blocklist/{sha}", params={"reason": "taken off in the test"}, headers=admin).status_code == 200; assert not held(up(small)["id"])      # removing needs a reason now
