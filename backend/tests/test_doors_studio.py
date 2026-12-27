"""The doors of the Studio and the editors (27 Dec, with mobile/test/doorsStudio.test.ts): off = closed; on = the main thing happens once; a wrong person is refused."""
import base64, pytest
from app import models as M, post_tools as PT, routes_social2
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_v6 import u

F = BASE["features"]
def ok(r): assert r.status_code == 200, (r.status_code, r.text[:300]); return r.json()
def put(row):
    with SessionLocal() as db: db.merge(row); db.commit()
def media(owner="usr_riya", sec=60, kind="video", ext="mp4", **k):
    mid = M.nid("m")[:20].replace("_", ""); put(M.MediaFile(id=mid, owner_id=owner, mime=f"{kind}/{ext}", size=5, kind=kind, duration_sec=sec, public=False, **{"scan_status": "clean", **k})); return f"/media/{mid}.{ext}"
def post(owner="usr_riya", **k):
    pid = M.nid("p"); put(M.Post(**{"id": pid, "author_id": owner, "text": "Tea at six", "kind": "post", "at": M.now_ms(), **k})); return pid

@pytest.fixture
def sw(monkeypatch, client):
    cache.clear()
    def go(**k):
        for a, b in k.items(): monkeypatch.setitem(F, a, b)
        cache.clear()
    return go
@pytest.fixture
def other(client): return u(client, "u5")


def no_birthday(who):
    """Not known to be an adult."""
    with SessionLocal() as db: x = db.get(M.User, who); x.profile = {k: v for k, v in (x.profile or {}).items() if k != "birthDate"}; db.commit()
    cache.clear()

CUBE = "LUT_3D_SIZE 2\n" + "\n".join(f"{r} {g} {b}" for b in (0, 1) for g in (0, 1) for r in (0, 1))

# switch: (what it stands on, the call as (method, path, body), the answer while it is off). {p} = riya's post, {v} her video, {a} her sound clip
DOORS = {
    "mediaKit": ([], ("get", "/me/media-kit", None), 404),
    "canvasPosts": ([], ("put", "/posts/{p}/canvas", {"caption": {"text": "Hello", "color": "#FF0000", "y": 0.5}}), 403),
    "videoColour": (["studioJobs"], ("post", "/studio/looks", {"name": "Warm.cube", "text": CUBE}), 404),
    "moodSplit": (["studioJobs"], ("post", "/studio/jobs", {"type": "cut_video", "src": "{v}", "cut": "split", "every": 15}), 404),
    "cutroomLooks": (["videoRender"], ("post", "/cutroom/jobs", {"clips": [{"mediaUrl": "{v}", "start": 0, "end": 5}, {"mediaUrl": "{v}", "start": 6, "end": 9}], "shape": "1:1"}), 403),
    "studioAngles": (["studioJobs", "studioProjects"], ("post", "/studio/angles/sync", {"a": "{v}", "b": "{v}"}), 404),
    "echoes": ([], ("post", "/posts/{p}/echoes", {"url": "{a}", "durationSec": 5}), None),
    "captionCheck": (["captionLangs"], ("put", "/posts/{p}/captions/ta", {"text": "ஆறு மணிக்கு தேநீர்", "ok": True}), 404),
    "bestTime": ([], ("get", "/me/post-times?by=lang", None), 404),
    "dubTracks": (["autoDub", "autoEdits", "videoTimeline"], ("put", "/posts/{p}/voices/ta", {"checked": True}), 404),
    "vidClip": ([], ("post", "/posts/{p}/clip", {"from": 3, "to": 9}), 404),
    "introVideo": ([], ("put", "/me/profile/more", {"intro": "{v}"}), 404),
}
def send(c, h, x, **at):
    m, p, b = x
    fill = lambda t: t.format(**at) if isinstance(t, str) and t[:1] in "/{" else [fill(y) for y in t] if isinstance(t, list) else {k: fill(y) for k, y in t.items()} if isinstance(t, dict) else t      # noqa: E731
    return getattr(c, m)(fill(p), headers=h, **({"json": fill(b)} if b is not None else {}))

