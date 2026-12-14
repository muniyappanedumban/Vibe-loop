"""R187 G7 cancel: the author can stop their own video render. A queued one ends at once; a running one is stopped by its worker within about
a second (the progress reporter checks the cancel flag, and render.run kills FFmpeg). The post itself is never changed by a cancel."""
import os, stat, time
import pytest
from app import render, models as M
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture()
def me(client):
    from tests.conftest import login
    return login(client, "u1@demo.vibeloop.app")


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "videoTimeline", True)


def post(pid):
    with SessionLocal() as db:
        db.merge(M.Post(id=pid, author_id="usr_riya", kind="flick", text="v", media_kind="video", media_url="/media/c.mp4")); db.commit()


def job(pid, **v):
    with SessionLocal() as db:
        db.merge(M.KV(ns="render", key=pid, value={"postId": pid, **v})); db.commit()


def state(pid):
    with SessionLocal() as db:
        k = db.get(M.KV, ("render", pid)); return dict(k.value) if k else {}


def test_a_queued_render_is_cancelled_at_once_and_the_post_is_unchanged(client, riya, on):
    post("cx_q"); job("cx_q", status="queued", held=3)
    r = client.post("/posts/cx_q/timeline/render/cancel", headers=riya); assert r.status_code == 200, r.text
    assert state("cx_q")["status"] == "cancelled" and state("cx_q")["error"].startswith("Stopped.")
    with SessionLocal() as db: assert db.get(M.Post, "cx_q").edit.get("render") == "cancelled"


def test_a_running_render_gets_the_cancel_flag_and_its_worker_stops_it(client, riya, on):
    post("cx_r"); job("cx_r", status="running", progress=0.4)
    assert client.post("/posts/cx_r/timeline/render/cancel", headers=riya).status_code == 200
    assert state("cx_r")["cancel"] is True and state("cx_r")["status"] == "running"       # the worker, not the route, ends it


def test_nothing_being_made_and_someone_elses_post_are_refused(client, riya, me, on):
    post("cx_n"); job("cx_n", status="done")
    assert client.post("/posts/cx_n/timeline/render/cancel", headers=riya).status_code == 409
    assert client.post("/posts/cx_missing/timeline/render/cancel", headers=riya).status_code == 404
    post("cx_o"); job("cx_o", status="running")
    assert client.post("/posts/cx_o/timeline/render/cancel", headers=me).status_code == 404      # not theirs: not shown


def test_the_reporter_raises_when_the_author_has_cancelled(client):
    job("cx_rep", status="running", progress=0.1, cancel=True)
    tell = render._reporter("cx_rep", 10.0, every=0)
    with pytest.raises(render.RenderCancelled): tell(3.0)
    assert state("cx_rep")["progress"] == 0.1                                              # nothing more is written


def test_a_cancel_stops_a_running_ffmpeg_within_about_a_second(tmp_path, monkeypatch):
    """A stand-in FFmpeg that prints progress forever; the reporter asks to stop after its first report; run() must end at once."""
    fake = tmp_path / "ffmpeg"
    fake.write_text("#!/bin/sh\nwhile true; do echo out_time_us=1000000; sleep 0.1; done\n"); fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(render, "FFMPEG", str(fake))
    calls = []
    def stop_after_first(s):
        calls.append(s)
        raise render.RenderCancelled()
    render._job.progress = stop_after_first
    t0 = time.monotonic()
    try:
        with pytest.raises(render.RenderCancelled): render.run([str(fake), "-i", "x", "o.mp4"])
    finally: render._job.progress = None
    assert calls and time.monotonic() - t0 < 5
