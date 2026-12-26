"""Self-hosted speech output and translation (EM-09-004, EM-10-004, EM-10-005). Owner decision 28 Nov 2026: free and
self-hosted, nothing sent to an outside company.

  POST /speech/say {text, lang}          → {url} a WAV made by Piper on this server       (features.speechOutput)
  POST /translate {text, target, source?} → {text, source, target} via our own LibreTranslate (features.translation)
  POST /messages/{mid}/translate {target}  → the same for one chat message: never in a PIN-locked chat, never an encrypted or view-once message
  GET/PUT /conv/{cid}/translate {auto, target} → this person's own "translate this chat" choice, kept in the chat's state for them (the app asks
                                            message by message; nothing translated is stored anywhere)
  GET /admin/translation                    → is the model there, which languages, the daily limit (config.read)
The 22 scheduled languages of India and English. The engine is ours (owner, 4 Dec: no paid service, no new package); a language it lacks
gets an honest 422, a missing engine 503, a slow one 503 with Retry-After. limits.translatePerDay counts every translation of a person.

Piper: PIPER_BIN (default `piper` on PATH) + PIPER_VOICES, a folder of `<lang>.onnx` voices (e.g. en.onnx, hi.onnx), each with its own `<lang>.onnx.json` beside it: it names the data set, and a voice whose
licence does not allow business use is refused by that name (rji_avatar.VOICES).
A second speaker (features.secondVoice, OFF; page 99, M10): Kokoro 82M, code and voices Apache 2.0, for English and Hindi. KOKORO_BIN is a small start file on the server that runs
`python -m kokoro "$@"`; it needs that package, its voices kept on the server, about 1.2 GB of memory while it speaks, and espeak-ng (GPL, a program of its own) for Hindi. Without it: Piper.
LibreTranslate: LIBRETRANSLATE_URL, an internal URL of the self-hosted container (default unset = off). Speech is
a private file for the person who asked, opened by a link that ends and deleted by the first hourly clean-up after an hour; translations are never kept. Either text can be private. Without the engine the
endpoint answers 503 with a plain message and the app hides the button. Text is never logged.
"""
import contextlib, fcntl, os, secrets, shutil, subprocess, time
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .perms import perm
from .ratelimit import write_limit

BASE["features"]["speechOutput"] = False
BASE["features"]["translation"] = False
BASE["features"].setdefault("secondVoice", False); __import__("app.feature_registry", fromlist=["META"]).META["secondVoice"] = ("both", "LoopVib15", "normal", ["speechOutput"])
__import__("app.feature_registry", fromlist=["META"]).META.setdefault("translation", ("core", "vibeloop4", "normal", []))   # R72: exploreTranslate depends on it
router = APIRouter(tags=["speech"])

def current_user_lazy():
    from .security import current_user
    return current_user

CODES = ("en", "as", "bn", "brx", "doi", "gu", "hi", "kn", "ks", "kok", "mai", "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur")
LANGS = "^(" + "|".join(CODES) + ")$"

def piper_bin() -> str | None: return os.environ.get("PIPER_BIN") or shutil.which("piper")
def voice(lang: str) -> str | None:
    from .storage import inside
    d = os.environ.get("PIPER_VOICES"); p = inside(d, f"{lang}.onnx") if d and lang in CODES else None
    return p if p and os.path.isfile(p) and allowed(p) else None
def allowed(path: str) -> bool:
    """Not a voice whose licence forbids business use, or isn't settled (rji_avatar.VOICES), whatever name its file was given."""
    from .rji_avatar import voice_facts
    return voice_facts(path)["used"]
def voice_files() -> list[dict]:
    """For staff: every voice in the folder, whose it is and whether it is used."""
    from .rji_avatar import voice_facts
    d = os.environ.get("PIPER_VOICES") or ""
    return [{"file": f, **voice_facts(os.path.join(d, f))} for f in sorted(os.listdir(d)) if f.endswith(".onnx")] if d and os.path.isdir(d) else []
