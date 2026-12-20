"""R142: the Studio FFmpeg engine. Runs only where STUDIO_FFMPEG points at a binary (the owner's LGPL build); skipped elsewhere."""
import os, subprocess
import pytest
from app import models as M, studio_jobs as SJ, studio_ffmpeg as SF
from app.config_resolver import BASE
from app.db import SessionLocal

FF = os.environ.get("STUDIO_FFMPEG") or os.path.expanduser("~/Desktop/vibeloop/models/ffmpeg-lgpl/bin/ffmpeg")
pytestmark = pytest.mark.skipif(not os.path.isfile(FF), reason="no FFmpeg binary here")


@pytest.fixture(autouse=True)
def engine(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    monkeypatch.setenv("STUDIO_FFMPEG", FF); SF.encoders.cache_clear()
    monkeypatch.setitem(BASE["features"], "studioJobs", True); monkeypatch.setitem(BASE, "exports", {"hdPaid": False, "uhdPaid": False})
    monkeypatch.setitem(SJ.ENGINE, "fn", SF.run); monkeypatch.setitem(SJ.ENGINE, "name", "ffmpeg"); cache.clear()


def clip(sec=4):
    from app.render import media_dir
    mid = M.nid("m")[:20].replace("_", ""); path = os.path.join(media_dir(), f"{mid}.mp4")
    subprocess.run([FF, "-hide_banner", "-y", "-f", "lavfi", "-i", f"testsrc=size=640x360:rate=25:duration={sec}", "-f", "lavfi", "-i", f"sine=duration={sec}",
                    "-c:v", "mpeg4", "-c:a", "aac", "-shortest", path], capture_output=True, check=True, timeout=60)
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime="video/mp4", size=os.path.getsize(path), kind="video", duration_sec=sec, public=False, scan_status="clean")); db.commit()
    return f"/media/{mid}.mp4"


def test_formats_come_from_the_binary():
    assert SF.can_make("mp4", "video") and SF.can_make("aac", "audio") and SF.can_make("wav", "audio")
    assert not SF.can_make("webm", "video")                      # no VP8/VP9 encoder in the LGPL build
    if "libmp3lame" not in SF.encoders(FF): assert not SF.can_make("mp3", "audio")


