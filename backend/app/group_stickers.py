"""Inside Joke (gap L736): a group's own sticker labels, seen only by its members. features.groupStickers, OFF by default.
A label is short words on one of our drawn arts (CanvasArt) or a VibeMoji. Up to 30 per group.
  GET    /conv/{cid}/stickers            members: the group's labels
  POST   /conv/{cid}/stickers {text, art|moji}   members add (checked like a message, write-limited)
  DELETE /conv/{cid}/stickers/{sid}      who added it, or the group's owner/admins (works with the switch OFF too: removing is never blocked)
KV ns "groupstk", key = the conv id, value {items: [{id, text, art|moji, by, at}]} where "by" is a keyed hash, never a person's id (the API says "mine": true/false).
Membership through routes_groups.group (leavers and the banned are out)."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M
from .security import current_user
from .ratelimit import write_limit

BASE["features"].setdefault("groupStickers", False)
META["groupStickers"] = ("hush", "vibeloop6", "normal", [])
router = APIRouter()
NS, MAX = "groupstk", 30


def _on(db: Session, u: M.User):
    from .feature_center import may
    if not may(db, u, "groupStickers", "hush"): raise HTTPException(404, "Not available")   # the admin's rules and the person's own off


def _by(uid: str) -> str:
    """Who added it, as a keyed hash: no person's id is stored, so nothing is left behind when an account is erased (R162 rotation aware)."""
    from .hmac_keys import mac
    return mac("groupstk-by", uid.encode(), 24)


def _mine(it: dict, uid: str) -> bool:
    from .hmac_keys import macs
    return it.get("by") in {m[:24] for m in macs("groupstk-by", uid.encode())}


def _out(it: dict, uid: str) -> dict:
    return {**{k: v for k, v in it.items() if k != "by"}, "mine": _mine(it, uid)}


class StickerIn(BaseModel):
    text: str = Field(min_length=1, max_length=24); art: str | None = Field(default=None, max_length=20); moji: int | None = Field(default=None, ge=1, le=1000)

    @model_validator(mode="after")
    def _one(self):
        from .layers import ART
        if (self.art is None) == (self.moji is None): raise ValueError("Pick one drawing or one VibeMoji")
        if self.art is not None and self.art not in ART: raise ValueError("Unknown drawing")
        self.text = " ".join(self.text.split())
        if not self.text: raise ValueError("Write a label")
        return self


def _items(db: Session, cid: str) -> list[dict]:
    r = db.get(M.KV, (NS, cid)); return list((r.value or {}).get("items") or []) if r else []


@router.get("/conv/{cid}/stickers")
def list_(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_groups import group
    c = group(db, cid, u); return {"items": [_out(x, u.id) for x in _items(db, c.id)], "max": MAX}


@router.post("/conv/{cid}/stickers")
def add(cid: str, b: StickerIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_groups import group
    from .routes_trust import check_message
    c = group(db, cid, u)
    from .routes_groups import can_post
    if not can_post(c, u.id, db): raise HTTPException(403, "Only admins can post in this group")
    check_message(db, u, c, b.text)
    from .kvutil import kv_lock
    r = kv_lock(db, NS, c.id); items = list((r.value or {}).get("items") or [])
    if len(items) >= MAX: raise HTTPException(409, f"Up to {MAX} stickers in a group")
    it = {"id": secrets.token_hex(5), "text": b.text, **({"art": b.art} if b.art else {"moji": b.moji}), "by": _by(u.id), "at": M.now_ms()}
    r.value = {"items": items + [it]}; db.commit(); return _out(it, u.id)


@router.delete("/conv/{cid}/stickers/{sid}")
def remove(cid: str, sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group, role
    c = group(db, cid, u)
    from .kvutil import kv_lock
    r = kv_lock(db, NS, c.id); items = list((r.value or {}).get("items") or [])
    it = next((x for x in items if x.get("id") == sid[:20]), None)
    if not it: raise HTTPException(404, "Sticker not found")
    if not _mine(it, u.id) and role(c, u.id) not in ("owner", "admin"): raise HTTPException(403, "Only who added it or a group admin can remove it")
    r.value = {"items": [x for x in items if x is not it]}; db.commit(); return {"removed": True}
