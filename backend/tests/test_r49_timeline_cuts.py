"""R49: a saved timeline edit reaches the video: cuts, what moves with them, always from the video as it was before any edit, and an approval of the old version ends."""
import os, shutil, subprocess, tempfile
import pytest
from app import config, models as M, render, timeline_render as tr
from app.config_resolver import BASE
from app.db import SessionLocal

CUT = {"id": "c", "at": 1, "until": 2, "cut": True}
DOC = [{"id": "video", "kind": "video", "items": [CUT]}]


def test_cuts_are_joined_and_times_go_both_ways():
    d = {"tracks": [{"kind": "video", "items": [{"at": 3, "until": 4, "cut": True, "pause": True}, {"at": 1, "until": 2, "cut": True}, {"at": 1.5, "until": 2.5, "cut": True}, {"at": 0, "until": 9}, {"at": 5, "until": 6, "cut": True, "hidden": True}]}]}
    assert tr.cuts_of(d) == [(1, 2.5), (3, 4)] and tr.cuts_of(d, hard=True) == [(1, 2.5)]
    assert tr.cuts_of({"tracks": [{**d["tracks"][0], "hidden": True}]}) == []
    c = tr.cuts_of(d)
    for t in (0.5, 2.7, 5): assert abs(tr.before(tr.after(t, c), c) - t) < 1e-6
    assert tr.before(1, c) == 2.5 and tr.before(1, c, end=True) == 1


def test_captions_follow_the_cuts_and_come_back():
    caps = [{"text": "a", "at": 0, "until": 1}, {"text": "b", "at": 1.2, "until": 1.8}, {"text": "c", "at": 3, "until": 4}]
    shown, gone = tr.move_captions(caps, [], [(1, 2)])
    assert [(c["text"], c["at"], c["until"]) for c in shown] == [("a", 0, 1), ("c", 2, 3)] and [c["text"] for c in gone] == ["b"]
    back, gone = tr.move_captions(shown, [(1, 2)], [], dropped=gone)
    assert back == caps and gone == []
    auto = [{"text": "my secret is out", "at": 0, "until": 3, "auto": True}]
    assert tr.move_captions(auto, [], [(1, 2)], hard=[(1, 2)])[0] == []          # words were cut: not shown in writing either
    assert tr.move_captions(auto, [], [(1, 2)])[0][0]["until"] == 2              # only a pause was


def test_a_cut_shortens_picture_and_sound_alike():
    cmd = tr.build("ffmpeg", "in.mp4", "out.mp4", [], [], True, cuts=[(1, 2)]); fc = cmd[cmd.index("-filter_complex") + 1]
    assert "select='not(gte(t,0.9990)*lt(t,1.9990))'" in fc and "[said]" in cmd                      # the picture
    assert "atrim=start=0.0000:end=1.0000" in fc and "atrim=start=2.0000," in fc and "concat=n=2:v=0:a=1[said]" in fc   # the sound: the same cut


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_real_cuts_with_and_without_sound():
    d = tempfile.mkdtemp(); src, out = os.path.join(d, "a.mp4"), os.path.join(d, "b.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=25:duration=6", "-f", "lavfi", "-i", "sine=duration=6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", src], check=True)
    length = lambda s: float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", s, "-show_entries", "stream=duration", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip())  # noqa: E731
    cuts = [(0.5, 1.5), (2, 3), (4, 4.5)]
    subprocess.run(tr.build("ffmpeg", src, out, [], [], True, cuts=cuts), check=True)
    assert abs(length("v:0") - 3.5) < 0.08 and abs(length("a:0") - 3.5) < 0.08
    subprocess.run(tr.build("ffmpeg", src, out, [{"path": src, "at": 0, "until": 2, "gain": -6, "duck": True}], [], True, cuts=cuts), check=True)
    assert abs(length("v:0") - 3.5) < 0.08 and abs(length("a:0") - 3.5) < 0.08
    subprocess.run(tr.build("ffmpeg", src, out, [], [], False, cuts=cuts), check=True); assert abs(length("v:0") - 3.5) < 0.08


