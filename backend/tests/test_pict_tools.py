"""Page 99, pictures and sound (LoopVib15, 26 Dec): finer cut-outs, new background, enlarge, things, blur by distance, the one list of checks, first three seconds, whose turn, voice notes, second voice. All OFF."""
import base64, hashlib, io, json, os, stat, subprocess, sys, types
import httpx, numpy as np, pytest
from PIL import Image, ImageDraw
from app import captions as CAP, clear_sound as CS, config, engine_packs as EP, local_ai as LA, magic_edit as ME, media_checks as MC, models as M, photo_cut as PC, photo_tools as PT, render as R, see_files as SF, social_more as SM, studio_more as ST, studio_smart as SS
from app.config_resolver import BASE
from app.db import SessionLocal

NEW = ("cleanCut", "newBackground", "enlargePhoto", "thingPlaces", "farBlur", "pictureCheck", "brandCheck", "soundCheck", "openingGuess", "voiceTurns", "noteFiner", "secondVoice")
FILES = os.environ.get("PICT_FILES", "")      # a folder with the real files, for a look on one's own computer; never in the repo
real = pytest.mark.skipif(not FILES, reason="the real files are not here")

@pytest.fixture()
def on(monkeypatch):
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def go(*keys):
        for k in keys: monkeypatch.setitem(BASE["features"], k, True)
        cache.clear()
    return go

def subject(w=600, h=800) -> Image.Image:
    im = Image.effect_noise((w, h), 14).convert("RGB"); d = ImageDraw.Draw(im); d.ellipse((w * .3, h * .25, w * .7, h * .85), fill=(200, 40, 30)); d.rectangle((w * .42, h * .4, w * .58, h * .6), fill=(240, 220, 60)); return im
def send(client, who, im, name="p.png", kind="PNG"): b = io.BytesIO(); im.save(b, kind); r = client.post("/media", headers=who, files={"file": (name, b.getvalue(), f"image/{kind.lower()}")}); assert r.status_code == 200, r.text; return r.json()["url"]
def pic(client, who, url): r = client.get(url, headers=who); assert r.status_code == 200; return Image.open(io.BytesIO(r.content)).convert("RGB")


def test_all_off_and_closed(client, riya):
    assert all(BASE["features"][k] is False for k in NEW); body = {"url": "/media/abc.png"}
    for m, p in (("POST", "/studio/new-back"), ("POST", "/studio/enlarge"), ("POST", "/studio/things"), ("POST", "/me/checks")): assert client.request(m, p, headers=riya, json=body).status_code == 404, p; assert client.request(m, p, json=body).status_code == 401
    assert client.get("/studio/opening?url=/media/a.mp4", headers=riya).status_code == 404 and client.get("/studio/turns?url=/media/a.mp4", headers=riya).status_code == 404
    assert client.post("/sound/check", headers=riya, files={"file": ("a.wav", b"RIFF", "audio/wav")}).status_code == 404
    assert client.get("/studio/photo-tools", headers=riya).json() == {"newBackground": False, "enlargePhoto": False, "thingPlaces": False, "thingsReady": False, "festivals": []}

def test_the_server_files_stay_on_the_server(client, riya, admin, monkeypatch, tmp_path):
    monkeypatch.setattr(EP, "_dir", lambda: str(tmp_path)); monkeypatch.setattr(EP, "_whole", set()); got = []; monkeypatch.setattr(EP, "begin", lambda packs: got.append(packs)); f = b"file"
    monkeypatch.setitem(EP.PACKS, "cutout", ("Finer cut-outs", ("cleanCut",), {"cutout.onnx": ("https://github.com/x/y", 4, hashlib.sha256(f).hexdigest())}))
    try:
        r = client.post("/admin/engine-packs/cutout", headers=admin, json={"on": True, "reason": "for a test"}).json()["packs"]; row = next(x for x in r if x["key"] == "cutout"); assert row["server"] and row["on"] and not row["here"] and "Apache" in row["licence"][1] and got == [["cutout"]]
        assert next(x for x in r if x["key"] == "eye")["on"] is False      # nothing for a phone comes with it
        with SessionLocal() as db: assert EP.file_of(db, "cutout") is None      # asked for, not here: today's way, and it is on its way
        p = EP._path("cutout", "cutout.onnx"); open(p, "wb").write(f)
        with SessionLocal() as db: assert EP.file_of(db, "cutout") == p and "cutout.onnx" not in EP.page_files(db)
        assert client.get(EP.address("cutout", "cutout.onnx")).status_code == 404 and "cutout" not in client.get("/engine-packs", headers=riya).json()
        assert client.post("/admin/engine-packs/cutout", headers=riya, json={"on": True, "reason": "for a test"}).status_code == 403
    finally: client.post("/admin/engine-packs/cutout", headers=admin, json={"on": False, "reason": "for a test"})

