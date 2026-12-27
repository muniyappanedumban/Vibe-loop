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


def test_a_ladder_made_by_another_server_is_served_from_the_bucket(client, riya, admin, tmp_path, monkeypatch):
    """Several servers (27 Dec): with HLS_IN_BUCKET=1 the ladder goes to the bucket, master last; a server whose disk has none takes the file from there once."""
    from app import storage
    from app.config_resolver import BASE
    class Bucket:
        def __init__(self): self.d = {}; self.order = []
        def upload_file(self, path, bucket, key, ExtraArgs=None): self.d[key] = open(path, "rb").read(); self.order.append(key)
        def download_file(self, bucket, key, path):
            if key not in self.d: raise RuntimeError("Not Found 404")
            open(path, "wb").write(self.d[key])
    monkeypatch.setitem(BASE["features"], "hlsRenditions", True); monkeypatch.setattr(hls.render, "media_dir", lambda: str(tmp_path))
    url = upload(client, riya, "v.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\0" * 64)["url"]; make_public(url); mid = url.split("/")[-1].split(".")[0]
    b = Bucket(); monkeypatch.setenv("HLS_IN_BUCKET", "1"); monkeypatch.setenv("MEDIA_BACKEND", "s3"); monkeypatch.setenv("S3_BUCKET", "t"); monkeypatch.setattr(storage, "client", lambda: b)      # after the upload: the file itself stays on disk here
    out = hls.hls_dir(mid); os.makedirs(out); open(os.path.join(out, "360.m3u8"), "w").write("#EXTM3U\n"); open(os.path.join(out, "360_00001.ts"), "wb").write(b"\x47" * 188); open(os.path.join(out, "master.m3u8"), "w").write("#EXTM3U\n")
    assert hls._to_bucket(mid, out) == 3 and b.order[-1] == f"hls/{mid}/master.m3u8" and set(b.d) == {f"hls/{mid}/360.m3u8", f"hls/{mid}/360_00001.ts", f"hls/{mid}/master.m3u8"}
    with SessionLocal() as db: db.merge(M.KV(ns=hls.NS, key=mid, value={"status": "done", "renditions": ["360p"]})); db.commit()
    shutil.rmtree(out)      # this server never made it
    r = client.get(f"/hls/{mid}/360_00001.ts"); assert r.status_code == 200 and r.content == b"\x47" * 188 and os.path.isfile(os.path.join(out, "360_00001.ts"))
    assert client.get(f"/hls/{mid}/480.m3u8").status_code == 404      # not in the bucket either
