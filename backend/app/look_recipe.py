"""Filters, part 1: how strong a lens is drawn. A recipe is data ({look, strength}); the phone draws it over the photo or video and nothing is
baked, uploaded or computed about a face. Older apps ignore it and draw the same lens at full strength, so `look` must be the post's lens.

Stored in Post.edit["recipe"] for a Drop, and KV "blink_look"/<spark id> for a Blink (that table has no JSON column to spare).
Strength only weakens a lens (0.2 to 1): no setting goes beyond what the lens does today, so none can lighten skin more than it does.
Switch: features.lookRecipes (off by default). Off: a recipe is refused, none is sent out, and lenses are drawn as before.
"""
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE

BASE["features"]["lookRecipes"] = False
NS = "blink_look"
EDIT_KEY = "recipe"


class Recipe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    look: str = Field(min_length=1, max_length=20)
    strength: float = Field(ge=0.2, le=1, allow_inf_nan=False)


def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "lookRecipes") is True

def check(db: Session, u: M.User, r: Recipe | None, lens: str | None, has_media: bool = True) -> dict | None:
    """What is stored, or None. Full strength is the lens as it is, so it is not stored."""
    if r is None: return None
    if not on(db, u): raise HTTPException(400, "Lens strength isn't available")
    if not lens or lens == "none" or r.look != lens: raise HTTPException(400, "The strength must belong to the chosen lens")
    if not has_media: raise HTTPException(400, "Lens strength needs a photo or video")
    s = round(r.strength, 2)
    return None if s == 1 else {"look": lens, "strength": s}

def clean(r, lens: str | None) -> dict | None:
    """A stored recipe as it may be sent out: exactly the known fields, only for the lens it was made for."""
    if not isinstance(r, dict) or r.get("look") != lens: return None
    s = r.get("strength")
    return {"look": lens, "strength": float(s)} if isinstance(s, (int, float)) and not isinstance(s, bool) and 0.2 <= s <= 1 else None

def put_blink(db: Session, spark_id: str, r: dict | None, layers: list | None = None):
    v = {**(r or {}), **({"layers": layers} if layers else {})}
    if v: db.add(M.KV(ns=NS, key=spark_id, value=v))

def blinks(db: Session, u: M.User, sparks: list) -> dict[str, dict]:
    """{spark id: {"recipe": ..., "layers": [...]}} in one query; nothing while the switch is off."""
    lens = {s.id: s.lens for s in sparks}
    if not lens or not on(db, u): return {}
    out = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(list(lens)))):
        v = r.value if isinstance(r.value, dict) else {}; c = clean(v, lens[r.key]); ls = v.get("layers")
        d = {**({"recipe": c} if c else {}), **({"layers": ls} if isinstance(ls, list) and ls else {})}
        if d: out[r.key] = d
    return out

def check_layers(db: Session, u: M.User, items: list | None, public: bool) -> list:
    """A Blink's text and art. The same rules as a Drop's; off = refused."""
    if not items: return []
    if not on(db, u): raise HTTPException(400, "Text on Blinks isn't available")
    from .layers import check as check_items
    from .routes_trust import is_teen
    if any(s.kind == "moji" for s in items): raise HTTPException(400, "VibeMoji stickers aren't available on Blinks")
    from .realtime import feature
    return [{**s, "photo": 0} for s in check_items(items, True, is_teen(u) and public, db is not None and feature(db, u, "exportLayers") is True, db is not None and feature(db, u, "drawLayers") is True, _styled(db, u, items, "blink"))]

def _styled(db: Session, u: M.User, items: list, use: str) -> dict | None:
    """Asked only when a layer has a font, a style or an icon: a plain one costs no extra reads."""
    if not any(s.kind == "icon" or s.font or s.style or s.color2 for s in items): return None
    from .text_styles import allowed
    return allowed(db, u, use)

def forget(db: Session, spark_ids: list):
    """The Blinks are gone: so is what was written on them, and their view limits."""
    for r in db.scalars(select(M.KV).where(M.KV.ns.in_((NS, "blink_limit")), M.KV.key.in_(spark_ids))) if spark_ids else []: db.delete(r)
