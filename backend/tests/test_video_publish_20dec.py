"""Owner 20 Dec (phone): a video posted untrimmed or longer than 3 minutes, and a photo with a magic filter, must publish and play whole."""
import shutil, subprocess, pytest
from app.config_resolver import BASE

need_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def test_untrimmed_edit_is_accepted(client, riya):
    r = client.post("/posts", headers=riya, json={"kind": "video", "text": "t", "edit": {"trimStart": 0, "trimEnd": 0, "speed": 1, "captions": []}})
    assert r.status_code != 422, r.text       # 0 = to the end (Studio sends it when the phone did not say how long the clip is)


def test_long_video_edit_is_accepted(client, riya):
    r = client.post("/posts", headers=riya, json={"kind": "video", "text": "t", "edit": {"trimStart": 0, "trimEnd": 600, "speed": 1, "captions": [{"text": "late", "at": 400}]}})
    assert r.status_code != 422, r.text       # the length limit is the admin's (check_post_video), not 180 s in the form


def test_bad_trim_still_refused(client, riya):
    r = client.post("/posts", headers=riya, json={"kind": "video", "text": "t", "edit": {"trimStart": 10, "trimEnd": 5, "speed": 1, "captions": []}})
    assert r.status_code == 422


@need_ffmpeg
def test_magic_filter_photo_publishes_and_opens(client, riya, monkeypatch, tmp_path):
    monkeypatch.setitem(BASE["features"], "magicFilters", True)
    out = tmp_path / "p.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=96x64", "-frames:v", "1", str(out)], check=True)
    url = client.post("/media", headers=riya, files={"file": ("p.png", out.read_bytes(), "image/png")}).json()["url"]
    m = client.post("/media/magic", headers=riya, json={"url": url, "filter": "noir"}).json()["url"]
    p = client.post("/posts", headers=riya, json={"kind": "photo", "text": "magic", "mediaUrl": m})
    assert p.status_code == 200, p.text
    assert client.get(m).status_code == 200, "a published magic photo must open for everyone"