@pytest.mark.parametrize("to,good", [("https://release-assets.githubusercontent.com/f", True), ("https://169.254.169.254/f", False), ("http://release-assets.githubusercontent.com/f", False), ("https://githubusercontent.com.evil.example/f", False)])
def test_only_the_step_to_githubs_own_host(monkeypatch, tmp_path, to, good):
    f = b"file"; seen = []
    def out(r): seen.append(r.url.host); return httpx.Response(302, headers={"location": to}) if r.url.host == "github.com" else httpx.Response(200, content=f)
    monkeypatch.setattr(EP, "PACKS", {"far": ("x", (), {"far.onnx": ("https://github.com/a/b", 4, hashlib.sha256(f).hexdigest())})}); monkeypatch.setattr(EP, "_dir", lambda: str(tmp_path)); monkeypatch.setattr(EP, "_whole", set()); monkeypatch.setattr(EP, "_transport", httpx.MockTransport(out))
    why = EP.fetch("far"); assert (why is None) is good and EP.here("far") is good and len(seen) == (2 if good else 1)

def test_every_server_file_has_its_licences(): assert set(EP.LICENCES) == EP.SERVER and all(len(x) == 3 for x in EP.LICENCES.values()) and all(len(EP.PACKS[k][2]) == 1 for k in EP.SERVER)


def test_new_background(client, riya, admin, on):
    url, back = send(client, riya, subject()), send(client, riya, Image.new("RGB", (900, 500), (0, 0, 250))); on("newBackground"); ask = lambda **k: client.post("/studio/new-back", headers=riya, json={"url": url, **k})      # noqa: E731
    r = ask(colour="#00ff00"); assert r.status_code == 200, r.text; im = pic(client, riya, r.json()["url"]); assert im.size == (600, 800)
    p = im.getpixel((8, 8)); assert p[1] > 200 and p[0] < 60; assert im.getpixel((300, 640))[0] > 150; assert pic(client, riya, url).getpixel((8, 8)) == subject_like(client, riya, url)
    assert pic(client, riya, ask(photo=back).json()["url"]).getpixel((8, 8))[2] > 200
    assert ask().status_code == 400 and ask(colour="#00ff00", photo=back).status_code == 400 and ask(colour="green").status_code == 422
    assert ask(festival="diwali").status_code == 404 and client.get("/studio/photo-tools", headers=riya).json()["festivals"] == []      # that part isn't on here
    assert client.post("/studio/new-back", headers=admin, json={"url": url, "colour": "#00ff00"}).status_code == 404      # somebody else's
    theirs = send(client, admin, Image.new("RGB", (300, 300), (9, 9, 9))); assert ask(photo=theirs).status_code == 404
    plain = send(client, riya, Image.new("RGB", (300, 300), (90, 90, 90))); assert client.post("/studio/new-back", headers=riya, json={"url": plain, "colour": "#00ff00"}).status_code == 422
def subject_like(client, who, url): return pic(client, who, url).getpixel((8, 8))

def test_festival_colours_come_from_the_list_that_is_there(client, riya, on, monkeypatch):
    look = ["#101040", "#402060", "#FFC850", "#FF5050"]; fl = types.ModuleType("app.festival_looks"); fl.KEY = "newBackground"; fl.pack = lambda db: {"off": ["pongal"]}
    fl.book = lambda: {"festivals": [{"id": "diwali", "name": "Diwali", "scene": "page:lamps", "look": look}, {"id": "pongal", "name": "Pongal", "scene": "x", "look": look}, {"id": "quiet", "name": "Quiet", "scene": "x", "calm": True, "look": look}, {"id": "bare", "name": "Bare", "scene": "none", "look": look}]}
    import app; monkeypatch.setitem(sys.modules, "app.festival_looks", fl); monkeypatch.setattr(app, "festival_looks", fl, raising=False); on("newBackground")
    assert [f["id"] for f in client.get("/studio/photo-tools", headers=riya).json()["festivals"]] == ["diwali"]; url = send(client, riya, subject())
    r = client.post("/studio/new-back", headers=riya, json={"url": url, "festival": "diwali"}); assert r.status_code == 200, r.text; assert client.post("/studio/new-back", headers=riya, json={"url": url, "festival": "quiet"}).status_code == 404
    a = PT.festival_back(look, 90, 160); assert a.shape == (160, 90, 3) and (a == PT.festival_back(look, 90, 160)).all() and a.std() > 5

def test_a_changed_background_gets_the_note(client, riya, on):
    from app import edited_signs as ES
    on("newBackground", "editedSigns"); url = client.post("/studio/new-back", headers=riya, json={"url": send(client, riya, subject()), "colour": "#00ff00"}).json()["url"]
    with SessionLocal() as db: assert db.get(M.KV, (ES.NS, url.split("/")[-1].split(".")[0])).value["signs"] == ["tool"]

def test_enlarge_makes_nothing_up(client, riya, admin, on):
    on("enlargePhoto"); url = send(client, riya, subject(300, 400)); r = client.post("/studio/enlarge", headers=riya, json={"url": url}).json(); assert (r["width"], r["height"]) == (600, 800) and "No detail" in r["says"] and pic(client, riya, r["url"]).size == (600, 800)
    assert client.post("/studio/enlarge", headers=admin, json={"url": url}).status_code == 404 and client.post("/studio/enlarge", headers=riya, json={"url": send(client, riya, Image.new("RGB", (2100, 100)))}).status_code == 409
    img = np.zeros((40, 40, 3), np.uint8); img[:, 20:] = 200; big = ME.enlarge(img); assert big.shape == (80, 80, 3) and set(np.unique(big[:, :34])) == {0} and set(np.unique(big[:, 46:])) == {200}      # no bright or dark rim beside an edge