@pytest.fixture
def mine(client, dated, monkeypatch):
    """riya's post, video and sound clip, with a made voice waiting for her yes; no FFmpeg is started."""
    from app import cutroom, render, studio_angles as SA, studio_ffmpeg as FF
    monkeypatch.setattr(cutroom, "_run", lambda jid: None); monkeypatch.setattr(render, "path_of", lambda url: "here"); monkeypatch.setattr(FF, "binary", lambda: "ff"); monkeypatch.setattr(FF, "can_make", lambda *a: True)
    clap = [0] * 20 + [9000, 4000] + [0] * 200; monkeypatch.setattr(SA, "_pcm", lambda ff, p: b"".join(int(v).to_bytes(2, "little", signed=True) * 80 for v in clap))
    monkeypatch.setattr(PT.N, "count", lambda db, who, path, default, lo, hi: lo)
    v = media(); at = {"v": v, "a": media(kind="audio", ext="m4a", sec=5)}; at["p"] = post(media_url=v, media_kind="video")
    with SessionLocal() as db: kv_put(db, "vdub", at["p"], {"status": "done", "lang": "ta", "file": media(kind="audio", ext="m4a", sec=5), "src": v, "lines": [], "by": "usr_riya"}); db.commit()
    return at


@pytest.mark.parametrize("key", sorted(DOORS))
def test_only_its_own_switch_opens_it(client, riya, mine, sw, key):
    needs, x, off = DOORS[key]; sw(**{k: k != key for k in DOORS}, **{n: True for n in needs})      # everything else is on
    r = send(client, riya, x, **mine); assert r.status_code == off if off else r.status_code in (403, 404), (r.status_code, r.text[:200])
    sw(**{key: True}); assert send(client, {}, x, **mine).status_code == 401; ok(send(client, riya, x, **mine))
    for n in needs: sw(**{n: False}); assert send(client, riya, x, **mine).status_code in (403, 404), n; sw(**{n: True})


@pytest.mark.parametrize("key,no", [("canvasPosts", 404), ("captionCheck", 404), ("dubTracks", 404), ("moodSplit", 404), ("cutroomLooks", 400), ("studioAngles", 404), ("echoes", 400), ("introVideo", 400)])
def test_nobody_uses_the_post_or_the_file_of_another(client, other, mine, sw, key, no):
    sw(**{key: True}, **{n: True for n in DOORS[key][0]}); r = send(client, other, DOORS[key][1], **mine); assert r.status_code == no, (r.status_code, r.text[:200])


def test_what_the_tools_keep_is_the_persons_own(client, riya, other, mine, sw):
    sw(videoColour=True, studioJobs=True, moodSplit=True, autoDub=True, autoEdits=True, videoTimeline=True, captionLangs=True, captionCheck=True, dubTracks=True, canvasPosts=True, echoes=True); p = mine["p"]
    lid = ok(send(client, riya, DOORS["videoColour"][1]))["id"]; assert [x["name"] for x in ok(client.get("/studio/looks", headers=riya))["items"]] == ["Warm"]
    ok(client.delete(f"/studio/looks/{lid}", headers=other)); assert len(ok(client.get("/studio/looks", headers=riya))["items"]) == 1 and ok(client.get("/studio/looks", headers=other))["items"] == []
    assert client.post("/studio/looks", headers=riya, json={"name": "x", "text": "not a look file at all, only words"}).status_code == 422
    assert client.post("/studio/jobs", headers=riya, json={"type": "cut_video", "src": media(sec=10), "cut": "split", "every": 15}).status_code == 400      # shorter than one part
    assert client.put(f"/posts/{p}/captions/ta", headers=riya, json={"text": " ", "ok": True}).status_code == 422
    ok(send(client, riya, DOORS["captionCheck"][1], **mine)); got = {x["lang"]: x["checked"] for x in ok(client.get(f"/posts/{p}/caption-langs", headers=riya))["items"]}; assert got["ta"] and not got["hi"]
    ok(send(client, riya, DOORS["dubTracks"][1], **mine)); assert send(client, riya, DOORS["dubTracks"][1], **mine).status_code == 409      # the made voice is used once
    assert [x["lang"] for x in ok(client.get(f"/posts/{p}/voices", headers=other))["items"]] == ["ta"]; assert client.delete(f"/posts/{p}/voices/ta", headers=other).status_code == 404
    assert ok(send(client, riya, DOORS["canvasPosts"][1], **mine))["canvas"]["caption"]["text"] == "Hello"
    for _ in range(3): ok(send(client, riya, DOORS["echoes"][1], **mine))
    assert send(client, riya, DOORS["echoes"][1], **mine).status_code == 429 and len(ok(client.get(f"/posts/{p}/echoes", headers=other))) == 3


