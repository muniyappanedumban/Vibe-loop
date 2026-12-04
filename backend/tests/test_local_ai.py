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


# ---------- chat translation (owner, 4 Dec) ----------
def _engine(monkeypatch, seen=None, status=200, boom=None):
    import httpx
    monkeypatch.setitem(BASE["features"], "translation", True); monkeypatch.setenv("LIBRETRANSLATE_URL", "http://lt:5000")
    class R:
        status_code = status
        def raise_for_status(self):
            if status >= 400: raise httpx.HTTPStatusError("x", request=None, response=None)
        def json(self): return {"translatedText": "நன்றி", "detectedLanguage": {"language": "en"}}
    def post(url, json, timeout):
        if boom: raise boom
        (seen if seen is not None else []).append(json); return R()
    monkeypatch.setattr(local_ai.httpx, "post", post)

def _msg(client, h, text="thank you"):
    return client.post("/conv/cv_u1/messages", headers=h, json={"text": text}).json()["id"]

def test_a_message_is_translated_and_nothing_kept(client, riya, monkeypatch):
    seen = []; _engine(monkeypatch, seen); mid = _msg(client, riya)
    r = client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "ta"})
    assert r.status_code == 200 and r.json()["text"] == "நன்றி" and r.json()["machine"] and r.headers["cache-control"] == "no-store" and seen[0]["q"] == "thank you"
    assert client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "sat"}).status_code == 200      # all 22 languages are asked for
    assert client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "fr"}).status_code == 422
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db: assert not [x for x in db.query(M.KV) if "நன்றி" in str(x.value)]

def test_never_locked_encrypted_or_view_once(client, riya, monkeypatch):
    _engine(monkeypatch); mid = _msg(client, riya)
    from app import models as M, private_chats as PCx
    from app.db import SessionLocal
    monkeypatch.setattr(PCx, "is_locked", lambda db, u, c: True); monkeypatch.setattr(PCx, "shut", lambda db, u, c: True)
    assert client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "hi"}).status_code == 423      # still locked: the chat's own answer
    monkeypatch.setattr(PCx, "shut", lambda db, u, c: False)
    assert client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "hi"}).status_code == 403      # unlocked, but locked with the PIN: never
    assert client.put("/conv/cv_u1/translate", headers=riya, json={"auto": True, "target": "hi"}).status_code == 403
    monkeypatch.setattr(PCx, "is_locked", lambda db, u, c: False)
    for k in ({"enc": {"v": 1}}, {"kind": "viewonce"}):
        with SessionLocal() as db: m = db.get(M.ChatMsg, mid); [setattr(m, a, v) for a, v in k.items()]; db.commit()
        assert client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "hi"}).status_code == 409
        with SessionLocal() as db: m = db.get(M.ChatMsg, mid); m.enc, m.kind = None, "text"; db.commit()

def test_honest_when_missing_slow_or_over_the_limit(client, riya, admin, monkeypatch):
    import httpx
    monkeypatch.setitem(BASE["features"], "translation", True); monkeypatch.delenv("LIBRETRANSLATE_URL", raising=False); mid = _msg(client, riya)      # switch first: settings are cached
    r = client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "hi"}); assert r.status_code == 503 and "set up" in r.text
    monkeypatch.setenv("LIBRETRANSLATE_URL", "https://translate.example.com"); assert local_ai.lt_url() is None      # not a machine of ours
    _engine(monkeypatch, boom=httpx.ReadTimeout("slow"))
    r = client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "hi"}); assert r.status_code == 503 and "slow" in r.text and r.headers["retry-after"]
    _engine(monkeypatch); from app.ratelimit import limiter
    monkeypatch.setattr(limiter, "hit", lambda key, n, w: 60 if key.startswith("translate:day:") else None)
    assert client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "hi"}).status_code == 429

def test_auto_is_my_own_choice_and_admin_sees_the_state(client, riya, admin, monkeypatch):
    _engine(monkeypatch)
    assert client.put("/conv/cv_u1/translate", headers=riya, json={"auto": True}).status_code == 400
    assert client.put("/conv/cv_u1/translate", headers=riya, json={"auto": True, "target": "ml"}).json() == {"auto": True, "target": "ml"}
    assert client.get("/conv/cv_u1/translate", headers=riya).json()["target"] == "ml"
    assert client.put("/conv/cv_u1/translate", headers=riya, json={"auto": False}).json() == {"auto": False, "target": None}
    s = client.get("/admin/translation", headers=admin).json(); assert s["on"] and s["engine"] and len(s["languages"]) == 23 and s["perDay"] == 200
    assert client.get("/admin/translation", headers=riya).status_code == 403

def test_chat_translation_is_off_by_default(client, riya):
    mid = _msg(client, riya)
    assert client.post(f"/messages/{mid}/translate", headers=riya, json={"target": "hi"}).status_code == 404 and client.get("/conv/cv_u1/translate", headers=riya).status_code == 404

def test_translate_text_for_server_jobs_counts_nobody(monkeypatch):
    import pytest
    from fastapi import HTTPException
    _engine(monkeypatch); from app.ratelimit import limiter
    monkeypatch.setattr(limiter, "hit", lambda *a: 60)      # a person's limit doesn't apply here
    assert local_ai.translate_text("thank you", "ta")["text"] == "நன்றி"
    with pytest.raises(HTTPException) as e: local_ai.translate_text("x", "fr")
    assert e.value.status_code == 422
