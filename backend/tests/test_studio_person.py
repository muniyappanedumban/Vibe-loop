"""Drawn people in films, clips and stickers (avatarUse) and words to voice (studioVoice): both OFF. The voice here is a small stand-in program that writes a tone; no real voice, face or photo."""
import io, json, os, stat, subprocess, sys, wave
import pytest
from app import avatar_use as U, models as M, rji_studio as S, studio_jobs as SJ, studio_person as SP, studio_project as P, studio_templates as T, studio_voice as SV
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_avatar_use import body as four, file
from tests.test_friend_engines import born
from tests.test_my_avatar import ME, RECIPE, put as keep_avatar
from tests.test_studio_project import FF, engine, make, put, real, save, video  # noqa: F401

WHO = next(iter(U.library()))
PIPER = f"""#!{sys.executable}
import sys, wave, math, array
a = sys.argv; t = sys.stdin.read(); r = 16000 if "hi" in a[a.index("--model") + 1].split("/")[-1] else 22050; n = int(r * max(0.4, len(t.split()) * 0.3))
with wave.open(a[a.index("--output_file") + 1], "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(r); w.writeframes(array.array("h", (int((9000 if (i // (r // 4)) % 2 == 0 else 300) * math.sin(i * 0.06)) for i in range(n))).tobytes())
"""


@pytest.fixture
def on(monkeypatch):
    from app import rights as R
    from app.cache import cache
    real = R.settings; monkeypatch.setattr(R, "settings", lambda db: {**real(db), "enforce": False})      # who a reviewer approved: test_avatar_use.py
    for k in ("avatarUse", "aiLabels", "studioTemplates", "avatarMoods", "myAvatar", "studioVoice"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); born(ME, 1995)


@pytest.fixture
def piper(monkeypatch, tmp_path):
    exe = tmp_path / "piper"; exe.write_text(PIPER); exe.chmod(exe.stat().st_mode | stat.S_IXUSR); d = tmp_path / "voices"; d.mkdir()
    for n in ("en", "hi", "hi-anu", "xx", "../ta"): (d / f"{n.replace('../', '')}.onnx").write_bytes(b"v") if n != "../ta" else None
    monkeypatch.setenv("PIPER_BIN", str(exe)); monkeypatch.setenv("PIPER_VOICES", str(d))


def layer(who=WHO, **k): return {"kind": "person", "who": who, "wear": "", "x": 0.5, "y": 1, "scale": 1, **k}
def film(clip, *layers, **k): return {"clips": [{"url": clip, "kind": "photo", "end": 4}], "tracks": [{"id": "o", "kind": "overlay", "items": [{"id": f"p{i}", "at": 0, "until": 4, "layer": la} for i, la in enumerate(layers)]}, *k.pop("tracks", [])], **k}
def photo(colour="navy", size="720x1280"): return put("image", "jpg", "image/jpeg", ["-f", "lavfi", "-i", f"color=c={colour}:s={size}", "-frames:v", "1"])
def bare(): return put("image", "jpg", "image/jpeg", None)
def mine(client, riya):
    assert keep_avatar(client, riya, {"recipe": RECIPE}).status_code == 200; b, ids = four(); r = client.put("/me/avatar/pictures", headers=riya, json=b); assert r.status_code == 200, r.text; return ids
def run_once():
    with SessionLocal() as db: return SJ.run_once(db)


# ---------------------------------------------------------------- drawing
def test_the_mouth_follows_loudness_only():
    assert {p for p, _ in SP.mouths([0.0] * 100, 10, 1)} == {"plain", "blink"} and SP.loud(b"\0\0" * 8000) == [0.0] * 10 and SP.loud(b"\x05\0" * 8000) == [0.0] * 10
    m = SP.mouths([1.0] * 40, 4, 3); assert max(n for p, n in m if p == "talk") <= 9 and {"talk", "half"} <= {p for p, _ in m}
    for sec, fps in ((3.137, 25), (0.05, 30), (12.34, 30)): assert sum(n for _, n in SP.mouths([0.3, 0.9, 0.0] * 40, sec, 5, fps)) == max(1, round(sec * fps))
    blinks = [i for i, (p, _) in enumerate(SP.mouths([], 20, 2)) if p == "blink"]; assert 4 <= len(blinks) <= 7
    assert {p for p, _ in SP.mouths([], 6, 1, rest="laugh")} == {"laugh", "blink"}


