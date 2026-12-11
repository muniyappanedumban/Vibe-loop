"""R49/R125 dubbing: our own speech-to-text, translation and voices; OFF behind autoDub; only a language with both a translation engine and a
voice is offered; nothing on the post changes; the minutes count like the other video jobs."""
import pytest
from fastapi import HTTPException
from app import config
from app.config_resolver import BASE
from app.dubbing import plan_lines, mix_cmd, DUCK


def test_sentences_are_translated_one_by_one_and_failures_are_left_out():
    caps = [{"text": "hello there", "at": 1.0, "until": 2.0}, {"text": "  ", "at": 3, "until": 4}, {"text": "bad one", "at": 5, "until": 6}, {"text": "bye", "at": 7, "until": 8}]
    def tr(t):
        if t == "bad one": raise ValueError("model hiccup")
        return {"hello there": "नमस्ते", "bye": ""}.get(t, t)
    assert plan_lines(caps, tr) == [{"at": 1.0, "until": 2.0, "said": "hello there", "dubbed": "नमस्ते"}]   # empty, failed and empty-result sentences keep the original sound


def test_a_missing_engine_stops_the_whole_job():
    def gone(t): raise HTTPException(503, "engine missing")
    with pytest.raises(HTTPException): plan_lines([{"text": "hi", "at": 0, "until": 1}], gone)


def test_the_mix_turns_the_original_down_and_places_each_voice_at_its_time():
    cmd = mix_cmd("ffmpeg", "v.mp4", [("a.wav", 1.5), ("b.wav", 10.0)], "out.m4a")
    f = cmd[cmd.index("-filter_complex") + 1]
    assert f"[0:a]volume={DUCK}[o]" in f and "[1:a]adelay=1500|1500[v0]" in f and "[2:a]adelay=10000|10000[v1]" in f
    assert "amix=inputs=3:duration=first" in f and cmd[-1] == "out.m4a" and "-map" in cmd and "[a]" in cmd


def test_off_and_honest_about_languages(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M, dubbing
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert BASE["features"]["autoDub"] is False
    with SessionLocal() as db:
        db.merge(M.Post(id="db_1", author_id="usr_riya", kind="video", text="v", media_kind="video", media_url="/media/x.mp4")); db.commit()
    monkeypatch.setitem(BASE["features"], "videoTimeline", True); monkeypatch.setitem(BASE["features"], "autoEdits", True)
    assert client.post("/posts/db_1/dub", headers=riya, json={"lang": "hi"}).status_code == 403          # autoDub OFF
    assert client.get("/dub/languages", headers=riya).status_code == 403
    monkeypatch.setitem(BASE["features"], "autoDub", True)
    monkeypatch.setattr(dubbing, "languages", lambda: [])                                               # no engine or voice on this server
    assert client.get("/dub/languages", headers=riya).json()["languages"] == []
    assert client.post("/posts/db_1/dub", headers=riya, json={"lang": "hi"}).status_code == 422         # nothing queued
    assert client.post("/posts/db_1/dub", headers=riya, json={"lang": "Hindi!"}).status_code == 422
    assert client.get("/posts/db_1/dub", headers=riya).json()["status"] == "none"


def test_a_hidden_drop_makes_nothing_and_the_hold_is_released(client, riya):
    from app.db import SessionLocal
    from app import models as M, dubbing as D, video_ops as V
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); mo = V._month()
        db.merge(M.Post(id="db_h", author_id=u.id, kind="video", text="v", media_kind="video", media_url="/media/x.mp4", hidden=True))
        db.merge(M.KV(ns="vusage", key=f"{u.id}:{mo}", value={"sec": 0, "held": 30}))
        db.merge(M.KV(ns=D.NS, key="db_h", value={"status": "running", "by": u.id, "src": "/media/x.mp4", "lang": "hi", "held": 30, "month": mo, "started": M.now_ms()})); db.commit()
        row = db.get(M.KV, (D.NS, "db_h"))
        assert D.process(db, row) == "failed" and "file" not in row.value
        assert db.get(M.KV, ("vusage", f"{u.id}:{mo}")).value == {"sec": 0, "held": 0}      # released, nothing charged


def test_the_persons_speech_text_is_in_their_export_and_named_for_erasure(client, riya):
    from app.db import SessionLocal
    from app import models as M, export_kv, erase_extra
    assert "vdub" in erase_extra.BY_POST
    with SessionLocal() as db:
        db.merge(M.KV(ns="vdub", key="db_x", value={"status": "done", "by": "usr_riya", "lang": "ta", "lines": [{"at": 0, "until": 1, "said": "hi", "dubbed": "வணக்கம்"}], "at": 1})); db.commit()
        out, missing = export_kv.export(db, "usr_riya")
    assert out["vdub"][0]["lines"][0]["dubbed"] == "வணக்கம்" and "vdub" not in missing


def test_the_ai_stop_claims_no_new_job(client, monkeypatch):
    """c3: dubbing's worker asks the AI emergency stop, as render.py does. Waiting jobs keep their place."""
    from app import dubbing as D, ai_stop, models as M
    from app.db import SessionLocal
    claimed = []
    monkeypatch.setattr(D, "_claim", lambda db: claimed.append(1) or None)
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key=ai_stop.KEY, value={"on": True})); db.commit()
    try:
        assert D.run_pending(3) == 0 and claimed == []                      # stopped: nothing is even claimed
        with SessionLocal() as db: db.merge(M.KV(ns="kill", key=ai_stop.KEY, value={"on": False})); db.commit()
        assert D.run_pending(3) == 0 and claimed == [1]                      # on again: it looks for work (none waiting here)
    finally:
        with SessionLocal() as db:
            if r := db.get(M.KV, ("kill", ai_stop.KEY)): db.delete(r)
            db.commit()