def raw_rows():      # one ball at (208, 208) of 52 x 52, seen twice; one unsure cup
    r = np.zeros((3549, 85), np.float32); at = 52 * 52 + 26 * 26 + 6 * 13 + 6; r[at, :4] = (0.5, 0.5, np.log(52 / 32), np.log(52 / 32)); r[at, 4] = 0.9; r[at, 5 + SF.THINGS.index("ball")] = 1; r[at + 1] = r[at]; r[at + 1, 0] -= 0.98; r[at + 1, 4] = 0.6; r[0, 4] = 0.3; r[0, 5 + SF.THINGS.index("cup")] = 1; return r
def test_things(client, riya, on, monkeypatch):
    assert len(SF.THINGS) == len(set(SF.THINGS)) == 80; b = SF.boxes(raw_rows(), 416 / 832, 832, 416); assert [x["key"] for x in b] == ["ball"] and abs(b[0]["x"] - 0.4375) < 0.01 and b[0]["sure"] == 0.9 and SF.boxes(np.zeros((3549, 85), np.float32), 1, 9, 9) == []
    on("thingPlaces"); url = send(client, riya, subject()); assert client.post("/studio/things", headers=riya, json={"url": url}).status_code == 409      # its file isn't here
    assert client.get("/studio/photo-tools", headers=riya).json()["thingsReady"] is False; monkeypatch.setattr(EP, "file_of", lambda db, p: "/nowhere.onnx"); assert client.post("/studio/things", headers=riya, json={"url": url}).status_code == 503
    monkeypatch.setattr(SF, "ask", lambda *a: [{"key": "ball", "sure": 0.9, "x": 0, "y": 0, "w": 1, "h": 1}]); r = client.post("/studio/things", headers=riya, json={"url": url}).json(); assert r["things"][0]["key"] == "ball" and "never says who" in r["says"]

def test_a_missing_or_broken_file_is_todays_way(client, riya, on, monkeypatch, tmp_path):
    bad = tmp_path / "x.onnx"; bad.write_bytes(b"no"); img = np.asarray(subject())[:, :, ::-1].copy(); out = str(tmp_path / "o.png"); assert SM.cut_out(img, out, file=str(bad)) and SF.ask("far", str(bad), img) is None and SF.ask("far", None, img) is None
    on("photoBlur", "farBlur"); monkeypatch.setattr(EP, "file_of", lambda db, p: str(bad)); assert client.post("/studio/blur-back", headers=riya, json={"url": send(client, riya, subject())}).status_code == 200
    far = np.zeros((256, 256), np.uint8); far[64:220, 77:179] = 230; b = ST.blur_far(img, far); assert b.shape == img.shape and (b[380:500, 270:330] == img[380:500, 270:330]).all() and b[:60].std() < img[:60].std()


# ---- the one list ----
def test_picture_rows():
    ok = lambda im: {r["key"]: r["ok"] for r in MC.picture_rows(np.asarray(im)[:, :, ::-1].copy())}      # noqa: E731
    assert ok(subject(1080, 1350)) == {"size": True, "light": True, "sharp": True, "shape": True}; assert ok(Image.new("RGB", (900, 300), (5, 5, 5))) == {"size": False, "light": False, "sharp": False, "shape": False}
def test_brand_rows():
    im = Image.new("RGB", (800, 800), (240, 240, 240)); logo = Image.new("RGBA", (200, 100), (0, 0, 0, 0)); d = ImageDraw.Draw(logo); d.ellipse((5, 5, 95, 95), fill=(200, 0, 30, 255)); d.rectangle((110, 20, 190, 80), fill=(20, 40, 160, 255)); im.paste(logo.resize((240, 120)), (500, 640), logo.resize((240, 120))); L = np.asarray(logo)[:, :, [2, 1, 0, 3]].copy()
    a = np.asarray(im)[:, :, ::-1].copy(); kit = {"colours": ["#C8001E"], "words": ["Selvi Foods", "since 1990"]}; r = {x["key"]: x for x in MC.brand_rows(a, kit, L, "From SELVI  foods!")}
    assert r["logo"]["ok"] and r["words"] == {"key": "words", "ok": False, "says": "Not there: since 1990"}; plain = np.asarray(subject(800, 800).convert("L").convert("RGB"))[:, :, ::-1].copy(); assert MC.logo_seen(plain, L) is False and MC.colour_share(plain, ["#C8001E"]) < 0.01
    assert [x["key"] for x in MC.brand_rows(a, {}, None, None)] == ["kit"] and [x["key"] for x in MC.brand_rows(a, {"words": ["x"], "colours": ["#C8001E"]}, None, None)] == ["colours"] and MC.logo_seen(a, np.full((50, 50, 3), 90, np.uint8)) is None
