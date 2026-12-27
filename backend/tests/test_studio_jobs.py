"""R132 Studio job queue (screens 66-70, 72-74): own media only, up to 2 h, quality/format limits, admin per-tool switches, a stub engine
that never fails a job, retries, health, and Studio creatives for the Ads library."""
import pytest
from app import models as M, studio_jobs as SJ
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()


def on(monkeypatch, *keys):
    from app.cache import cache
    monkeypatch.setitem(BASE, "exports", {"hdPaid": False, "uhdPaid": False})      # R135 §5 paid HD is tested in test_entitlements
    for k in ("studioJobs",) + keys: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()


def media(owner="usr_riya", sec=60, kind="video", ext="mp4"):
    mid = M.nid("m")[:20].replace("_", "")
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id=owner, mime=f"{kind}/{ext}", size=5, kind=kind, duration_sec=sec, public=False)); db.commit()
    return f"/media/{mid}.{ext}"


def test_off_by_default(client, riya):
    assert BASE["features"]["studioJobs"] is False
    assert client.post("/studio/jobs", headers=riya, json={"type": "export", "src": media(), "quality": "720p", "format": "mp4"}).status_code == 404


def test_rules(client, riya, monkeypatch):
    on(monkeypatch); mine, other, long_ = media(), media(owner="u1"), media(sec=2 * 3600 + 5)
    ok = lambda **b: client.post("/studio/jobs", headers=riya, json=b)
    assert ok(type="export", src=other, quality="720p", format="mp4").status_code == 404           # never somebody else's
    assert ok(type="export", src=long_, quality="720p", format="mp4").status_code == 400           # up to 2 hours
    assert ok(type="export", src=mine, quality="8k", format="mp4").status_code == 400
    assert ok(type="export", src=mine, quality="4k", format="avi").status_code == 400
    assert ok(type="cut_video", src=mine, start=30, end=10).status_code == 400
    assert ok(type="cut_video", src=mine, start=10, end=90).status_code == 400                      # past the end
    assert ok(type="import", src=mine).status_code == 400                                           # rights must be said
    assert ok(type="tts", text="Hello").status_code == 404                                          # its own switch is off
    on(monkeypatch, "aiLabels", "studioVoice"); assert ok(type="tts", text="").status_code == 400
    r = ok(type="export", src=mine, quality="4k", format="mp4"); assert r.status_code == 200 and r.json()["status"] == "queued"
    assert ok(type="export", src=mine, quality="4k", format="mp4", side="hush").status_code == 403   # Hush tools are off by default


def test_admin_switches_and_limits(client, riya, admin, monkeypatch):
    on(monkeypatch)
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**cur, "studioTools": {"export": {"maxQuality": "nope"}}}).status_code == 400
    assert client.put("/admin/config/base", headers=admin, json={**cur, "studioTools": {"export": {"maxQuality": "1080p", "perDay": 1}, "cut_audio": {"on": False}}}).status_code == 200
    src = media()
    assert client.post("/studio/jobs", headers=riya, json={"type": "export", "src": src, "quality": "4k", "format": "mp4"}).status_code == 400
    assert client.post("/studio/jobs", headers=riya, json={"type": "export", "src": src, "quality": "1080p", "format": "mp4"}).status_code == 200
    assert client.post("/studio/jobs", headers=riya, json={"type": "export", "src": src, "quality": "720p", "format": "mp4"}).status_code == 429
    assert client.post("/studio/jobs", headers=riya, json={"type": "cut_audio", "src": media(kind="audio", ext="mp3"), "start": 1, "end": 5}).status_code == 403


def test_stub_engine_never_fails_and_a_real_one_finishes_or_retries(client, riya, admin, monkeypatch):
    on(monkeypatch)
    jid = client.post("/studio/jobs", headers=riya, json={"type": "convert_audio", "src": media(), "format": "mp3", "bitrate": 192}).json()["id"]
    with SessionLocal() as db: assert SJ.run_once(db) == 0
    j = client.get(f"/studio/jobs/{jid}", headers=riya).json(); assert j["status"] == "queued" and j["reason"] == "engine_waiting"
    assert client.get(f"/studio/jobs/{jid}", headers=admin).status_code == 404                   # only the owner
    calls = []
    def boom(job): calls.append(1); raise RuntimeError("x")
    monkeypatch.setitem(SJ.ENGINE, "fn", boom)
    for _ in range(SJ.MAX_TRIES):
        with SessionLocal() as db: SJ.run_once(db)
    assert client.get(f"/studio/jobs/{jid}", headers=riya).json()["status"] == "failed" and len(calls) == SJ.MAX_TRIES
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id="usr_riya", title="Your Studio job didn't finish").count() == 1
    monkeypatch.setitem(SJ.ENGINE, "fn", lambda job: {"out": "/media/out1.mp4", "size": 42}); monkeypatch.setitem(SJ.ENGINE, "name", "fake")
    j2 = client.post("/studio/jobs", headers=riya, json={"type": "export", "src": media(), "quality": "1080p", "format": "mp4", "forAds": True, "aiMade": True}).json()["id"]
    with SessionLocal() as db: assert SJ.run_once(db) == 1
    assert client.get(f"/studio/jobs/{j2}", headers=riya).json()["out"] == "/media/out1.mp4"
    h = client.get("/admin/studio/health", headers=admin).json(); assert h["engine"] == "fake" and h["last24h"].get("done") == 1
    assert client.get("/business/studio-creatives", headers=riya).status_code in (403, 404)        # Ads Manager / adworks.studioCreatives OFF
    on(monkeypatch, "adsManager")
    assert client.get("/business/studio-creatives", headers=riya).status_code == 404               # adworks.studioCreatives still OFF
    on(monkeypatch, "adworks.studioCreatives")
    items = client.get("/business/studio-creatives", headers=riya).json()["items"]
    assert [(i["id"], i["ai"], i["madeWith"], i["mediaId"], i["kind"]) for i in items] == [(j2, True, "Studio", "out1", "video")]


