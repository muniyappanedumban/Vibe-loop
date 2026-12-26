"""The AI emergency stop and a person's own AI switch: every place, and what they must never stop."""
import ast, os, pathlib, secrets
import pytest
from app import ai_stop as A, captions, cutroom, hls, models as M, render, studio_fx
from app.db import SessionLocal
from tests.test_v5 import set_features
from tests.test_hardening import PNG

ME = "usr_riya"
def stop(on):
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key=A.KEY, value={"on": on})); db.commit()
def own(value):
    with SessionLocal() as db: u = db.get(M.User, ME); u.settings = {**(u.settings or {}), "aiEnabled": value}; db.commit()
def kv(ns, key):
    with SessionLocal() as db: r = db.get(M.KV, (ns, key)); return dict(r.value) if r else None
def put(ns, key, **v):
    with SessionLocal() as db: db.merge(M.KV(ns=ns, key=key, value={"status": "queued", "owner": ME, "at": M.now_ms(), **v})); db.commit()
def upload(kind="video", mime="video/mp4", ext="mp4"):
    mid = secrets.token_hex(12)
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id=ME, mime=mime, size=5, kind=kind, duration_sec=3, public=True)); db.commit()
    with open(os.path.join(render.media_dir(), f"{mid}.{ext}"), "wb") as f: f.write(b"x")
    return f"/media/{mid}.{ext}"
def video_post(url):
    with SessionLocal() as db:
        p = M.Post(id=M.nid("p"), author_id=ME, kind="motion", text="x", interest="Life", mood="Happy", tags=[], at=M.now_ms(), audience="public", media_url=url, media_kind="video"); db.add(p); db.commit(); return p.id

@pytest.fixture(autouse=True)
def quiet(monkeypatch, client, admin):
    """No ffmpeg, no threads: what would start is noted."""
    started = []
    class T:
        def __init__(self, target=None, args=(), **k): self.t, self.a = target, args
        def start(self): started.append((self.t.__module__, self.t.__name__, *self.a))
    for m in (cutroom, studio_fx, hls): monkeypatch.setattr(m.threading, "Thread", T)
    monkeypatch.setattr(render, "FFMPEG", "ffmpeg"); monkeypatch.setattr(studio_fx, "beats_of", lambda p: {"bpm": 1, "beats": []}); monkeypatch.setattr(studio_fx, "_check_height", lambda *a: None); monkeypatch.setattr(captions, "capable", lambda: True)
    set_features(client, admin, videoRender=True, autoCaptions=True, hlsRenditions=True, chatbot=True)   # R114 port: Saathi has its own master switch (chatbot) on the tip
    yield started
    stop(False)

# every way to start a job: name → (client, header) → response
def saathi(c, h): return c.post("/assistant/conversations", headers=h, json={})
def saathi_msg(c, h):
    put("assistantConv", "asc_t", user=ME, module="glow", lang="en", messages=[])
    return c.post("/assistant/conversations/asc_t/messages", headers=h, json={"text": "support hours"})
STARTS = {
    "captions": lambda c, h: c.post(f"/posts/{video_post(upload())}/captions/auto", headers=h),
    "cut room": lambda c, h: c.post("/cutroom/jobs", headers=h, json={"clips": [{"mediaUrl": upload()}, {"mediaUrl": upload()}]}),
    "effects": lambda c, h: c.post("/studio/fx", headers=h, json={"op": "boomerang", "videoUrl": upload()}),
    "beats": lambda c, h: c.get(f"/studio/beats?audioUrl={upload()}", headers=h),
    "streaming versions": lambda c, h: c.post("/media/hls", headers=h, json={"url": upload()}),
    "saathi": saathi, "saathi message": saathi_msg,
}

@pytest.mark.parametrize("name", STARTS)
def test_the_stop_refuses_a_new_job_and_writes_nothing(client, riya, quiet, name):
    stop(True)
    if name == "saathi message": put("assistantConv", "asc_t", user=ME, module="glow", lang="en", messages=[])
    with SessionLocal() as db: n = db.query(M.KV).filter(M.KV.ns.in_([captions.NS, cutroom.NS, studio_fx.NS, hls.NS, "assistantConv"])).count()
    r = STARTS[name](client, riya); assert (r.status_code, r.json()["detail"]) == (503, A.WORDS)
    with SessionLocal() as db: assert db.query(M.KV).filter(M.KV.ns.in_([captions.NS, cutroom.NS, studio_fx.NS, hls.NS, "assistantConv"])).count() == n
    assert quiet == []

