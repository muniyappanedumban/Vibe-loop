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


def test_fades_and_own_volume():
    assert cutroom.fades(0, 10) == ""
    assert cutroom.fades(2, 10) == ",afade=t=in:d=2,afade=t=out:st=8:d=2"
    assert cutroom.fades(5, 4) == ",afade=t=in:d=2.0,afade=t=out:st=2.0:d=2.0"      # short music: half each
    assert cutroom.fades(2, None) == ",afade=t=in:d=2"
    g = ";".join(cutroom.mix_graph("[ac]", 2, (0.5, 0), None, True, True, cutroom.fades(2, 10), 0.3)[0])
    assert "volume=0.5,afade=t=in" in g and "[ac]volume=0.3[own]" in g and "[own][mu]amix=inputs=2:duration=first" in g

def level(path, at, sec):
    out = subprocess.run([FF, "-hide_banner", "-ss", str(at), "-t", str(sec), "-i", path, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(out.split("mean_volume:")[1].split("dB")[0])

@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_short_music_never_cuts_the_video_and_fades(client, riya, admin, tmp_path):
    """The video keeps its whole length when only a short sound is kept, and the music is softer at its start."""
    vids = []
    for i in range(2):
        p = tmp_path / f"{i}.mp4"; p.write_bytes(clip(4, False)); vids.append(str(p))
    song = str(tmp_path / "s.m4a"); subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=5", "-c:a", "aac", song], check=True)
    ins = [(v, 0.0, 4.0, False) for v in vids]
    for mix, audio_ in (({"music": {"path": song, "volume": 1.0, "startSec": 0}, "voice": None, "keepOriginal": False, "duck": True, "fade": cutroom.fades(2, 5)}, None), (None, (song, 1.0, False))):
        out = str(tmp_path / "o.mp4"); subprocess.run(cutroom.build_cmd(ins, out, 1.0, audio_, mix), check=True, timeout=120)
        assert 7.5 < cutroom.seconds(out) < 8.6
        if mix: assert level(out, 0, 0.3) < level(out, 2.2, 0.3) - 6
    voice = str(tmp_path / "v.m4a"); subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1", "-c:a", "aac", voice], check=True)
    mix = {"music": {"path": song, "volume": 1.0, "startSec": 0}, "voice": {"path": voice, "volume": 1.0}, "keepOriginal": True, "duck": True}
    out = str(tmp_path / "d.mp4"); subprocess.run(cutroom.build_cmd(ins, out, 1.0, None, mix), check=True, timeout=120)
    assert level(out, 3.5, 0.5) > -50      # the music goes on after the voice has ended
