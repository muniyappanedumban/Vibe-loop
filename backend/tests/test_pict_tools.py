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
