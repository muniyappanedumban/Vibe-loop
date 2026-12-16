"""Creator Studio 1.0, part 1: a project of many clips becomes one checked video. The real-engine tests run where an FFmpeg is."""
import json, os, shutil, subprocess
import pytest
from app import models as M, studio_ffmpeg as SF, studio_jobs as SJ, studio_project as SP, studio_render as SR
from app.config_resolver import BASE
from app.db import SessionLocal

FF = os.environ.get("STUDIO_FFMPEG") or shutil.which("ffmpeg") or os.path.expanduser("~/Desktop/vibeloop/models/ffmpeg-lgpl/bin/ffmpeg")
real = pytest.mark.skipif(not os.path.isfile(FF), reason="no FFmpeg binary here")


@pytest.fixture
def tara(client):
    from tests.conftest import login
    return login(client, "admin@vibeloop.app")      # another person


@pytest.fixture(autouse=True)
def engine(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setenv("STUDIO_FFMPEG", FF); SF.encoders.cache_clear()
    for k in ("studioJobs", "studioProjects", "drafts"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setitem(BASE, "exports", {"hdPaid": False, "uhdPaid": False}); monkeypatch.setitem(SJ.ENGINE, "fn", SF.run); monkeypatch.setitem(SJ.ENGINE, "name", "ffmpeg"); cache.clear()


def put(kind, ext, mime, args, sec=None, owner="usr_riya"):
    from app.render import media_dir
    mid = M.nid("m")[:20].replace("_", ""); path = os.path.join(media_dir(), f"{mid}.{ext}")
    if args is None: open(path, "wb").write(b"x")
    else: subprocess.run([FF, "-hide_banner", "-y", *args, path], capture_output=True, check=True, timeout=60)
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id=owner, mime=mime, size=os.path.getsize(path), kind=kind, duration_sec=sec, public=False, scan_status="clean")); db.commit()
    return f"/media/{mid}.{ext}"


def video(sec=4, size="640x360", sound=True, **kw):
    a = ["-f", "lavfi", "-i", f"testsrc=size={size}:rate=25:duration={sec}"]
    return put("video", "mp4", "video/mp4", a + (["-f", "lavfi", "-i", f"sine=duration={sec}"] if sound else []) + ["-c:v", "mpeg4", "-c:a", "aac", "-shortest"], sec, **kw)


def save(client, h, body, did="proj_one1", **kw):
    r = client.put(f"/me/drafts/{did}", headers=h, json={"kind": "studio", "body": {"v": 2, "title": "Trip", **body}, **kw}); assert r.status_code == 200, r.text
    return r.json()


def make(client, h, d, **kw): return client.post(f"/studio/projects/{d['id']}/render", headers=h, json={"version": d["version"], "quality": "480p", **kw})


def test_off_is_not_there(client, riya, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "studioProjects", False); cache.clear()
    assert client.put("/me/drafts/proj_off1", headers=riya, json={"kind": "studio", "body": {"v": 2, "clips": []}}).status_code == 404
    assert client.get("/studio/projects/proj_off1/history", headers=riya).status_code == 404


def test_the_plan_is_checked_and_never_a_command():
    ok = {"v": 2, "clips": [{"url": "/media/a1.mp4", "end": 2}]}
    assert SP.seconds(SP.read(ok)) == 2
    two = SP.read({"v": 2, "clips": [{"url": "/media/a1.mp4", "end": 4, "speed": 2, "join": "fade"}, {"url": "/media/a1.mp4", "end": 1}]})
    assert SP.joins(two) == [pytest.approx(1 / 3, abs=0.02)] and SP.seconds(two) == pytest.approx(2 + 1 - SP.joins(two)[0], abs=0.01)
    for bad in ({"clips": []}, {"clips": [{"url": "/etc/passwd", "end": 2}]}, {"clips": [{"url": "/media/../x.mp4", "end": 2}]}, {"clips": [{"url": "/media/a1.mp4;rm", "end": 2}]}, {"clips": [{"url": "/media/a1.mp4", "end": 2, "speed": 9}]},
                {"clips": [{"url": "/media/a1.mp4", "end": 60, "reverse": True}]}, {"clips": ok["clips"], "tracks": [{"id": "m", "kind": "music", "items": [{"id": "1", "at": 0, "until": 2, "src": "http://x/y.mp3"}]}]}):
        with pytest.raises(SP.HTTPException) as e: SP.read({"v": 2, **bad})
        assert e.value.status_code == 400


