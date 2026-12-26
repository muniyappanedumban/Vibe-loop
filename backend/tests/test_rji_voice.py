"""R192 phase 2: RAJI voice and languages. Nothing is live: whisper and Piper are stubbed; the device voice is the fallback."""
import pytest
from fastapi import HTTPException
from app import models as M
from app.config_resolver import BASE
from app.rji_ai import ENGINES
from app.rji_lang import detect, inr, disclosure, label


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(*keys, off=()):
        for k in ("rji", *ENGINES, "rjiLangDetect", *keys): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on

@pytest.fixture()
def no_model(monkeypatch):
    from app import rji_models
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: None); monkeypatch.setattr(rji_models, "external_reply", lambda db, u, cfg, msgs: None)

@pytest.fixture()
def ears(monkeypatch):
    """whisper stub: the clip's 'url' names what was said, e.g. /media/hi-aaj-kya-hai.m4a → 'aaj kya hai'."""
    from app import rji_voice, speech
    said = {}
    def fake(db, u, url, lang="auto", max_sec=60):
        said["lang"] = lang; name = url.split("/")[-1].split(".")[0]
        return said.get("text", name.replace("-", " ")), said.get("heard")
    monkeypatch.setattr(speech, "clip_to_text", fake); monkeypatch.setattr(rji_voice, "_piper", lambda db, u, text, lang: None)
    return said


def test_language_detection_indian_first():
    assert detect("remind me to call Ravi") == "en"
    assert detect("aaj kya kaam hai bhai") == "hi-Latn"                     # Hinglish, code-mixed
    assert detect("मुझे कल याद दिलाना") == "hi"
    assert detect("मी उद्या येणार आहे") == "mr"                                  # Devanagari, Marathi words
    assert detect("நாளை நினைவூட்டு") == "ta" and detect("నాకు గుర్తు చేయి") == "te" and detect("ನನಗೆ ನೆನಪಿಸು") == "kn"
    assert detect("എന്നെ ഓർമ്മിപ്പിക്കൂ") == "ml" and detect("আমাকে মনে করিয়ে দাও") == "bn" and detect("મને યાદ કરાવો") == "gu" and detect("ਮੈਨੂੰ ਯਾਦ ਕਰਾਓ") == "pa" and detect("ମୋତେ ମନେ ପକାଅ") == "or"
    assert detect("", "ta") == "ta" and detect("12345", "kn") == "kn"
    from app.rji_lang import voice_lang as v      # a Tamil voice can't read an English answer; numbers and languages that share their letters keep the one asked for
    assert v("Your plan ends on 3 January", "ta") == "en" and v("உங்கள் திட்டம்", "en") == "ta" and v("aapka plan hai", "ta") == "hi-Latn" and v("Your plan", "hi-Latn") == "hi-Latn"
    assert v("₹200", "ta") == "ta" and v("आपका प्लान", "mr") == "mr" and v("আপোনাৰ", "as") == "as" and v("உங்கள் திட்டம்", "ta") == "ta"
    assert inr(12345678900) == "₹12,34,56,789" and inr(99900) == "₹999" and inr(150000000, "hi", words=True) == "₹15 लाख" and inr(2500000000, words=True) == "₹2.5 crore"
    assert "AI" in disclosure("ta", "Riya") and "Riya" in disclosure("hi-Latn", "Riya") and label("hi-Latn") == "RAJI · automated" and label("te") != label("en")


def test_voice_is_off_until_the_admin_turns_it_on(client, riya, on):
    assert client.get("/rji/voice/capabilities", headers=riya).status_code == 404
    on(off=("rjiVoice",))
    assert client.get("/rji/voice/capabilities", headers=riya).status_code == 404
    assert client.post("/rji/voice/turn", headers=riya, json={"url": "/media/x.m4a"}).status_code == 404


