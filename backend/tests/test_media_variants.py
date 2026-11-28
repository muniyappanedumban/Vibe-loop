"""§4 media variants (vlq #339): burned-in watermark copy, private UHD original, public display copy, downloads use them."""
import os, secrets, shutil, subprocess
import pytest
from app.db import SessionLocal
from app import models as M, media_variants as MV
from app.routes_media import MEDIA_DIR

pytestmark = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not installed")


def _media(kind: str, w: int, h: int) -> str:
    os.makedirs(MEDIA_DIR, exist_ok=True)
    mid = secrets.token_hex(12); ext, mime = ("jpg", "image/jpeg") if kind == "image" else ("mp4", "video/mp4")
    path = os.path.join(MEDIA_DIR, f"{mid}.{ext}")
    src = ["-f", "lavfi", "-i", f"color=c=0x3355aa:s={w}x{h}:d=1"] + (["-frames:v", "1"] if kind == "image" else ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-t", "1"])
    subprocess.run(["ffmpeg", "-y", "-v", "error", *src, path], check=True, timeout=60)
    db = SessionLocal(); db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime=mime, size=os.path.getsize(path), kind=kind, public=True, scan_status="clean")); db.commit(); db.close()
    return f"/media/{mid}.{ext}"

def _post(items):
    db = SessionLocal(); p = M.Post(author_id="usr_riya", kind="photo", text="variants", media=items, media_url=items[0]["url"]); db.add(p); db.commit(); pid = p.id; db.close(); return pid

def _on(client, admin):
    assert client.put("/admin/config/base", json={"features": {"mediaDownloads": True}}, headers=admin).status_code in (200, 201)

def _size(url: str) -> tuple[int, int]:
    return MV._probe(os.path.join(MEDIA_DIR, url.split("/")[-1]))

def _bottom_right_pixel(url: str):
    from PIL import Image
    im = Image.open(os.path.join(MEDIA_DIR, url.split("/")[-1])).convert("RGB"); w, h = im.size
    return im.getpixel((w - 30, h - 20)), im.getpixel((10, 10))


def test_uhd_photo_gets_private_original_display_copy_and_burned_watermark(client, admin, riya):
    _on(client, admin)
    orig = _media("image", 2000, 2400); pid = _post([{"url": orig, "kind": "image"}])
    assert client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya).status_code == 200
    assert MV.run_pending() == 1
    db = SessionLocal(); p = db.get(M.Post, pid); m = p.media[0]; job = db.get(M.KV, (MV.NS, pid)).value; db.close()
    assert job["status"] == "done"
    assert m["orig"] == orig and m["uhd"] == orig and m["url"] != orig and m["wm"]
    assert _size(m["url"])[1] == 1280 and _size(m["wm"])[1] == 1280            # public + watermarked copies are display size
    corner, plain = _bottom_right_pixel(m["wm"])
    assert corner != plain                                                      # the label is IN the pixels
    name = orig.split("/")[-1]
    assert client.get(orig).status_code == 404                                  # private original: not from the public URL
    assert client.get(m["url"]).status_code == 200                              # the public Drop still shows
    r = client.get(f"/posts/{pid}/download", headers=admin).json()              # free download = burned-in copy
    assert r["burnedIn"] is True and r["watermark"] is None and r["url"].startswith(m["wm"] + "?exp=")
    assert client.get(f"/posts/{pid}/download?quality=uhd", headers=admin).status_code == 402   # UHD is paid
    own = client.get(f"/posts/{pid}/download?quality=uhd", headers=riya).json()                  # the author can take their original
    assert own["url"].startswith(orig + "?exp=") and client.get(own["url"]).status_code == 200    # signed link opens it
    assert client.get(f"/media/{name}", headers=riya).status_code == 200                           # and the owner can, signed in


def test_small_video_gets_watermark_copy_only(client, admin, riya):
    _on(client, admin)
    v = _media("video", 640, 360); pid = _post([{"url": v, "kind": "video"}])
    client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya)
    assert MV.run_pending() == 1
    db = SessionLocal(); m = db.get(M.Post, pid).media[0]; db.close()
    assert m["url"] == v and "uhd" not in m and "orig" not in m and m["wm"].endswith(".mp4")
    assert _size(m["wm"]) == (640, 360)
    assert client.get(v).status_code == 200                                     # not UHD: nothing is made private


def test_watermark_free_refused_until_variant_exists(client, admin, riya):
    _on(client, admin)
    img = _media("image", 800, 600); pid = _post([{"url": img, "kind": "image"}])
    client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya)
    db = SessionLocal(); MediaUser = db.get(M.User, "u4"); db.close()
    from app import media_rights as MR
    db = SessionLocal(); MR.grant(db, "usr_admin", f"{pid}:0", "clean", "ord_test"); db.commit(); db.close()
    assert client.get(f"/posts/{pid}/download?clean=1", headers=admin).status_code == 409   # paid, but no watermarked copy yet
    MV.run_pending()
    r = client.get(f"/posts/{pid}/download?clean=1", headers=admin).json()
    assert r["watermark"] is None and r["burnedIn"] is False and r["url"].startswith(img + "?exp=")


def test_rerun_is_idempotent_and_hidden_post_dropped(client, admin, riya):
    _on(client, admin)
    img = _media("image", 800, 600); pid = _post([{"url": img, "kind": "image"}])
    client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya); MV.run_pending()
    db = SessionLocal(); first = db.get(M.Post, pid).media[0]["wm"]; db.close()
    client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya); MV.run_pending()
    db = SessionLocal(); assert db.get(M.Post, pid).media[0]["wm"] == first; p = db.get(M.Post, pid); p.hidden = True; db.commit(); db.close()
    client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya); MV.run_pending()
    db = SessionLocal(); assert db.get(M.KV, (MV.NS, pid)).value["status"] == "dropped"; db.close()
