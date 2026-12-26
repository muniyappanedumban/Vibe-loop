"""RAJI language help (R192, preview #4 + #11): in-chat translation and Hinglish->native-script transliteration.
features.rjiTranslate OFF by default; admin + the person's RAJI switch gate it. Runs on the free local model
(rji_models.generate, prefer server) — no outside AI spend. When no model is installed it says so honestly and
returns available:false; it never invents a translation."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .rji_lang import WRITE, label, wbase
from .security import current_user

BASE["features"].setdefault("rjiTranslate", False); META["rjiTranslate"] = ("core", "vibeloop-rji", "low", ["rji"])
BASE["features"].setdefault("rajiManyLangs", False); META["rajiManyLangs"] = ("rji", "vibeloop15", "low", ["rji", "rjiTranslate"])
router = APIRouter(tags=["rji"])


def _gate(db: Session, u: M.User):
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rjiTranslate") is not True: raise HTTPException(404, "Not available")


def _run(db: Session, u: M.User, system: str, text: str) -> dict:
    from . import rji_models
    from .rji_plans import tier_of
    out = rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": system}, {"from": "user", "text": text}], prefer="server")
    if not out: return {"available": False, "text": None, "note": "Translation isn't available right now. Nothing is guessed."}
    return {"available": True, "text": out["text"].strip()[:2000], "model": out.get("model"), "note": None}


class XlateIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000); to: str = Field(max_length=10); frm: str | None = Field(default=None, max_length=10)
    many: bool = False      # one of several languages asked at once (rajiManyLangs): the app asks one after the other, so each shows when it is ready


@router.post("/rji/translate")
def translate(b: XlateIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); to = wbase(b.to)
    if b.many:
        from .realtime import feature
        if feature(db, u, "rajiManyLangs") is not True: raise HTTPException(404, "Not available")
    if to not in WRITE: raise HTTPException(422, "Unknown target language")
    src = f" from {WRITE[wbase(b.frm)][0]}" if b.frm else ""
    system = (f"Translate the user's message{src} into {WRITE[to][0]} ({WRITE[to][1]}). "
              "Reply with only the translation, no quotes, no notes. Keep names, numbers and @handles as they are.")
    return {**_run(db, u, system, b.text), "to": to, "toLabel": label(to)}


class TranslitIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000); to: str = Field(max_length=10)


@router.post("/rji/transliterate")
def transliterate(b: TranslitIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); to = wbase(b.to)
    if to not in WRITE or to == "en": raise HTTPException(422, "Pick an Indian-script language")
    system = (f"Rewrite the user's romanized text in the {WRITE[to][0]} script ({WRITE[to][1]}). Keep the same words and meaning — "
              "do not translate, only change the script. Reply with only the rewritten text.")
    return {**_run(db, u, system, b.text), "to": to, "toLabel": label(to)}
