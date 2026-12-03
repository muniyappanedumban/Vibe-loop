"""M15 dual camera (features.dualCamera, OFF): marks the author's own Drop of exactly two photos as one picture with the second in its corner.
The photos stay ordinary photos of the Drop; canvas.dual only says how to show them, and changing the photos takes it off (routes_posts_edit)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter()

@router.put("/posts/{pid}/dual")
def set_dual(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .serial import post_json
    if not feature(db, u, "dualCamera"): raise HTTPException(403, "This feature is switched off")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if [(m or {}).get("kind") for m in (p.media or [])] != ["image", "image"]: raise HTTPException(400, "This needs a Drop with exactly two photos")
    p.canvas = {**(p.canvas or {}), "dual": True}; db.commit(); return post_json(db, p, u)
