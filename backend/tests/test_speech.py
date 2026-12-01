# Voice typing (EM-09-003): own clip only, switch off by default, plain 503 without whisper, clip deleted after reading.
import json, os
from tests.test_v4 import upload
from tests.conftest import login
from app import speech, captions, render, models as M
from app.config_resolver import BASE
from app.db import SessionLocal

def clip(c, h):
    return upload(c, h, "q.m4a", b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 400, durationSec=3)

def test_off_by_default(client, riya):
    assert client.post("/speech/transcribe", headers=riya, json={"url": "/media/abc.m4a"}).status_code == 404

def test_owner_only_and_unavailable(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "speechInput", True)
    v = clip(client, riya)
    assert client.post("/speech/transcribe", headers=admin, json={"url": v["url"]}).status_code == 404
    monkeypatch.setattr(captions, "capable", lambda: False)
    r = client.post("/speech/transcribe", headers=riya, json={"url": v["url"]}); assert r.status_code == 503 and "type" in r.json()["detail"]

def test_transcribes_and_deletes_clip(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "speechInput", True)
    monkeypatch.setattr(captions, "capable", lambda: True)
    monkeypatch.setattr(captions, "whisper_bin", lambda: "whisper"); monkeypatch.setattr(captions, "whisper_model", lambda: "m.bin")
    monkeypatch.setattr(render, "FFMPEG", "ffmpeg")
    def fake_run(cmd, **kw):
        if cmd[0] == "whisper":
            with open(cmd[cmd.index("-of") + 1] + ".json", "w") as f:
                json.dump({"transcription": [{"text": " how do I reset", "offsets": {"from": 0, "to": 900}}, {"text": "my password?", "offsets": {"from": 900, "to": 1800}}]}, f)
    monkeypatch.setattr(speech.subprocess, "run", fake_run)
    v = clip(client, riya); mid = v["url"].split("/")[-1].split(".")[0]
    r = client.post("/speech/transcribe", headers=riya, json={"url": v["url"], "lang": "en"})
    assert r.status_code == 200 and r.json()["text"] == "how do I reset my password?", r.text
    db = SessionLocal(); assert db.get(M.MediaFile, mid) is None; db.close()
    assert not [f for f in os.listdir(render.media_dir()) if f.startswith(mid + ".")]

def test_voice_transcript_members_only_cached(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "voiceTranscripts", True)
    monkeypatch.setattr(captions, "capable", lambda: True)
    monkeypatch.setattr(captions, "whisper_bin", lambda: "whisper"); monkeypatch.setattr(captions, "whisper_model", lambda: "m.bin")
    monkeypatch.setattr(render, "FFMPEG", "ffmpeg")
    runs = []
    def fake_run(cmd, **kw):
        runs.append(cmd[0])
        if cmd[0] == "whisper":
            with open(cmd[cmd.index("-of") + 1] + ".json", "w") as f:
                json.dump({"result": {"language": "ta"}, "transcription": [{"text": " vanakkam", "offsets": {"from": 0, "to": 900}, "tokens": [{"text": "van", "p": 0.9}, {"text": "akkam", "p": 0.7}]}]}, f)
    monkeypatch.setattr(speech.subprocess, "run", fake_run)
    v = clip(client, riya)
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "Voice note · 3s", "kind": "voice", "durationSec": 3, "attachment": {"url": v["url"]}}); assert m.status_code == 200, m.text
    mid = m.json()["id"]
    assert client.post(f"/messages/{mid}/transcript", headers=admin).status_code == 404          # not in this chat
    u1 = login(client, "u1@demo.vibeloop.app")
    r = client.post(f"/messages/{mid}/transcript", headers=u1).json()
    assert r == {"text": "vanakkam", "confidence": 0.8, "lang": "ta", "machine": True}
    assert client.post(f"/messages/{mid}/transcript", headers=riya).json()["text"] == "vanakkam" and runs.count("whisper") == 1