def test_captions_one_at_a_time_and_every_word_whole():
    c = lambda i, a, z, **k: {"id": i, "at": a, "until": z, **k}
    p = SP.read({"v": 2, "clips": [{"url": "/media/a1.mp4", "end": 5}], "captions": {"mark": "#FFD500"}, "tracks": [{"id": "c", "kind": "captions", "items": [
        c("1", 0, 2, text="one two", words=[{"at": 0}, {"at": 1}]), c("2", 1.5, 9, text="மூன்று three", alt="moondru")]}]})
    assert SR.caption_steps(p, 5, True) == [(0, 1, ["one", "two"], 0, None), (1, 2, ["one", "two"], 1, None), (2, 5, ["மூன்று", "three", "moondru"], None, 2)]
    assert SR.in_order([0, 1, 2, 3], [False, True, True, False]) == [0, 2, 1, 3] and SR.in_order([0, 1, 2, 3], [True, False, False, True]) == [3, 1, 2, 0]      # Urdu from the right, English from the left
    im = SR.draw_caption(["வணக்கம்"] * 14 + ["averyveryverylongwordindeedthatneverends"], 270, 480, p.captions); box = im.getbbox()
    assert box and box[0] > 0 and box[2] < 270 and box[1] >= 0 and box[3] <= im.height


def test_only_own_files_limits_and_one_job(client, riya, tara, monkeypatch):
    a, hers = put("video", "mp4", "video/mp4", None, 4), put("video", "mp4", "video/mp4", None, 4, owner="usr_admin")
    assert client.put("/me/drafts/proj_hers1", headers=riya, json={"kind": "studio", "body": {"v": 2, "clips": [{"url": hers, "end": 2}]}}).status_code == 404
    assert client.put("/me/drafts/proj_hers1", headers=riya, json={"kind": "studio", "body": {"v": 2, "clips": [{"url": a, "end": 2}], "tracks": [{"id": "b", "kind": "broll", "items": [{"id": "1", "at": 0, "until": 1, "src": hers}]}]}}).status_code == 404
    long = save(client, riya, {"clips": [{"url": a, "end": 9}]}, "proj_long1"); assert make(client, riya, long).status_code == 400
    d = save(client, riya, {"clips": [{"url": a, "end": 2}]}); assert make(client, tara, d).status_code == 404
    assert make(client, riya, {**d, "version": d["version"] + 1}).status_code == 409
    lim = client.get("/studio/limits", headers=riya).json(); assert [x["id"] for x in lim["qualities"]] == ["480p", "720p", "1080p"] and lim["maxMin"] == 10 and lim["left"] == 20 and make(client, riya, d, quality="4k").status_code == 400
    j = make(client, riya, d).json(); assert j["status"] == "queued" and j["project"] == d["id"]
    assert make(client, riya, d).json()["id"] == j["id"]                        # two taps: one job
    assert make(client, riya, d, quality="720p").status_code == 429             # one at a time
    assert "doc" not in json.dumps(client.get("/studio/jobs", headers=riya).json())
    assert client.post(f"/studio/jobs/{j['id']}/cancel", headers=tara).status_code == 404
    assert client.post(f"/studio/jobs/{j['id']}/cancel", headers=riya).json()["status"] == "cancelled"
    monkeypatch.setitem(BASE, "studioTools", {"project": {"on": False}})
    from app.cache import cache
    cache.clear(); assert make(client, riya, d).status_code == 403
    assert SJ.validate({"studioTools": {"project": {"maxMin": 90}}}) and not SJ.validate({"studioTools": {"project": {"maxMin": 5, "atOnce": 2}}}) and SJ.validate({"studioTools": {"export": {"maxMin": 5}}})


def test_go_back_keeps_everything_and_goes_with_the_project(client, riya):
    a = put("video", "mp4", "video/mp4", None, 4); d = save(client, riya, {"clips": [{"url": a, "end": 2}]}, "proj_hist1"); d2 = save(client, riya, {"clips": [{"url": a, "end": 3}, {"url": a, "end": 1}]}, "proj_hist1", baseVersion=d["version"])
    h = client.get("/studio/projects/proj_hist1/history", headers=riya).json(); assert [(x["version"], x["clips"], x["seconds"]) for x in h["items"]] == [(1, 1, 2)]
    back = client.post("/studio/projects/proj_hist1/restore", headers=riya, json={"version": 1}).json(); assert back["version"] == 3 and len(back["body"]["clips"]) == 1
    assert {x["version"] for x in client.get("/studio/projects/proj_hist1/history", headers=riya).json()["items"]} == {1, 2}
    client.delete("/me/drafts/proj_hist1", headers=riya)
    with SessionLocal() as db: assert db.get(M.KV, (SP.HIST, "proj_hist1")) is None


