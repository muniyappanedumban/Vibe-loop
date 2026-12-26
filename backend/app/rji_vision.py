"""RAJI Vision (R192, owner decision 8, 12 Dec): the 15 AI/vision features under one admin-controlled engine.
features.rjiVision OFF by default; every feature has its own admin on/off. No outside AI spend: the ready ones
run on tools already here (ffmpeg via video_ops, Whisper via captions, the free local text model via rji_models);
the ones that need an image/audio model stay honestly 'waiting for the model' until the owner installs one and the
admin registers its path — never faked (same honest rule as RAJI Studio's lip-sync). The Hugging Face account that
downloads a model is the owner's; its token lives on the server, never in the app or repo."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("rjiVision", False); META["rjiVision"] = ("core", "vibeloop-rji", "low", ["rji"])
router = APIRouter(tags=["rji"])
NS = "rji"
STAFF = perm("config")

# needs: tool (built elsewhere in LoopVib; TOOLS names the switches that open it) | ffmpeg | whisper | text | audio-model | vision-model | client. The ready ones reuse code already in the app.
FEATURES = {
    "altText":        {"name": "Describe a picture",        "needs": "reader"},
    "objectTags":     {"name": "Object & scene tags",       "needs": "tool"},
    "bgRemoval":      {"name": "Background removal",         "needs": "tool"},
    "upscale":        {"name": "Image upscaling",            "needs": "tool"},
    "snapFilter":     {"name": "Smart snap filter",          "needs": "vision-model"},
    "faceLight":      {"name": "Face-aware light",           "needs": "vision-model"},
    "thumbnail":      {"name": "Thumbnail suggestion",       "needs": "tool"},
    "storyboard":     {"name": "Storyboard from a script",   "needs": "text"},
    "aiMusic":        {"name": "AI background music",         "needs": "audio-model"},
    "sceneDetect":    {"name": "Scene detection",            "needs": "ffmpeg"},
    "reelTrim":       {"name": "Best-moments reel trim",      "needs": "ffmpeg"},
    "colourLook":     {"name": "Colour & look suggestions",   "needs": "ffmpeg"},
    "captions":       {"name": "Video captions & subtitles",  "needs": "whisper"},
    "subtitleXlate":  {"name": "Translated subtitles",        "needs": "whisper"},
    "panoramaView":   {"name": "360 panorama viewer",         "needs": "client"},
    "foodGuess":      {"name": "Food photo to dish name",     "needs": "vision-model"},
}
# feature: (its switches, one of them is enough; where people find it; the file it needs from engine_packs.py)
TOOLS = {"upscale": (("enlargePhoto",), "Studio extras, Enlarge", None),
         "bgRemoval": (("newBackground", "photoSticker"), "Studio extras, New background; stickers from own photos", None),
         "objectTags": (("thingPlaces",), "Studio extras, Things in a photo", "places"),
         "thumbnail": (("mediaHelpers",), "Covers for an own video", None)}
MODEL_NEEDS = ("vision-model", "audio-model")
DEFAULTS = {"features": {k: False for k in FEATURES}, "device": "cpu", "hfAccount": "", "engines": {}, "perDayAll": 200, "describePerDay": 30}
DEVICES = ("cpu", "gpu", "phone")


def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, "vision")); v = (r.value if r else None) or {}
    out = {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS}}
    out["features"] = {**DEFAULTS["features"], **(v.get("features") or {})}
    out["engines"] = dict(v.get("engines") or {})
    return out


def _ready(db: Session, cfg: dict, needs: str) -> bool:
    """Is the tool a feature needs actually here right now? Never guesses yes."""
    if needs in ("ffmpeg", "client", "reader"): return True       # ffmpeg ships on the media server; the panorama viewer is client-side; reader: colours always, words when Tesseract is installed
    if needs == "whisper":
        from .captions import capable; return capable()
    if needs == "text":
        from .rji_models import config as mc; return bool(mc(db).get("serverOn"))
    eng = (cfg.get("engines") or {}).get(needs) or {}             # vision-model / audio-model: only when the owner installed one and the admin registered its bin+model
    import os
    return bool(eng.get("bin") and eng.get("model") and os.path.exists(eng["bin"]) and os.path.exists(eng["model"]))


def _tool(db: Session, u: M.User | None, key: str) -> tuple[str, str]:
    """(ready | off | waiting_model, what staff have to do). Only looks: no file is fetched by it."""
    from . import engine_packs as EP
    from .realtime import feature
    sw, _where, pack = TOOLS[key]
    on = {"upscale": lambda: feature(db, u, "enlargePhoto"), "bgRemoval": lambda: feature(db, u, "newBackground") is True or feature(db, u, "photoSticker"),
          "objectTags": lambda: feature(db, u, "thingPlaces"), "thumbnail": lambda: feature(db, u, "mediaHelpers")}[key]() is True
    if not on: return "off", "Its own switch is off: " + " or ".join(sw) + "."
    if key == "thumbnail":
        from .render import FFMPEG
        if not FFMPEG: return "waiting_model", "The film program (ffmpeg) is not on this server."
    if pack and not (EP.wanted(db, pack) and EP.here(pack)): return "waiting_model", f"Its file is not on this server yet: the pack \"{EP.PACKS[pack][0]}\" on the page of the engine files."
    return "ready", ""


def status_of(db: Session, cfg: dict, key: str, u: M.User | None = None) -> str:
    f = FEATURES[key]
    if not cfg["features"].get(key): return "off"
    if key in TOOLS: return _tool(db, u, key)[0]
    return "ready" if _ready(db, cfg, f["needs"]) else "waiting_model"


def ensure(db: Session, key: str) -> dict:
    """Run-time guard for a Vision feature. Raises until the engine is really present. Callers get the needs/engine back."""
    from .realtime import feature
    if feature(db, None, "rjiVision") is not True: raise HTTPException(404, "RAJI Vision is off")
    if key not in FEATURES: raise HTTPException(404, "Unknown vision feature")
    cfg = config(db); st = status_of(db, cfg, key)
    if st == "off" and cfg["features"].get(key): raise HTTPException(409, f"engine_waiting: {FEATURES[key]['name']} isn't available yet")      # its own switch is off
    if st == "off": raise HTTPException(403, f"{FEATURES[key]['name']} is off in RAJI Vision settings")
    if st == "waiting_model": raise HTTPException(409, f"engine_waiting: {FEATURES[key]['name']} isn't available yet")
    return {"needs": FEATURES[key]["needs"], "cfg": cfg}


@router.get("/rji/vision/capabilities")
def capabilities(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rjiVision") is not True: raise HTTPException(404, "Not available")
    cfg = config(db)
    items = [{"key": k, "name": FEATURES[k]["name"], "needs": FEATURES[k]["needs"], "status": status_of(db, cfg, k, u)} for k in FEATURES]
    return {"items": items, "note": "A tool marked Not yet is not available today. Nothing is faked."}


# --- Describe a picture (owner, 16 Dec): only what can be measured. The app adds the number of faces, counted on the phone. ---
MOST_BYTES = 12 * 1024 * 1024

def colour_of(r: int, g: int, b: int) -> str:
    import colorsys
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255); h *= 360
    if v < 0.18: return "black"
    if s < 0.14: return "white" if v > 0.85 else "grey"
    if h < 45 and v < 0.62 and s > 0.3 and h >= 12: return "brown"
    return next(n for end, n in ((12, "red"), (42, "orange"), (68, "yellow"), (165, "green"), (200, "turquoise"), (258, "blue"), (295, "purple"), (340, "pink"), (361, "red")) if h < end)

def look(data: bytes) -> dict:
    """The measured facts of one picture: its shape, whether it is dark or bright, and the colours that fill a good part of it (biggest first, three at most)."""
    import io
    from PIL import Image, ImageOps
    from . import image_limits  # noqa: F401  a picture that is too big is refused
    with Image.open(io.BytesIO(data)) as i:
        i.draft("RGB", (256, 256)); w, h = i.size
        if i.getexif().get(274) in (5, 6, 7, 8): w, h = h, w
        p = ImageOps.exif_transpose(i).convert("RGBA"); p.thumbnail((96, 96)); flat = Image.new("RGBA", p.size, (255, 255, 255, 255)); flat.alpha_composite(p); px = list(flat.convert("RGB").getdata())
    part: dict[str, int] = {}
    for c in px: n = colour_of(*c); part[n] = part.get(n, 0) + 1
    light = sum(0.299 * r + 0.587 * g + 0.114 * b for r, g, b in px) / len(px)
    return {"shape": "wide" if w > h * 1.15 else "tall" if h > w * 1.15 else "square", "light": "dark" if light < 60 else "bright" if light > 195 else "",
            "colours": [n for n, k in sorted(part.items(), key=lambda x: -x[1]) if k >= len(px) * 0.15][:3]}

def _open(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    """Closed is said before the form is looked at."""
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rjiVision") is not True: raise HTTPException(404, "Not available")

@router.post("/rji/vision/describe", dependencies=[Depends(_open)])
def describe(file: UploadFile, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    """The person's own picture, before it is posted. It is looked at in memory and not kept; nothing here says who or what is in it."""
    from . import read_text
    from .ai_stop import refuse, refuse_own, switch_off
    from .assistant import mask
    from .perms import is_staff
    from .rji_ai import count_use, settings_of, usage
    refuse_own(u); refuse(db); cfg = ensure(db, "altText")["cfg"]; most = int(cfg["describePerDay"])
    if not settings_of(db, u)["switches"]["pictures"]: raise switch_off("pictures", "Describing pictures is off in your RAJI settings")
    if not is_staff(u) and int(usage(db, u.id).get("describe") or 0) >= most: raise HTTPException(429, f"RAJI describes {most} pictures a day for you. Come back tomorrow, or type the words yourself.")
    data = file.file.read(MOST_BYTES + 1)
    if len(data) > MOST_BYTES: raise HTTPException(413, "This picture is too big. Please type the words yourself")
    db.commit()      # no database connection is held while the picture is read
    try: seen = look(data)
    except Exception: raise HTTPException(422, "This picture can't be opened here. Please type the words yourself") from None
    t = read_text.words(data); words = "" if t is None else " ".join(x for x in mask(t)[0].split() if any(c.isalnum() for c in x))
    count_use(db, u.id, "describe"); db.commit()
    return {**seen, "text": words[:300] if len(words) >= 3 else "", "wordsRead": t is not None}


