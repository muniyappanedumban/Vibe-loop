"""Studio FFmpeg effects: real files in, real MP4 out (skipped where ffmpeg isn't installed)."""
import os, shutil, subprocess, tempfile, time, pytest
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_cutroom import clip

FF = shutil.which("ffmpeg")


def gen(args, suffix) -> bytes:
    fd, p = tempfile.mkstemp(suffix=suffix); os.close(fd)
    subprocess.run([FF, "-y", "-loglevel", "error", *args, p], check=True); d = open(p, "rb").read(); os.remove(p); return d


def wait(client, h, jid):
    for _ in range(160):
        s = client.get(f"/studio/fx/{jid}", headers=h).json()
        if s["status"] in ("done", "failed", "skipped"): return s
        time.sleep(0.5)
    return s


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_fx_ops(client, riya, admin):
    set_features(client, admin, videoRender=True)
    vid = upload(client, riya, "v.mp4", clip(3, True), durationSec=3)
    png = upload(client, riya, "p.png", gen(["-f", "lavfi", "-i", "testsrc=size=640x480:duration=1", "-frames:v", "1"], ".png"))
    wav = upload(client, riya, "a.m4a", gen(["-f", "lavfi", "-i", "sine=frequency=330:duration=2", "-c:a", "aac"], ".m4a"))
    # PRD-105: 240p source can't be exported as 1080p
    assert client.post("/studio/fx", headers=riya, json={"op": "freeze", "videoUrl": vid["url"], "at": 1, "height": 1080}).status_code == 400
    assert client.get(f"/studio/fx/heights?mediaUrl={vid['url']}", headers=riya).json()["allowed"] == [720]
    jobs = {
        "audiogram": {"op": "audiogram", "audioUrl": wav["url"], "imageUrl": png["url"]},
        "motion": {"op": "motion", "imageUrl": png["url"], "effect": "zoom", "seconds": 3},
        "freeze": {"op": "freeze", "videoUrl": vid["url"], "at": 1, "hold": 1, "zoom": True},
        "lowerthird": {"op": "lowerthird", "videoUrl": vid["url"], "title": "Riya Kapoor", "subtitle": "chai expert", "seconds": 2},
        "frame": {"op": "frame", "imageUrl": png["url"], "style": "polaroid", "color": "#FFF4C2"},
        "split": {"op": "frame", "imageUrl": png["url"], "imageUrl2": png["url"], "style": "split2"},
        "film": {"op": "frame", "imageUrl": png["url"], "style": "film", "color": "#111111"},
        "boomerang": {"op": "boomerang", "videoUrl": vid["url"], "start": 0.5, "seconds": 1, "times": 2},
        "counter": {"op": "counter", "videoUrl": vid["url"], "from_n": 0, "to_n": 1000, "label": "fans", "seconds": 2},
    }
    for name, body in jobs.items():
        r = client.post("/studio/fx", headers=riya, json=body)
        if r.status_code == 503 and name in ("lowerthird", "counter"): continue   # no font on this machine
        assert r.status_code == 200, (name, r.text)
        s = wait(client, riya, r.json()["id"]); assert s["status"] == "done", (name, s)
        assert s["mediaUrl"].endswith(".png" if body["op"] == "frame" else ".mp4")


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_bounce_clip(client, riya, admin):
    """The social engines, 26 Dec: shorter clips, a trail and forward only (features.bounceClip, OFF)."""
    from app import render
    set_features(client, admin, videoRender=True); vid = upload(client, riya, "v.mp4", clip(3, True), durationSec=3)
    ask = lambda **k: client.post("/studio/fx", headers=riya, json={"op": "boomerang", "videoUrl": vid["url"], "start": 0.5, "seconds": 0.5, "times": 2, **k})
    assert ask().status_code == 400                                              # OFF: one second at least, as before
    set_features(client, admin, videoRender=True, bounceClip=True)
    try:
        for bad in ({"ghost": 9}, {"ghost": 1.5}, {"way": "back"}, {"seconds": 0.3}): assert ask(**bad).status_code == 400, bad
        for more, long in (({"ghost": 4}, 2.0), ({"ghost": 0, "way": "forward"}, 1.0), ({}, 2.0)):
            r = ask(**more); assert r.status_code == 200, r.text
            s = wait(client, riya, r.json()["id"]); assert s["status"] == "done", s
            got = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=duration", "-of", "csv=p=0", render.path_of(s["mediaUrl"])], capture_output=True, text=True).stdout
            assert abs(float(got.strip()) - long) < 0.15, (more, got)
    finally: set_features(client, admin, videoRender=False, bounceClip=False)