@contextlib.contextmanager
def _alone(sec: float):
    """The second speaker takes over a gigabyte: one at a time over all workers of this server. False: somebody else has it."""
    from .render import media_dir
    lock, end, got = open(os.path.join(media_dir(), ".second_voice.lock"), "a"), time.monotonic() + sec, False
    try:
        while not got:
            try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); got = True
            except OSError:
                if time.monotonic() > end: break
                time.sleep(0.2)
        yield got
    finally: lock.close()
def _drop(path: str) -> None:
    try: os.unlink(path)
    except OSError: pass
SECOND = {"en": ("b", "bf_emma"), "hi": ("h", "hf_alpha")}      # language: its letter there, the voice
def second_bin() -> str | None: b = os.environ.get("KOKORO_BIN") or ""; return b if os.path.isfile(b) and os.access(b, os.X_OK) else None
def ours(u: str | None) -> str | None:
    """Only a machine of ours (as studio_write.url): this computer, a private address, or a name inside our own network."""
    import ipaddress, re
    from urllib.parse import urlsplit
    u = (u or "").strip().rstrip("/")
    if not u: return None
    try: p = urlsplit(u); h = p.hostname or ""; p.port
    except ValueError: return None
    try: ip = ipaddress.ip_address(h); ip = getattr(ip, "ipv4_mapped", None) or ip; ours = ip.is_private and not ip.is_unspecified and not ip.is_link_local and ip != ipaddress.ip_address("fd00:ec2::254")
    except ValueError: ours = bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*", h)) and h.lower() not in ("instance-data", "metadata")      # the cloud's own page about this machine is never a place of ours
    return u if ours and p.scheme in ("http", "https") and not p.username else None
def lt_url(lang: str | None = None) -> str | None:
    """Our translation: the place staff filled for the Indian languages when it is on, answers and knows this one (own_places.translateIndian), else LibreTranslate."""
    from . import own_places
    return own_places.place("translate", lang) or ours(os.environ.get("LIBRETRANSLATE_URL"))
def can_speak(lang: str) -> bool:
    from . import own_places
    return bool(voice(lang) or own_places.place("speak", lang))

SAY_NS, SAY_KEEP_MS = "readAloud", 3_600_000   # one row per audio file, its time first in the key

def sweep(db: Session, batch: int = 500) -> int:
    """Hourly: the audio of what people had read out goes, with its file. One its owner used somewhere since is theirs to keep."""
    from . import storage
    from .media_publish import private_use
    cut, n = f"{M.now_ms() - SAY_KEEP_MS:015d}", 0
    while rows := list(db.scalars(select(M.KV).where(M.KV.ns == SAY_NS, M.KV.key < cut).order_by(M.KV.key).limit(batch))):
        files = db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_([r.key.split("-", 1)[1] for r in rows]))).all()
        gone = [m for m in files if not m.public and not private_use(db, m)]
        storage.erase([f"{m.id}.wav" for m in gone], db)
        for x in (*gone, *rows): db.delete(x)
        db.commit(); n += len(gone)
    return n

def _on(db: Session, u: M.User, flag: str):
    from .ai_stop import refuse
    from .realtime import feature
    if not feature(db, u, flag): raise HTTPException(404, "Not available")
    refuse(db)      # the emergency stop

class SayIn(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    lang: str = Field(default="en", pattern=LANGS)
    second: bool = False      # the other speaker, when it is there; else the usual one

@router.get("/speech/capabilities")
def capabilities():
    """What this server can do, so the app shows only working buttons."""
    d = os.environ.get("PIPER_VOICES") or ""
    voices = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".onnx") and allowed(os.path.join(d, f))) if d and os.path.isdir(d) else []
    voices = sorted({*(voices if piper_bin() else []), *(c for c in CODES if can_speak(c) and not voice(c))})
    return {"speak": bool(voices), "voices": voices, "second": sorted(SECOND) if second_bin() else [], "translate": bool(lt_url())}

