"""RAJI voice (R192 phase 2, owner GO 12 Dec; Indian users first). Everything OFF: features.rji, rjiVoice; rjiLangDetect (auto-detect of the
language spoken or written, admin ON/OFF; the person has their own autoDetect switch too).

POST /rji/voice/turn {url, conversationId?, lang?, speak?}: the person's own short clip (an upload, ≤ maxClipSec) → text with the same self-hosted
whisper.cpp the captions use (speech.clip_to_text: the clip is deleted once read) → rji_chat.respond in the language heard → the answer, and
how to speak it: a Piper wav made on our server when a voice for that language is installed (local_ai.voice), else {engine: "device"} so the
app's own speech voice reads it, in the language's Indian tag (hi-IN, ta-IN …). Nothing is sent to a paid service. Voice turns are kept in the
conversation only when the person turned saveVoiceTranscripts on (consent, owner rule); otherwise the turn is answered and forgotten.
POST /rji/voice/say {text, lang}: speak a text (voice notes, read aloud) the same way. GET /rji/voice/capabilities: what works here.
Admin: GET/PUT /admin/rji/voice {maxClipSec, languages (which of rji_lang.LANGS are offered), deviceSpeech, disclosure}. The disclosure
(rji_lang.DISCLOSURE) opens every call or chat RAJI has with somebody else; it cannot be turned off (owner rule), only its wording seen."""
import os, secrets, subprocess
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import client_ip, write_limit
from .rji_lang import LANGS, base, device_tag, disclosure, label, voice_lang
from .security import audit, current_user

router = APIRouter(tags=["rji-voice"])
NS = "rji"
BASE["features"].setdefault("rjiLangDetect", False); META["rjiLangDetect"] = ("core", "vibeloop-rji", "normal", ["rji", "rjiVoice"])
BASE["features"].setdefault("rjiVoice247", False); META["rjiVoice247"] = ("core", "vibeloop-rji", "medium", ["rji", "rjiVoice", "rjiWakeWord"])   # owner 15 Dec: 24/7 voice, OFF
DEFAULTS = {"wakeModel": {"version": "", "files": []}, "wakeFetch": {"quiet": True, "cellular": False, "userButton": True}, "maxClipSec": 60, "languages": list(LANGS), "deviceSpeech": True, "maxSayChars": 1500}


def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, "voice")); v = (r.value if r else None) or {}
    out = {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS}}
    out["languages"] = [x for x in out["languages"] if x in LANGS] or ["en"]; return out

def _piper(db: Session, u: M.User, text: str, lang: str) -> str | None:
    """A wav spoken by Piper on our server, as a signed media link; None when no voice for the language is installed here."""
    from . import local_ai
    from .ai_stop import stopped
    if stopped(db): return None      # emergency STOP ALL silences server voice (device/none fallback)
    v, exe = local_ai.voice(base(lang)), local_ai.piper_bin()
    from . import own_places
    if not (v and exe) and not own_places.place("speak", base(lang)): return None
    from .render import media_dir
    from .routes_media import signed_attachment
    mid = secrets.token_hex(12); out = os.path.join(media_dir(), f"{mid}.wav")
    if not (v and exe):      # a voice from the place staff filled (own_places.voiceIndian); nothing is held while it speaks
        db.commit()
        if not own_places.speak(text, base(lang), out): return None
    try: v and exe and subprocess.run([exe, "--model", v, "--output_file", out], input=text, text=True, check=True, timeout=60, capture_output=True)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError, OSError): return None
    db.add(M.MediaFile(id=mid, owner_id=u.id, mime="audio/wav", size=os.path.getsize(out), kind="audio", scan_status="clean", name="rji-ai.wav"))
    db.add(M.KV(ns=local_ai.SAY_NS, key=f"{M.now_ms():015d}-{mid}", value={})); db.commit()      # swept with the other read-aloud files
    return signed_attachment({"url": f"/media/{mid}.wav"})["url"]

