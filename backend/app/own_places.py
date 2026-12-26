"""Places for four free Indian speech and translation programs on machines of our own (page 99 M09, M11, M12, M17). All switches OFF.
  listen     speechIndian      words from speech, for languages whisper lacks       IndicConformer
  speak      voiceIndian       a voice for RAJI and Read aloud where Piper has none  Indic Parler-TTS
  voice      voiceOwnPlace     the person's own voice in RAJI Studio                 IndicF5, only with the yes rji_studio already asks for (cloneOk)
  translate  translateIndian   all 22 languages                                     IndicTrans2
Nothing is downloaded or run here: staff put a program on a machine of ours and give its address. Only an address inside our own network is taken (local_ai.ours), nothing follows a redirect.
A place counts only after "Check now" got an answer from it, and only for the languages it named. Until then everything works as before (whisper.cpp, Piper, LibreTranslate, the phone's voice).

  GET  /admin/places                      each place: program, licence, source, languages, what it waits for
  PUT  /admin/places/{kind} {url}         empty: taken away
  POST /admin/places/{kind}/check         asks the machine GET {url}/languages

What such a machine answers (the small program around the model is ours to put there; it is not in this repository):
  GET  /languages                                        [{"code": "ta"}, …]
  POST /listen?lang=ta        body: wav, 16 kHz, mono     {"segments": [{"text", "from", "to"}]}, times in milliseconds
  POST /speak                 {"text", "lang"}            a wav
  POST /own-voice             form: sample (sound file), sampleText, text, lang          a wav
  POST /translate             {"q", "source", "target", "format": "text"} -> {"translatedText", "detectedLanguage"?}     as LibreTranslate
Words and sounds are never logged."""
import logging, time
from typing import Literal
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import SessionLocal, get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