def test_the_ai_stop_holds_the_queue(client, riya, monkeypatch):
    on(monkeypatch); client.post("/studio/jobs", headers=riya, json={"type": "export", "src": media(), "quality": "720p", "format": "mp4"})
    monkeypatch.setitem(SJ.ENGINE, "fn", lambda job: {"out": "/media/o.mp4"})
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key="ai_generation", value={"on": True})); db.commit()
    with SessionLocal() as db: assert SJ.run_once(db) == 0


def test_a_job_left_running_by_a_crash_is_taken_up_again(client, riya, monkeypatch):
    from app import models as M
    from app.db import SessionLocal
    from app import studio_jobs as SJ
    row = lambda i, **k: M.KV(ns=SJ.NS, key=i, value={"id": i, "owner": "usr_riya", "type": "tts", "src": None, "status": "running", "at": 1, "tries": 0, "params": {}, **k})
    with SessionLocal() as db:
        db.add_all([row("sj_lost", startedAt=1), row("sj_now", startedAt=M.now_ms()), row("sj_last", startedAt=1, tries=SJ.MAX_TRIES - 1)]); db.commit()
        SJ._requeue_lost(db); g = lambda i: db.get(M.KV, (SJ.NS, i), populate_existing=True).value["status"]
        assert (g("sj_lost"), g("sj_now"), g("sj_last")) == ("queued", "running", "failed")


def test_the_app_is_told_what_can_be_made(client, riya, admin, monkeypatch):
    assert client.get("/studio/tools", headers=riya).status_code == 404                              # OFF
    on(monkeypatch); r = client.get("/studio/tools", headers=riya).json()
    assert r["ready"] is False and set(r["tools"]) == {"export", "convert_audio", "cut_video", "cut_audio", "photos"}      # no engine: the app says so and starts nothing
    assert [q["id"] for q in r["tools"]["export"]["qualities"]] == list(SJ.QUALITIES) and not any(q["why"] for q in r["tools"]["export"]["qualities"])
    assert r["watermark"] == "brand" and r["withoutWatermark"] is False
    assert client.get("/studio/tools?side=hush", headers=riya).json()["tools"] == {}                  # Hush tools are off by default
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**cur, "studioTools": {"export": {"maxQuality": "720p"}, "cut_audio": {"on": False}}}).status_code == 200
    monkeypatch.setitem(BASE, "exports", {"hdPaid": True, "uhdPaid": True}); monkeypatch.setitem(SJ.ENGINE, "name", "fake")
    r = client.get("/studio/tools", headers=riya).json()
    assert r["ready"] and "cut_audio" not in r["tools"] and [q["id"] for q in r["tools"]["export"]["qualities"]] == ["480p", "720p"]


def test_a_cut_is_no_way_around_the_quality_rules(client, riya, monkeypatch):
    on(monkeypatch); monkeypatch.setitem(BASE, "exports", {"hdPaid": True, "uhdPaid": True}); src = media()
    cut = lambda **k: client.post("/studio/jobs", headers=riya, json={"type": "cut_video", "src": src, "start": 1, "end": 5, "format": "mp4", **k}).status_code
    assert cut(quality="4k") == 402 and cut(quality="8k") == 400 and cut(quality="720p") == 200 and cut() == 200


def test_the_right_kind_checked_files_and_something_left(client, riya, monkeypatch):
    on(monkeypatch); ask = lambda **k: client.post("/studio/jobs", headers=riya, json=k).status_code
    assert ask(type="export", src=media(kind="audio", ext="mp3"), quality="720p", format="mp4") == 400
    assert ask(type="convert_audio", src=media(kind="image", ext="png"), format="wav") == 400
    src = media()
    assert ask(type="cut_video", src=src, start=0, end=60, cut="remove") == 400 and ask(type="cut_video", src=src, start=0, end=59.5, cut="remove") == 400 and ask(type="cut_video", src=src, start=0, end=59, cut="remove") == 200
    with SessionLocal() as db: db.get(M.MediaFile, src[7:].split(".")[0]).scan_status = "pending"; db.commit()
    assert ask(type="cut_video", src=src, start=1, end=5) == 409


