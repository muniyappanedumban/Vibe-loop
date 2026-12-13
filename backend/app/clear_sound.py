"""Clear sound and picture (owner approved the preview on 13 Dec): noise clean-up, sound modes, equaliser, volume above normal and a clearer picture.

Seven switches, all OFF. `clearSound` is the main one: while it is off for a person, every other one is off for them too.
  GET /admin/sound/range → {range, limits}
  PUT /admin/sound/range {range, was, reason}     `was` = what the page showed: 409 when somebody changed it since
The app reads GET /app-config → sound: {calls, modes, boost, edit, picture, rji, range} or null. Volume is a percentage of the normal signal
(200 = twice, about 6 dB); headphones have their own, never higher, limit.
Editing: Post.edit.noise (off|less|least), eq (five bands, dB) and picture (0-200 %) are used when the video is rendered, plain FFmpeg on our own
server, and only while `clearEdit` / `clearPicture` are on for the author."""
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter(tags=["sound"])
NS, KEY, CACHE_KEY = "clearsound", "range", "clearsound:range"
MAIN = "clearSound"
# the app's word: the switch
PARTS = {"calls": "clearCalls", "modes": "soundModes", "boost": "soundBoost", "edit": "clearEdit", "picture": "clearPicture", "rji": "rjiSound"}
for _k in (MAIN, *PARTS.values()):
    BASE["features"].setdefault(_k, False); META[_k] = ("both", "vibeloop7", "normal", [] if _k == MAIN else [MAIN])

BANDS = (60, 170, 1000, 3000, 9000)   # deep bass, bass, middle, voice, treble (Hz)
EQ_MAX = 8


class Range(BaseModel):
    """What a person can choose from. Percentages of the normal signal."""
    volumeMax: int = Field(default=200, ge=100, le=200); headphonesMax: int = Field(default=150, ge=100, le=200)
    volumeStep: int = Field(default=10, ge=5, le=25); volumeStart: int = Field(default=100, ge=50, le=100)
    pictureMax: int = Field(default=200, ge=50, le=200); pictureStep: int = Field(default=25, ge=10, le=50)

    @model_validator(mode="after")
    def _order(self):
        if self.headphonesMax > self.volumeMax: raise ValueError("The headphones limit can't be above the highest volume")
        return self


class RangeIn(BaseModel):
    range: Range; was: Range; reason: str = Field(min_length=5, max_length=300)


def _read(v) -> dict:
    """A saved value that no longer fits the rules falls back to the standard range, never to no limit."""
    try: return Range(**(v or {})).model_dump()
    except ValueError: return Range().model_dump()

def saved(db: Session) -> dict:
    r = db.query(M.KV).filter(M.KV.ns == NS, M.KV.key == KEY).first()
    return _read(r.value if r else None)

def public(db: Session, features: dict) -> dict | None:
    """For one person, from their resolved switches. None = today's app."""
    if features.get(MAIN) is not True: return None
    return {**{p: features.get(k) is True for p, k in PARTS.items()}, "range": cache.get_or_set(CACHE_KEY, 30, lambda: saved(db))}

def on(db: Session, u: M.User | None, part: str) -> bool:
    from .realtime import feature
    return bool(u) and feature(db, u, MAIN) is True and feature(db, u, PARTS[part]) is True


# ---- RJI: it offers, the person taps (RjiAi.tsx); the phone then checks the person's own "RJI may change my sound" ----
_ASK = [("modes", re.compile(r"\b(?:travel|train|bus|metro) (?:mode|sound)\b", re.I), {"mode": "travel"}, "Turn on Travel mode", "Turn on Travel mode: strongest noise clean-up and louder speech?"),
        ("modes", re.compile(r"\b(?:headphones?|headset) mode\b", re.I), {"mode": "headphones"}, "Turn on Headset mode", "Turn on Headset mode?"),
        ("modes", re.compile(r"\bnormal (?:mode|sound)\b", re.I), {"mode": "normal"}, "Back to Normal", "Put the sound back to Normal?"),
        ("calls", re.compile(r"\b(?:background noise|noise cancel\w{0,8}|clean my voice|clear my voice|shor kam)\b", re.I), {"clean": "strong"}, "Clean my voice", "Clean your voice more strongly in calls?"),
        ("boost", re.compile(r"\b(?:volume up|louder|awaaz badhao)\b", re.I), {"louder": True}, "Make calls louder", "Make the other person's voice one step louder in calls?"),
        ("boost", re.compile(r"\b(?:volume down|softer|quieter|awaaz kam)\b", re.I), {"louder": False}, "Make calls softer", "Make the other person's voice one step softer in calls?")]