@router.post("/speech/say")
def say(b: SayIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _on(db, u, "speechOutput")
    from . import own_places
    from .realtime import feature
    v, exe = voice(b.lang), piper_bin(); other = second_bin() if b.second and b.lang in SECOND and feature(db, u, "secondVoice") is True else None
    if not (v and exe) and not other and not own_places.place("speak", b.lang): raise HTTPException(503, "Read aloud isn't available in this language yet.")
    from .render import media_dir
    from .routes_media import signed_attachment
    mid = secrets.token_hex(12); out = os.path.join(media_dir(), f"{mid}.wav")
    db.commit()      # nothing is held while Piper speaks
    if other:
        with _alone(5) as mine:
            try: mine and subprocess.run([other, "-l", SECOND[b.lang][0], "-m", SECOND[b.lang][1], "-o", out], input=b.text, text=True, check=True, timeout=45, capture_output=True, env={**{k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "HF_HOME", "TMPDIR", "LD_LIBRARY_PATH")}, "HF_HUB_OFFLINE": "1"})
            except (subprocess.SubprocessError, OSError): mine = False
        if not (mine and os.path.isfile(out) and os.path.getsize(out) > 44): other = None; _drop(out)      # half a file is nobody's
    if not other and not (v and exe) and not own_places.speak(b.text, b.lang, out): _drop(out); raise HTTPException(503, "Read aloud didn't work. Please try again.")
    try: other or (v and exe and subprocess.run([exe, "--model", v, "--output_file", out], input=b.text, text=True, check=True, timeout=60, capture_output=True))
    except subprocess.TimeoutExpired: _drop(out); raise HTTPException(503, "That took too long — try a shorter piece.")
    except (subprocess.CalledProcessError, OSError): _drop(out); raise HTTPException(503, "Read aloud didn't work. Please try again.")
    mf = M.MediaFile(id=mid, owner_id=u.id, mime="audio/wav", size=os.path.getsize(out), kind="audio", scan_status="clean", name="read-aloud.wav"); db.add(mf)
    db.add(M.KV(ns=SAY_NS, key=f"{M.now_ms():015d}-{mid}", value={})); db.commit()
    # never public and never shared with someone else: the text can be a followers-only Drop or a private answer
    return {"url": signed_attachment({"url": f"/media/{mid}.wav"})["url"], "second": bool(other)}

class TrIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    target: str = Field(pattern=LANGS)
    source: str = Field(default="auto", pattern="^(auto|" + "|".join(CODES) + ")$")

def _engine(db: Session, u: M.User, text: str, target: str, source: str = "auto") -> dict:
    """One translation for a person, counted against limits.translatePerDay."""
    if not lt_url(): raise HTTPException(503, "Translation isn't set up on this server yet.")
    from .ratelimit import limiter
    from .user_app import setting
    most = max(1, min(int(setting(db, "limits.translatePerDay", u) or 200), 5000))
    if (retry := limiter.hit(f"translate:day:{u.id}", most, 86_400)): raise HTTPException(429, f"You can translate {most} times a day.", headers={"Retry-After": str(retry)})
    db.commit()      # no connection is held while the model works
    return translate_text(text, target, source)

def translate_text(text: str, target: str, source: str = "auto") -> dict:
    """One translation by our own model, without any per-person count: for server jobs that keep their own limit (dubbing on the render
    worker). Nothing is kept, nothing logged but the failure's kind. 503 missing or slow, 422 a language it lacks. The caller holds no row."""
    from . import own_places
    lt = ours(os.environ.get("LIBRETRANSLATE_URL")); own = own_places.place("translate", target) if source == "auto" or own_places.place("translate", source) else None
    if own and lt and own != lt:      # our own place first; when it is down or lacks something, everything works as before
        try: return _translated(own, text, target, source, 15)
        except HTTPException: pass
        own = None
    return _translated(own or lt, text, target, source)