def test_a_person_is_never_blown_up_and_shapes_fall_without_a_jump(tmp_path, on):
    with SessionLocal() as db: pics = U.pictures(db, ME, WHO)
    t = SP.track(pics, layer(scale=2), 2160, 3840, 0, 1, None, str(tmp_path), 0, True); from PIL import Image
    with Image.open(tmp_path / "a0-plain.png") as im: assert im.height <= pics["plain"].height * SP.MOST_BIGGER and t["y"] == round(3840 - im.height + 38.4)
    c = SP.track(pics, layer(frame="circle"), 720, 1280, 0, 1, None, str(tmp_path), 1, True)
    with Image.open(tmp_path / "a1-plain.png") as im: assert im.width == im.height and im.convert("RGBA").getpixel((0, 0))[3] == 0 and c["how"] is None
    for w in SP.FALLS: f = SP.fall_tile(w, ["#ff0000", "#00ff00", "#0000ff"], 12, 120, 200); assert f.size == (120, 400) and f.crop((0, 0, 120, 200)).tobytes() == f.crop((0, 200, 120, 400)).tobytes() and f.getbbox()
    assert SP.fall_tile("petals", ["#ff0000"], 0, 120, 200) is None and len({round(x + y, 3) for x, y in SP.places(20)}) > 15, "not all on one line"


# ---------------------------------------------------------------- the rules of a film
def test_off_there_is_no_new_row_and_no_film(client, riya, monkeypatch):
    keys = lambda: {x["key"] for x in client.get("/studio/mine", headers=riya).json()["items"]}; lim = client.get("/studio/limits", headers=riya).json()["parts"]
    assert not {"person", "fall"} & keys() and lim["person"] is False and lim["fall"] is False
    d = save(client, riya, film(bare(), layer()), "with_off"); assert make(client, riya, d).status_code == 403
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "avatarUse", True); monkeypatch.setitem(BASE["features"], "aiLabels", True); cache.clear(); assert {"person", "fall"} <= keys()
    assert client.put("/studio/mine", headers=riya, json={"off": ["person"] * 40}).status_code == 200 and make(client, riya, d).status_code == 403


def test_who_and_how_many(client, riya, on, monkeypatch):
    a = bare(); go = lambda did, *l: make(client, riya, save(client, riya, film(a, *l), did)).status_code
    assert go("with_1", layer("nobody1")) == 400 and go("with_2", *[layer()] * 3) == 400 and go("with_3", *[{"kind": "fall", "what": "stars", "colours": ["#ffffff"], "many": 5}] * 2) == 400
    assert go("with_4", {"kind": "fall", "what": "stars", "colours": ["#ffffff"], "many": 60}) == 400 and go("with_5", layer(back="red")) == 400 and go("with_6", layer("mine")) == 409
    d = save(client, riya, film(a, layer(), extra=1), "with_7"); assert d["body"]["tracks"][0]["items"][0]["layer"] == layer() and make(client, riya, d).status_code == 200
    with SessionLocal() as db: j = next(r.value for r in db.scalars(SJ.select(M.KV).where(M.KV.ns == SJ.NS))); assert j["ai"] is False and "label" not in j["params"], "a drawn person alone needs no word"


def test_deleting_the_avatar_stops_what_waits(client, riya, on):
    mine(client, riya); d = save(client, riya, film(bare(), layer("mine")), "with_mine"); j = make(client, riya, d).json(); assert j["status"] == "queued"
    with SessionLocal() as db: r = db.get(M.KV, (SJ.NS, j["id"])); assert r.value["ai"] and r.value["params"]["label"] == ["Avatar"]
    client.delete("/me/avatar", headers=riya); assert client.get(f"/studio/jobs/{j['id']}", headers=riya).json()["status"] == "cancelled"
    d = client.get("/me/drafts/with_mine", headers=riya).json(); assert d["body"]["tracks"][0]["items"][0]["layer"]["who"] == "mine"; r = make(client, riya, d); assert r.status_code == 409 and "not here any more" in r.json()["detail"]