def tone(sec=4, amp=0.3, noise=0.0, gaps=True):
    t = np.arange(int(sec * MC.RATE)) / MC.RATE; x = amp * np.sin(2 * np.pi * 220 * t) * ((t % 1 < 0.6) if gaps else 1) + noise * np.random.default_rng(1).standard_normal(len(t)); return np.clip(x, -1, 1).astype(np.float32)
def test_sound_rows():
    k = lambda x: {r["key"]: r["ok"] for r in MC.sound_rows(x)}      # noqa: E731
    assert k(tone()) == {"loud": True, "quiet": True, "noise": True}; assert k(tone(amp=3))["loud"] is False; assert k(tone(amp=0.01))["quiet"] is False; assert k(tone(noise=0.04))["noise"] is False; assert k(tone(gaps=False))["noise"] is True; assert k(np.zeros(64000, np.float32)) == {"sound": False}; assert k(tone(0.1)) == {"length": False}

def test_checks_over_the_server(client, riya, admin, on):
    url = send(client, riya, subject(1080, 1350)); ask = lambda who=riya, **k: client.post("/me/checks", headers=who, json={"url": url, **k})      # noqa: E731
    on("pictureCheck"); r = ask().json(); assert [g["key"] for g in r["groups"]] == ["picture"] and {c["key"] for c in r["groups"][0]["checks"]} == {"size", "light", "sharp", "shape", "rights"} and all(set(c) == {"key", "ok", "says"} for c in r["groups"][0]["checks"])
    assert ask(admin).status_code == 404 and client.post("/me/checks", headers=riya, json={"url": "../x"}).status_code == 422
    on("brandCheck"); assert [g["key"] for g in ask().json()["groups"]] == ["picture"]      # the brand kit itself is off
    on("brandKit"); assert ask().json()["groups"][1]["checks"][0]["key"] == "kit"
    assert client.put("/me/brand-kit", headers=riya, json={"colours": ["#C8281E"], "words": [" Selvi  Foods ", "Selvi Foods", ""]}).json()["words"] == ["Selvi Foods"]; assert client.put("/me/brand-kit", headers=riya, json={"colours": ["#C8281E"]}).json()["words"] == ["Selvi Foods"]      # an older app
    b = {c["key"]: c["ok"] for c in ask(text="By Selvi Foods").json()["groups"][1]["checks"]}; assert b == {"colours": True, "words": True}
    on("contentKeywords"); w = ask(text="#viral #viral").json()["groups"][0]; assert w["key"] == "words" and not w["checks"][0]["ok"]

@pytest.mark.skipif(not R.FFMPEG, reason="no FFmpeg")
def test_sound_check_and_finer_notes(client, riya, on, monkeypatch, tmp_path):
    f = str(tmp_path / "a.wav"); subprocess.run([R.FFMPEG, "-v", "error", "-y", "-f", "f32le", "-ar", "16000", "-ac", "1", "-i", "pipe:0", f], input=tone(noise=0.04).tobytes(), check=True); wav = open(f, "rb").read(); up = lambda p, b=wav: client.post(p, headers=riya, files={"file": ("a.wav", b, "audio/wav")})      # noqa: E731
    on("soundCheck"); r = up("/sound/check").json()["groups"][0]; assert r["key"] == "sound" and {c["key"]: c["ok"] for c in r["checks"]}["noise"] is False; assert up("/sound/check", b"not a sound" * 99).status_code == 415
    on("clearSound", "clearNotes"); asked = []; monkeypatch.setattr(EP, "file_of", lambda db, p: asked.append(p) or "/x.onnx"); monkeypatch.setattr(SF, "ask", lambda what, file, x, sec: asked.append(len(x)) or None)
    assert up("/sound/note").status_code == 200 and asked == []; on("noteFiner"); assert up("/sound/note").json()["audio"] and asked == ["quiet", 64000]      # not done with the file: the usual clean-up answers
    monkeypatch.setattr(SF, "ask", lambda what, file, x, sec: x * 0); d = up("/sound/note").json()["audio"]; g = str(tmp_path / "b.m4a"); open(g, "wb").write(base64.b64decode(d)); assert MC.sound_of(g)[0]["says"] == "It has no sound"


# ---- a film before it is posted ----
def wave(*parts): return [v for sec, v in parts for _ in range(round(sec * 10))]
def test_turns():
    t = lambda w, **k: CAP.turns_of({"sec": len(w) / 10, "wave": w, **k})      # noqa: E731
    w = wave((3, 85), (0.6, 5), (2, 62), (0.6, 5), (3, 84), (0.6, 5), (2, 60)); r = t(w, words=[{"w": "hello", "at": 0.1, "until": 0.4}, {"w": "yes", "at": 4, "until": 4.3}]); assert r["voices"] == 2 and [x["voice"] for x in r["turns"]] == [1, 2, 1, 2] and [x["text"] for x in r["turns"]] == ["hello", "yes", "", ""] and "estimate" in r["says"]
    one = t(wave((3, 85), (0.6, 5), (2, 83), (0.6, 5), (3, 84))); assert one["voices"] == 1 and len(one["turns"]) == 1 and "one voice" in one["says"].lower(); assert t(wave((3, 85), (0.6, 5), (4.4, 60)))["voices"] == 2; assert t([])["voices"] == 0 and t(w, silent=True)["turns"] == []; assert CAP.turns_of({"sec": 7000, "wave": [50] * 2000})["turns"] == []