def rji_ask(db: Session, u: M.User, text: str) -> dict | None:
    hit = next((x for x in _ASK if x[1].search(text)), None)
    return {"sound": hit[2], "label": hit[3], "say": hit[4]} if hit and len(text) <= 80 and on(db, u, "rji") and on(db, u, hit[0]) else None


# ---- editing: what the render worker lets through, and the filters made from it ----
def allowed(db: Session, u: M.User | None, edit: dict) -> dict:
    out = {k: edit[k] for k in ("noise", "eq") if k in edit} if on(db, u, "edit") else {}
    if edit.get("picture") and on(db, u, "picture"): out["picture"] = min(_pct(edit["picture"]), saved(db)["pictureMax"])
    return out

def _pct(v) -> int: return max(0, min(200, v)) if isinstance(v, int) and not isinstance(v, bool) else 0

# The order matters: rumble out, steady noise out, then quiet what is left between words. No loudness here: that would lift the noise again.
_RUMBLE = "highpass=f=130,highpass=f=130"
NOISE = {"less": f"{_RUMBLE},afftdn=nr=20:nf=-25",
         "least": f"{_RUMBLE},anlmdn=s=0.001:p=0.004:r=0.01,afftdn=nr=24:nf=-20,afftdn=nr=12:nf=-38:tn=1,agate=threshold=0.03:ratio=2:range=0.12:attack=5:release=220"}

def audio_filters(edit: dict) -> list[str]:
    f = [NOISE[n]] if isinstance(n := edit.get("noise"), str) and n in NOISE else []
    eq = edit.get("eq")
    if isinstance(eq, list) and len(eq) == len(BANDS) and all(isinstance(g, int) and not isinstance(g, bool) for g in eq) and any(eq):
        f += [f"equalizer=f={hz}:t=q:w=0.9:g={max(-EQ_MAX, min(EQ_MAX, g))}" for hz, g in zip(BANDS, eq) if g] + ["alimiter=limit=0.95:level=false"]
    return f

def picture_filter(edit: dict) -> str:
    """Grain out, a little light and contrast, then sharper; '' = as filmed. Goes after the size cap."""
    k = _pct(edit.get("picture")) / 100
    if not k: return ""
    return (f",hqdn3d={4 * k:.2f}:{3 * k:.2f}:{6 * k:.2f}:{4.5 * k:.2f},eq=brightness={0.03 * k:.3f}:contrast={1 + 0.08 * k:.3f}:saturation={1 + 0.05 * k:.3f}"
            f",unsharp=5:5:{0.5 * k:.2f}:5:5:0")


@router.get("/admin/sound/range")
def get_range(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return {"range": saved(db), "limits": {k: [f.metadata[0].ge, f.metadata[1].le] for k, f in Range.model_fields.items()}}

@router.put("/admin/sound/range")
def put_range(b: RangeIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    r = kv_lock(db, NS, KEY, {}); now, new = _read(r.value), b.range.model_dump()
    if now != b.was.model_dump(): db.rollback(); raise HTTPException(409, "Somebody changed this range since. Load the page again")
    diff = [k for k in new if new[k] != now[k]]
    if not diff: db.rollback(); return {"range": now}
    r.value = new
    audit(db, a.handle, "sound.range", f"({b.reason}): " + "; ".join(f"{k}: {now[k]} → {new[k]}" for k in diff)); db.commit(); cache.delete(CACHE_KEY)
    return {"range": new}