def test_a_voice_turn_answers_in_the_language_heard_and_keeps_nothing_without_consent(client, riya, on, no_model, ears):
    on()
    cap = client.get("/rji/voice/capabilities", headers=riya).json()
    assert cap["autoDetect"] == {"admin": True, "mine": True} and cap["saveVoiceTranscripts"] is False and len(cap["languages"]) == 13 and cap["hinglish"]
    assert client.post("/rji/voice/turn", headers=riya, json={"url": "/media/a.m4a"}).status_code == 403       # microphone is off until the person turns it on (consent)
    client.put("/rji/settings", headers=riya, json={"switches": {"microphone": True}})
    r = client.post("/rji/voice/turn", headers=riya, json={"url": "/media/remind-me-to-call-Ravi.m4a"}).json()
    assert ears["lang"] == "auto" and r["heard"] == "remind me to call Ravi" and r["reply"]["intent"] == "remind" and r["heardLang"] == "en"
    assert r["speak"] == {"engine": "device", "text": r["reply"]["text"], "lang": "en-IN", "rate": 1.0} and r["stored"] is False and r["conversationId"] is None
    assert client.get("/rji/conversations", headers=riya).json()["items"] == []            # no transcript was kept
    assert client.get("/rji/reminders", headers=riya).json()["items"][0]["text"] == "call Ravi"       # but the reminder was set
    ears["text"] = "aaj kya kaam hai bhai"
    r = client.post("/rji/voice/turn", headers=riya, json={"url": "/media/a.m4a"}).json()
    assert r["heardLang"] == "hi-Latn" and r["speak"]["lang"] == "hi-IN" and r["label"] == "RAJI · automated"
    ears["text"] = "நாளை நினைவூட்டு"
    r = client.post("/rji/voice/turn", headers=riya, json={"url": "/media/a.m4a"}).json()
    assert r["heardLang"] == "ta" and r["reply"]["label"] == "RAJI · தானியங்கி" and r["speak"]["lang"] == ("ta-IN" if detect(r["reply"]["text"]) == "ta" else "en-IN")      # the voice that can read these words
    # consent: transcripts kept; the person's chosen language wins once auto-detect is off for them
    client.put("/rji/settings", headers=riya, json={"saveVoiceTranscripts": True, "autoDetect": False, "lang": "hi-IN", "speechRate": 1.2})
    ears["text"] = "remind me to pay rent"
    r = client.post("/rji/voice/turn", headers=riya, json={"url": "/media/a.m4a"}).json()
    assert ears["lang"] == "hi" and r["stored"] and r["conversationId"] and r["heardLang"] == "hi" and r["speak"]["rate"] == 1.2
    c = client.get("/rji/conversations/" + r["conversationId"], headers=riya).json()
    assert c["messages"][0]["voice"] is True and c["lang"] == "hi"
    r = client.post("/rji/voice/turn", headers=riya, json={"url": "/media/a.m4a", "lang": "ta", "speak": False}).json()
    assert r["heardLang"] == "ta" and r["speak"] is None


def test_admin_language_detect_off_and_the_persons_switches(client, riya, admin, on, no_model, ears):
    on(off=("rjiLangDetect",))
    client.put("/rji/settings", headers=riya, json={"switches": {"microphone": True}})
    ears["text"] = "aaj kya kaam hai bhai"
    r = client.post("/rji/voice/turn", headers=riya, json={"url": "/media/a.m4a"}).json()
    assert r["heardLang"] == "en"                                                             # the admin turned detection off: the setting (en-IN) is used
    assert client.get("/rji/voice/capabilities", headers=riya).json()["autoDetect"]["admin"] is False
    client.put("/rji/settings", headers=riya, json={"switches": {"voiceReplies": False}})
    r = client.post("/rji/voice/turn", headers=riya, json={"url": "/media/a.m4a"}).json(); assert r["speak"] is None
    assert client.post("/rji/voice/say", headers=riya, json={"text": "hello"}).status_code == 403
    client.put("/rji/settings", headers=riya, json={"switches": {"voiceReplies": True, "microphone": False}})
    assert client.post("/rji/voice/turn", headers=riya, json={"url": "/media/a.m4a"}).status_code == 403
    s = client.post("/rji/voice/say", headers=riya, json={"text": "₹1,50,000 mil gaye", "lang": "hi-Latn"}).json()
    assert s == {"engine": "device", "text": "₹1,50,000 mil gaye", "lang": "hi-IN", "rate": 1.0}
    client.put("/rji/settings", headers=riya, json={"switches": {"voice": False}})
    assert client.post("/rji/voice/say", headers=riya, json={"text": "hello"}).status_code == 403


