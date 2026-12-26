"""The media player everywhere (owner approved the preview on 15 Dec): small player, background, small window, files from the phone, during calls, RAJI.

`inAppPlayer` (media library) stays the main switch: while it is off for a person, every part here is off for them too. All OFF.
  GET /admin/player/limits → {limits}
  PUT /admin/player/limits {limits, was, reason}     `was` = what the page showed: 409 when somebody changed it since
The app reads GET /app-config → player: {everywhere, background, window, openWith, calls, next, raji, formats, tv, clean, tapPause, limits} or null.
Files on the phone are played on the phone: nothing about them is sent to us. Sound choices and noise control are clear_sound.py's."""
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter(tags=["player"])
NS, KEY, CACHE_KEY = "mediaplayer", "limits", "mediaplayer:limits"
MAIN = "inAppPlayer"
# the app's word: the switch
PARTS = {"everywhere": "playerEverywhere", "background": "playerBackground", "window": "playerWindow", "openWith": "playerOpenWith",
         "calls": "playerCalls", "next": "playerNext", "raji": "playerRaji", "formats": "playerFormats", "tv": "playerTv",
         "clean": "videosClean", "tapPause": "videosTapPause"}      # owner 16 Dec: in Videos the buttons go while a video plays; two taps pause
# a part that needs the player to outlive its page
NEEDS = {p: [MAIN] if p == "everywhere" else [MAIN, "playerEverywhere"] for p in PARTS}
for _p, _k in PARTS.items():
    BASE["features"].setdefault(_k, False); META[_k] = ("both", "vibeloop7", "normal", NEEDS[_p])
# Party by plan (Videos + Party redesign): OFF = Watch together stays free; ON = it needs the plan key watch_party
BASE["features"].setdefault("videosLayout", False); META["videosLayout"] = ("glow", "vibeloop7", "normal", [])
META["videoFonts"] = ("glow", "vibeloop7", "normal", [])   # owner 22 Dec: Videos fonts (config_resolver videoLook.font)
META["videoLooks"] = ("glow", "vibeloop7", "normal", [])   # owner 21 Dec: Videos page looks A-D (config_resolver videoLook)
BASE["features"].setdefault("videosSideVolume", False); META["videosSideVolume"] = ("glow", "vibeloop4", "normal", [])      # owner 16 Dec: the volume alone on the left
BASE["features"].setdefault("partyHost", False); META["partyHost"] = ("glow", "vibeloop7", "normal", ["watchParty"])
BASE["features"].setdefault("partyVoice", False); META["partyVoice"] = ("glow", "vibeloop7", "normal", ["watchParty", "calls"])
BASE["features"].setdefault("partyPlan", False); META["partyPlan"] = ("glow", "vibeloop7", "normal", ["watchParty"])


class Limits(BaseModel):
    maxHeight: Literal[360, 480, 720, 1080, 2160] = 1080      # the best picture our own videos are played in
    resumeDays: int = Field(default=90, ge=1, le=365)      # how long a phone remembers a place in a video
    hideSec: int = Field(default=2, ge=1, le=10)      # Videos: the buttons go after so many seconds of play


class LimitsIn(BaseModel):
    limits: Limits; was: Limits; reason: str = Field(min_length=5, max_length=300)


def _read(v) -> dict:
    try: return Limits(**(v or {})).model_dump()
    except (TypeError, ValueError): return Limits().model_dump()

def saved(db: Session) -> dict:
    r = db.query(M.KV).filter(M.KV.ns == NS, M.KV.key == KEY).first()
    return _read(r.value if r else None)

def public(db: Session, features: dict) -> dict | None:
    """For one person, from their resolved switches. None = today's app."""
    if features.get(MAIN) is not True: return None
    on = {p: features.get(k) is True and all(features.get(n) is True for n in NEEDS[p]) for p, k in PARTS.items()}
    return {**on, "limits": cache.get_or_set(CACHE_KEY, 30, lambda: saved(db))} if on["everywhere"] else None