@real
def test_a_film_with_the_own_avatar(client, riya, on, piper):
    """The mouth opens where it is loud, the captions lie on top, the small word is in the picture, and the film, its cover and a cut of it say so."""
    from PIL import Image
    from app.render import media_dir
    ids = mine(client, riya); talk = file(hue=100)      # another colour for the open mouth, so the picture shows which one is there
    with SessionLocal() as db: r = db.get(M.KV, ("avataruse", ME)); v = json.loads(json.dumps(r.value)); v["sets"][""]["talk"] = talk; r.value = v; db.commit()
    voice = put("audio", "wav", "audio/wav", ["-f", "lavfi", "-i", "sine=frequency=300:duration=4", "-af", "volume='if(lt(t,2),1,0)':eval=frame"], 4)
    b = film(photo(), layer("mine"), {"kind": "fall", "what": "petals", "colours": ["#E5508F"], "many": 6}, cover={"at": 1}, captions={"mark": "#FFD500"}, tracks=[{"id": "v", "kind": "voice", "items": [{"id": "v1", "at": 0, "until": 4, "src": voice}]}, {"id": "c", "kind": "captions", "items": [{"id": "c1", "at": 0, "until": 4, "text": "Hello there"}]}])
    j = make(client, riya, save(client, riya, b, "with_real")).json(); run_once(); j = client.get(f"/studio/jobs/{j['id']}", headers=riya).json(); assert j["status"] == "done", j
    assert {x["key"]: x["ok"] for x in j["checks"]}["length"] and any(x["key"] == "person" for x in j["checks"])
    path = os.path.join(media_dir(), j["out"][7:])
    def at(t):
        raw = subprocess.run([FF, "-hide_banner", "-ss", str(t), "-i", path, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=60, check=True).stdout; w, h = map(int, j["madeAt"].split("x")); return Image.frombytes("RGB", (w, h), raw)
    faces = [at(t).resize((9, 16)).getpixel((4, 11))[1] for t in (0.15, 0.6, 1.2, 1.7, 2.6, 3.0, 3.5)]; assert max(faces[:4]) - max(faces[4:]) > 20, faces      # loud: the greener picture is seen; silent: never
    im = at(3); w, h = im.size; pill = im.crop((round(w * .4), round(h * .02), round(w * .6), round(h * .045))); assert max(max(p) for p in pill.getdata()) > 200 and im.getpixel((round(w * .25), round(h * .03)))[2] > 90
    with SessionLocal() as db: assert U.marks(db, [U.mid_of(j["out"])]) == {"Avatar"} and U.marks(db, [U.mid_of(j["cover"])]) == {"Avatar"}
    c = client.post("/studio/jobs", headers=riya, json={"type": "cut_video", "src": j["out"], "start": 0, "end": 1}).json(); run_once(); c = client.get(f"/studio/jobs/{c['id']}", headers=riya).json(); assert c["status"] == "done", c
    with SessionLocal() as db: assert U.marks(db, [U.mid_of(c["out"])]) == {"Avatar"}
    client.delete("/me/avatar", headers=riya); assert os.path.exists(path), "a finished film stays"


# ---------------------------------------------------------------- the voice
def test_voices_and_sentences(piper):
    assert [v["id"] for v in SV.voices()] == ["en", "hi", "hi-anu"] and SV.path_of("../en") is None and SV.for_lang("ta") is None
    long = SV.cut("word " * 200); assert all(len(x) <= SV.MOST for x in long) and " ".join(long).split() == ["word"] * 200 and SV.cut("नमस्ते। आप कैसे हैं?\nOne. Two!") == ["नमस्ते।", "आप कैसे हैं?", "One.", "Two!"]
    assert SV.quiet("One. Two three four five six.") == [{"at": 0, "until": 1.6, "text": "One."}, {"at": 1.6, "until": 3.5, "text": "Two three four five six."}]


def test_the_phone_and_the_server_end_sentences_alike():
    rows = json.load(open(os.path.join(os.path.dirname(__file__), "voice_sentences.json"), encoding="utf-8")); assert len(rows) >= 10
    for x in rows: assert SV.cut(x["text"]) == x["out"], x["text"]


def test_nobodys_text_keeps_the_voice_for_long(client, riya, on, piper, monkeypatch, tmp_path):
    for t in ("a\n" * 750, "a\n" * 2500, "Good day to you. " * 290): assert sum(map(len, SV.goes([t]))) <= 45 and not SV.too_long([t]) and all(len(SV.aloud(g)) <= SV.MOST for g in SV.goes([t])[0]), t[:20]
    assert SV.goes(["One. Two."]) == [[["One."], ["Two."]]] and sum(len(g) for g in SV.goes(["a\n" * 750])[0]) < 100, "no caption for each letter"
    v = SV.voice_file([{"voice": "en", "text": "Good day to you. " * 60}], 0.3, str(tmp_path / "v.wav")); assert len(v["lines"]) >= 30 and all(a["until"] <= b["at"] + 0.011 for a, b in zip(v["lines"], v["lines"][1:])) and abs(v["lines"][-1]["until"] - v["sec"]) < 0.02
    seen = []; first = [{"voice": "en", "text": "One two three four five six seven eight nine ten. " * 5}]
    with pytest.raises(SJ.CantMake, match="too long for one clip"): SV.voice_file(first, 0.3, str(tmp_path / "w.wav"), lambda: seen.append(1), 4)
    assert len(seen) == 2, "it stops as soon as the clip is full"
    monkeypatch.setattr(SV, "TIME", 0)
    with pytest.raises(SJ.CantMake, match="too long to read"): SV.voice_file(first, 0.3, str(tmp_path / "x.wav"))
    monkeypatch.setattr(SV, "PIECES", 1); r = client.post("/studio/jobs", headers=riya, json={"type": "tts", "text": "One. Two.", "lang": "en"}); assert r.status_code == 400 and "too long" in r.json()["detail"]
    with pytest.raises(SJ.CantMake): SV.voice_file(first, 0.3, str(tmp_path / "x.wav"))


def test_a_film_never_waits_for_a_text(client, riya, on, piper, monkeypatch):
    for k in ("text",): jid = client.post("/studio/jobs", headers=riya, json={"type": "tts", k: "Hello.", "lang": "en"}).json()["id"]
    with SessionLocal() as db:
        db.add(M.KV(ns=SJ.NS, key="sj_lane", value={"id": "sj_lane", "owner": ME, "type": "gif", "status": "queued", "at": M.now_ms(), "tries": 0, "params": {}})); db.commit()
        done = []; monkeypatch.setattr(SJ, "_work", lambda j: done.append(j["type"]) or {"out": None, "size": 0}); assert SJ.run_once(db, 4, "films") == 1 and done == ["gif"]
        from app import studio_desk as D
        r = db.get(M.KV, (SJ.NS, jid)); r.value = {**r.value, "status": "running", "startedAt": M.now_ms()}; db.commit(); assert D.waits(db, "voice") == "full" and D.waits(db, "films") is None
        r.value = {**r.value, "status": "queued"}; db.commit(); assert SJ.run_once(db, 1, "voice") == 1 and done == ["gif", "tts"]


def test_a_waiting_text_is_asked_again_and_the_ai_rules_hold(client, riya, on, piper, monkeypatch):
    from app import ai_stop
    from app.cache import cache
    go = lambda: client.post("/studio/jobs", headers=riya, json={"type": "tts", "text": "Hello.", "lang": "en"}); j = go().json()["id"]
    monkeypatch.setitem(BASE["features"], "studioVoice", False); cache.clear(); run_once(); r = client.get(f"/studio/jobs/{j}", headers=riya).json(); assert r["status"] == "failed" and "switched off" in r["error"], r
    monkeypatch.setitem(BASE["features"], "studioVoice", True); cache.clear(); j = go().json()["id"]; client.put("/me/ai", headers=riya, json={"on": False}); assert go().status_code == 403
    run_once(); assert client.get(f"/studio/jobs/{j}", headers=riya).json()["status"] == "failed"; client.put("/me/ai", headers=riya, json={"on": True})
    counted = []; monkeypatch.setattr(ai_stop, "spend", lambda db, u, tool: counted.append(tool)); assert go().status_code == 200 and counted == ["studio_voice"]
    monkeypatch.setattr(ai_stop, "stopped", lambda db: True); assert go().status_code == 503 and counted == ["studio_voice"]


def test_a_file_that_comes_after_the_stop_is_taken_away(client, riya, on, piper, monkeypatch):
    from app.render import media_dir
    j = client.post("/studio/jobs", headers=riya, json={"type": "tts", "text": "Hello.", "lang": "en"}).json()["id"]; real_, made = SJ._work, []
    def late(job):
        res = real_(job); made.append(res["out"])
        with SessionLocal() as db: r = db.get(M.KV, (SJ.NS, j)); r.value = {**r.value, "status": "cancelled"}; db.commit()
        return res
    monkeypatch.setattr(SJ, "_work", late); assert run_once() == 0; mid = U.mid_of(made[0])
    with SessionLocal() as db: assert db.get(M.MediaFile, mid) is None and U.marks(db, [mid]) == set() and db.get(M.KV, (SJ.NS, j)).value["status"] == "cancelled"
    assert not os.path.exists(os.path.join(media_dir(), made[0][7:]))


def test_no_transaction_stands_open_while_a_clip_is_made(client, riya, on, piper, monkeypatch, tmp_path):
    seen = []
    with SessionLocal() as db:
        u = db.get(M.User, ME); monkeypatch.setattr(S, "_ffmpeg_person", lambda *a: seen.append(db.in_transaction()))
        got = S._person(db, u, {"who": WHO, "wear": "", "script": "Hello my friend. How are you?", "lang": "en"}, {"maxSec": 60}, str(tmp_path / "o.mp4")); assert seen == [False] and got["words"] == ["Made voice"]


def test_the_mark_follows_into_what_is_made_of_it(client, riya, on, piper, monkeypatch, tmp_path):
    from app import magic_video as V, render
    with SessionLocal() as db:
        src = db.get(M.MediaFile, file()); U.mark(db, ME, src.id, U.AVATAR); db.commit(); p = tmp_path / "a.png"; p.write_bytes(b"x"); new, _ = render._new_media(db, ME, str(p), "image", "image/png", "png", src); db.commit(); assert U.marks(db, [new.id]) == {"Avatar"}
        p.write_bytes(b"x"); other, _ = render._new_media(db, ME, str(p), "image", "image/png", "png", db.get(M.MediaFile, file())); db.commit(); assert U.marks(db, [other.id]) == set()
    monkeypatch.setattr(V, "clean", lambda s, out, *a: open(out, "wb").write(b"film")); got = V.run({"type": "magic_clean", "src": f"/media/{src.id}.png", "owner": ME, "params": {"boxes": []}})
    with SessionLocal() as db: assert U.marks(db, [U.mid_of(got["out"])]) == {"Avatar"}


def test_no_voice_here_the_tool_is_not_offered(client, riya, on, monkeypatch):
    monkeypatch.delenv("PIPER_VOICES", raising=False); assert "tts" not in client.get("/studio/tools", headers=riya).json()["tools"]
    r = client.post("/studio/jobs", headers=riya, json={"type": "tts", "text": "Hello", "lang": "en"}); assert r.status_code == 400 and "Captions still work" in r.json()["detail"]


def test_words_to_voice(client, riya, on, piper, monkeypatch):
    from app.render import media_dir
    t = client.get("/studio/tools", headers=riya).json()["tools"]["tts"]; assert [v["id"] for v in t["voices"]] == ["en", "hi", "hi-anu"] and t["maxLetters"] == 1500
    go = lambda **b: client.post("/studio/jobs", headers=riya, json={"type": "tts", **b})
    assert go(text="Hello", lang="ta").status_code == 400 and go(text="a" * 1501, lang="en").status_code == 400 and go(text="Hello", lang="../en").status_code == 400 and go(turns=[{"voice": "en", "text": "Hi"}, {"voice": "zz", "text": "Yo"}]).status_code == 400
    a = go(text="Hello my friend. How are you today?", lang="en").json(); b = go(turns=[{"voice": "en", "text": "Did you eat? I did."}, {"voice": "hi-anu", "text": "Not yet"}]).json()
    from app import ai_stop
    monkeypatch.setattr(ai_stop, "stopped", lambda db: True); assert run_once() == 0; monkeypatch.undo(); assert client.get(f"/studio/jobs/{a['id']}", headers=riya).status_code in (200, 404)


def test_the_times_are_the_files_times(client, riya, on, piper):
    from app.render import media_dir
    go = lambda **b: client.post("/studio/jobs", headers=riya, json={"type": "tts", **b}).json()["id"]
    a, b = go(text="Hello my friend. How are you today?", lang="en"), go(turns=[{"voice": "en", "text": "Did you eat? I did."}, {"voice": "hi-anu", "text": "Not yet"}]); run_once(); a, b = (client.get(f"/studio/jobs/{i}", headers=riya).json() for i in (a, b))
    assert a["status"] == b["status"] == "done", (a, b); assert [x["text"] for x in a["lines"]] == ["Hello my friend.", "How are you today?"] and [x["turn"] for x in b["lines"]] == [0, 0, 1]
    for j in (a, b):
        with wave.open(os.path.join(media_dir(), j["out"][7:])) as w: assert abs(w.getnframes() / w.getframerate() - j["sec"]) < 0.02
        ls = j["lines"]; assert all(x["at"] < x["until"] for x in ls) and all(p["until"] < q["at"] for p, q in zip(ls, ls[1:])) and abs(ls[-1]["until"] - j["sec"]) < 0.02
        with SessionLocal() as db: assert U.marks(db, [U.mid_of(j["out"])]) == {"Made voice"} and db.get(M.KV, (SJ.NS, j["id"])).value["ai"] is True
    assert "lines" not in client.get("/studio/jobs", headers=riya).json()["items"][0]


# ---------------------------------------------------------------- ready-made films
ROWS = [t for t in T.ALL if t.get("people")]


def filled(t, **k): return T.fill(t, [{"url": "/media/a1.jpg", "name": "", "kind": "image", "dur": 0}], {}, T.FilmIn(files=[{"url": "/media/a1.jpg", "kind": "image"}], who=[WHO, "mine"][:len(t["people"])], **k))


@pytest.mark.parametrize("t", ROWS, ids=lambda t: t["id"])
def test_a_film_with_a_person_is_as_long_as_the_voice(t):
    lines = [{"at": 0, "until": 4, "text": "One", "turn": 0}, {"at": 4.3, "until": 7, "text": "Two", "turn": 0}, {"at": 7.3, "until": 12, "text": "Three", "turn": 1}]
    b = filled(t, say="x", voice={"url": "/media/v1.wav", "sec": 12, "lines": lines}); p = P.read(b); total = P.seconds(p); assert 13.6 <= total <= 13.7, total
    assert [c.model_extra["text"] for c in P.items(p, "captions")] == ["One", "Two", "Three"] and P.items(p, "captions")[0].at == 0.4 and len(U.people_in(p)) == len(t["people"]) and "fall" not in P.used_parts(p)
    v = P.items(p, "voice"); assert [(x.at, x.until, x.model_extra["from"], x.model_extra["by"]) for x in v] == [(0.4, 7.4, 0, "p0"), (7.7, 12.4, 7.3, "p1" if len(t["people"]) == 2 else "p0")]
    assert all(la["wear"] == "" for la in U.people_in(p)) and "ready" not in b
    q = P.read(T.fill(t, [{"url": "/media/a1.mp4", "name": "", "kind": "video", "dur": 2}], {}, T.FilmIn(files=[{"url": "/media/a1.mp4", "kind": "video"}], who=[WHO] * len(t["people"]), say="One two three. Four"))); assert q.clips[-1].kind == "still" and P.seconds(q) >= 3.2 + 1.6 and not P.items(q, "voice") and len(P.items(q, "captions")) == 2


def test_only_while_people_may_be_used_and_calm_days_stay_quiet(client, riya, admin, on, monkeypatch):
    from app.cache import cache
    from app.festival_looks import book
    assert client.get("/studio/templates", headers=riya).json()["items"] == []; client.put("/admin/studio/templates", headers=admin, json={"ids": [t["id"] for t in ROWS], "on": True})
    cards = client.get("/studio/templates", headers=riya).json()["items"]; assert [(c["id"], c["people"]) for c in cards] == [(t["id"], len(t["people"])) for t in ROWS] and all(c["say"]["most"] for c in cards)
    f = [{"url": bare(), "kind": "image"}]; go = lambda tid="personWish", **k: client.post(f"/studio/templates/{tid}/film", headers=riya, json={"files": f, "say": "Happy day", **k}); fall = {"what": "petals", "colours": ["#ffffff"], "many": 9}
    assert go().status_code == 400 and go("personStory", who=[WHO]).status_code == 400 and go(who=["nobody1"]).status_code == 400 and go(who=["mine"]).status_code == 409 and go(who=[WHO], say="x" * 301).status_code == 400 and go(who=[WHO], fest="nothing").status_code == 422
    calm = next(x["id"] for x in book()["festivals"] if x.get("calm")); r = go(who=[WHO], fest=calm, fall=fall, ready={"fest": calm, "who": "person", "lang": "en"}).json(); assert "ready" not in r and "fall" not in json.dumps(r["tracks"])
    r = go(who=[WHO], fest="diwali", fall=fall, ready={"fest": "diwali", "who": "person", "lang": "en"}); assert r.status_code == 200 and r.json()["ready"]["lang"] == "en" and "petals" in r.text; assert save(client, riya, r.json(), "wish_1")["body"]["ready"]["fest"] == "diwali"
    monkeypatch.setitem(BASE["features"], "avatarUse", False); cache.clear(); assert client.get("/studio/templates", headers=riya).json()["items"] == [] and go(who=[WHO]).status_code == 404


# ---------------------------------------------------------------- stickers
def test_stickers_with_a_person(client, riya, on, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "avatarStickers", True); cache.clear(); go = lambda **b: client.post("/me/avatar-stickers", headers=riya, json=b)
    assert go(mood="sad", who=WHO).status_code == 422 and go(mood="love").status_code == 422 and go(mood="love", who=WHO, spec={}).status_code == 422 and go(mood="love", who="mine").status_code == 409
    urls = {go(mood=m, who=WHO, words=w).json()["url"] for m, w in (("happy", ""), ("laugh", "நன்றி"), ("love", "नमस्ते"), ("wow", "Wow"), ("cool", ""), ("sleepy", ""), ("party", ""))}; assert len(urls) == 7 and go(mood="happy", who=WHO).json()["url"] in urls
    ids = mine(client, riya); r = go(mood="love", who="mine").json()["url"]
    with SessionLocal() as db: assert U.marks(db, [U.mid_of(r)]) == {"Avatar"} and U.marks(db, [U.mid_of(x) for x in urls]) == set() and U.pictures(db, ME, "mine")["plain"].size == (600, 600)
    client.delete("/me/avatar", headers=riya)
    with SessionLocal() as db: assert db.get(M.MediaFile, U.mid_of(r)) and not db.get(M.MediaFile, ids[0])      # a sent sticker stays, the kept pictures go


# ---------------------------------------------------------------- RAJI Studio
@pytest.fixture
def clips(client, riya, admin, on, monkeypatch):
    from app.cache import cache
    for k in ("rji", "rjiStudio"): monkeypatch.setitem(BASE["features"], k, True)
    from app import rji_ai
    monkeypatch.setattr(rji_ai, "gate", lambda *a, **k: {"tier": "business"}); cache.clear()


def clip(client, riya, **k): return client.post("/rji/studio/avatar", headers=riya, json={"script": "Hello my friend. How are you today?", "lang": "en", **k})
def job(uid, jid):
    with SessionLocal() as db: r = db.get(M.KV, ("rji", f"studio:{uid}:{jid}")); return r and r.value
def work():
    with SessionLocal() as db: S.run_studio(db)


def test_a_clip_with_a_person_needs_no_photo(client, riya, clips, piper, monkeypatch):
    assert clip(client, riya).status_code == 400 and clip(client, riya, photoUrl=bare()).status_code == 400 and clip(client, riya, who="mine").status_code == 409 and clip(client, riya, who="nobody1").status_code == 400
    got = []; monkeypatch.setattr(S, "_ffmpeg_person", lambda photo, wav, lines, out, sec, pics, heard, words: (open(out, "wb").write(b"v"), got.append((photo, bool(wav), len(lines), sec, bool(heard), words)))); monkeypatch.setattr(S, "_mark", lambda p: 1 / 0)
    mine(client, riya); j = clip(client, riya, who="mine"); assert j.status_code == 200, j.text; work(); v = job(ME, j.json()["id"]); assert v["status"] == "done" and v["marked"] and got[0][1:3] == (True, 2) and got[0][5] == ["Avatar", "Made voice"] and v["sec"] == got[0][3], v
    assert "drawn person" in S._out(v)["label"]
    with SessionLocal() as db: assert U.marks(db, [U.mid_of(v["out"])]) == {"Avatar", "Made voice", "AI-made"}
    monkeypatch.delenv("PIPER_VOICES"); j = clip(client, riya, who=WHO).json(); work(); assert job(ME, j["id"])["status"] == "done" and got[1][1] is False and got[1][5] == []


@pytest.mark.parametrize("ends", ["well", "badly"])
def test_the_avatar_deleted_while_the_clip_is_made(client, riya, clips, piper, monkeypatch, ends):
    made = []
    def slow(photo, wav, lines, out, sec, pics, heard, words):
        open(out, "wb").write(b"v"); made.append(out); client.delete("/me/avatar", headers=riya)
        if ends == "badly": raise RuntimeError("broken")
    monkeypatch.setattr(S, "_ffmpeg_person", slow); mine(client, riya); j = clip(client, riya, who="mine").json(); work(); v = job(ME, j["id"]); assert v["status"] == "failed" and v["error"] == "Your avatar was deleted" and made and not os.path.exists(made[0])
    with SessionLocal() as db: assert db.get(M.MediaFile, os.path.basename(made[0])[:-4]) is None
    work(); assert len(made) == 1


def test_a_text_that_is_too_long_fails_at_once(client, riya, clips, piper, monkeypatch):
    monkeypatch.setattr(S, "_ffmpeg_person", lambda *a: 1 / 0); j = clip(client, riya, who=WHO, script="word " * 290).json(); work(); v = job(ME, j["id"]); assert v["status"] == "failed" and v["tries"] == 1 and "too long" in v["error"]


@real
def test_the_clip_is_really_made(client, riya, clips, piper, monkeypatch):
    from app import render
    monkeypatch.setattr(render, "FFMPEG", FF)
    if "libx264" not in subprocess.run([FF, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout:
        if not os.path.isfile("/opt/homebrew/bin/ffmpeg"): pytest.skip("no x264 here")
        monkeypatch.setattr(render, "FFMPEG", "/opt/homebrew/bin/ffmpeg")
    mine(client, riya); j = clip(client, riya, who="mine", photoUrl=photo("green")).json(); work(); v = job(ME, j["id"]); assert v["status"] == "done", v
    path = os.path.join(render.media_dir(), v["out"][7:]); from app.routes_uploads import probe_duration
    assert abs((probe_duration(path) or v["sec"]) - v["sec"]) < 0.2


# ---------------------------------------------------------------- RAJI opens the page
def test_raji_fills_the_page_and_makes_nothing(client, riya, on, monkeypatch):
    from app import raji_parts as R
    from app.cache import cache
    ask = "make a Pongal greeting film with my avatar"
    for k in ("rji", "raji01", "rajiParts"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    def say(q):
        with SessionLocal() as db: return R.part_answer(db, db.get(M.User, ME), q)
    g = say(ask); assert g["open"] == "StudioTemplates" and g["params"] == {"template": "personWish", "who": "mine"} and "Nothing is posted" in g["say"]
    for k in ("festivalCalendar", "festivalLooks"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); assert say(ask)["params"]["fest"] == "pongal" and say(f"create a video with {WHO} saying come to our shop today")["params"] == {"template": "personTalk", "say": "come to our shop today", "who": WHO}
    assert say("make a video with somebody") is None or say("make a video with somebody").get("open") != "StudioTemplates"
    monkeypatch.setitem(BASE["features"], "avatarUse", False); cache.clear(); g = say(ask); assert g is None or g["open"] != "StudioTemplates"
    with SessionLocal() as db: assert not db.scalars(SJ.select(M.KV).where(M.KV.ns == SJ.NS)).all()


def test_festival_words_only_in_approved_languages(client, riya, on, monkeypatch):
    from app import festival_looks as F
    from app.cache import cache
    for k in ("festivalCalendar", "festivalLooks"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); d = client.get("/me/festivals/words?id=diwali", headers=riya).json(); assert d["langs"][0] == "en" and d["items"]
    waits = next((l for l in F.book()["by"]["diwali"].get("check", ()) if l in F.book()["by"]["diwali"]["greet"]), None); assert not waits or waits not in d["langs"] and client.get(f"/me/festivals/words?id=diwali&lang={waits}", headers=riya).json()["items"] == []
    for l in d["langs"][:3]: got = client.get(f"/me/festivals/words?id=diwali&lang={l}", headers=riya).json()["items"]; assert got and {w["lang"] for w in got} == {l}
