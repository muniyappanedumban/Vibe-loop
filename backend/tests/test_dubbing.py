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
