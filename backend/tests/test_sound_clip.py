"""vlq #367: crop a song / extract audio from a video (features.soundClips)."""
import os, shutil, subprocess
import pytest
from app.db import SessionLocal
from app import models as M
from app.render import media_dir
from tests.conftest import login
from tests.test_trust_safety import cfg

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def _file(mid, kind, owner="usr_riya", sec=6):
    os.makedirs(media_dir(), exist_ok=True)
    ext = "mp4" if kind == "video" else "m4a"; path = os.path.join(media_dir(), f"{mid}.{ext}")
    src = ["-f", "lavfi", "-i", f"sine=frequency=440:duration={sec}"]
    vid = ["-f", "lavfi", "-i", f"color=c=blue:s=64x64:d={sec}"] if kind == "video" else []
    subprocess.run(["ffmpeg", "-y", "-v", "error", *vid, *src, "-shortest", *(["-c:v", "libx264", "-pix_fmt", "yuv420p"] if kind == "video" else []), "-c:a", "aac", path], check=True)
    db = SessionLocal()
    try: db.add(M.MediaFile(id=mid, owner_id=owner, mime="video/mp4" if kind == "video" else "audio/mp4", size=os.path.getsize(path), kind=kind, duration_sec=sec, scan_status="clean")); db.commit()
    finally: db.close()
    return f"/media/{mid}.{ext}"


def test_off_by_default_and_each_person_can_turn_it_off(client, admin, riya):
    from app.config_resolver import BASE
    assert BASE["features"]["soundClips"] is False and client.get("/me/profile", headers=riya).json()["sound_clips"] is True
    url = _file("clipuser00000000000001", "audio"); body = {"mediaUrl": url, "start": 0, "end": 2}
    assert client.post("/sounds/clip", headers=riya, json=body).status_code == 403
    cfg(client, admin, {"features": {"soundClips": True}})
    assert client.post("/sounds/clip", headers=riya, json=body).status_code == 200
    assert client.patch("/me/profile", headers=riya, json={"sound_clips": False}).json()["sound_clips"] is False
    r = client.post("/sounds/clip", headers=riya, json=body); assert r.status_code == 403 and "You turned" in r.text
    client.patch("/me/profile", headers=riya, json={"sound_clips": True})
    r = client.post("/sounds/clip", headers=riya, json=body); assert r.status_code == 200
    j = r.json(); assert client.get(j["view"]).status_code == 200      # the owner hears it before saving it: a player sends no sign-in
    assert "?" in j["view"] and client.get(j["mediaUrl"]).status_code != 200


def test_admin_off_wins(client, admin, riya):
    cfg(client, admin, {"features": {"soundClips": False}})
    url = _file("clipoff000000000000000a", "audio")
    assert client.post("/sounds/clip", headers=riya, json={"mediaUrl": url, "start": 0, "end": 2}).status_code == 403


def test_crop_song_and_video_to_audio(client, admin, riya):
    cfg(client, admin, {"features": {"soundClips": True}})
    song = _file("clipsong0000000000000001", "audio")
    from app.avatar_use import VOICE, mark, marks, mid_of
    with SessionLocal() as db: mark(db, "usr_riya", mid_of(song), VOICE); db.commit()
    r = client.post("/sounds/clip", headers=riya, json={"mediaUrl": song, "start": 1, "end": 4})
    assert r.status_code == 200, r.text; d = r.json()
    with SessionLocal() as db: assert marks(db, [mid_of(d["mediaUrl"])]) == {VOICE}      # a piece of a made voice is a made voice
    assert d["mediaUrl"].endswith(".m4a") and not d["fromVideo"] and 2.5 <= (d["durationSec"] or 0) <= 3.5
    vid = _file("clipvid00000000000000001", "video")
    r = client.post("/sounds/clip", headers=riya, json={"mediaUrl": vid, "start": 0, "end": 5}); assert r.status_code == 200, r.text
    assert r.json()["fromVideo"]
    with SessionLocal() as db:
        mf = db.get(M.MediaFile, r.json()["mediaUrl"].split("/")[-1].split(".")[0]); assert mf.kind == "audio" and mf.owner_id == "usr_riya" and not mf.public


def test_rules(client, admin, riya):
    cfg(client, admin, {"features": {"soundClips": True}, "limits": {"soundMaxSec": 3}})
    song = _file("clipsong0000000000000002", "audio")
    assert client.post("/sounds/clip", headers=riya, json={"mediaUrl": song, "start": 0, "end": 5}).status_code == 400      # over the cap
    assert client.post("/sounds/clip", headers=riya, json={"mediaUrl": song, "start": 2, "end": 1}).status_code == 400      # end before start
    other = login(client, "u1@demo.vibeloop.app")
    assert client.post("/sounds/clip", headers=other, json={"mediaUrl": song, "start": 0, "end": 2}).status_code == 404     # not their file


def test_a_playlist_dressed_as_a_song_is_never_followed():
    import tempfile
    from app.sound_clip import clip_cmd
    with tempfile.TemporaryDirectory() as d:
        real, bad, out = (os.path.join(d, x) for x in ("other.ts", "x.m4a", "out.m4a"))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=duration=2", "-c:a", "aac", "-f", "mpegts", real], check=True)
        open(bad, "w").write(f"#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2,\n{real}\n#EXT-X-ENDLIST\n")
        assert subprocess.run(clip_cmd(bad, out, 0, 1), capture_output=True).returncode != 0 and not os.path.exists(out)
