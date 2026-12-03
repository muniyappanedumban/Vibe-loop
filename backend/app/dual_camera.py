"""M15 dual camera (features.dualCamera, OFF): marks the author's own Drop of exactly two photos as one picture with the second in its corner.
ONE LIST 1072 Dual Frame (features.dualFrame, OFF): the same for two photos somebody picked, also next to each other or one above the other.
The photos stay ordinary photos of the Drop; canvas.dual only says how to show them, and changing the photos takes it off (routes_posts_edit)."""
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter()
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
    p.canvas = {**(p.canvas or {}), "dual": LAYOUTS[lay]}; db.commit(); return post_json(db, p, u)
