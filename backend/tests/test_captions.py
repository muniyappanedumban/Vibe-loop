"""#98 auto captions: unavailable path (no whisper on CI), parsing whisper.cpp JSON, editing captions."""
from app import captions as CAP
from app import models as M
from app.db import SessionLocal
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_signature import u
from tests.test_hush_media import MP4


def _video_post(client, h):
    v = upload(client, h, "clip.mp4", MP4, durationSec=8)["url"]
    return client.post("/posts", headers=h, json={"kind": "photo", "text": "talk", "media": [{"url": v}]}).json()["id"]


def test_parse_whisper_json():
    data = {"transcription": [{"offsets": {"from": 0, "to": 1800}, "text": " hello  there "}, {"offsets": {"from": 1800, "to": 2500}, "text": "[BLANK_AUDIO]"},
                              {"offsets": {"from": 2500, "to": 4000}, "text": "x" * 120}]}
    caps = CAP.parse_whisper_json(data)
    assert caps[0] == {"text": "hello there", "at": 0.0, "until": 1.8, "align": "center", "style": "clean", "auto": True}
    assert len(caps) == 2 and len(caps[1]["text"]) == CAP.MAX_TEXT


def test_auto_captions_flow(client, riya, admin, monkeypatch):
    pid = _video_post(client, riya)
    assert client.post(f"/posts/{pid}/captions/auto", headers=riya).status_code == 403  # off by default
    set_features(client, admin, autoCaptions=True)
    monkeypatch.setattr(CAP, "capable", lambda: False)
    r = client.post(f"/posts/{pid}/captions/auto", headers=riya).json()
    assert r["status"] == "unavailable" and "aren't available" in r["error"]
    assert client.get(f"/posts/{pid}/captions", headers=riya).json()["status"] == "unavailable"
    # worker on a capable server: fake whisper output
    monkeypatch.setattr(CAP, "capable", lambda: True)
    client.post(f"/posts/{pid}/captions/auto", headers=riya)
    import subprocess, json, os
    def fake_run(cmd, **kw):
        if "-oj" in cmd:
            base = cmd[cmd.index("-of") + 1]
            with open(base + ".json", "w") as fh: json.dump({"transcription": [{"offsets": {"from": 500, "to": 2000}, "text": "chai time"}]}, fh)
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(CAP.subprocess, "run", fake_run)
    monkeypatch.setattr(CAP, "whisper_bin", lambda: "/bin/true"); monkeypatch.setattr(CAP, "whisper_model", lambda: "/dev/null")
    from app import render; monkeypatch.setattr(render, "FFMPEG", "/bin/true")
    monkeypatch.setattr(render, "path_of", lambda url: "/dev/null")
    assert CAP.run_pending() >= 1
    g = client.get(f"/posts/{pid}/captions", headers=riya).json()
    assert g["status"] == "done" and g["captions"][0]["text"] == "chai time" and g["captions"][0]["at"] == 0.5
    # edit them
    e = client.put(f"/posts/{pid}/captions", headers=riya, json={"captions": [{"text": "Chai time ☕", "at": 0.5}, {"text": "first", "at": 0}]}).json()
    assert [c["text"] for c in e["captions"]] == ["first", "Chai time ☕"]
    assert client.put(f"/posts/{pid}/captions", headers=riya, json={"captions": [{"text": "", "at": 0}]}).status_code == 422
    assert client.get(f"/posts/{pid}/captions", headers=u(client, "u1")).status_code == 404
    t = client.post("/posts", headers=riya, json={"kind": "thought", "text": "no video"}).json()["id"]
    assert client.get(f"/posts/{t}/captions", headers=riya).status_code == 400