def test_export_cut_and_convert_make_real_files(client, riya):
    src = clip()
    jobs = [client.post("/studio/jobs", headers=riya, json=b).json()["id"] for b in (
        {"type": "export", "src": src, "quality": "480p", "format": "mp4"},
        {"type": "cut_video", "src": src, "start": 1, "end": 3, "format": "mp4", "quality": "480p"},
        {"type": "convert_audio", "src": src, "format": "aac", "bitrate": 128})]
    assert client.post("/studio/jobs", headers=riya, json={"type": "export", "src": src, "quality": "480p", "format": "webm"}).status_code == 400
    with SessionLocal() as db: SJ.run_once(db, limit=10)
    from app.render import media_dir
    for jid in jobs:
        j = client.get(f"/studio/jobs/{jid}", headers=riya).json(); assert j["status"] == "done", j
        out = os.path.join(media_dir(), j["out"].split("/")[-1]); assert os.path.getsize(out) > 1000
        with SessionLocal() as db: mf = db.get(M.MediaFile, j["out"][7:].split(".")[0]); assert mf.owner_id == "usr_riya" and not mf.public
    probe = subprocess.run([os.path.join(os.path.dirname(FF), "ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                            os.path.join(media_dir(), client.get(f"/studio/jobs/{jobs[1]}", headers=riya).json()["out"].split("/")[-1])], capture_output=True, text=True).stdout
    assert 1.5 <= float(probe.strip()) <= 2.6                         # the cut is the asked 2 seconds
    for jid in jobs[:2]:      # Creative Studio (owner 19 Dec): the sound must still be in the exported and the cut video
        f = os.path.join(media_dir(), client.get(f"/studio/jobs/{jid}", headers=riya).json()["out"].split("/")[-1])
        a = subprocess.run([os.path.join(os.path.dirname(FF), "ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", f], capture_output=True, text=True).stdout
        assert "audio" in a, f"no sound in {jid}"


def test_a_playlist_dressed_as_a_video_is_never_followed():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        real = os.path.join(d, "other.ts"); bad = os.path.join(d, "x.mp4"); out = os.path.join(d, "out.mp4")
        subprocess.run([FF, "-hide_banner", "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=25:duration=1", "-c:v", "mpeg4", "-f", "mpegts", real], capture_output=True, check=True, timeout=60)
        open(bad, "w").write(f"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\n{real}\n#EXT-X-ENDLIST\n")
        job = {"type": "export", "params": {"format": "mp4", "quality": "480p"}}
        r = subprocess.run(SF._cmd(FF, bad, out, job), capture_output=True, text=True, timeout=60)
        assert r.returncode != 0 and not (os.path.exists(out) and os.path.getsize(out)), r.stderr[-300:]


def _made(client, riya, body):
    from app.render import media_dir
    r = client.post("/studio/jobs", headers=riya, json=body); assert r.status_code == 200, r.text
    with SessionLocal() as db: SJ.run_once(db, limit=10)
    j = client.get(f"/studio/jobs/{r.json()['id']}", headers=riya).json(); assert j["status"] == "done", j
    with SessionLocal() as db: assert body["type"] == "photos" or db.get(M.MediaFile, j["out"][7:].split(".")[0]).duration_sec or not __import__("shutil").which("ffprobe")
    return os.path.join(media_dir(), j["out"].split("/")[-1])


def _corner(path, sec=0.5):
    """The colours of the bottom right corner of one picture."""
    return subprocess.run([FF, "-v", "error", "-ss", str(sec), "-i", path, "-frames:v", "1", "-vf", "crop=iw/4:ih/8:iw-iw/4:ih-ih/8,format=rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True, timeout=60).stdout


def test_the_watermark_people_are_told_about_is_in_the_picture(client, riya):
    from app import entitlements as EN
    src = clip(); body = {"type": "export", "src": src, "quality": "480p", "format": "mp4"}
    marked = _corner(_made(client, riya, body))
    with SessionLocal() as db: EN.grant(db, "usr_riya", "watermark_free", "o1", None, "purchase"); db.commit()
    plain = _corner(_made(client, riya, {**body, "watermark": "none"})); real = _corner(os.path.join(__import__("app.render", fromlist=["x"]).media_dir(), src.split("/")[-1]))
    off = lambda a: sum(abs(x - y) for x, y in zip(a, real)) / len(real)
    assert len(marked) == len(plain) == len(real) and off(marked) > 4 * max(off(plain), 0.5)


def test_a_part_is_taken_out_and_the_rest_moves_up(client, riya):
    out = _made(client, riya, {"type": "cut_video", "src": clip(), "start": 1, "end": 3, "cut": "remove", "format": "mp4"})
    d = float(subprocess.run([os.path.join(os.path.dirname(FF), "ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out], capture_output=True, text=True).stdout)
    assert 1.7 <= d <= 2.3                                            # 4 seconds without 2


def test_silent_parts_are_cut_and_no_silence_is_said_at_once(client, riya):
    from app.render import media_dir
    src = clip(); path = os.path.join(media_dir(), src.split("/")[-1])
    r = client.post("/studio/jobs", headers=riya, json={"type": "cut_video", "src": src, "cut": "silence", "format": "mp4"}); assert r.status_code == 200, r.text
    with SessionLocal() as db: SJ.run_once(db, limit=10)
    j = client.get(f"/studio/jobs/{r.json()['id']}", headers=riya).json(); assert (j["status"], j["error"]) == ("failed", "No silent parts were found.")
    subprocess.run([FF, "-y", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=6", "-f", "lavfi", "-i", "aevalsrc='if(between(t,2,4),0,0.4*sin(2000*t))':d=6:s=44100", "-c:v", "mpeg4", "-c:a", "aac", path], capture_output=True, check=True, timeout=60)
    out = _made(client, riya, {"type": "cut_video", "src": src, "cut": "silence", "format": "mp4"})
    d = float(subprocess.run([os.path.join(os.path.dirname(FF), "ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out], capture_output=True, text=True).stdout)
    assert 4.0 <= d <= 4.6                                            # 6 seconds without 2, a little quiet left on both sides


def test_photos_come_out_of_a_video(client, riya):
    from PIL import Image
    src = clip()
    for f, kind in (("jpg", "JPEG"), ("png", "PNG")):
        with Image.open(_made(client, riya, {"type": "photos", "src": src, "start": 1, "format": f})) as i: assert (i.size, i.format) == ((640, 360), kind)
