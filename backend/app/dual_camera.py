"""M15 dual camera (features.dualCamera, OFF): marks the author's own Drop of exactly two photos as one picture with the second in its corner.
ONE LIST 1072 Dual Frame (features.dualFrame, OFF): the same for two photos somebody picked, also next to each other or one above the other.
The photos stay ordinary photos of the Drop; canvas.dual only says how to show them, and changing the photos takes it off (routes_posts_edit)."""
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter()
from .config_resolver import BASE as _B
from .feature_registry import META as _M
_B["features"].setdefault("nowThen", False); _M["nowThen"] = ("glow", "vibeloop6", "normal", ["dualFrame"])
LAYOUTS = {"corner": True, "side": "side", "stack": "stack"}   # corner stays True: an older app shows the two others as two photos

@router.put("/posts/{pid}/dual")
def set_dual(pid: str, b: dict = Body(default={}), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .serial import post_json
    lay = b.get("layout", "corner")
    if not isinstance(lay, str) or lay not in LAYOUTS: raise HTTPException(400, "Unknown layout")
    if not (feature(db, u, "dualFrame") or (lay == "corner" and feature(db, u, "dualCamera"))): raise HTTPException(403, "This feature is switched off")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if [(m or {}).get("kind") for m in (p.media or [])] != ["image", "image"]: raise HTTPException(400, "This needs a Drop with exactly two photos")
    labels = b.get("labels")      # L1157 Now & Then (features.nowThen, OFF): a short word on each photo, e.g. "2019" / "Today"
    cv = {k: v for k, v in (p.canvas or {}).items() if k not in ("dualLabels", "dualLook")}
    look = b.get("look")      # two-way photo (features.twoWayPhoto, OFF): the small picture's shape and size, and how often the two swap by themselves
    if look is not None and lay == "corner" and feature(db, u, "twoWayPhoto"):
        num = lambda k, lo, hi: k not in look or (type(look[k]) is int and lo <= look[k] <= hi)
        if not isinstance(look, dict) or set(look) - {"shape", "size", "every"} or look.get("shape", "rounded") not in ("rounded", "circle", "heart") or not num("size", 22, 50) or not num("every", 0, 10): raise HTTPException(400, "Unknown look")
        if look: cv["dualLook"] = dict(look)
    if labels is not None and lay in ("side", "stack"):
        if not feature(db, u, "nowThen"): raise HTTPException(403, "This feature is switched off")
        import unicodedata as _ud
        clean = lambda x: " ".join("".join(" " if ch.isspace() else ch for ch in x if ch.isspace() or _ud.category(ch)[0] != "C").split()) if isinstance(x, str) else ""   # no control or zero-width characters, one line
        labels = [clean(x) for x in labels] if isinstance(labels, list) else []
        if len(labels) != 2 or not all(0 < len(x) <= 24 for x in labels): raise HTTPException(400, "Two labels of 1 to 24 letters")
        from .safety_rules import check as _safety; _safety(db, u, "glow", " ".join(labels), [], "post")      # as any words on a Drop
        cv["dualLabels"] = labels
    p.canvas = {**cv, "dual": LAYOUTS[lay]}; db.commit(); return post_json(db, p, u)