def test_text_chat_also_follows_the_language(client, riya, on, no_model):
    on()
    r = client.post("/rji/chat", headers=riya, json={"text": "मुझे कल याद दिलाना"}).json()["reply"]
    assert r["lang"] == "hi" and r["label"] == "RAJI · स्वचालित"
    r = client.post("/rji/chat", headers=riya, json={"text": "remind me to call Ravi", "lang": "ta"}).json()["reply"]
    assert r["lang"] == "ta"


def test_admin_voice_config(client, admin, riya, on):
    on()
    g = client.get("/admin/rji/voice", headers=admin).json()
    assert g["maxClipSec"] == 60 and len(g["languages"]) == 13 and g["deviceSpeech"] and "No paid speech service" in g["note"] and "AI" in g["disclosure"]["hi-Latn"]
    assert client.put("/admin/rji/voice", headers=admin, json={"languages": ["hi", "ta"]}).status_code == 422          # English stays
    assert client.put("/admin/rji/voice", headers=admin, json={"languages": ["en", "xx"]}).status_code == 422
    g = client.put("/admin/rji/voice", headers=admin, json={"languages": ["en", "hi", "ta"], "maxClipSec": 30, "deviceSpeech": False}).json()
    assert g["languages"] == ["en", "hi", "ta"] and g["maxClipSec"] == 30
    cap = client.get("/rji/voice/capabilities", headers=riya).json()
    assert [x["code"] for x in cap["languages"]] == ["en", "hi", "ta"] and cap["maxClipSec"] == 30 and cap["deviceSpeech"] is False
    assert client.get("/admin/rji/voice", headers=riya).status_code in (401, 403)


def test_wake_model_manifest_admin_only(client, admin, riya, on):
    on("rjiWakeWord")
    f = {"path": "am/final.mdl", "url": "https://files.example.in/w/final.mdl", "sha256": "a" * 64}
    assert client.get("/rji/voice/capabilities", headers=riya).json()["always"] == {"admin": False, "mine": False, "onPhone": False, "model": None, "fetch": {"quiet": True, "cellular": False, "userButton": True}}
    for bad in ({**f, "url": "http://x.in/a"}, {**f, "path": "../etc"}, {**f, "path": "a/../b"}, {**f, "sha256": "zz"}):
        assert client.put("/admin/rji/voice", headers=admin, json={"wakeModel": {"version": "1", "files": [bad]}}).status_code == 422
    assert client.put("/admin/rji/voice", headers=admin, json={"wakeModel": {"version": "1", "files": [f]}}).status_code == 200
    assert client.get("/rji/voice/capabilities", headers=riya).json()["always"]["model"] is None          # admin switch still off
    on("rjiWakeWord", "rjiVoice247")
    m = client.get("/rji/voice/capabilities", headers=riya).json()["always"]["model"]
    assert m["version"] == "1" and m["files"][0]["sha256"] == "a" * 64
    assert client.put("/admin/rji/voice", headers=admin, json={"wakeFetch": {"quiet": False, "cellular": True, "userButton": True}}).status_code == 200
    assert client.get("/rji/voice/capabilities", headers=riya).json()["always"]["fetch"] == {"quiet": False, "cellular": True, "userButton": True}