def test_media_kit_is_for_adults_and_the_best_time_names_no_number(client, riya, other, dated, mine, sw):
    sw(mediaKit=True, bestTime=True); k = ok(client.get("/me/media-kit", headers=riya)); assert k["drops30"] >= 1 and "followers" in k
    no_birthday("u5"); assert client.get("/me/media-kit", headers=other).status_code == 403
    with SessionLocal() as db:
        for r in db.query(M.PostReaction): db.delete(r)
        db.commit()
    assert ok(client.get("/me/post-times?by=lang", headers=riya))["enough"] is False


def test_a_clip_link_and_a_hello_video(client, riya, other, mine, sw):
    sw(vidClip=True, introVideo=True); assert ok(send(client, other, DOORS["vidClip"][1], **mine))["link"].endswith("?t=3&e=9")
    for a, e in ((9, 3), (0, 181), ("x", 4)): assert client.post(f"/posts/{mine['p']}/clip", headers=riya, json={"from": a, "to": e}).status_code == 422
    with SessionLocal() as db: db.get(M.Post, mine["p"]).hidden = True; db.commit()
    assert send(client, other, DOORS["vidClip"][1], **mine).status_code == 404
    me = client.get("/me", headers=riya).json()["handle"]; v = media(); ok(client.put("/me/profile/more", headers=riya, json={"intro": v})); see = lambda: ok(client.get(f"/people/{me}/more", headers=other)).get("intro")      # noqa: E731
    assert see() == v
    with SessionLocal() as db: f = db.get(M.MediaFile, v[7:].split(".")[0]); assert f.public; f.scan_status = "blocked"; db.commit()      # others can play it; blocked by the safety check: gone
    assert see() is None and client.put("/me/profile/more", headers=riya, json={"intro": "https://example.com/a.mp4"}).status_code == 422
    ok(client.put("/me/profile/more", headers=riya, json={"intro": None})); assert see() is None


@pytest.mark.parametrize("key,out", [("storyMap", "map"), ("storyTimeline", "timeline"), ("storyQuiz", "quiz")])
def test_a_story_becomes_only_what_is_on(client, riya, sw, key, out):
    sw(storyMaker=True, storyMap=True, storyTimeline=True, storyQuiz=True); sw(**{key: False}); o = ok(client.get("/maker", headers=riya))["outputs"]; assert not o[out] and sum(bool(o[x]) for x in ("map", "timeline", "quiz")) == 2
    sw(**{key: True}); assert ok(client.get("/maker", headers=riya))["outputs"][out]; sw(storyMaker=False); assert not any(ok(client.get("/maker", headers=riya))["outputs"].values()); assert client.get("/maker").status_code == 401