NS = "ownplaces"; log = logging.getLogger("vibeloop"); router = APIRouter(tags=["speech"])
ALL22 = ["as", "bn", "brx", "doi", "gu", "hi", "kn", "kok", "ks", "mai", "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur"]
GATED = "Somebody of ours signs in there and accepts the page's conditions before the files can be fetched"
MACHINE = "A machine of our own with room for it. How much memory and time it needs was not measured here"
# kind: switch, program, licence read on its own page (26 Dec 2026), source, languages it says it knows, extra words
PLACES = {
    "listen": ("speechIndian", "IndicConformer 600M (AI4Bharat)", "MIT", "https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual", ALL22, "Words from speech in the languages whisper.cpp doesn't know, and where whisper.cpp isn't there. The language must be known: it doesn't guess it."),
    "speak": ("voiceIndian", "Indic Parler-TTS (AI4Bharat)", "Apache 2.0", "https://huggingface.co/ai4bharat/indic-parler-tts", ["as", "bn", "brx", "doi", "en", "gu", "hi", "kn", "kok", "mai", "ml", "mni", "mr", "ne", "or", "sa", "sat", "sd", "ta", "te", "ur"], "RAJI's voice and Read aloud, only where no Piper voice is installed."),
    "voice": ("voiceOwnPlace", "IndicF5 (AI4Bharat)", "MIT", "https://huggingface.co/ai4bharat/IndicF5", ["as", "bn", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"], "A person's own voice in RAJI Studio. Only with their own sample and their own yes; its makers ask for the same."),
    "translate": ("translateIndian", "IndicTrans2 (AI4Bharat)", "MIT, the program and its models", "https://github.com/AI4Bharat/IndicTrans2", [*ALL22, "en"], "Translation. While it answers it is asked in place of LibreTranslate."),
}
for _k, (_s, *_x) in PLACES.items():
    BASE["features"].setdefault(_s, False); META.setdefault(_s, ("core", "vibeloop15", "high" if _k == "voice" else "normal", []))
MAX_WAV, KEEP = 40 * 1024 * 1024, 15
_seen: dict = {}


def _rows(db: Session) -> dict:
    from .realtime import feature
    r = db.get(M.KV, (NS, "all")); v = r.value if r and isinstance(r.value, dict) else {}
    return {k: v.get(k) or {} for k, x in PLACES.items() if (v.get(k) or {}).get("url") and feature(db, None, x[0]) is True}

def forget() -> None: _seen.clear()

def place(kind: str, lang: str | None = None) -> str | None:
    """The address of a place that is switched on, answered its last check and knows this language. Looked up at most every 15 seconds in each process."""
    from .local_ai import ours
    if _seen.get("till", 0) < time.monotonic():
        try:
            with SessionLocal() as db: _seen.update(v=_rows(db), till=time.monotonic() + KEEP)
        except Exception: log.info("own places could not be read"); return None
    x = _seen["v"].get(kind) or {}; langs = x.get("langs") or []
    return ours(x.get("url")) if langs and (lang is None or lang.split("-")[0] in langs) else None

def _wav(url: str, out: str, **how) -> str | None:
    """A wav from one of our machines into the file `out`; None when it gave no sound. The caller holds no row."""
    try:
        with httpx.stream("POST", url, timeout=120, trust_env=False, follow_redirects=False, **how) as r:
            if r.status_code != 200: raise ValueError("answer")
            raw = b""
            for part in r.iter_bytes():
                raw += part
                if len(raw) > MAX_WAV: raise ValueError("too big")
        if len(raw) < 100 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE": raise ValueError("not a wav")
        with open(out, "wb") as f: f.write(raw)
        return out
    except Exception as e: log.info("a place for sound gave nothing: %s", type(e).__name__); return None

def speak(text: str, lang: str, out: str) -> str | None:
    u = place("speak", lang); return _wav(f"{u}/speak", out, json={"text": text, "lang": lang.split("-")[0]}) if u else None

def own_voice(sample: str, said: str, text: str, lang: str, out: str) -> str | None:
    """Only rji_studio._clone_wav calls this, after it saw the person's yes (cloneOk)."""
    u = place("voice", lang)
    if not u: return None
    with open(sample, "rb") as f: return _wav(f"{u}/own-voice", out, files={"sample": ("sample", f, "application/octet-stream")}, data={"sampleText": said, "text": text, "lang": lang.split("-")[0]})

def hears(lang: str | None, whisper: bool) -> bool:
    """Is this language one for our place? Only what whisper doesn't know, or everything the place knows when whisper isn't there."""
    from .rji_languages import WHISPER
    return bool(lang and lang != "auto" and (not whisper or lang not in WHISPER) and place("listen", lang))

def listen(wav: str, lang: str) -> dict:
    """What whisper.cpp would have written ({"transcription": …, "result": …}), so captions.parse_whisper_json reads it. Raises when there is no good answer."""
    with open(wav, "rb") as f: r = httpx.post(f"{place('listen', lang)}/listen", params={"lang": lang}, content=f.read(), headers={"Content-Type": "audio/wav"}, timeout=300, trust_env=False, follow_redirects=False)
    if r.status_code != 200: raise ValueError("the place for listening gave no answer")
    segs = r.json().get("segments"); num = lambda v: int(v) if isinstance(v, (int, float)) and 0 <= v < 86_400_000 else 0  # noqa: E731
    if not isinstance(segs, list): raise ValueError("the place for listening gave no segments")
    return {"transcription": [{"text": str(s.get("text") or ""), "offsets": {"from": num(s.get("from")), "to": num(s.get("to"))}} for s in segs[:2000] if isinstance(s, dict)], "result": {"language": lang}}


CFG = perm("config")
def _json(db: Session) -> dict:
    from .realtime import feature
    r = db.get(M.KV, (NS, "all")); v = r.value if r and isinstance(r.value, dict) else {}; out = []
    for k, (switch, name, lic, src, langs, does) in PLACES.items():
        x = v.get(k) or {}; on = feature(db, None, switch) is True; waits = [] if x.get("url") else [MACHINE, *([] if k == "translate" else [GATED]), "Its address, typed here"]
        if x.get("url") and not x.get("langs"): waits.append("An answer from it: press Check now")
        if k == "voice": waits.append("The person's own sample and their yes, each time a person wants it")
        out.append({"id": k, "switch": switch, "on": on, "name": name, "licence": lic, "source": src, "says": langs, "does": does, "url": x.get("url") or "", "langs": x.get("langs") or [], "at": x.get("at"), "waits": waits, "state": "Works" if on and x.get("langs") else "Answers, switched off" if x.get("langs") else "Waits"})
    return {"places": out, "say": "Nothing is fetched or started from here. Until a place answers, everything works as before."}

@router.get("/admin/places")
def get_places(db: Session = Depends(get_db), _: M.User = Depends(CFG)): return _json(db)

Kind = Literal["listen", "speak", "voice", "translate"]
class PlaceIn(BaseModel): url: str = Field(default="", max_length=200)

@router.put("/admin/places/{kind}")
def put_place(kind: Kind, b: PlaceIn, db: Session = Depends(get_db), a: M.User = Depends(CFG)):
    from .local_ai import ours
    url = b.url.strip().rstrip("/")
    if url and not ours(url): raise HTTPException(422, "Only a machine inside our own network: a private address, or a name without a dot")
    r = kv_lock(db, NS, "all", {}); r.value = {**(r.value or {}), kind: {"url": url} if url else {}}; audit(db, a.handle, "ownplaces.put", f"{kind} {'set' if url else 'taken away'}"); db.commit(); forget(); return _json(db)

@router.post("/admin/places/{kind}/check")
def check_place(kind: Kind, db: Session = Depends(get_db), a: M.User = Depends(CFG)):
    from .local_ai import CODES, ours
    r = db.get(M.KV, (NS, "all")); url = ours(((r.value if r else None) or {}).get(kind, {}).get("url"))
    if not url: raise HTTPException(409, "Type its address first")
    db.commit()      # nothing is held while the machine answers
    try: j = httpx.get(f"{url}/languages", timeout=10, trust_env=False, follow_redirects=False).json(); langs = sorted({c for x in j if isinstance(x, dict) and (c := x.get("code")) in CODES})
    except Exception: langs = []
    r = kv_lock(db, NS, "all", {}); v = dict(r.value or {})
    if (v.get(kind) or {}).get("url", "") != url: db.rollback(); raise HTTPException(409, "The address changed meanwhile. Check again")
    r.value = {**v, kind: {"url": url, "langs": langs, "at": M.now_ms()}}; audit(db, a.handle, "ownplaces.check", f"{kind} {len(langs)} languages"); db.commit(); forget(); return {**_json(db), "answered": bool(langs)}