def test_fx_validation(client, riya, admin):
    set_features(client, admin, videoRender=True)
    assert client.post("/studio/fx", headers=riya, json={"op": "nope"}).status_code == 400
    assert client.post("/studio/fx", headers=riya, json={"op": "motion", "imageUrl": "/media/nothere.png", "effect": "zoom"}).status_code == 400


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_edl_export(client, riya, admin):
    set_features(client, admin, videoRender=True)
    a = upload(client, riya, "a.mp4", clip(2, True), durationSec=2); b = upload(client, riya, "b.mp4", clip(2, False), durationSec=2)
    j = client.post("/cutroom/jobs", headers=riya, json={"clips": [{"mediaUrl": a["url"], "start": 0, "end": 1.5}, {"mediaUrl": b["url"]}]}).json()
    e = client.get(f"/cutroom/jobs/{j['id']}/edl", headers=riya)
    assert e.status_code == 200 and "001  CLIP001" in e.text and "002  CLIP002" in e.text
    js = client.get(f"/cutroom/jobs/{j['id']}/edl?format=json", headers=riya).json(); assert js["events"][1]["recIn"] == 1.5


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_beats(client, riya, admin):
    set_features(client, admin, videoRender=True)
    # a click every 0.5 s = 120 bpm
    clicks = gen(["-f", "lavfi", "-i", "aevalsrc=sin(2*PI*1000*t)*lt(mod(t\\,0.5)\\,0.04):s=16000:d=6", "-c:a", "aac"], ".m4a")
    a = upload(client, riya, "clicks.m4a", clicks)
    r = client.get(f"/studio/beats?audioUrl={a['url']}", headers=riya).json()
    assert len(r["beats"]) >= 6 and r["bpm"] and 100 <= r["bpm"] <= 140, r


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_beats_of_the_music_join_clips_uses(client, riya, admin):
    """ONE LIST 952: by soundId, with the rights Join clips asks for, and only while its music switch is on."""
    from app import models as M   # noqa: F401  (tables are loaded)
    from app.db import SessionLocal
    from app.models_sounds import Sound
    clicks = gen(["-f", "lavfi", "-i", "aevalsrc=sin(2*PI*1000*t)*lt(mod(t\\,0.5)\\,0.04):s=16000:d=6", "-c:a", "aac"], ".m4a")
    mine, other = upload(client, riya, "m.m4a", clicks), upload(client, admin, "o.m4a", clicks)
    with SessionLocal() as db:
        db.add_all([Sound(id="snd_b_mine", title="m", url=mine["url"], source="original", created_by="usr_riya"), Sound(id="snd_b_other", title="o", url=other["url"], source="original", created_by="usr_admin")]); db.commit()
    ask = lambda q: client.get("/studio/beats" + q, headers=riya)
    set_features(client, admin, videoRender=True, cutroomMix=False); assert ask("?soundId=snd_b_mine").status_code == 403
    set_features(client, admin, videoRender=True, cutroomMix=True)
    r = ask("?soundId=snd_b_mine"); assert r.status_code == 200 and len(r.json()["beats"]) >= 6, r.text
    assert ask("?soundId=snd_b_other").status_code == 400 and ask("?soundId=nope").status_code == 400
    assert ask("").status_code == 400 and ask(f"?soundId=snd_b_mine&audioUrl={mine['url']}").status_code == 400