def test_opening():
    v = {"sec": 10, "shots": [1.2], "wave": wave((10, 80)), "words": [{"w": "Three", "at": 0.2, "until": 0.5}, {"w": "tips", "at": 0.5, "until": 0.9}], "strip": None}; r = SS.opening_of(v); assert r["estimate"] == "strong" and all(c["ok"] for c in r["checks"]) and "no promise" in r["says"]
    b = {c["key"]: c["ok"] for c in SS.opening_of({**v, "shots": [], "wave": wave((4, 3), (6, 80)), "words": [{"w": "Hello", "at": 4, "until": 5}]})["checks"]}; assert b == {"sound": False, "loud": False, "words": False, "point": False}      # movement can't be told here, so it isn't there
    def strip(*greys): im = Image.new("L", (40 * len(greys), 72)); [im.paste(g, (i * 40, 0, i * 40 + 40, 72)) for i, g in enumerate(greys)]; f = io.BytesIO(); im.save(f, "JPEG"); return {"n": len(greys), "img": "data:image/jpeg;base64," + base64.b64encode(f.getvalue()).decode()}
    m = lambda s: SS._moves({"sec": s["n"], "strip": s, "shots": []}); assert m(strip(90, 90, 90, 90, 200)) is False and m(strip(90, 140, 90, 90)) is True; assert SS.opening_of({"sec": 9, "silent": True})["estimate"] == "weak"      # noqa: E731
def test_opening_and_turns_routes(client, riya, admin, on):
    keys = ("studioJobs", "studioProjects", "studioSmart"); on(*keys, "openingGuess", "voiceTurns"); uid = client.get("/me", headers=riya).json()["id"]; mid = "pictfilm1"
    with SessionLocal() as db: db.merge(M.MediaFile(id=mid, owner_id=uid, mime="video/mp4", size=9, kind="video", scan_status="clean", name="a.mp4")); db.commit()
    q = f"?url=/media/{mid}.mp4"; assert client.get("/studio/opening" + q, headers=riya).json() == {"ready": False} == client.get("/studio/turns" + q, headers=riya).json()
    with SessionLocal() as db: db.merge(M.KV(ns=SS.NS, key=mid, value={"owner": uid, "sec": 8, "shots": [1], "wave": wave((3, 85), (0.6, 5), (4.4, 60)), "strip": {"n": 1, "img": "x"}, "silent": False, "words": None})); db.commit()
    assert client.get("/studio/opening" + q, headers=riya).json()["estimate"] == "strong" and client.get("/studio/turns" + q, headers=riya).json()["voices"] == 2; assert client.get("/studio/opening" + q, headers=admin).status_code == 404 and client.get("/studio/turns?url=x", headers=riya).status_code == 400


# ---- the second voice ----
def test_second_voice(client, riya, admin, on, monkeypatch, tmp_path):
    say = lambda **k: client.post("/speech/say", headers=riya, json={"text": "Hello", **k})      # noqa: E731
    def prog(name, body): p = tmp_path / name; p.write_text(f"#!{sys.executable}\n" + body); p.chmod(p.stat().st_mode | stat.S_IEXEC); return str(p)
    first = prog("piper", "import sys;open(sys.argv[-1],'wb').write(b'P'*99)"); (tmp_path / "en.onnx").write_bytes(b"x"); monkeypatch.setenv("PIPER_BIN", first); monkeypatch.setenv("PIPER_VOICES", str(tmp_path)); on("speechOutput")
    assert client.get("/speech/capabilities").json()["second"] == [] and client.get("/admin/translation", headers=admin).json()["second"]["here"] is False
    log = tmp_path / "log"; monkeypatch.setenv("KOKORO_BIN", prog("two", f"import sys,os;a=sys.argv;t=sys.stdin.read();open({str(log)!r},'w').write(' '.join(a[1:5])+t+os.environ.get('HF_HUB_OFFLINE','')+str('DATABASE_URL' in os.environ));open(a[-1],'wb').write(b'K'*99)")); assert client.get("/speech/capabilities").json()["second"] == ["en", "hi"]
    assert say(second=True).json()["second"] is False and not log.exists()      # its switch is off
    on("secondVoice"); assert say().json()["second"] is False; assert say(second=True).json()["second"] is True and log.read_text() == "-l b -m bf_emmaHello1False"
    monkeypatch.setenv("KOKORO_BIN", prog("bad", "raise SystemExit(1)")); r = say(second=True); assert r.status_code == 200 and r.json()["second"] is False; assert say(second=True, lang="hi").status_code == 503 and LA.second_bin()