# idea 21 (owner yes 21 Dec, features.billReader OFF, registered in next_phase): RAJI reads the person's own bill photo with the free
# text reader and SUGGESTS the amount, due date and who to pay. Not kept, never paid, never sent anywhere: the person checks and decides.
import re as _re
_AMT = _re.compile(r"(?i)(grand total|total amount|amount due|amount payable|net payable|total due|payable|balance due|total)\D{0,12}?(?:rs\.?|inr|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)")
_RUPEE = _re.compile(r"(?:rs\.?|inr|₹)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", _re.I)
_DUE = _re.compile(r"(?i)(?:due date|due on|pay by|last date|payment due|due)\s*[:\-]?\s*([0-9]{1,2}[\-/. ](?:[0-9]{1,2}|[a-z]{3,9})[\-/. ][0-9]{2,4})")


def bill_parts(text: str) -> dict:
    """amount (rupees), due (as written), payee (first line with letters): each None when not found. Pure, for tests."""
    t = text[:5000]; amt = None
    for m in _AMT.finditer(t):
        v = float(m.group(2).replace(",", "")); amt = v if amt is None or m.group(1).lower() != "total" or v > amt else amt
    if amt is None:
        vals = [float(x.replace(",", "")) for x in _RUPEE.findall(t)]; amt = max(vals) if vals else None
    d = _DUE.search(t); payee = next((ln.strip()[:60] for ln in t.splitlines() if sum(c.isalpha() for c in ln) >= 3), None)
    return {"amount": amt, "due": d.group(1) if d else None, "payee": payee}