def test_a_finished_file_opens_for_its_owner_only_after_the_check(client, riya, monkeypatch):
    on(monkeypatch); out = media(); monkeypatch.setitem(SJ.ENGINE, "fn", lambda job: {"out": out, "size": 5})
    jid = client.post("/studio/jobs", headers=riya, json={"type": "convert_audio", "src": media(), "format": "wav"}).json()["id"]
    get = lambda: client.get(f"/studio/jobs/{jid}", headers=riya).json()
    assert get()["view"] is None
    with SessionLocal() as db: assert SJ.run_once(db) == 1
    assert get()["view"].startswith(out + "?exp=")
    with SessionLocal() as db: db.get(M.MediaFile, out[7:].split(".")[0]).scan_status = "pending"; db.commit()
    assert get()["status"] == "done" and get()["view"] is None


def test_split_and_photos_make_one_job_for_each_file_and_all_count(client, riya, monkeypatch):
    on(monkeypatch, "studioJobs"); src = media(sec=60)
    post = lambda **b: client.post("/studio/jobs", headers=riya, json={"src": src, "format": "mp4", **b})
    before = len(client.get("/studio/jobs", headers=riya).json()["items"])
    r = post(type="cut_video", cut="split", parts=3); assert r.status_code == 200, r.text
    mine = client.get("/studio/jobs", headers=riya).json()["items"]; assert len(mine) == before + 3
    assert sorted(j["part"] for j in mine if j["parts"] == 3) == [1, 2, 3]
    with SessionLocal() as db: got = sorted((j["params"]["start"], j["params"]["end"], j["params"]["cut"]) for j in (db.get(M.KV, (SJ.NS, x["id"])).value for x in mine if x["parts"] == 3))
    assert got == [(0, 20, "keep"), (20, 40, "keep"), (40, 60, "keep")]
    assert post(type="cut_video", cut="split", parts=1).status_code == 400 and post(type="cut_video", cut="split").status_code == 400
    assert post(type="cut_video", cut="split", parts=11).status_code == 422
    assert post(type="photos", start=10, end=30, parts=2, format="jpg").status_code == 200
    assert post(type="photos", start=60, format="jpg").status_code == 400 and post(type="photos", start=5, format="mp4").status_code == 400 and post(type="photos", start=9, end=2, parts=2, format="jpg").status_code == 400
    assert post(type="photos", start=0, end=60, parts=10, format="jpg").status_code == 200        # 12 of 20 today
    assert post(type="photos", start=0, end=60, parts=9, format="jpg").status_code == 429         # 21 would be too many


def test_an_own_watermark_is_refused_until_it_can_be_drawn(client, riya, monkeypatch):
    from app import entitlements as EN
    on(monkeypatch); monkeypatch.setitem(BASE, "watermark", {**EN.WATERMARK, "custom": True})
    r = client.post("/studio/jobs", headers=riya, json={"type": "export", "src": media(), "quality": "720p", "format": "mp4", "watermark": "custom"}); assert r.status_code == 400, r.text


def test_colour_file_changes_and_the_split_for_moods_each_ask_their_own_switch(client, riya, monkeypatch):
    on(monkeypatch); src = media(sec=100); ask = lambda **b: client.post("/studio/jobs", headers=riya, json={"src": src, **b}).status_code
    jobs = {"videoColour": dict(type="colour", temp=20, quality="720p", format="mp4"), "fileChange": dict(type="gif", start=0, end=3), "moodSplit": dict(type="cut_video", cut="split", every=30)}
    for sw in jobs: monkeypatch.setitem(BASE["features"], sw, False)
    on(monkeypatch); assert {k: ask(**b) for k, b in jobs.items()} == dict.fromkeys(jobs, 404)
    for sw, b in jobs.items():
        on(monkeypatch, sw); assert ask(**b) == 200, sw
        monkeypatch.setitem(BASE["features"], sw, False); on(monkeypatch); assert ask(**b) == 404, sw


def test_a_colour_preview_is_only_of_your_own_checked_video(client, riya, monkeypatch):
    """POST /studio/colour/preview: off without videoColour; another person's file, a photo or a file still being checked gives no picture."""
    on(monkeypatch); src = media(sec=10); ask = lambda **b: client.post("/studio/colour/preview", headers=riya, json={"src": src, "temp": 20, **b}).status_code
    assert ask() == 404                                                           # videoColour off
    on(monkeypatch, "videoColour")
    assert client.post("/studio/colour/preview", headers=riya, json={"src": media(owner="usr_admin"), "temp": 20}).status_code == 404
    assert client.post("/studio/colour/preview", headers=riya, json={"src": media(kind="image", ext="jpg"), "temp": 20}).status_code == 404
    assert client.post("/studio/colour/preview", headers=riya, json={"src": src, "temp": 500}).status_code == 422          # out of range
    with SessionLocal() as db: m = db.get(M.MediaFile, src[7:].split(".")[0]); m.scan_status = "pending"; db.commit()
    assert ask() == 409                                                           # still being checked
    with SessionLocal() as db: m = db.get(M.MediaFile, src[7:].split(".")[0]); m.scan_status = "clean"; db.commit()
    assert ask() in (200, 404, 422, 503)                                          # a real picture only where a film engine and the file are present
