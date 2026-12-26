# Video render worker: real FFmpeg trim/speed + faststart + poster, queue, admin retry, switch.
import os, shutil, subprocess, pytest
from tests.conftest import login
from tests.test_v4 import upload
from tests.test_v5 import set_features
from app import render, models as M
from app.db import SessionLocal

need_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")

def clip(tmp_path, secs=4) -> bytes:
    out = tmp_path / "src.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=15:duration={secs}", "-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out)], check=True)
    return out.read_bytes()

def video_post(client, h, data, edit=None):
    v = upload(client, h, "clip.mp4", data, durationSec=4)
    body = {"kind": "motion", "text": "render me", "mediaUrl": v["url"], **({"edit": edit} if edit else {})}
    r = client.post("/posts", headers=h, json=body); assert r.status_code == 200, r.text
    return r.json(), v["url"]

@need_ffmpeg
def test_render_applies_trim_speed_and_poster(client, riya, tmp_path):
    edit = {"trimStart": 1, "trimEnd": 3, "speed": 2, "captions": [{"text": "hi", "at": 2}]}
    p, src = video_post(client, riya, clip(tmp_path), edit)
    assert p["edit"]["render"] == "queued"
    assert client.get(f"/posts/{p['id']}/render", headers=riya).json()["status"] == "queued"
    assert render.run_pending() >= 1
    job = client.get(f"/posts/{p['id']}/render", headers=riya).json(); assert job["status"] == "done", job
    db = SessionLocal(); post = db.get(M.Post, p["id"])
    assert post.media_url != src and post.media_url.endswith(".mp4") and post.edit["rendered"] and post.edit["speed"] == 1
    assert post.edit["captions"][0]["at"] == 0.5            # (2 - 1) / 2
    assert post.media[0]["poster"].endswith(".jpg") and os.path.isfile(render.path_of(post.media[0]["poster"]))
    out = db.get(M.MediaFile, post.media_url.split("/")[-1].split(".")[0]); db.close()
    assert out.public and out.duration_sec and 0.8 <= out.duration_sec <= 1.3   # 2 s window at 2× ≈ 1 s
    assert client.get(post.media_url).status_code == 200

def test_render_skipped_without_ffmpeg(client, riya, monkeypatch):
    from tests.test_hush_media import MP4
    monkeypatch.setattr(render, "FFMPEG", None)
    p, _ = video_post(client, riya, MP4)
    render.run_pending()
    j = client.get(f"/posts/{p['id']}/render", headers=riya).json(); assert j["status"] == "skipped" and "ffmpeg" in j["error"]

def test_admin_queue_retry_and_switch(client, riya, admin, monkeypatch):
    from tests.test_hush_media import MP4
    monkeypatch.setattr(render, "FFMPEG", None)
    p, _ = video_post(client, riya, MP4); render.run_pending()
    assert client.get("/admin/render", headers=riya).status_code == 403
    q = client.get("/admin/render", headers=admin).json(); assert q["counts"].get("skipped", 0) >= 1
    assert client.post(f"/admin/render/{p['id']}/retry", headers=admin).json()["status"] == "queued"
    assert client.get(f"/posts/{p['id']}/render", headers=login(client, "u1@demo.vibeloop.app")).status_code == 404  # author only
    set_features(client, admin, videoRender=False)
    p2, _ = video_post(client, riya, MP4)
    assert client.get(f"/posts/{p2['id']}/render", headers=riya).json()["status"] == "none"

def test_cover_frame_mapping_and_validation(client, riya):
    # #366 thumbnail picker: source seconds → rendered clip seconds (after trim + speed)
    assert render.cover_at({}) == 0.3
    assert render.cover_at({"coverAt": 3, "trimStart": 1, "speed": 2}) == 1.0
    assert render.poster_cmd("a.mp4", "b.jpg", 1.25)[5] == "1.250"
    from tests.test_hush_media import MP4
    v = upload(client, riya, "clip.mp4", MP4, durationSec=4)
    bad = client.post("/posts", headers=riya, json={"kind": "motion", "text": "x", "mediaUrl": v["url"], "edit": {"trimStart": 1, "trimEnd": 2, "coverAt": 3}})
    assert bad.status_code == 422


@need_ffmpeg
def test_choose_cover_frame(client, riya, admin, tmp_path):
    """CAT10K M051.A02: the author picks the poster frame; others can't; time is clamped to the clip."""
    p, _ = video_post(client, riya, clip(tmp_path))
    assert client.post(f"/posts/{p['id']}/cover", headers=admin, json={"at": 1}).status_code == 404
    r = client.post(f"/posts/{p['id']}/cover", headers=riya, json={"at": 99}); assert r.status_code == 200, r.text
    assert r.json()["at"] <= 4 and r.json()["poster"].endswith(".jpg") and client.get(r.json()["poster"]).status_code == 200
    db = SessionLocal(); post = db.get(M.Post, p["id"]); assert post.media[0]["poster"] == r.json()["poster"]; post.audience = "circle"; db.commit(); db.close()
    r = client.post(f"/posts/{p['id']}/cover", headers=riya, json={"at": 1}).json()      # for some people only: the new cover opens by the author's link, not by its address
    assert client.get(r["poster"]).status_code == 404 and client.get(r["view"][r["poster"]]).status_code == 200
