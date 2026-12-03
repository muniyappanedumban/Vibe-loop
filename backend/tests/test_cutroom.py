"""#49 Cutroom join: two real clips (made with ffmpeg) → one MP4 owned by the user, private until posted."""
import os, shutil, subprocess, time, pytest
from tests.test_v4 import upload
from tests.test_v5 import set_features

FF = shutil.which("ffmpeg")


def clip(seconds: int, audio: bool) -> bytes:
    import tempfile
    fd, p = tempfile.mkstemp(suffix=".mp4"); os.close(fd)
    cmd = [FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=15:duration={seconds}"]
    if audio: cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", p]
    subprocess.run(cmd, check=True); data = open(p, "rb").read(); os.remove(p); return data


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_join_two_clips(client, riya, admin):
    set_features(client, admin, videoRender=True)
    a = upload(client, riya, "a.mp4", clip(2, True), durationSec=2); b = upload(client, riya, "b.mp4", clip(2, False), durationSec=2)
    j = client.post("/cutroom/jobs", headers=riya, json={"clips": [{"mediaUrl": a["url"], "start": 0, "end": 1.5}, {"mediaUrl": b["url"]}]})
    assert j.status_code == 200, j.text
    for _ in range(120):
        s = client.get(f"/cutroom/jobs/{j.json()['id']}", headers=riya).json()
        if s["status"] in ("done", "failed", "skipped"): break
        time.sleep(0.5)
    assert s["status"] == "done", s
    assert s["mediaUrl"].endswith(".mp4") and 2.5 <= (s.get("durationSec") or 0) <= 4.5


def test_only_own_videos(client, riya, admin):
    set_features(client, admin, videoRender=True)
    from tests.test_v6 import upload_png
    img = upload_png(client, riya)
    assert client.post("/cutroom/jobs", headers=riya, json={"clips": [{"mediaUrl": img}, {"mediaUrl": img}]}).status_code == 400


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_join_with_music(client, riya, admin):
    import tempfile
    set_features(client, admin, videoRender=True)
    fd, p = tempfile.mkstemp(suffix=".m4a"); os.close(fd)
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=660:duration=5", "-c:a", "aac", p], check=True)
    mus = upload(client, riya, "song.m4a", open(p, "rb").read()); os.remove(p)
    a = upload(client, riya, "a.mp4", clip(2, True), durationSec=2); b = upload(client, riya, "b.mp4", clip(2, False), durationSec=2)
    j = client.post("/cutroom/jobs", headers=riya, json={"clips": [{"mediaUrl": a["url"]}, {"mediaUrl": b["url"]}], "audio": {"mediaUrl": mus["url"], "volume": 0.6}}).json()
    for _ in range(120):
        s = client.get(f"/cutroom/jobs/{j['id']}", headers=riya).json()
        if s["status"] in ("done", "failed", "skipped"): break
        time.sleep(0.5)
    assert s["status"] == "done", s


def _done(client, riya, body):
    j = client.post("/cutroom/jobs", headers=riya, json=body); assert j.status_code == 200, j.text
    for _ in range(120):
        s = client.get(f"/cutroom/jobs/{j.json()['id']}", headers=riya).json()
        if s["status"] in ("done", "failed", "skipped"): return s
        time.sleep(0.5)


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_transitions_and_shapes(client, riya, admin):
    set_features(client, admin, videoRender=True, cutroomLooks=False)
    a, b, c = (upload(client, riya, f"{n}.mp4", clip(2, n != "b"), durationSec=2)["url"] for n in "abc")
    three = {"clips": [{"mediaUrl": a}, {"mediaUrl": b}, {"mediaUrl": c}]}
    for x in ({"transition": "fade"}, {"shape": "1:1"}): assert client.post("/cutroom/jobs", headers=riya, json={**three, **x}).status_code == 403      # OFF
    s = _done(client, riya, three); assert s["status"] == "done" and 5.7 <= s["durationSec"] <= 6.4, s      # a silent clip in the middle, without an end: no gap
    set_features(client, admin, videoRender=True, cutroomLooks=True)
    try:
        s = _done(client, riya, {**three, "transition": "fade", "shape": "1:1"}); assert s["status"] == "done" and 4.8 <= s["durationSec"] <= 5.3, s       # two overlaps of half a second
        assert client.post("/cutroom/jobs", headers=riya, json={**three, "transition": "spin"}).status_code == 422
    finally: set_features(client, admin, videoRender=True, cutroomLooks=False)


def test_a_transition_is_never_longer_than_a_third_of_a_clip():
    from app.cutroom import build_cmd
    g = " ".join(build_cmd([("a", 0, 0.6, True), ("b", 0, 2.0, True)], "o", 1.0, transition="slide")); assert "xfade=transition=slideleft:duration=0.200:offset=0.400" in g
    with pytest.raises(ValueError): build_cmd([("a", 0, None, True), ("b", 0, 2.0, True)], "o", 1.0, transition="slide")
