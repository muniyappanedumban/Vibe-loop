# Self-hosted read aloud + translation: switches off by default, plain 503 without engine; speech is a private file that goes after an hour, translations are never stored.
from app import local_ai
from app.config_resolver import BASE

def test_off_by_default(client, riya):
    assert client.post("/speech/say", headers=riya, json={"text": "hi"}).status_code == 404
    assert client.post("/translate", headers=riya, json={"text": "hi", "target": "ta"}).status_code == 404

def test_unavailable_without_engine(client, riya, monkeypatch):
    for f in ("speechOutput", "translation"): monkeypatch.setitem(BASE["features"], f, True)
    monkeypatch.delenv("PIPER_VOICES", raising=False); monkeypatch.delenv("LIBRETRANSLATE_URL", raising=False)
    assert client.post("/speech/say", headers=riya, json={"text": "hello"}).status_code == 503
    assert client.post("/translate", headers=riya, json={"text": "hello", "target": "hi"}).status_code == 503
    c = client.get("/speech/capabilities").json(); assert not c["speak"] and not c["translate"]

def test_translate_keeps_nothing(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "translation", True); monkeypatch.setenv("LIBRETRANSLATE_URL", "http://lt:5000")
    calls = []
    class R:
        def raise_for_status(self): pass
        def json(self): return {"translatedText": "வணக்கம்", "detectedLanguage": {"language": "en"}}
    monkeypatch.setattr(local_ai.httpx, "post", lambda url, json, timeout: calls.append(json) or R())
    for _ in range(2):
        r = client.post("/translate", headers=riya, json={"text": "hello friend", "target": "ta"}); assert r.status_code == 200
    assert r.json() == {"text": "வணக்கம்", "source": "en", "target": "ta", "machine": True} and len(calls) == 2
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db: assert not [r for r in db.query(M.KV) if "வணக்கம்" in str(r.value) or "hello friend" in str(r.value)]      # it can be a private message

def test_say_with_fake_piper(client, riya, monkeypatch, tmp_path):
    monkeypatch.setitem(BASE["features"], "speechOutput", True)
    (tmp_path / "en.onnx").write_bytes(b"x"); monkeypatch.setenv("PIPER_VOICES", str(tmp_path)); monkeypatch.setenv("PIPER_BIN", "piper")
    def fake(cmd, input, **kw): open(cmd[cmd.index("--output_file") + 1], "wb").write(b"RIFF0000WAVE")
    monkeypatch.setattr(local_ai.subprocess, "run", fake)
    u = client.post("/speech/say", headers=riya, json={"text": "Your ticket is open", "lang": "en"}).json()["url"]
    assert client.get(u).status_code == 200                              # the link that was given opens
    assert client.get(u.split("?")[0]).status_code in (401, 403, 404)    # the bare address doesn't: the text can be a followers-only Drop
    again = client.post("/speech/say", headers=riya, json={"text": "Your ticket is open", "lang": "en"}).json()["url"]
    assert again.split("?")[0] != u.split("?")[0]                        # nobody is handed another request's file
    from app import models as M
    from app.db import SessionLocal
    mid = u.split("/")[-1].split(".")[0]
    with SessionLocal() as db:
        assert db.get(M.MediaFile, mid).public is False and local_ai.sweep(db) == 0      # not an hour old yet
        monkeypatch.setattr(local_ai, "SAY_KEEP_MS", -1000)
        assert local_ai.sweep(db) == 2
        db.expire_all(); assert db.get(M.MediaFile, mid) is None
    assert client.get(u).status_code == 404
