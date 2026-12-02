import shutil, subprocess, pytest
from app import timeline_render as tr

def _p(u): return "/m/" + u.split("/media/")[1] if u.startswith("/media/") else None

DOC = {"tracks": [{"kind": "music", "items": [{"src": "/media/song.mp3", "at": 1, "until": 5}, {"src": "http://evil/x.mp3"}]},
                  {"kind": "sfx", "items": [{"src": "/media/pop.wav", "at": 2, "gain": 99}]},
                  {"kind": "music", "hidden": True, "items": [{"src": "/media/h.mp3"}]}]}

def test_only_own_visible_audio_and_bounded_gain():
    a = tr.audio_items(DOC, _p)
    assert [x["path"] for x in a] == ["/m/song.mp3", "/m/pop.wav"]
    assert a[0]["duck"] and not a[1]["duck"] and a[1]["gain"] == 6

def test_fonts_per_script():
    assert tr.font_for("வணக்கம்").endswith("NotoSansTamil-Regular.ttf")
    assert tr.font_for("नमस्ते").endswith("NotoSansDevanagari-Regular.ttf")
    assert tr.font_for("vanakkam").endswith("NotoSans-Regular.ttf")

def test_caption_text_never_in_filter():
    files = []
    lines = tr.caption_lines([{"at": 0, "until": 2, "text": "a':drawtext=evil", "alt": "வணக்கம்"}], lambda t: (files.append(t), f"/t/{len(files)}")[1])
    cmd = tr.build("ffmpeg", "in.mp4", "out.mp4", tr.audio_items(DOC, _p), lines, True)
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "evil" not in fc and "textfile='/t/1'" in fc and "textfile='/t/2'" in fc and len(lines) == 2
    assert "sidechaincompress" in fc and "[a]" in fc and cmd[-1] == "out.mp4"

def test_no_audio_no_voice_is_silent():
    cmd = tr.build("ffmpeg", "i", "o", [], [], False)
    assert "-an" in cmd and "-map" in cmd

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no ffmpeg")
def test_real_render(tmp_path):
    ff = shutil.which("ffmpeg"); v = tmp_path / "v.mp4"; m = tmp_path / "m.wav"; out = tmp_path / "o.mp4"
    subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "testsrc=d=2:s=320x240", "-f", "lavfi", "-i", "sine=d=2", "-shortest", str(v)], check=True)
    subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=2", str(m)], check=True)
    t = tmp_path / "c.txt"; t.write_text("வணக்கம்")
    lines = [] if not tr.can_burn(ff) else [{"file": str(t), "font": tr.font_for("வணக்கம்"), "at": 0, "until": 2, "row": 0}]
    audio = [{"path": str(m), "at": 0, "until": 0, "gain": -12, "duck": True}]
    subprocess.run(tr.build(ff, str(v), str(out), audio, lines, True, 240), check=True, timeout=60)
    assert out.stat().st_size > 1000


def test_no_template_expansion_and_unsafe_paths_refused():
    fc = tr.build("ffmpeg", "i", "o", [], [{"file": "/t/1", "font": "/f.ttf", "at": 0, "until": 1, "row": 0}], True)
    assert "expansion=none" in fc[fc.index("-filter_complex") + 1]
    with pytest.raises(AssertionError): tr.build("ffmpeg", "i", "o", [], [{"file": "/t/a':x", "font": "/f.ttf", "at": 0, "until": 1, "row": 0}], True)


def test_music_without_voice_keeps_the_video_length():
    cmd = tr.build("ffmpeg", "i", "o", [{"path": "/m.mp3", "at": 0, "until": 0, "gain": -12, "duck": True}], [], False)
    assert "apad[a]" in cmd[cmd.index("-filter_complex") + 1]


def test_worker_pass_off_by_default_then_mixes_shifted_and_cleans_up(client, riya, monkeypatch):
    import os, tempfile, types
    from app import config
    from app.config_resolver import BASE
    from app.db import SessionLocal
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    from app import models as M
    scratch = tempfile.mkdtemp(prefix="tl", dir=os.environ.get("TMPDIR") or None)
    vid = os.path.join(scratch, "v.mp4"); open(vid, "wb").write(b"old")
    doc = {"tracks": [{"id": "m", "kind": "music", "items": [{"id": "a", "src": "/media/s.mp3", "at": 4, "until": 10}, {"id": "b", "src": "/media/s.mp3", "at": 0, "until": 1}]},
                      {"id": "c", "kind": "captions", "items": [{"id": "c1", "at": 2, "until": 6, "text": "hi"}]}]}
    seen = []
    def run(cmd): seen.append(cmd); open(cmd[-1], "wb").write(b"new")
    with SessionLocal() as db:
        p = types.SimpleNamespace(id="p-tl", author_id="usr_riya", edit={"trimStart": 2, "speed": 2})
        db.merge(M.KV(ns="timeline", key="p-tl", value=doc)); db.merge(M.MediaFile(id="s", owner_id="usr_riya", mime="audio/mpeg", size=1, kind="audio")); db.commit()   # the author's own sound (the sweep's ownership check)
        args = (db, p, vid, True, run, lambda u: "/m/s.mp3" if u.startswith("/media/") else None, "ffmpeg", scratch)
        monkeypatch.setitem(BASE["features"], "videoTimeline", False)
        assert tr.apply(*args) is False and not seen
        monkeypatch.setitem(BASE["features"], "videoTimeline", True); db.info.clear()   # feature() caches per session
        monkeypatch.setattr(tr, "can_burn", lambda ff: True)
        assert tr.apply(*args) is True and open(vid, "rb").read() == b"new"
        fc = seen[0][seen[0].index("-filter_complex") + 1]
        assert "adelay=1000|1000" in fc and fc.count("[m") >= 1 and "[m2]" not in fc   # 4 s on the source = 1 s after trim 2 at 2x; the cut-away item is gone
        assert "between(t,0.00,2.00)" in fc
        assert sorted(os.listdir(scratch)) == ["v.mp4"]                                  # caption text files and the temp output are gone
        db.query(M.KV).filter(M.KV.ns == "timeline", M.KV.key == "p-tl").delete(); db.commit()



def test_another_persons_private_media_never_goes_into_a_public_video(client, riya, monkeypatch):
    """Security sweep (vibeloop2): a music/SFX item naming someone else's private file (a chat or Hush voice note) is left out of the render."""
    import os, tempfile, types
    from app import config, models as M
    from app.config_resolver import BASE
    from app.db import SessionLocal
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "videoTimeline", True)
    scratch = tempfile.mkdtemp(prefix="tl", dir=os.environ.get("TMPDIR") or None); vid = os.path.join(scratch, "v.mp4"); open(vid, "wb").write(b"old")
    seen = []
    with SessionLocal() as db:
        db.merge(M.MediaFile(id="victimvoice", owner_id="usr_admin", mime="audio/m4a", size=1, kind="audio"))
        db.merge(M.KV(ns="timeline", key="p-tl2", value={"tracks": [{"id": "m", "kind": "music", "items": [{"id": "a", "src": "/media/victimvoice.m4a", "at": 0, "until": 5}]}]}))
        db.commit(); db.info.clear()
        p = types.SimpleNamespace(id="p-tl2", author_id="usr_riya", edit={})
        assert tr.apply(db, p, vid, True, lambda c: seen.append(c), lambda u: "/m/x.m4a", "ffmpeg", scratch) is False and not seen