@router.post("/rji/vision/bill", dependencies=[Depends(_open)])
def read_bill(file: UploadFile, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    from . import read_text
    from .ai_stop import refuse, refuse_own
    from .realtime import feature
    if feature(db, u, "billReader") is not True: raise HTTPException(404, "Not available")
    refuse_own(u); refuse(db)
    data = file.file.read(MOST_BYTES + 1)
    if len(data) > MOST_BYTES: raise HTTPException(413, "This picture is too big")
    db.commit()
    t = read_text.words(data)
    if t is None: return {"read": False, "say": "Reading bills isn't set up on this server yet."}
    b = bill_parts(t); found = [k for k in ("amount", "due", "payee") if b[k]]
    say = ("Please check: " + ", ".join(x for x in (f"₹{b['amount']:,.2f}" if b["amount"] else "", f"due {b['due']}" if b["due"] else "", f"to {b['payee']}" if b["payee"] else "") if x) + ". RAJI never pays a bill.") if found else "I could not find an amount or a due date on this bill."
    return {"read": True, **b, "say": say, "suggestOnly": True}


class VisionIn(BaseModel):
    features: dict[str, bool] | None = None
    device: Literal["cpu", "gpu", "phone"] | None = None
    hfAccount: str | None = Field(default=None, max_length=120)
    engines: dict[str, dict] | None = None
    perDayAll: int | None = Field(default=None, ge=0, le=1_000_000)
    describePerDay: int | None = Field(default=None, ge=0, le=1_000)


@router.get("/admin/rji/vision")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cfg = config(db)
    from .read_text import languages
    return {**cfg, "readsWords": languages(), "devices": list(DEVICES),
            "catalogue": {k: {"name": v["name"], "needs": v["needs"], "status": status_of(db, cfg, k), **({"where": TOOLS[k][1], "switches": list(TOOLS[k][0]), "waits": _tool(db, None, k)[1]} if k in TOOLS else {})} for k, v in FEATURES.items()},
            "note": "Free: features on ffmpeg/Whisper/the local text model. Four rows are tools LoopVib already has: they open with their own switches. 'waiting_model': register an owner-installed image/audio engine (bin+model path) to turn them on. No outside AI spend."}


@router.put("/admin/rji/vision")
def admin_put(b: VisionIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if b.features and any(k not in FEATURES for k in b.features): raise HTTPException(422, "unknown vision feature")
    if b.engines and any(n not in MODEL_NEEDS for n in b.engines): raise HTTPException(422, "engine keys are vision-model / audio-model")
    row = kv_lock(db, NS, "vision", {}); v = dict(row.value or {}); d = b.model_dump(exclude_none=True)
    if "features" in d: d["features"] = {**(v.get("features") or {}), **d["features"]}
    if "engines" in d: d["engines"] = {**(v.get("engines") or {}), **d["engines"]}
    row.value = {**v, **d}; audit(db, a.handle, "rji.vision", ",".join(sorted(d))); db.commit()
    return admin_get(a, db)


# Food photo to dish name (owner yes 22 Dec): the admin registers engines["vision-model"] = {bin: a python with torch+transformers,
# model: the folder of the free Apache-2.0 food model}. scripts/food_guess.py runs it on our own server; nothing goes outside.
def guess_food(bin_: str, model: str, data: bytes, top: int = 3) -> list[dict]:
    import json, os, subprocess
    script = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "food_guess.py")
    r = subprocess.run([bin_, "-I", script, model, str(top)], input=data, capture_output=True, timeout=60)
    if r.returncode != 0: raise RuntimeError("food engine failed")
    return [{"dish": str(x["dish"])[:60], "sure": round(float(x["sure"]), 2)} for x in json.loads(r.stdout) if float(x["sure"]) >= 0.2][:top]

@router.post("/rji/vision/food", dependencies=[Depends(_open)])
def food(file: UploadFile, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    """The person's own food photo: suggests up to 3 dish names. Looked at in memory, not kept."""
    from .ai_stop import refuse, refuse_own
    refuse_own(u); refuse(db); eng = ensure(db, "foodGuess")["cfg"]["engines"]["vision-model"]
    data = file.file.read(MOST_BYTES + 1)
    if len(data) > MOST_BYTES: raise HTTPException(413, "This picture is too big")
    db.commit()
    try: return {"guesses": guess_food(eng["bin"], eng["model"], data)}
    except Exception: raise HTTPException(422, "RAJI couldn't name this dish. Please type it yourself") from None
