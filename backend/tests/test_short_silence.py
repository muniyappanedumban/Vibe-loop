"""Under 3 seconds with no sound at all: the loudness step gave numbers that are none and the film was never made. Real films of drawn pictures; a film that has sound stays exactly as it was."""
import os, subprocess
import pytest
from app import cutroom as C, media_helpers as MH, studio_jobs as SJ
from app.db import SessionLocal
from app.render import media_dir
from tests.test_studio_project import FF, engine, make, put, real, save, video  # noqa: F401

PLAIN = "loudnorm=I=-14:TP=-1.5:LRA=11"
def photo(): return put("image", "png", "image/png", ["-f", "lavfi", "-i", "color=c=navy:s=320x400", "-frames:v", "1"])
def path(url): return os.path.join(media_dir(), url[7:].split("?")[0])
def heard(p): r = subprocess.run([FF, "-v", "error", "-i", p, "-vn", "-c:a", "pcm_s16le", "-f", "md5", "-"], capture_output=True, text=True); assert r.returncode == 0 and r.stdout, r.stderr; return r.stdout
def film(client, h, clip, name="proj_quiet1"):
    j = make(client, h, save(client, h, {"clips": [clip]}, name)).json()
    with SessionLocal() as db: SJ.run_once(db)
    r = client.get(f"/studio/jobs/{j['id']}", headers=h).json(); assert r["status"] == "done", r; return path(r["out"])


@real
@pytest.mark.parametrize("sec", [1, 2])
def test_a_short_film_of_a_silent_photo_is_made(client, riya, sec):
    p = film(client, riya, {"url": photo(), "kind": "photo", "end": sec}); assert abs(C.seconds(p) - sec) < 0.15
    r = subprocess.run([FF, "-hide_banner", "-i", p, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr; assert float(r.split("max_volume:")[1].split("dB")[0]) < -80


@real
@pytest.mark.parametrize("sec", [2, 5])
def test_a_film_with_sound_is_as_loud_as_before(client, riya, monkeypatch, sec):
    src = video(6); new = heard(film(client, riya, {"url": src, "end": sec}, "proj_loud1")); monkeypatch.setattr(C, "LOUDNORM", PLAIN); assert heard(film(client, riya, {"url": src, "end": sec}, "proj_loud2")) == new


@real
def test_joined_clips_and_posts_too(tmp_path, monkeypatch):
    """Cutroom's mix and the loudness of a post use the same step."""
    quiet, loud = path(video(2, sound=False)), path(video(2)); hush = str(tmp_path / "q.wav"); subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "2", hush], check=True)
    def run(src, aud, out, voice=hush): return subprocess.run([FF, *C.build_cmd([(src, 0, 2, aud)], str(tmp_path / out), 1.0, mix={"voice": {"path": voice, "volume": 1.0}, "keepOriginal": True})[1:]], capture_output=True, text=True)
    r = run(quiet, False, "a.mp4"); assert r.returncode == 0, r.stderr
    r = run(loud, True, "b.mp4"); assert r.returncode == 0, r.stderr; new = heard(str(tmp_path / "b.mp4"))
    ff = lambda: subprocess.run([FF, "-v", "error", "-y", "-i", hush, "-af", ",".join(MH.audio_filters({"loudness": "auto"})), "-c:a", "aac", str(tmp_path / "c.m4a")], capture_output=True, text=True); assert ff().returncode == 0
    monkeypatch.setattr(C, "LOUDNORM", PLAIN); assert run(loud, True, "d.mp4").returncode == 0 and heard(str(tmp_path / "d.mp4")) == new
    assert run(quiet, False, "e.mp4").returncode != 0 and ff().returncode != 0, "without the repair both stop"