@real
def test_a_whole_film(client, riya):
    from PIL import Image
    from app.render import media_dir
    a, b, quiet = video(), video(3, "360x640"), video(3, sound=False); song = put("audio", "wav", "audio/wav", ["-f", "lavfi", "-i", "sine=frequency=300:duration=2"], 2)
    ph = put("image", "png", "image/png", None); Image.new("RGB", (300, 200), "red").save(os.path.join(media_dir(), ph[7:]))
    it = lambda i, at, until, **k: {"id": i, "at": at, "until": until, **k}
    d = save(client, riya, {"shape": "9:16", "fit": "soft", "captions": {"mark": "#FFD500", "box": True},
        "clips": [{"url": a, "start": 1, "end": 3, "join": "slide", "clean": True, "look": {"light": 10, "contrast": 20, "colour": -20, "temp": 30}}, {"url": b, "end": 2, "speed": 2, "turn": 90, "flip": True, "join": "black"},
                  {"url": quiet, "end": 1, "reverse": True, "zoom": 1.5}, {"url": ph, "kind": "photo", "end": 1.5, "zoomTo": 1.3}, {"url": a, "kind": "still", "start": 2, "end": 2.5, "fadeOut": 0.2}],
        "tracks": [{"id": "b", "kind": "broll", "items": [it("1", 1, 2, src=b, w=0.4, x=1, y=0, see=0.8), it("2", 3, 4, src=ph)]}, {"id": "o", "kind": "overlay", "items": [it("3", 0, 2, layer={"kind": "text", "value": "Hello", "x": 0.5, "y": 0.2, "scale": 1})]},
                   {"id": "c", "kind": "captions", "items": [it("4", 0.2, 1.5, text="வணக்கம் friends", words=[{"at": 0.2}, {"at": 0.9}]), it("5", 2, 3, text="the end")]},
                   {"id": "m", "kind": "music", "items": [it("6", 0, 30, src=song, again=True, fadeOut=1)]}, {"id": "s", "kind": "sfx", "items": [it("7", 1, 1.5, src=song)]}]}, "proj_film1")
    j = make(client, riya, d).json()
    with SessionLocal() as db: assert SJ.run_once(db) == 1, client.get(f"/studio/jobs/{j['id']}", headers=riya).json()
    r = client.get(f"/studio/jobs/{j['id']}", headers=riya).json(); assert r["status"] == "done" and r["madeAt"] == "480x854", r
    assert {c["key"]: c["ok"] for c in r["checks"]} == {"length": True, "size": True, "black": True, "sound": True, "words": True}, r["checks"]
    f = os.path.join(media_dir(), r["out"][7:]); info = json.loads(subprocess.run([os.path.join(os.path.dirname(FF), "ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", f], capture_output=True, text=True).stdout)["streams"]
    want = SP.seconds(SP.read(d["body"])); assert len(info) == 2 and all(abs(float(s["duration"]) - want) < 0.1 for s in info), (info, want)
    with SessionLocal() as db:
        mf = db.get(M.MediaFile, r["out"][7:].split(".")[0]); assert mf.owner_id == "usr_riya" and not mf.public and db.get(M.KV, (SP.DOC, j["id"])) is None


@real
def test_stopped_while_it_is_made_leaves_nothing(client, riya, monkeypatch):
    from app.render import media_dir
    d = save(client, riya, {"clips": [{"url": video(), "end": 2}, {"url": video(), "end": 2}]}, "proj_stop1"); j = make(client, riya, d).json(); before = set(os.listdir(media_dir())); go = SR.Run.go
    def once(self, args): out = go(self, args); client.post(f"/studio/jobs/{j['id']}/cancel", headers=riya); return out
    monkeypatch.setattr(SR.Run, "go", once)
    with SessionLocal() as db: SJ.run_once(db)
    r = client.get(f"/studio/jobs/{j['id']}", headers=riya).json(); assert r["status"] == "cancelled" and not r["out"] and set(os.listdir(media_dir())) == before


@real
def test_a_broken_file_is_tried_again_then_said(client, riya):
    d = save(client, riya, {"clips": [{"url": put("video", "mp4", "video/mp4", None, 4), "end": 2}]}, "proj_bad1"); j = make(client, riya, d).json()
    with SessionLocal() as db:
        for _ in range(3): SJ.run_once(db)
    r = client.get(f"/studio/jobs/{j['id']}", headers=riya).json(); assert r["status"] == "failed" and "try again" in r["error"]
