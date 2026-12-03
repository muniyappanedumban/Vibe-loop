"""V4: staff give a VibeMoji its own picture. features.vibemojiPictures, OFF.

  GET /admin/vibemoji/pictures → {id: url}      PUT /admin/vibemoji/pictures/{id} {mediaUrl | null, reason}      null = the drawn one again
  GET /app-config → vibemojiPictures: {id: url}      empty while OFF
The number stays the same (1 to 1000), so reactions already given, and an app that doesn't know the pictures, keep working."""
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["vibemoji"]); KEY = ("appcfg", "vibemojiPictures")
MAX_BYTES, MAX_PICTURES = 300_000, 200      # every app loads the list, and shows many of them at once

def pictures(db: Session) -> dict[str, str]:
    r = db.get(M.KV, KEY); return dict(r.value or {}) if r else {}

class PictureIn(BaseModel): mediaUrl: str | None = Field(default=None, max_length=200); reason: str = Field(min_length=3, max_length=300)

@router.get("/admin/vibemoji/pictures")
def get_pictures(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return pictures(db)

@router.put("/admin/vibemoji/pictures/{mid}")
def put_picture(b: PictureIn, mid: int = Path(ge=1, le=1000), a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .motion_cfg import clean_image
    f = clean_image(db, b.mediaUrl) if b.mediaUrl else None
    if f and f.size > MAX_BYTES: raise HTTPException(413, "At most 300 KB: people see many of these at once")
    r = kv_lock(db, *KEY); v = dict(r.value or {}); old = v.pop(str(mid), None)
    if f:
        from .media_publish import publish
        if len(v) >= MAX_PICTURES: raise HTTPException(409, f"At most {MAX_PICTURES} VibeMoji can have their own picture")
        from .routes_uploads import ALL_EXT
        publish(db, f, a.id); v[str(mid)] = f"/media/{f.id}.{ALL_EXT[f.mime]}"      # always with its ending: the app knows a picture by it
    r.value = v; audit(db, a.handle, "vibemoji.picture", f"#{mid} {old} -> {b.mediaUrl} ({b.reason})"[:500]); db.commit()
    return v
