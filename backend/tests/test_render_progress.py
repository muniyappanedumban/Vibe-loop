"""R187 G7: a video export shows how far it is. FFmpeg's -progress lines are read while it works (render.run), saved on the job row
at most once a second and only rising (render._reporter), and GET /posts/{pid}/timeline gives renderProgress while it runs. Errors
still carry FFmpeg's own words; retry stays render.MAX_ATTEMPTS."""
import shutil, subprocess, tempfile, os
import pytest
from app import render, models as M
from app.db import SessionLocal

FF = shutil.which("ffmpeg")


def test_progress_lines_are_read_as_seconds():
    assert render.progress_seconds("out_time_us=2500000") == 2.5 and render.progress_seconds("out_time_ms=1000000") == 1.0
    assert render.progress_seconds("frame=12") is None and render.progress_seconds("out_time_us=N/A") is None and render.progress_seconds("") is None


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_run_reports_rising_progress_and_still_says_ffmpeg_errors(monkeypatch):
    monkeypatch.setattr(render, "FFMPEG", FF)
    d = tempfile.mkdtemp(); out = os.path.join(d, "o.mp4"); seen: list[float] = []
    render._job.progress = seen.append
    try:
        render.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:d=3:r=25", "-c:v", "libx264", "-preset", "ultrafast", out])
        assert os.path.getsize(out) > 0 and seen and seen[-1] >= 2.5 and seen == sorted(seen)
        with pytest.raises(render.FFmpegError) as e: render.run([FF, "-y", "-v", "error", "-i", os.path.join(d, "missing.mp4"), out])
        assert "missing.mp4" in str(e.value)
    finally:
        render._job.progress = None; shutil.rmtree(d, ignore_errors=True)


def test_the_reporter_saves_only_rising_progress_on_a_running_job(client):
    with SessionLocal() as db:
        db.merge(M.KV(ns="render", key="rp_1", value={"postId": "rp_1", "status": "running"})); db.commit()
    tell = render._reporter("rp_1", 10.0, every=0)
    tell(2.0); tell(1.0); tell(20.0)
    with SessionLocal() as db: assert db.get(M.KV, ("render", "rp_1")).value["progress"] == 0.99      # capped below done; never went back
    with SessionLocal() as db:
        r = db.get(M.KV, ("render", "rp_1")); r.value = {**r.value, "status": "done", "progress": 0.5}; db.commit()
    render._reporter("rp_1", 10.0, every=0)(9.0)
    with SessionLocal() as db: assert db.get(M.KV, ("render", "rp_1")).value["progress"] == 0.5        # a finished job is not touched


def test_the_timeline_says_how_far_a_running_render_is(client, riya, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "videoTimeline", True)
    with SessionLocal() as db:
        db.merge(M.Post(id="rp_p", author_id="usr_riya", kind="flick", text="v", media_kind="video", media_url="/media/rp.mp4"))
        db.merge(M.KV(ns="render", key="rp_p", value={"postId": "rp_p", "status": "running", "progress": 0.42})); db.commit()
    r = client.get("/posts/rp_p/timeline", headers=riya); assert r.status_code == 200, r.text
    assert r.json()["renderProgress"] == 0.42
    with SessionLocal() as db:
        k = db.get(M.KV, ("render", "rp_p")); k.value = {**k.value, "status": "done"}; db.commit()
    assert client.get("/posts/rp_p/timeline", headers=riya).json()["renderProgress"] is None


def test_a_silent_hung_ffmpeg_is_killed_at_the_limit(monkeypatch, tmp_path):
    """bg vibeloop8: the limit must hold even when FFmpeg prints nothing (a stalled input or a blocked filter)."""
    import time
    fake = tmp_path / "ffmpeg"; fake.write_text("#!/bin/sh\nsleep 30\n"); fake.chmod(0o755)
    monkeypatch.setattr(render, "FFMPEG", str(fake)); monkeypatch.setattr(render, "TIMEOUT_SEC", 2)
    render._job.progress = lambda s: None
    t0 = time.monotonic()
    try:
        with pytest.raises(subprocess.TimeoutExpired): render.run([str(fake), "-i", "x", "o.mp4"])
    finally: render._job.progress = None
    assert time.monotonic() - t0 < 8                                 # killed at the limit, not after the 30 s sleep
