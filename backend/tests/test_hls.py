import os
# HLS renditions (EM-18-020 / EM-13-054): owner-only request, no upscaling, master written last, served only while public.
import shutil, subprocess, pytest
from tests.test_v4 import upload
from tests.conftest import login
from app import hls, models as M
from app.config_resolver import BASE
from app.db import SessionLocal

need_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")

def clip(tmp_path, size="640x360", secs=3) -> bytes:
    out = tmp_path / "src.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size={size}:rate=15:duration={secs}", "-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out)], check=True)
    return out.read_bytes()

def make_public(url):
    db = SessionLocal(); m = db.get(M.MediaFile, url.split("/")[-1].split(".")[0]); m.public = True; db.commit(); db.close()

def test_ladder_never_upscales():
    assert [r[0] for r in hls.ladder_for(360)] == [240, 360]
    assert [r[0] for r in hls.ladder_for(1080)] == [240, 360, 480, 720, 1080]
    assert hls.ladder_for(181)[0][0] == 180

def test_switch_off_by_default(client, riya):
    assert client.post("/media/hls", headers=riya, json={"url": "/media/abcdef1234.mp4"}).status_code == 404

@need_ffmpeg
def test_hls_build_and_serve(client, riya, admin, tmp_path, monkeypatch):
    monkeypatch.setitem(BASE["features"], "hlsRenditions", True)
    v = upload(client, riya, "clip.mp4", clip(tmp_path), durationSec=3); make_public(v["url"])
    assert client.post("/media/hls", headers=admin, json={"url": v["url"]}).status_code == 404       # not the owner
    started = []
    monkeypatch.setattr(hls.threading, "Thread", lambda target, args, daemon: type("T", (), {"start": lambda self: started.append(args)})())
    r = client.post("/media/hls", headers=riya, json={"url": v["url"]}); assert r.status_code == 200 and r.json()["status"] == "queued"
    hls.build(*started[0])
    s = client.get(f"/media/hls/{r.json()['id']}").json()
    assert s["status"] == "done" and s["renditions"] == ["240p", "360p"], s
    m = client.get(s["master"]); assert m.status_code == 200 and "RESOLUTION=640x360" in m.text and "240.m3u8" in m.text
    pl = client.get(s["playlists"]["240p"]).text; seg = [x for x in pl.splitlines() if x.endswith(".ts")][0]
    assert client.get(f"/hls/{s['id']}/{seg}").headers["content-type"] == "video/mp2t"
    a = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", os.path.join(hls.hls_dir(s["id"]), seg)], capture_output=True, text=True).stdout
    assert "audio" in a, "published video lost its sound"      # Creative Studio (owner 19 Dec): sound kept on the publish path
    assert client.get(f"/hls/{s['id']}/..%2Fsecret.ts").status_code == 404
    db = SessionLocal(); db.get(M.MediaFile, s["id"]).public = False; db.commit(); db.close()      # made private again → gone
    assert client.get(s["master"]).status_code == 404
