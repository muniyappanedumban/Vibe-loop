"""R49 automatic edit suggestions: OFF; author only; FFmpeg output parsed into cuts/splits; usage counted only after a finished job; a monthly
limit (free 0 by default) refuses before any work."""
import shutil, subprocess
import pytest
from app import config
from app.config_resolver import BASE
from app.video_ops import parse_silences, parse_scenes, silence_cmd


def test_parsers():
    err = "[silencedetect @ 0x1] silence_start: 1.2\n[silencedetect @ 0x1] silence_end: 2.5 | silence_duration: 1.3\nsilence_start: 4\nsilence_end: 4.2"
    assert parse_silences(err, 0.6) == [{"at": 1.2, "until": 2.5}]                     # the 0.2 s pause is too short
    assert parse_scenes("n:0 pts:12 pts_time:3.5 x\nn:1 pts_time:1.25 y") == [1.25, 3.5]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg isn't installed here")
def test_real_ffmpeg_finds_a_pause(tmp_path):
    f = str(tmp_path / "a.wav")
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-filter_complex",
                    "[1]atrim=duration=1.5[s];[0][s]concat=n=2:v=0:a=1,apad=pad_dur=0[a];[a][0]concat=n=2:v=0:a=1", "-t", "3.5", f], capture_output=True, check=True)
    r = subprocess.run(silence_cmd("ffmpeg", f, -40, 0.6), capture_output=True, text=True)
    cuts = parse_silences(r.stderr, 0.6); assert cuts and 0.8 <= cuts[0]["at"] <= 1.2


def test_off_and_the_limit(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        db.merge(M.Post(id="vo_1", author_id="usr_riya", kind="video", text="v", media_kind="video", media_url="/media/x.mp4")); db.commit()
    assert client.post("/posts/vo_1/suggest", headers=riya, json={"kind": "silence"}).status_code == 403
    monkeypatch.setitem(BASE["features"], "videoTimeline", True); monkeypatch.setitem(BASE["features"], "autoEdits", True)
    r = client.post("/posts/vo_1/suggest", headers=riya, json={"kind": "silence"}); assert r.status_code == 402 and "plan" in r.json()["detail"]     # free limit 0 by default
    L = dict(BASE.get("limits") or {}); L["autoEditMinutes"] = 10; monkeypatch.setitem(BASE, "limits", L)
    assert client.post("/posts/vo_1/suggest", headers=riya, json={"kind": "silence"}).json() == {"status": "queued"}
    u = client.get("/me/video/usage", headers=riya).json(); assert u["usedSec"] == 0 and u["heldSec"] == 1   # held, not taken, before it's done
    L["autoEditMinutes"] = 0; monkeypatch.setitem(BASE, "limits", L)
    with SessionLocal() as db:
        db.merge(M.Post(id="vo_2", author_id="usr_riya", kind="video", text="v", media_kind="video", media_url="/media/y.mp4")); db.commit()
    assert client.post("/posts/vo_2/suggest", headers=riya, json={"kind": "scenes"}).status_code == 402      # the hold counts against the limit


def test_any_error_releases_the_hold_and_a_dead_worker_is_reaped(client, riya):
    from app.db import SessionLocal
    from app import models as M, video_ops as V
    db = SessionLocal()
    try:
        u = db.query(M.User).first(); mo = V._month()
        db.merge(M.KV(ns="vusage", key=f"{u.id}:{mo}", value={"sec": 0, "held": 30})); db.commit()
        row = M.KV(ns=V.NS, key="p-err", value={"status": "running", "by": u.id, "src": "/media/x.mp4", "req": {"kind": "silence", "noiseDb": "bad"}, "held": 10, "month": mo, "started": M.now_ms()})
        db.merge(row); db.commit(); row = db.get(M.KV, (V.NS, "p-err"))
        import app.render as R; R_ff, R_po = R.FFMPEG, R.path_of
        R.FFMPEG, R.path_of = "ffmpeg", (lambda s: "/nonexistent.mp4")
        try: assert V.process(db, row) == "failed"
        finally: R.FFMPEG, R.path_of = R_ff, R_po
        assert db.get(M.KV, ("vusage", f"{u.id}:{mo}")).value["held"] == 20
        db.merge(M.KV(ns=V.NS, key="p-dead", value={"status": "running", "by": u.id, "held": 20, "month": mo, "started": M.now_ms() - V.STALE_MS - 1})); db.commit()
        assert V.reap(db) == 1
        assert db.get(M.KV, ("vusage", f"{u.id}:{mo}")).value["held"] == 0 and db.get(M.KV, (V.NS, "p-dead")).value["status"] == "failed"
    finally:
        db.query(M.KV).filter(M.KV.ns == V.NS, M.KV.key.in_(["p-err", "p-dead"])).delete(synchronize_session=False); db.commit(); db.close()


def test_a_failed_analysis_never_shows_the_server_s_files(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M, render as R, video_ops as V
    monkeypatch.setattr(R, "FFMPEG", "ffmpeg"); monkeypatch.setattr(R, "path_of", lambda s: "/srv/media/x.mp4")
    monkeypatch.setattr(V.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "/srv/media/x.mp4: Invalid data found"))
    with SessionLocal() as db:
        db.merge(M.KV(ns=V.NS, key="p-path", value={"status": "running", "by": "usr_riya", "src": "/media/x.mp4", "req": {"kind": "silence"}, "held": 0, "month": V._month()})); db.commit()
        row = db.get(M.KV, (V.NS, "p-path")); assert V.process(db, row) == "failed" and row.value["error"] == "The analysis didn't work. Try again."