@pytest.mark.parametrize("name", STARTS)
def test_without_the_stop_it_starts(client, riya, quiet, name): assert STARTS[name](client, riya).status_code == 200

@pytest.mark.parametrize("name", STARTS)
def test_a_persons_own_off_reaches_captions_and_saathi_only(client, riya, quiet, name):
    own(False); r = STARTS[name](client, riya)
    if name in ("captions", "saathi", "saathi message"): assert (r.status_code, r.json()["detail"]) == (403, A.OWN)
    else: assert r.status_code == 200

@pytest.mark.parametrize("value", [True, None, "no", 0])
def test_only_an_explicit_off_counts_as_off(value): assert A.own_off(M.User(settings={"aiEnabled": value})) is False

def test_a_video_post_is_still_posted_and_waits(client, riya, quiet, monkeypatch):
    ran = []; monkeypatch.setattr(render, "process", lambda db, row: ran.append(row.key))
    stop(True); url = upload()
    r = client.post("/posts", headers=riya, json={"kind": "motion", "text": "x", "mediaUrl": url}); assert r.status_code == 200
    assert render.run_pending() == 0 and ran == [] and kv(render.NS, r.json()["id"])["status"] == "queued"
    stop(False); assert render.run_pending() >= 1 and r.json()["id"] in ran

def test_captions_wait_too(client, quiet, monkeypatch):
    ran = []; monkeypatch.setattr(captions, "process", lambda db, row: ran.append(row.key)); put(captions.NS, "p_wait", postId="p_wait")
    stop(True); captions.run_pending(); assert ran == [] and kv(captions.NS, "p_wait")["status"] == "queued"
    stop(False); captions.run_pending(); assert "p_wait" in ran

@pytest.mark.parametrize("ns,run", [(cutroom.NS, lambda: cutroom._run("j1")), (studio_fx.NS, lambda: studio_fx._run("j1")), (hls.NS, lambda: hls.build("j1", "/media/j1.mp4"))], ids=["cut room", "effects", "streaming"])
def test_a_job_that_meets_the_stop_is_kept_and_goes_on_once(client, quiet, ns, run):
    put(ns, "j1"); stop(True); run()
    v = kv(ns, "j1"); assert v["status"] == "queued" and v["held"] is True and not v.get("error")
    assert A.resume_all() == 0 and quiet == []
    stop(False); assert A.resume_all() == 1 and quiet[0][2] == "j1" and "held" not in kv(ns, "j1")
    assert A.resume_all() == 0 and len(quiet) == 1

def test_a_job_that_was_never_held_is_not_started_twice(client, quiet):
    put(cutroom.NS, "j2"); assert A.resume_all() == 0 and quiet == []

@pytest.mark.parametrize("value,want", [(None, False), ({"on": False}, False), ({"on": True}, True), ({}, True), ({"on": None}, True), ({"on": "x"}, True)])
def test_what_cannot_be_read_counts_as_stopped(client, value, want):
    with SessionLocal() as db:
        if r := db.get(M.KV, ("kill", A.KEY)): db.delete(r); db.commit()
        if value is not None: db.add(M.KV(ns="kill", key=A.KEY, value=value)); db.commit()
        assert A.stopped(db) is want
def test_a_read_that_fails_counts_as_stopped():
    class Db:
        def get(self, *a, **k): raise RuntimeError("down")
        def rollback(self): pass
    assert A.stopped(Db()) is True

def test_the_admins_key_test_is_refused_too(client, admin, monkeypatch):
    from app import routes_integrations as RI
    called = []; monkeypatch.setattr(RI, "test_ai", lambda cfg: called.append(1) or {"ok": True, "message": ""}); stop(True)
    assert client.post("/admin/integrations/ai/test", headers=admin).status_code == 503 and called == []
def test_a_staff_retry_is_refused_and_changes_nothing(client, admin):
    put(render.NS, "p_x", status="failed", postId="p_x"); stop(True)
    assert client.post("/admin/render/p_x/retry", headers=admin).status_code == 503 and kv(render.NS, "p_x")["status"] == "failed"
    stop(False); assert client.post("/admin/render/p_x/retry", headers=admin).status_code == 200 and kv(render.NS, "p_x")["status"] == "queued"