def _translated(base: str | None, text: str, target: str, source: str, wait: float = 30) -> dict:
    if not base: raise HTTPException(503, "Translation isn't set up on this server yet.")
    if target not in CODES or (source != "auto" and source not in CODES): raise HTTPException(422, "This language can't be translated here yet.")
    try:
        r = httpx.post(f"{base}/translate", json={"q": text, "source": source, "target": target, "format": "text"}, timeout=wait)
    except httpx.TimeoutException: raise HTTPException(503, "Translation is slow right now. Try again in a moment.", headers={"Retry-After": "30"})
    except Exception: raise HTTPException(503, "Translation isn't reachable right now. Try again in a moment.", headers={"Retry-After": "30"})
    if getattr(r, "status_code", 200) == 400: raise HTTPException(422, "This language can't be translated here yet.")
    try: r.raise_for_status(); j = r.json()
    except Exception: raise HTTPException(503, "Translation is busy. Try again in a moment.", headers={"Retry-After": "30"})
    src = (j.get("detectedLanguage") or {}).get("language") or source
    return {"text": str(j.get("translatedText") or "")[:6000], "source": src, "target": target, "machine": True}

@router.post("/translate")
def translate(b: TrIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _on(db, u, "translation")
    return _engine(db, u, b.text, b.target, b.source)


# ---------- chats ----------
NEVER_HERE = "Messages of a locked chat, encrypted messages and view-once messages are never sent for translation."

def _chat_ok(db: Session, u: M.User, c: M.Conv) -> None:
    from . import private_chats as PCx
    if PCx.is_locked(db, u, c): raise HTTPException(403, NEVER_HERE)      # locked with the PIN: not even after unlocking

class MsgTrIn(BaseModel): target: str = Field(pattern=LANGS)

@router.post("/messages/{mid}/translate")
def translate_message(mid: str, b: MsgTrIn, u: M.User = Depends(write_limit("search")), db: Session = Depends(get_db)):
    from fastapi.responses import JSONResponse
    from .routes_chat import get_msg
    _on(db, u, "translation")
    m, c = get_msg(db, mid, u); _chat_ok(db, u, c)
    if m.enc or m.kind not in ("text",) or not (m.text or "").strip(): raise HTTPException(409, NEVER_HERE if m.enc or m.kind == "viewonce" else "Only the words of a message can be translated.")
    out = _engine(db, u, m.text[:5000], b.target)
    return JSONResponse({**out, "messageId": m.id}, headers={"Cache-Control": "no-store"})

class AutoIn(BaseModel): auto: bool; target: str | None = Field(default=None, pattern=LANGS)

def _auto_json(c: M.Conv, uid: str) -> dict:
    from .routes_chat import my_state
    t = my_state(c, uid).get("translateTo"); return {"auto": bool(t), "target": t}

@router.get("/conv/{cid}/translate")
def get_auto(cid: str, u: M.User = Depends(current_user_lazy()), db: Session = Depends(get_db)):
    from .routes_chat import get_conv
    _on(db, u, "translation"); c = get_conv(db, cid, u); return {**_auto_json(c, u.id), "available": bool(lt_url())}

@router.put("/conv/{cid}/translate")
def put_auto(cid: str, b: AutoIn, u: M.User = Depends(current_user_lazy()), db: Session = Depends(get_db)):
    """Only this person's own choice; the other side never learns of it."""
    from .routes_chat import get_conv, set_state
    _on(db, u, "translation"); get_conv(db, cid, u); c = db.get(M.Conv, cid, with_for_update=True, populate_existing=True)      # the state is one value: two changes one after the other
    if b.auto:
        _chat_ok(db, u, c)
        if not b.target: raise HTTPException(400, "Choose the language to translate into.")
    set_state(c, u.id, translateTo=b.target if b.auto else None); db.commit(); return _auto_json(c, u.id)

@router.get("/admin/translation")
def admin_status(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .config_resolver import resolve
    from .user_app import setting
    return {"on": resolve(db, None)["features"].get("translation") is True, "engine": bool(lt_url()), "second": {"here": bool(second_bin()), "languages": sorted(SECOND), "waits": "KOKORO_BIN: a start file on the server for the free speaker Kokoro 82M (about 1.2 GB of memory while it speaks)"}, "languages": list(CODES),
            "perDay": int(setting(db, "limits.translatePerDay") or 200), "address": "LIBRETRANSLATE_URL (a private address of ours; set on the server)"}
