"""The free download carries the watermark in the picture itself. Off by default: the label only."""
import os, subprocess
import pytest
from app import config_resolver as R, models as M, render, wm_copy as W
from app.cache import cache
from app.db import SessionLocal

pytestmark = [pytest.mark.usefixtures("dated"), pytest.mark.skipif(not render.FFMPEG or not render.FFPROBE, reason="needs ffmpeg")]
MID = "a" * 20 + f"{int((os.environ.get('PYTEST_XDIST_WORKER') or 'gw0')[2:] or 0):04d}"      # one per worker: the media folder is shared by parallel workers

@pytest.fixture
def post(client, riya, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); [monkeypatch.setitem(R.BASE["features"], k, True) for k in ("mediaDownloads", "burnedWatermark")]; cache.clear()
    path = os.path.join(render.media_dir(), MID + ".png"); subprocess.run([render.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:size=600x400", "-frames:v", "1", path], check=True)
    with SessionLocal() as db:
        db.query(M.KV).filter(M.KV.ns == W.NS).delete(); db.query(M.MediaFile).filter_by(scan_note=W.NOTE).delete(); db.merge(M.MediaFile(id=MID, owner_id="usr_riya", mime="image/png", size=1, kind="image", public=True, scan_status="clean"))
        p = M.Post(author_id="usr_riya", kind="photo", text="wm", hue=1, media=[{"url": f"/media/{MID}.png", "kind": "image"}]); db.add(p); db.commit(); pid = p.id
    client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya); yield pid
    cache.clear(); os.path.exists(path) and os.remove(path)

def get(client, h, pid): return client.get(f"/posts/{pid}/download", headers=h)
def row():
    with SessionLocal() as db: return dict(db.get(M.KV, (W.NS, MID)).value)

def test_off_the_label_only(client, admin, post, monkeypatch):
    monkeypatch.setitem(R.BASE["features"], "burnedWatermark", False); cache.clear(); r = get(client, admin, post).json(); assert r["burnedIn"] is False and MID in r["url"] and r["watermark"]

def test_made_once_and_served(client, admin, riya, post):
    r = get(client, admin, post); assert r.status_code == 409 and "being prepared" in r.json()["detail"] and "retry-after" not in r.headers and get(client, admin, post).status_code == 409
    assert W.run_pending() == 1 and W.run_pending() == 0; r = get(client, admin, post).json(); assert r["burnedIn"] is True and MID not in r["url"]
    f = client.get(r["url"]); assert f.status_code == 200 and f.headers["content-type"] == "image/jpeg" and client.get(r["url"].split("?")[0]).status_code in (401, 403, 404)      # only by its signed link
    assert MID in get(client, riya, post).json()["url"]      # the author's own media: as it is
    with SessionLocal() as db: assert db.get(M.Post, post).media == [{"url": f"/media/{MID}.png", "kind": "image"}]

def test_a_new_name_makes_a_new_copy(client, admin, post):
    get(client, admin, post); W.run_pending(); old = row()["url"].split("/")[-1]
    with SessionLocal() as db: r = db.get(M.KV, (W.NS, MID)); r.value = {**r.value, "text": "@before · VibeLoop"}; db.commit()
    assert "being prepared" in get(client, admin, post).json()["detail"] and not os.path.exists(os.path.join(render.media_dir(), old)); W.run_pending(); assert get(client, admin, post).json()["burnedIn"]

def test_a_broken_file_stops_after_three_tries(client, admin, post):
    get(client, admin, post); open(os.path.join(render.media_dir(), MID + ".png"), "w").close()
    assert W.run_pending(5) == 3 and row()["status"] == "failed" and get(client, admin, post).status_code == 409

def test_unused_copies_go_after_7_days(client, admin, post):
    get(client, admin, post); W.run_pending(); f = os.path.join(render.media_dir(), row()["url"].split("/")[-1]); assert W.sweep() == 0 and os.path.exists(f)
    with SessionLocal() as db: r = db.get(M.KV, (W.NS, MID)); r.value = {**r.value, "at": 1}; db.commit()
    assert W.sweep() == 1 and not os.path.exists(f)

def set_original(status):
    with SessionLocal() as db:
        f = db.get(M.MediaFile, MID)
        if status: f.scan_status = status
        else: db.delete(f)
        db.commit()

def test_a_blocked_original_takes_its_copy_with_it(client, admin, post):
    get(client, admin, post); W.run_pending(); f = os.path.join(render.media_dir(), row()["url"].split("/")[-1]); assert get(client, admin, post).status_code == 200
    set_original("blocked"); assert get(client, admin, post).status_code == 409 and not os.path.exists(f)

def test_blocked_while_it_is_made(client, admin, post, monkeypatch):
    get(client, admin, post); real = W.burn
    def burn(*a): real(*a); set_original("blocked")
    monkeypatch.setattr(W, "burn", burn); W.run_pending(5); assert not row().get("url")
    with SessionLocal() as db: assert db.query(M.MediaFile).filter_by(scan_note=W.NOTE).count() == 0

@pytest.mark.parametrize("status", ["blocked", None])
def test_the_clean_up_takes_it_when_the_original_is_blocked_or_gone(client, admin, post, status):
    get(client, admin, post); W.run_pending(); f = os.path.join(render.media_dir(), row()["url"].split("/")[-1]); set_original(status); assert W.sweep() == 1 and not os.path.exists(f)

def test_a_copy_takes_none_of_the_authors_space(client, admin, post):
    from app.transfer_limits import caps
    def used():
        with SessionLocal() as db: return caps(db, db.get(M.User, "usr_riya"))["used"]
    before = used(); get(client, admin, post); W.run_pending(); assert row()["status"] == "done" and used() == before