# ---- with the real files, on one's own computer only ----
@real
def test_real_files_say_what_they_should(tmp_path):
    import cv2, wave as W
    f = lambda n: os.path.join(FILES, n); img = cv2.imread(f("mess.jpg"))      # noqa: E731
    for n, p in (("u2netp.onnx", "cutout"), ("yolox_nano.onnx", "places"), ("midas_small.onnx", "far"), ("gtcrn.onnx", "quiet")): _, size, mark = next(iter(EP.PACKS[p][2].values())); b = open(f(n), "rb").read(); assert len(b) == size and hashlib.sha256(b).hexdigest() == mark
    assert {"person", "ball"} <= {x["key"] for x in SF.ask("places", f("yolox_nano.onnx"), img)}; far = SF.ask("far", f("midas_small.onnx"), img); assert far[120:160, 100:130].mean() > far[:30].mean() + 60
    a = SM.alpha_of(img, str(tmp_path / "a.png"), 1400, f("u2netp.onnx")); assert a[150, 240] > 240 and a[20, 20] == 0 and PC.cut_fine(np.full((300, 300, 3), 90, np.uint8), f("u2netp.onnx")) is None
    r = lambda n: np.frombuffer(W.open(f(n)).readframes(10**9), np.int16).astype(np.float32) / 32768; x, want = r("mix.wav"), r("enh_stream.wav"); y = SF.ask("quiet", f("gtcrn.onnx"), x, 30); n = min(len(y), len(want)); assert len(y) == len(x) and np.corrcoef(y[:n], want[:n])[0, 1] > 0.999      # noqa: E731


# ---- the review of 26 Dec: big pictures, the way back, what is said ----
def whole_enlarge(img):
    import cv2
    h, w = img.shape[:2]; big = cv2.resize(img, (w * 2, h * 2), interpolation=cv2.INTER_LANCZOS4); k = np.ones((3, 3), np.uint8); lo, hi = (cv2.resize(f(img, k), (w * 2, h * 2), interpolation=cv2.INTER_NEAREST) for f in (cv2.erode, cv2.dilate))
    return np.minimum(np.maximum(cv2.addWeighted(big, 1.35, cv2.GaussianBlur(big, (0, 0), 1.4), -0.35, 0), lo), hi)
def test_strips_leave_no_seam():
    import cv2
    img = np.random.default_rng(3).integers(0, 256, (600, 90, 3), np.uint8); assert (ME.enlarge(img) == whole_enlarge(img)).all()      # 1, 2: the same as in one piece
    small = np.random.default_rng(4).random((40, 30), np.float32); assert np.abs(np.vstack([ME.part(small, 700, 500, a, min(700, a + ME.ROWS)) for a in range(0, 700, ME.ROWS)]) - cv2.resize(small, (500, 700), interpolation=cv2.INTER_LINEAR)).max() < 0.04
    a = np.full((600, 50, 3), 100, np.uint8); ME.over(a, (0, 200, 0), np.float32([[1.0], [0.0]])); assert tuple(a[0, 0]) == (0, 200, 0) and tuple(a[-1, 0]) == (100, 100, 100)
def test_big_pictures_are_worked_on_small(monkeypatch):
    import cv2
    seen = []; cut, blur = cv2.grabCut, cv2.GaussianBlur; monkeypatch.setattr(cv2, "grabCut", lambda i, *a: seen.append(i.shape) or cut(i, *a)); monkeypatch.setattr(cv2, "GaussianBlur", lambda i, *a, **k: seen.append(i.shape) or blur(i, *a, **k))
    img = np.asarray(subject(2400, 3200))[:, :, ::-1].copy(); was = img.copy(); far = np.zeros((256, 256), np.uint8); far[64:220, 77:179] = 230
    for b in (ST.blur_back(img), ST.blur_far(img, far)): assert b.shape == img.shape and (img == was).all() and (b[1700:1750, 1150:1250] == img[1700:1750, 1150:1250]).mean() > 0.9 and b[:200].std() < img[:200].std() / 2
    assert seen and max(max(s[:2]) for s in seen) <= 1000; assert ST.blur_far(img, np.full((256, 256), 128, np.uint8)) is None      # 9: nothing lies behind, so today's blur does it
def test_one_place_until_it_is_saved(client, riya, on, monkeypatch):
    on("newBackground", "enlargePhoto", "photoBlur"); url = send(client, riya, subject()); free = []; save = ME._save; monkeypatch.setattr(ME, "_save", lambda *a: free.append(SM._cutting._value) or save(*a))
    for p, b in (("new-back", {"colour": "#00ff00"}), ("enlarge", {}), ("blur-back", {})): assert client.post(f"/studio/{p}", headers=riya, json={"url": url, **b}).status_code == 200
    assert free == [1, 1, 1] and SM._cutting._value == 2; plain = send(client, riya, Image.new("RGB", (300, 300), (90, 90, 90))); assert client.post("/studio/new-back", headers=riya, json={"url": plain, "colour": "#00ff00"}).status_code == 422 and SM._cutting._value == 2
