"""Creator Studio, more (owner 21 Dec "all ok and conform": preview ideas 1 and 6). Two switches, all OFF, admin + per-person:
  studioChapters  named chapters on my own video post; anyone who may see the post sees the list under the player and jumps to a part.
                  Finding the marks is video_ops' story job (L1355 chapters_of, features.autoHighlights); this only keeps the names and times.
  studioSafeZone  before posting, the editor warns when words or stickers sit under the app's buttons (worked out on the phone; the switch is here).
Colour match (idea 4) is the editor's "Same for all clips"; caption looks (idea 5) are My styles (studio_smart): neither is built twice."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import current_user

SW = ("studioChapters", "studioSafeZone")
for _k in SW: BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop2", "low", [])
router = APIRouter(tags=["studio-chapters"])
NS = "chapters"


def _on(db: Session, u: M.User | None, flag: str = "studioChapters") -> None:
    from .realtime import feature
    if feature(db, u, flag) is not True: raise HTTPException(404, "Not available")


class Mark(BaseModel): at: float = Field(ge=0, le=36000); name: str = Field(min_length=1, max_length=60)
class MarksIn(BaseModel): items: list[Mark] = Field(max_length=30)


@router.get("/posts/{pid}/chapters")
def chapters(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .glow_library import _visible
    if pid[:40] not in _visible(db, u, [pid[:40]]): raise HTTPException(404, "Not found")
    r = db.get(M.KV, (NS, pid[:40])); return {"items": ((r.value if r else None) or {}).get("items") or []}


@router.put("/posts/{pid}/chapters")
def put_chapters(pid: str, b: MarksIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    if p.media_kind != "video": raise HTTPException(400, "Chapters are for videos")
    xs = sorted(({"at": round(x.at, 1), "name": x.name.strip()} for x in b.items), key=lambda x: x["at"])
    if xs and xs[0]["at"] != 0: xs = [{"at": 0.0, "name": "Start"}] + xs          # a list always begins at the start
    if any(b2["at"] - a["at"] < 5 for a, b2 in zip(xs, xs[1:])): raise HTTPException(400, "Chapters are at least 5 seconds apart")
    r = kv_lock(db, NS, p.id, {}); r.value = {"items": xs[:30], "at": M.now_ms()}; db.commit(); return r.value