# ---- RAJI: it offers, the person taps; the phone then does it (components/PlayerHost.tsx) ----
_STOP = re.compile(r"\bstop(?: playing| the (?:video|movie|music|song))? (?:after|in) (15|30|45|60|90) ?min", re.I)
_ASK = [(re.compile(r"\b(?:carry on|continue|resume) (?:my |the )?(?:movie|video|film|song|music)\b", re.I), {"do": "resume"}, "Carry on", "Carry on from where you stopped?"),
        (re.compile(r"\b(?:pause|stop) (?:my |the )?(?:movie|video|film|song|music)\b", re.I), {"do": "pause"}, "Pause", "Pause what is playing?"),
        (re.compile(r"\b(?:next|skip) (?:movie|video|film|song)\b", re.I), {"do": "next"}, "Play the next one", "Play the next one?"),
        (re.compile(r"\b(?:open|show) (?:the |my )?(?:player|video) settings\b|\b(?:hide|show|keep) (?:the |my )?(?:video )?buttons (?:on|in|while|over|during) (?:the |my |a )?videos?\b", re.I), {"do": "settings"}, "Player settings", "Open the player settings?"),
        (re.compile(r"\b(?:open|show|change) (?:the |my )?(?:video |movie )?(?:sound settings|equali[sz]er)\b", re.I), {"do": "sound"}, "Sound choices", "Open the sound choices?"),
        (re.compile(r"\b(?:save|download) this video\b", re.I), {"do": "save"}, "Save", "Show how this video can be saved?"),
        (re.compile(r"\bunmute (?:my |the )?(?:movie|video|film)\b", re.I), {"do": "unmute"}, "Sound on", "Turn the sound on?"),
        (re.compile(r"\bmute (?:my |the )?(?:movie|video|film)\b", re.I), {"do": "mute"}, "Mute", "Mute the video?"),
        (re.compile(r"\b(?:brighter (?:picture|video)|make (?:the |my )?(?:video|movie|picture) brighter)\b", re.I), {"do": "brighter"}, "Brighter", "Make the picture brighter?"),
        (re.compile(r"\b(?:darker (?:picture|video)|make (?:the |my )?(?:video|movie|picture) darker)\b", re.I), {"do": "darker"}, "Darker", "Make the picture darker?"),
        (re.compile(r"\b(?:more bass|bass badhao)\b", re.I), {"tone": "bass"}, "More bass", "Set the sound to More bass?"),
        (re.compile(r"\b(?:theatre|theater|cinema) sound\b", re.I), {"tone": "theatre"}, "Theatre sound", "Set the sound to Theatre?")]

def raji_ask(db: Session, u: M.User, text: str) -> dict | None:
    if len(text) > 80: return None
    hit = ({"stopIn": int(m[1])}, f"Stop after {m[1]} minutes", f"Stop playing after {m[1]} minutes?") if (m := _STOP.search(text)) else \
        next(((a, label, say) for rx, a, label, say in _ASK if rx.search(text)), None)
    if not hit: return None
    from .realtime import feature
    if not (feature(db, u, "inAppPlayer") and feature(db, u, "playerEverywhere") and feature(db, u, "playerRaji")): return None
    return {"player": hit[0], "label": hit[1], "say": hit[2]}


@router.get("/admin/player/limits")
def get_limits(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"limits": saved(db)}

@router.put("/admin/player/limits")
def put_limits(b: LimitsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    r = kv_lock(db, NS, KEY, {}); now, new = _read(r.value), b.limits.model_dump()
    if now != b.was.model_dump(): db.rollback(); raise HTTPException(409, "Somebody changed this since. Load the page again")
    diff = [k for k in new if new[k] != now[k]]
    if not diff: db.rollback(); return {"limits": now}
    r.value = new
    audit(db, a.handle, "player.limits", f"({b.reason}): " + "; ".join(f"{k}: {now[k]} → {new[k]}" for k in diff)); db.commit(); cache.delete(CACHE_KEY)
    return {"limits": new}