# ---- never stopped ----
def test_uploads_and_their_safety_check_go_on(client, riya, monkeypatch):
    from app import routes_trust as RT
    seen = []; real = RT.on_new_media; monkeypatch.setattr(RT, "on_new_media", lambda *a: (seen.append(1), real(*a))[1])
    stop(True); r = client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}); assert r.status_code == 200 and seen == [1]
def test_a_person_is_still_reached(client, riya):
    """R114 port: on the tip Saathi's handover follows Saathi's own switch (test_r44_chatbot: off refuses handover), and the stop takes Saathi
    off; a person is reached through Speak Up, which never asks the AI switches. Seeing and deleting one's own Saathi talks go on."""
    put("assistantConv", "asc_h", user=ME, module="glow", lang="en", messages=[{"from": "user", "text": "help", "at": 1}]); stop(True); own(False)
    r = client.post("/speakup", headers=riya, json={"category": "other", "targetType": "none", "details": "I need a person, please"}); assert r.status_code == 200, r.text
    assert client.get("/assistant/conversations", headers=riya).status_code == 200; gone = client.delete("/assistant/conversations/asc_h", headers=riya); assert gone.status_code == 200
def test_what_was_made_stays_readable(client, riya):
    put(cutroom.NS, "j3", status="done", mediaUrl="/media/x.mp4"); stop(True)
    assert client.get("/cutroom/jobs/j3", headers=riya).json()["status"] == "done"

def test_speech_and_translation_stop_too(client, riya, monkeypatch):
    from app.config_resolver import BASE
    for f in ("speechOutput", "speechInput", "translation", "voiceTranscripts"): monkeypatch.setitem(BASE["features"], f, True)
    stop(True)
    for path, b in (("/speech/say", {"text": "hello"}), ("/translate", {"text": "hello", "target": "hi"})):
        r = client.post(path, headers=riya, json=b); assert r.status_code == 503 and A.WORDS in r.text, path
    for on, words in ((True, A.WORDS), (False, "type instead")):      # a spoken clip that can't be read is deleted too
        stop(on); url = upload("audio", "audio/mp4", "m4a"); monkeypatch.setattr(captions, "capable", lambda: False)
        r = client.post("/speech/transcribe", headers=riya, json={"url": url}); assert r.status_code == 503 and words in r.text
        assert not os.path.exists(os.path.join(render.media_dir(), url.split("/")[-1]))
        with SessionLocal() as db: assert db.get(M.MediaFile, url.split("/")[-1].split(".")[0]) is None