def speech_for(db: Session, u: M.User, text: str, lang: str, rate: float = 1.0) -> dict:
    """How the app should voice a text: our server's wav when there is one, else the device's own voice in the Indian tag of the language."""
    cfg = config(db); lang = voice_lang(text, lang)
    if (url := _piper(db, u, text, lang)): return {"engine": "server", "url": url, "lang": device_tag(lang), "rate": rate}
    if cfg["deviceSpeech"]: return {"engine": "device", "text": text, "lang": device_tag(lang), "rate": rate}
    return {"engine": "none", "lang": device_tag(lang)}


@router.get("/rji/voice/capabilities")
def capabilities(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import captions, local_ai
    from .realtime import feature
    from .rji_ai import on_for, settings_of
    if not on_for(db, u) or feature(db, u, "rjiVoice") is not True: raise HTTPException(404, "Not available")
    cfg = config(db); s = settings_of(db, u)
    langs = [{"code": c, "name": LANGS[c][0], "native": LANGS[c][1], "tag": LANGS[c][2], "serverVoice": local_ai.can_speak(c)} for c in cfg["languages"]]
    return {"listen": captions.capable(), "maxClipSec": cfg["maxClipSec"], "deviceSpeech": cfg["deviceSpeech"], "languages": langs, "hinglish": True,
            "autoDetect": {"admin": feature(db, u, "rjiLangDetect") is True, "mine": bool(s.get("autoDetect", True))}, "saveVoiceTranscripts": bool(s.get("saveVoiceTranscripts")),
            "always": {"admin": (a247 := feature(db, u, "rjiVoice247") is True), "mine": bool(s.get("voice247")), "onPhone": False,
                       "model": cfg["wakeModel"] if a247 and cfg["wakeModel"].get("files") else None,
                       "fetch": {**DEFAULTS["wakeFetch"], **cfg["wakeFetch"]}},   # owner 15 Dec: quiet fetch, cellular too, or a setup row in settings; each admin on/off   # onPhone: True only once the app build has the background listener
            "lang": s.get("lang") or "en-IN", "disclosure": disclosure(base(s.get("lang")), u.handle or "the account owner")}


class TurnIn(BaseModel):
    url: str = Field(max_length=300); conversationId: str | None = Field(default=None, max_length=40)
    lang: str | None = Field(default=None, max_length=10); speak: bool = True

@router.post("/rji/voice/turn")
def turn(b: TurnIn, req: Request, u: M.User = Depends(write_limit("rji_voice")), db: Session = Depends(get_db)):
    from .rji_ai import gate, settings_of
    from .rji_chat import respond
    from .ai_stop import switch_off
    from .speech import clip_to_text
    g = gate(db, u, "voice"); s = settings_of(db, u); cfg = config(db)
    if not s["switches"].get("microphone", True): raise switch_off("microphone", "Microphone access is off in your RAJI settings")
    want = base(b.lang or s.get("lang")); whisper_lang = "auto" if (s.get("autoDetect", True) and b.lang is None) else want
    from . import rji_limits as RL
    RL.voice_open(db, u, g["tier"]); clip = db.get(M.MediaFile, b.url.split("/")[-1].split("?")[0].split(".")[0]); sec = float(clip.duration_sec or 0) if clip else 0.0
    text, heard = clip_to_text(db, u, b.url, whisper_lang if whisper_lang in ("auto", *LANGS) else "auto", cfg["maxClipSec"])
    RL.voice_used(db, u, sec or len(text.split()) / 2.5)      # a clip with no known length counts by its words
    if not text: return {"heard": "", "reply": None, "speak": None, "stored": False, "message": "I did not catch that. Please try again or type."}
    out = respond(db, u, text, b.conversationId, b.lang, client_ip(req), store=bool(s.get("saveVoiceTranscripts")), voice=True, heard=heard, g={**g, "tier": g["tier"]})
    lang = out["reply"]["lang"]
    rate = min(float(s.get("speechRate") or 1.0), 0.85) if s.get("elderMode") else float(s.get("speechRate") or 1.0)   # elder mode: a calmer, slower voice
    speak = speech_for(db, u, out["reply"]["text"], lang, rate) if b.speak and s["switches"].get("voiceReplies", True) else None
    db.commit()      # the use gate() counted is saved only when the answer is there
    return {"heard": text[:500], "heardLang": lang, "label": label(lang), **out, "speak": speak}


class SayIn(BaseModel):
    text: str = Field(min_length=1, max_length=1500); lang: str | None = Field(default=None, max_length=10)

@router.post("/rji/voice/say")
def say(b: SayIn, u: M.User = Depends(write_limit("rji_voice")), db: Session = Depends(get_db)):
    from .ai_stop import switch_off
    from .rji_ai import gate, settings_of
    gate(db, u, "voice"); s = settings_of(db, u); cfg = config(db)
    if not s["switches"].get("voiceReplies", True): raise switch_off("voiceReplies", "Voice replies are off in your RAJI settings")
    lang = b.lang if b.lang in LANGS or b.lang == "hi-Latn" else base(s.get("lang"))
    out = speech_for(db, u, b.text[:cfg["maxSayChars"]], lang, float(s.get("speechRate") or 1.0)); db.commit()      # the use gate() counted is saved only when the answer is there
    return out


# ---------------------------------------------------------------- admin
class WakeFile(BaseModel):
    path: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")
    url: str = Field(min_length=12, max_length=400, pattern=r"^https://"); sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

class WakeModelIn(BaseModel):
    """The "Hello RAJI" listener's word files (Vosk, unzipped), hosted by us. The phone fetches them quietly; people never see this."""
    version: str = Field(default="", max_length=40); files: list[WakeFile] = Field(default_factory=list, max_length=40)


class WakeFetchIn(BaseModel):
    """How the word files reach the phone (owner 15 Dec): quietly on Wi-Fi while charging, also over mobile data, and/or a setup row the person taps. Each admin on/off."""
    quiet: bool = True; cellular: bool = False; userButton: bool = True

class VoiceCfgIn(BaseModel):
    wakeModel: WakeModelIn | None = None; wakeFetch: WakeFetchIn | None = None
    maxClipSec: int | None = Field(default=None, ge=5, le=300); languages: list[str] | None = None; deviceSpeech: bool | None = None
    maxSayChars: int | None = Field(default=None, ge=100, le=5000)

@router.get("/admin/rji/voice")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    from . import captions, local_ai
    cfg = config(db)
    return {**cfg, "listen": captions.capable(), "serverVoices": [c for c in LANGS if local_ai.can_speak(c)], "all": [{"code": c, "name": LANGS[c][0], "native": LANGS[c][1]} for c in LANGS],
            "disclosure": {c: disclosure(c, "the account owner") for c in ("en", "hi", "hi-Latn", "ta")}, "note": "Speech is self-hosted (whisper.cpp, Piper) or the phone's own voice. No paid speech service is called."}

@router.put("/admin/rji/voice")
def admin_put(b: VoiceCfgIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    if b.languages is not None:
        bad = [x for x in b.languages if x not in LANGS]
        if bad: raise HTTPException(422, f"unknown language {bad[0]}")
        if "en" not in b.languages: raise HTTPException(422, "English stays on as the fallback")
    row = kv_lock(db, NS, "voice", {}); v = {**DEFAULTS, **dict(row.value or {})}
    for k in DEFAULTS:
        if getattr(b, k) is not None: v[k] = getattr(b, k).model_dump() if k in ("wakeModel", "wakeFetch") else getattr(b, k)
    if b.wakeModel and any(".." in f.path.split("/") for f in b.wakeModel.files): raise HTTPException(422, "bad file path")
    row.value = v; audit(db, staff.handle, "rji.voice", ",".join(k for k in DEFAULTS if getattr(b, k) is not None)); db.commit()
    return admin_get(db)