def test_only_a_cleared_library_sound_goes_under_a_story_video(client, riya, monkeypatch, sw, tmp_path):
    from fastapi import HTTPException
    from app import render, rights
    from app.maker_video import library_sound
    from app.models_sounds import Sound
    f = tmp_path / "s.m4a"; f.write_bytes(b"x"); monkeypatch.setattr(render, "path_of", lambda url: str(f)); monkeypatch.setattr(rights, "settings", lambda db: {"enforce": False})
    for i, src, st in (("snd_lib", "library", "active"), ("snd_own", "original", "active"), ("snd_hid", "library", "hidden")): put(Sound(id=i, title="Drum", url="/media/x.m4a", source=src, status=st, created_by="usr_admin"))
    def ask(i):
        with SessionLocal() as db:
            try: return library_sound(db, db.get(M.User, "usr_riya"), i)[1]["id"]
            except HTTPException as e: return e.status_code
    sw(sounds=False); assert ask("snd_lib") == 404
    sw(sounds=True); assert ask("snd_lib") == "snd_lib" and ask("snd_own") == ask("snd_hid") == ask("nothing") == 404      # never the recording of another person


KINDS = {"sfSmartText": "smartText", "sfLocation": "location", "sfDate": "date", "sfFestival": "festival"}
@pytest.mark.parametrize("key", [*sorted(KINDS), "sfAnimatedText"])
def test_a_photo_words_collection_shows_only_with_its_switch_and_not_to_somebody_kept_away(client, riya, admin, sw, monkeypatch, key):
    from app import smart_filters as SF, user_app
    kind = KINDS.get(key, "date"); real = user_app.setting; monkeypatch.setattr(user_app, "setting", lambda db, path, who=None: True if ".smartFilters." in path else real(db, path, who))
    t = ok(client.post("/admin/smart-filters/templates", headers=admin, json={"type": kind, "name": "Calm day", "category": "Everyday", "text": {"en": "A calm day"}, "animated": key == "sfAnimatedText", "style": {"font": "NotoSans", "size": 30, "color": "#FFD27A", "animation": "fade" if key == "sfAnimatedText" else "none"}}))
    ok(client.post(f"/admin/smart-filters/templates/{t['id']}/publish", headers=admin, json={"reason": "tried in a test"}))
    seen = lambda: (cache.clear(), len(ok(client.get("/smart-filters", headers=riya))["templates"]))[1]      # noqa: E731
    sw(smartFilters=True, sfAnimatedText=True, **{k: True for k in KINDS}); assert seen() == 1
    sw(**{key: False}); assert seen() == 0; sw(**{key: True}); assert client.post("/admin/smart-filters/templates", headers=riya, json={}).status_code in (403, 422)
    with SessionLocal() as db: kv_put(db, SF.USERS, "usr_riya", {"away": True}); db.commit()
    assert seen() == 0


CROSS = {"crossTelegram": "telegram", "crossInstagram": "instagram", "crossFacebook": "facebook", "crossThreads": "threads", "crossYoutube": "youtube"}
@pytest.mark.parametrize("key", sorted(CROSS))
def test_each_other_app_has_its_own_door(client, riya, other, admin, dated, sw, key):
    svc = CROSS[key]; sw(crossPost=True, **{k: k != key for k in CROSS}); go = lambda h: client.get(f"/me/cross/{svc}/start", headers=h)      # noqa: E731
    shown = lambda: [a["id"] for a in ok(client.get("/me/cross", headers=riya))["apps"]]      # noqa: E731
    assert go(riya).status_code == 404 and svc not in shown() and len(shown()) == 4
    sw(**{key: True}); assert svc in shown() and go(riya).status_code == 409      # on, but the owner has not connected it
    b = {"svc": svc, "clientId": "1234567890", "bot": "loopvib_bot", "graph": "v24.0", "secret": "only-for-the-test", "reason": "tried in a test"}
    assert client.put("/admin/cross", headers=riya, json=b).status_code == 403 and "only-for-the-test" not in client.put("/admin/cross", headers=admin, json=b).text
    r = ok(go(riya)); assert r["code"].startswith("LoopVib-") if svc == "telegram" else r["url"].startswith("https://") and "only-for-the-test" not in r["url"]
    p = post(audience="public"); assert client.post(f"/posts/{p}/cross", headers=other, json={"to": [svc]}).status_code == 404 and client.post(f"/posts/{p}/cross", headers=riya, json={"to": [svc]}).status_code == 409      # not linked: nothing goes out
    no_birthday("u5"); assert go(other).status_code == 403
