# Side-by-side Drops (EM-13-052): real FFmpeg join, author opt-out, owner-only job, switch off by default.
import shutil, subprocess, pytest
from tests.test_v4 import upload
from tests.conftest import login
from app import duet
from app.config_resolver import BASE

need_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")

def clip(tmp_path, name, size="320x240"):
    out = tmp_path / name
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size={size}:rate=15:duration=3", "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out)], check=True)
    return out.read_bytes()

def test_off_by_default(client, riya):
    assert client.post("/posts/x/duet", headers=riya, json={"mediaUrl": "/media/a.mp4"}).status_code == 404

@need_ffmpeg
def test_duet_join_and_permission(client, riya, admin, tmp_path, monkeypatch):
    monkeypatch.setitem(BASE["features"], "duets", True)
    v = upload(client, riya, "orig.mp4", clip(tmp_path, "a.mp4"), durationSec=3)
    p = client.post("/posts", headers=riya, json={"kind": "motion", "text": "dance with me", "mediaUrl": v["url"]}).json()
    mine = upload(client, admin, "me.mp4", clip(tmp_path, "b.mp4", "240x320"), durationSec=3)
    started = []
    monkeypatch.setattr(duet.threading, "Thread", lambda target, args, daemon: type("T", (), {"start": lambda self: started.append(args)})())
    client.put("/me/duet-permission", headers=riya, json={"allow": False})
    assert client.post(f"/posts/{p['id']}/duet", headers=admin, json={"mediaUrl": mine["url"]}).status_code == 403
    client.put("/me/duet-permission", headers=riya, json={"allow": True})
    assert client.post(f"/posts/{p['id']}/duet", headers=admin, json={"mediaUrl": v["url"]}).status_code == 400   # not your upload
    r = client.post(f"/posts/{p['id']}/duet", headers=admin, json={"mediaUrl": mine["url"]}); assert r.status_code == 200, r.text
    assert r.json()["credit"].startswith("Duet with @")
    duet.run(*started[0])
    s = client.get(f"/duets/{r.json()['id']}", headers=admin).json(); assert s["status"] == "done", s
    assert client.get(f"/duets/{r.json()['id']}", headers=riya).status_code == 404
    from app import render
    path = render.path_of(s["url"]); w, h = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip().split(",")
    assert int(h) == 720 and int(w) > 720   # two clips side by side at 720p