def test_a_saved_edit_is_put_on_the_video_once_however_often(client, riya, monkeypatch):
    from app import storage
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setitem(BASE["features"], "videoTimeline", True); monkeypatch.setitem(BASE["features"], "videoRender", True)
    d = tempfile.mkdtemp(); pid = "vp_cuts"; seen = []
    def run(cmd): seen.append(cmd); open(cmd[-1], "wb").write(b"x")
    monkeypatch.setattr(render, "FFMPEG", "ffmpeg"); monkeypatch.setattr(render, "run", run); monkeypatch.setattr(render, "media_dir", lambda: d)
    monkeypatch.setattr(render, "path_of", lambda u: os.path.join(d, u.split("/")[-1])); monkeypatch.setattr(render, "has_audio", lambda s: False)
    monkeypatch.setattr(storage, "commit", lambda *a, **k: None)
    with SessionLocal() as db:
        db.merge(M.MediaFile(id="cutsrc", owner_id="usr_riya", mime="video/mp4", size=1, kind="video", public=True, duration_sec=6, scan_status="clean"))
        db.merge(M.Post(id=pid, author_id="usr_riya", kind="motion", text="v", media_kind="video", media_url="/media/cutsrc.mp4", media=[{"url": "/media/cutsrc.mp4", "kind": "video"}],
                        edit={"rendered": True, "render": "done", "source": "/media/original.mp4", "captions": [{"text": "late", "at": 3, "until": 4}]})); db.commit()
    url = f"/posts/{pid}/timeline"
    def go():
        with SessionLocal() as db: return render.process(db, db.get(M.KV, ("render", pid)))
    def post():
        with SessionLocal() as db: p = db.get(M.Post, pid); return p.media_url, dict(p.edit)
    assert client.post(url + "/render", json={"version": 1}, headers=riya).status_code == 409                    # nothing saved yet
    assert client.put(url, json={"version": 0, "tracks": DOC}, headers=riya).status_code == 200
    before = post()[1]
    r = client.post(url + "/render", json={"version": 1}, headers=riya); assert r.status_code == 200 and r.json()["render"] == "queued" and r.json()["shown"] == 0
    assert {k: v for k, v in post()[1].items() if k != "render"} != {k: v for k, v in before.items() if k != "render"}   # what an ad approval is compared with (ad_seen)
    assert client.post(url + "/render", json={"version": 1}, headers=riya).status_code == 409                    # one at a time
    assert "timeline" not in client.get(f"/posts/{pid}/render", headers=riya).json()
    assert go() == "done"
    first, e = post(); assert first != "/media/cutsrc.mp4" and e["captions"][0]["at"] == 2 and any("select=" in " ".join(c) for c in seen)
    g = client.get(url, headers=riya).json(); assert g["shown"] == 1 and g["base"] == "/media/cutsrc.mp4" and g["seconds"] == 6
    with SessionLocal() as db:                                                                                   # what was cut out can't be opened at the old address either
        from app import media_scope
        mf = db.get(M.MediaFile, "cutsrc"); assert not media_scope.is_open(db, mf) and not media_scope.may_view(db, mf, "usr_admin") and media_scope.may_view(db, mf, "usr_riya")
    assert "tl" not in (client.get(f"/posts/{pid}", headers=riya).json()["edit"])                                # cut-out words never leave the server
    seen.clear(); assert client.put(url, json={"version": 1, "tracks": []}, headers=riya).status_code == 200
    assert client.post(url + "/render", json={"version": 2}, headers=riya).status_code == 200 and go() == "done"
    assert any("cutsrc.mp4" in " ".join(c) for c in seen) and not any(first.split("/")[-1] in " ".join(c) for c in seen)   # from the uncut video again
    assert post()[1]["captions"][0]["at"] == 3
    all_cut = [{"id": "video", "kind": "video", "items": [{"id": "c", "at": 0, "until": 6, "cut": True}]}]
    client.put(url, json={"version": 2, "tracks": all_cut}, headers=riya); assert client.post(url + "/render", json={"version": 3}, headers=riya).status_code == 400



def test_the_parts_that_stay_between_cuts():
    assert tr.kept([(1, 2)]) == [(0.0, 1), (2, None)]
    assert tr.kept([(0, 1), (3, 4)]) == [(1, 3), (4, None)]          # a cut at the start leaves no empty part
    assert tr.kept([]) == [(0.0, None)]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
@pytest.mark.parametrize("cuts,left", [([(0.5, 1.5), (2, 3), (4, 4.5)], 3.5), ([(0, 1)], 5.0), ([(5, 6)], 5.0), ([(1, 2), (2, 3)], 4.0)],
                         ids=["three", "at-start", "at-end", "touching"])
def test_golden_picture_and_sound_stay_the_same_length(cuts, left):
    """vibeloop1 (CI 771506094 shard 9): after cuts, the exported sound is as long as the exported picture, so they stay in sync."""
    d = tempfile.mkdtemp(); src, out = os.path.join(d, "a.mp4"), os.path.join(d, "b.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=25:duration=6", "-f", "lavfi", "-i", "sine=duration=6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", src], check=True)
    subprocess.run(tr.build("ffmpeg", src, out, [], [], True, cuts=cuts), check=True)
    length = lambda s: float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", s, "-show_entries", "stream=duration", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip())  # noqa: E731
    v, a = length("v:0"), length("a:0")
    assert abs(v - left) < 0.08 and abs(a - left) < 0.08 and abs(v - a) < 0.08, (v, a, left)