# ---- complete: whoever starts a program or an outside AI call has a row ----
KNOWN = {"people3d.py": "asks", "rji_vision.py": "asks", "meaning_search.py": "asks", "read_text.py": "never stopped: reads the words in a photo with a plain program (Tesseract), no AI", "captions.py": "asks", "cutroom.py": "asks", "studio_fx.py": "asks", "hls.py": "asks", "render.py": "asks",
         "media_privacy.py": "never stopped: location data", "routes_uploads.py": "never stopped: reads a file's length",
         "magic_filters.py": "asks", "local_ai.py": "asks", "speech.py": "asks", "routes_render.py": "asks", "media_helpers.py": "asks", "video_ops.py": "asks", "dubbing.py": "asks",
         "studio_looks.py": "asks", "studio_ffmpeg.py": "runs inside studio_jobs' queue (studio_jobs.run_once asks ai_stop before every batch)",          # R114 port: on the tip since the branch
         "near_copies.py": "never stopped: compares pictures, no AI", "colour_search.py": "never stopped: the main colours of a photo, no AI",
         "timeline_render.py": "inside render's job (render.py asks before every job); can_burn only lists ffmpeg's filters",
         "wm_copy.py": "asks",
         "clear_sound.py": "never stopped: plain sound and picture filters, no AI",
         "studio_render.py": "runs inside studio_jobs' queue (studio_jobs.run_once asks ai_stop before every batch)",
         "studio_smart.py": "asks",      # runs inside studio_jobs' queue; reading speech also asks the person's own switch (reads)
         "studio_desk.py": "never stopped: staff time how fast the server makes a test film, no AI",
         "magic_video.py": "runs inside studio_jobs' queue (studio_jobs.run_once asks before every batch)",
         "rji_studio.py": "asks", "studio_voice.py": "asks", "rji_voice.py": "asks",
         "rji_avatar.py": "never stopped: engine wrapper run only inside rji_studio's job (run_studio asks ai_stop before every batch)",
         "loop_magic.py": "inside render's job (render.py asks before every job); apply() runs only from render.process, ffprobe reads the length",
         "media_positions.py": "never stopped: a tool the owner runs by hand (nothing in the server calls it); reads a file's own data, no AI",
         "media_sizes.py": "never stopped: smaller copies of pictures, no AI",
         "studio_angles.py": "asks",
         "ad_pictures.py": "never stopped: moves the layers of the person's own ad picture (ffmpeg, no shell, 150 s), no AI",
         "maker_video.py": "never stopped: joins the person's own finished slides into a video, no AI",
         "city3d.py": "never stopped: joins the pictures, words and music of the person's own map video (ffmpeg, no shell, 240 s), no AI",
         "photo_paper_extras.py": "never stopped: cuts the short film of the person's own moving photo (render.run), no AI",
         "social_more.py": "never stopped: cuts a sticker from the person's own photo in a separate program (20 s), and finds scene changes in a video (25 s), no AI",
         "shop_guide_film.py": "never stopped: joins the drawings and words of a shop guide into a video (ffmpeg, no shell, 120 s), no AI",
         "chat_markup.py": "never stopped: burns the person's own words and stickers into their own photo or video (ffmpeg), no AI",
         "duet_sync.py": "never stopped: compares small grey pictures of two videos to line them up (ffmpeg, no shell, 60 s), no AI",
         "engine_chat.py": "never stopped: how loud a voice note is, for its wave (ffmpeg, no shell, 30 s), no AI",
         "see_files.py": "never stopped: looks at one photo or cleans one voice note on this server, in a separate program with a time limit (page 99); its own switches, nothing leaves the server",
         "media_checks.py": "never stopped: reads how loud a recording is (ffmpeg, no shell, 25 s), no AI",
         "make_pictures.py": "never stopped: makes a short film from the staff's own drawn pictures (ffmpeg, no shell, 150 s), no AI",
         }
def test_every_file_that_runs_a_program_is_known():
    app = pathlib.Path(A.__file__).parent; found = set()
    for p in app.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("run", "Popen", "check_output", "check_call", "call") and isinstance(n.func.value, ast.Name) and n.func.value.id in ("subprocess", "render"): found.add(p.name)
    assert found == set(KNOWN), found ^ set(KNOWN)
    for f, why in KNOWN.items(): assert ("ai_stop" in (app / f).read_text()) is (why == "asks"), f
def test_nobody_calls_an_ai_provider_unasked():
    app = pathlib.Path(A.__file__).parent
    assert {p.name for p in app.rglob("*.py") if any(h in p.read_text() for h in ("api.anthropic.com", "api.openai.com", "generativelanguage.googleapis.com"))} == {"routes_integrations.py"}


def test_only_its_own_route_switches_ai_on_again(client, riya):
    """An app that echoes the whole settings object can say no, never yes."""
    get = lambda: client.get("/me/ai", headers=riya).json()["on"]
    assert get() is True
    for yes in (True, None, "true", 1):
        assert client.put("/settings", headers=riya, json={"aiEnabled": False, "currency": "INR"}).status_code == 200 and get() is False
        assert client.put("/settings", headers=riya, json={"aiEnabled": yes, "currency": "INR"}).status_code == 200 and get() is False, yes
    assert client.put("/me/ai", headers=riya, json={"on": True}).json() == {"on": True} and get() is True
    assert client.put("/me/ai", headers=riya, json={"on": False}).json() == {"on": False} and get() is False
    for bad in ({}, {"on": None}, {"on": "true"}, {"on": 1}): assert client.put("/me/ai", headers=riya, json=bad).status_code == 422 and get() is False, bad
    assert client.get("/me/ai").status_code == 401 and client.put("/me/ai", json={"on": True}).status_code == 401

def test_unit_an_echo_says_no_but_never_yes():
    from app.user_json import accept
    assert accept("settings", {"aiEnabled": False, "currency": "INR"}) == {"aiEnabled": False, "currency": "INR"}
    for v in (True, None, "false", 0, 1, [], {}): assert accept("settings", {"aiEnabled": v, "currency": "INR"}) == {"currency": "INR"}, v