@pytest.mark.parametrize("mode,ext", [("RGB", "jpg"), ("RGB", "png"), ("RGBA", "png"), ("LA", "png"), ("P", "png"), ("L", "jpg"), ("CMYK", "jpg")])
@pytest.mark.parametrize("turn", [1, 6])
def test_opening_small_shows_the_same_picture(tmp_path, mode, ext, turn):
    im = subject(1200, 800).convert(mode); p = str(tmp_path / f"a.{ext}"); ex = Image.Exif(); ex[274] = turn; im.save(p, exif=ex); a, b = ME.load(p), ME.load(p, 300)
    w, h = (800, 1200) if turn == 6 else (1200, 800); assert a.shape == (h, w, 3) and b.shape == (h // 4, w // 4, 3) and ME.size_of(p) == (w, h); import cv2; assert np.abs(cv2.resize(a, (w // 4, h // 4), interpolation=cv2.INTER_AREA).astype(int) - b).mean() < 4
    assert ME.load(p, 300, alpha=True).shape[2] == (4 if mode in ("RGBA", "LA") else 3)

@pytest.mark.skipif(not R.FFMPEG, reason="no FFmpeg")
def test_finer_notes_always_go_back(client, riya, on, monkeypatch, tmp_path):      # 3
    f = str(tmp_path / "a.wav"); subprocess.run([R.FFMPEG, "-v", "error", "-y", "-f", "f32le", "-ar", "16000", "-ac", "1", "-i", "pipe:0", f], input=tone(noise=0.04).tobytes(), check=True); wav = open(f, "rb").read(); on("clearSound", "clearNotes", "noteFiner"); monkeypatch.setattr(EP, "file_of", lambda db, p: "/x.onnx")
    up = lambda: client.post("/sound/note", headers=riya, files={"file": ("a.wav", wav, "audio/wav")}); real_ff = CS._ffmpeg; usual = []      # noqa: E731
    def bad(match, err):
        def go(*a, secs):
            if match in a: raise err
            usual.append("-af" in a); return real_ff(*a, secs=secs)
        return go
    from fastapi import HTTPException
    monkeypatch.setattr(SF, "ask", lambda w, file, x, sec: x)
    for match, err in (("16000", HTTPException(503, "slow")), ("pipe:9", None), ("f32le", OSError("full"))): usual.clear(); monkeypatch.setattr(CS, "_ffmpeg", bad(match, err)); r = up(); assert r.status_code == 200 and r.json()["audio"] and usual[-1] is (err is not None)
    def encode(*a, secs):
        if "-i" in a and str(a[a.index("-i") + 1]).endswith("note.raw"): raise HTTPException(503, "slow")
        usual.append("-af" in a); return real_ff(*a, secs=secs)
    usual.clear(); monkeypatch.setattr(CS, "_ffmpeg", encode); assert up().status_code == 200 and usual == [False, True]
    def broken(*a): raise RuntimeError("anything")
    usual.clear(); monkeypatch.setattr(CS, "_ffmpeg", bad("-", None)); monkeypatch.setattr(SF, "ask", broken); assert up().status_code == 200 and usual == [False, True]

def test_a_logo_of_any_kind(client, riya, on, monkeypatch, tmp_path):      # 8
    import cv2
    img = np.asarray(subject(400, 500))[:, :, ::-1].copy(); logo = np.random.default_rng(1).integers(0, 65536, (60, 120, 3)).astype(np.uint16); assert MC.logo_seen(img, logo) is False
    monkeypatch.setattr(MC, "_logo_seen", lambda *a: cv2.cvtColor(np.zeros((2, 2), np.float64), cv2.COLOR_BGR2GRAY)); assert MC.logo_seen(img, logo) is None; monkeypatch.undo()
    f = str(tmp_path / "l.png"); cv2.imwrite(f, logo); assert ME.load(f, 600, alpha=True).dtype == np.uint8
def test_the_checks_with_a_16_bit_logo(client, riya, on):
    import cv2
    url = send(client, riya, subject(1080, 1350)); uid = client.get("/me", headers=riya).json()["id"]; b = cv2.imencode(".png", np.random.default_rng(1).integers(0, 65536, (60, 120, 3)).astype(np.uint16))[1].tobytes(); open(os.path.join(R.media_dir(), "pictlogo16.png"), "wb").write(b)
    with SessionLocal() as db: db.merge(M.MediaFile(id="pictlogo16", owner_id=uid, mime="image/png", size=len(b), kind="image", scan_status="clean", name="l")); db.commit()
    on("pictureCheck", "brandCheck", "brandKit"); assert client.put("/me/brand-kit", headers=riya, json={"logo": "/media/pictlogo16.png"}).status_code == 200; r = client.post("/me/checks", headers=riya, json={"url": url}); assert r.status_code == 200, r.text
    g = {x["key"]: x["checks"] for x in r.json()["groups"]}; assert g["brand"] == [{"key": "logo", "ok": False, "says": "Your logo was not found. It may be missing, very small, turned or covered"}] and [c["says"] for c in g["picture"] if c["key"] == "rights"] == ["Not found among the newest public posts"]
def test_the_files_own_size_is_told(): assert MC.picture_rows(np.asarray(subject(1536, 1024))[:, :, ::-1].copy(), (6000, 4000))[0]["says"] == "6000 × 4000"      # 13

@pytest.mark.parametrize("first", ["வணக்கம்", "नमस्ते", "नमस्कार", "నమస్కారం", "നമസ്കാരം", "ನಮಸ್ಕಾರ", "Hello", "Namaskaram", "welcome back,"])
def test_greetings(first): assert SS.GREET.match(first + " friends") and SS.GREET.match(first)      # 10
@pytest.mark.parametrize("first", ["Hidden places", "History of Salem", "Three tips", "Heymans"])
def test_no_greetings(first): assert not SS.GREET.match(first)
def test_vowel_signs_count():      # 12
    ok = lambda word, text: next(r["ok"] for r in MC.brand_rows(None, {"words": [word]}, None, text))      # noqa: E731
    assert not ok("काका", "केकी") and ok("काका", "मेरे काका!") and ok("செல்வி", "இது செல்வி, உணவகம்") and not ok("செல்வி", "செல்வம்") and ok("Selvi Foods", "SELVI_foods.") and ok("Café", "cafe\u0301")

def test_no_new_try_right_after_a_fault(monkeypatch):      # 16
    import time
    got, row = [], {"on": True, "noteAt": time.time() * 1000 - 60_000}; monkeypatch.setattr(EP, "begin", lambda p: got.append(p)); monkeypatch.setattr(EP, "here", lambda p: False); monkeypatch.setattr(EP.N, "get", lambda *a: row)
    assert EP.file_of(None, "far") is None and got == []; row["noteAt"] -= EP.AGAIN; assert EP.file_of(None, "far") is None and got == [["far"]]
def test_second_voice_leaves_nothing_half_and_runs_alone(client, riya, on, monkeypatch, tmp_path):      # 6, 17
    p = tmp_path / "two"; p.write_text(f"#!{sys.executable}\nimport sys;sys.stdin.read();open(sys.argv[-1],'wb').write(b'K'*99);sys.exit(1)"); p.chmod(0o755); monkeypatch.setenv("KOKORO_BIN", str(p)); monkeypatch.setenv("PIPER_VOICES", str(tmp_path)); on("speechOutput", "secondVoice"); wavs = lambda: {f for f in os.listdir(R.media_dir()) if f.endswith(".wav")}; was = wavs()      # noqa: E731
    assert client.post("/speech/say", headers=riya, json={"text": "Hello", "lang": "hi", "second": True}).status_code == 503 and wavs() == was
    with LA._alone(0) as a, LA._alone(0) as b: assert a and not b
    with LA._alone(0) as a: assert a
def test_enlarge_asks_whose_picture_it_is(client, riya, on, monkeypatch):      # 18
    on("enlargePhoto"); url = send(client, riya, subject(300, 400)); monkeypatch.setattr(ME, "_theirs", lambda *a: "@someone"); assert client.post("/studio/enlarge", headers=riya, json={"url": url}).status_code == 403
def test_a_background_from_the_real_festival_list(client, riya, on):      # joined with festival_looks.py
    on("newBackground"); assert client.get("/studio/photo-tools", headers=riya).json()["festivals"] == []; on("festivalCalendar", "festivalLooks"); f = client.get("/studio/photo-tools", headers=riya).json()["festivals"]; from app import festival_looks as FL
    assert len(f) > 50 and "martyrs-day" not in {x["id"] for x in f} and {x["id"] for x in f} <= set(FL.book()["by"]); one = next(x for x in f if x["id"] == "new-year"); r = client.post("/studio/new-back", headers=riya, json={"url": send(client, riya, subject()), "festival": "new-year"}); assert r.status_code == 200, r.text
    assert r.json()["scene"] is False; top = np.asarray(pic(client, riya, r.json()["url"]))[:3].reshape(-1, 3).mean(0); want = [int(one["look"][0][i:i + 2], 16) for i in (1, 3, 5)]; assert np.abs(top - want).max() < 60
def test_the_scene_of_a_festival_stands_behind(client, riya, on, monkeypatch, tmp_path):
    on("newBackground", "festivalCalendar", "festivalLooks"); f = client.get("/studio/photo-tools", headers=riya).json()["festivals"]; assert all(x["pic"] for x in f)      # each of them has its large picture
    url = send(client, riya, subject()); go = lambda **k: client.post("/studio/new-back", headers=riya, json={"url": url, "festival": "diwali", **k}).json()      # noqa: E731
    a, b = go(scene=True), go(); assert a["scene"] is True and b["scene"] is False; x, y = (np.asarray(pic(client, riya, q["url"])).astype(int) for q in (a, b)); assert x.shape == y.shape and np.abs(x[:80] - y[:80]).mean() > 5
    big = PT.scene_back("diwali", 1080, 1440); assert big.shape == (1440, 1080, 3) and big.std() > 10
    monkeypatch.setattr(PT, "SCENES", type(PT.SCENES)(tmp_path)); assert go(scene=True)["scene"] is False      # no file: its colours, and it says so
@pytest.mark.parametrize("turn", range(1, 9))
def test_a_small_copy_is_turned_the_same_way(tmp_path, turn):
    im = Image.new("RGB", (800, 600), (10, 10, 10)); d = ImageDraw.Draw(im); d.rectangle((0, 0, 200, 150), fill=(250, 0, 0)); d.rectangle((600, 0, 800, 150), fill=(0, 250, 0)); p = str(tmp_path / "a.jpg"); ex = Image.Exif(); ex[274] = turn; im.save(p, exif=ex, quality=95); a, b = ME.load(p), ME.load(p, 200)
    import cv2; assert np.abs(cv2.resize(a, b.shape[1::-1], interpolation=cv2.INTER_AREA).astype(int) - b).mean() < 4
