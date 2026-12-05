"""One Tap Room (gap L1287, Dendo One 140 #140, vibeloop2): one tap makes an invite-only Hush group with only me in it and gives its
join link and QR at once. Not a second group or invite system: the group is an ordinary private Conv (every group rule after this), and the
link is routes_qr's scoped, expiring, revocable token ("request" by default: people who open it ask, the owner lets them in).
features.oneTapRoom, OFF; needs features.qrTokens too.
  POST /rooms/one-tap {title?, join?: "request"|"join", ttlHours?}  -> the group and {token, link} (the token is shown once)"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit

BASE["features"].setdefault("oneTapRoom", False); META["oneTapRoom"] = ("hush", "vibeloop2", "normal", ["qrTokens"])
router = APIRouter(tags=["one-tap-room"])


class TapIn(BaseModel):
    title: str | None = Field(default=None, max_length=80); join: Literal["request", "join"] = "request"; ttlHours: int = Field(default=24, ge=1, le=24 * 7)


@router.post("/rooms/one-tap")
def one_tap(b: TapIn, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    from .feature_center import may
    if not may(db, u, "oneTapRoom", "hush"): raise HTTPException(404, "Not available")
    from . import routes_qr as Q
    Q._on(db, u)
    title = " ".join((b.title or "").split()) or f"{u.name.split()[0] if u.name else u.handle}'s room"
    from .routes_trust import check_message
    c = M.Conv(title=title[:80], group=True, members=[u.id], created_by=u.id, state={u.id: {}}, module="hush", visibility="private")
    check_message(db, u, c, title)      # the same word filters as anything said in a chat
    db.add(c); db.flush()
    link = Q.create(Q.QrIn(kind=b.join, targetKind="group", targetId=c.id, ttlHours=b.ttlHours), u, db)      # commits
    from .routes_chat import conv_json
    return {"conv": conv_json(db, db.get(M.Conv, c.id), u), "invite": link}
