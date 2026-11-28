"""#299 Cutroom music + voice-over mixing: switch off by default, rights-cleared library music only, ducked + loudness-normalised."""
import os, shutil, subprocess, tempfile, time, pytest
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_cutroom import clip
from app import cutroom, models as M
from app.db import SessionLocal

FF = shutil.which("ffmpeg")

def audio(client, h, freq, sec=5):
    fd, p = tempfile.mkstemp(suffix=".m4a"); os.close(fd)
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={sec}", "-c:a", "aac", p], check=True)
    r = upload(client, h, "a.m4a", open(p, "rb").read()); os.remove(p); return r

def wait(client, h, jid):
    for _ in range(160):
        s = client.get(f"/cutroom/jobs/{jid}", headers=h).json()
        if s["status"] in ("done", "failed", "skipped"): return s
        time.sleep(0.5)
    return s

def test_graph_ducks_and_normalises():
    parts, out = cutroom.mix_graph("[ac]", 2, (0.5, 1.0), 1.0, True, True)
    g = ";".join(parts)
    assert "sidechaincompress" in g and "loudnorm=I=-14" in g and "amix=inputs=3" in g and out == "[mixo]"
    parts, _ = cutroom.mix_graph("[ac]", 2, None, 1.0, False, True)
    assert "amix" not in ";".join(parts) and "loudnorm" in ";".join(parts)  # voice only

@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_mix_switch_rights_and_render(client, riya, admin):
    set_features(client, admin, videoRender=True)
    a = upload(client, riya, "a.mp4", clip(2, True), durationSec=2); b = upload(client, riya, "b.mp4", clip(2, False), durationSec=2)
    vo = audio(client, riya, 440, 3)
    body = {"clips": [{"mediaUrl": a["url"]}, {"mediaUrl": b["url"]}], "voiceOver": {"mediaUrl": vo["url"]}}
    assert client.post("/cutroom/jobs", headers=riya, json=body).status_code == 403  # off by default
    set_features(client, admin, videoRender=True, cutroomMix=True)
    # library sound must be rights-cleared when the registry is enforced; someone else's original is refused
    from app.models_sounds import Sound
    other = audio(client, admin, 330)
    db = SessionLocal()
    try:
        db.add(Sound(id="snd_t_other", title="x", url=other["url"], source="original", created_by="usr_admin")); db.commit()
    finally: db.close()
    assert client.post("/cutroom/jobs", headers=riya, json={**body, "music": {"soundId": "snd_t_other"}}).status_code == 400
    mine = audio(client, riya, 660)
    j = client.post("/cutroom/jobs", headers=riya, json={**body, "music": {"mediaUrl": mine["url"], "volume": 0.4, "startSec": 0.5}})
    assert j.status_code == 200, j.text
    s = wait(client, riya, j.json()["id"]); assert s["status"] == "done", s
    assert client.post("/cutroom/jobs", headers=riya, json={**body, "audio": {"mediaUrl": mine["url"]}, "music": {"mediaUrl": mine["url"]}}).status_code == 400
