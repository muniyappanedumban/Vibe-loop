"""Calls and chat preview, screens 21, 23 and 25 (owner typed "OK all", 15 Dec; CALLS_15DEC.md). All OFF by default.

  moodByHand   #21 make a Mood by hand: words, stickers, emoji and drawing on a colour. The picture is drawn here by the same renderer as a photo with
               stickers (chat_markup) and comes back as the person's own private file; it is then posted as any photo Mood, with all its rules.
  moodReplies  #23 the owner of a Mood sees the replies to it in one place, and may change who sees it while it is up ("me" = only me).
               A reply is the message in their chat (meta.mood names the Mood): nothing is copied, so a deleted message is gone here too.
  dragShare    #25 the share page: hold the post and drop it on a friend. App only; it sends through the same /bridge/share."""
import os, tempfile
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy import cast, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from . import models as M
from .chat_markup import LayerIn, StrokeIn, burn_strokes
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["hush-touch"])
for _k in ("moodByHand", "moodReplies", "dragShare"):
    BASE["features"].setdefault(_k, False); META.setdefault(_k, ("hush", "vibeloop3", "normal", ["moodMedia"] if _k == "moodByHand" else []))
W, H = 1080, 1440
HEX = r"^#[0-9A-Fa-f]{6}$"

def _on(db: Session, u: M.User, key: str):
    from .realtime import feature
    if feature(db, u, key) is not True: raise HTTPException(404, "Not available")


class CanvasIn(BaseModel):
    top: str = Field(pattern=HEX); bottom: str = Field(pattern=HEX)
    strokes: list[StrokeIn] = Field(default_factory=list, max_length=40); layers: list[LayerIn] = Field(default_factory=list, max_length=30)

def ground(top: str, bottom: str) -> Image.Image:
    a, b = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (top, bottom))
    strip = Image.new("RGB", (1, H)); strip.putdata([tuple(round(x + (y - x) * i / (H - 1)) for x, y in zip(a, b)) for i in range(H)])
    return strip.resize((W, H))

@router.post("/media/mood-canvas")
def mood_canvas(b: CanvasIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    """→ {url}: a new private picture of the person's own. Posting it is a separate step (POST /status), where every Mood rule runs."""
    _on(db, u, "moodByHand")
    from .moods import check_post; check_post(db, u, "photo")
    if not b.strokes and not b.layers: raise HTTPException(422, "Draw or add something first")
    from .layer_export import burn
    from .render import _new_media
    im = ground(b.top, b.bottom).convert("RGBA")
    if b.strokes: im = burn_strokes(im, [s.model_dump() for s in b.strokes])
    im, skipped = burn(im, [x.model_dump(exclude_none=True) for x in b.layers])
    if skipped: raise HTTPException(422, "One of the stickers can't be added. Remove it and try again.")
    fd, tmp = tempfile.mkstemp(suffix=".jpg"); os.close(fd)
    try:
        im.convert("RGB").save(tmp, "JPEG", quality=92)
        mf, url = _new_media(db, u.id, tmp, "image", "image/jpeg", "jpg", None); mf.public = False
        db.flush()
        from . import safety_words
        safety_words.look(db, u, "hush", " ".join(x.value for x in b.layers if x.kind == "text") or None, f"media:{mf.id}")      # words drawn into a picture are read as written ones are
        db.commit()
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    return {"url": url}


def _mine(db: Session, sid: str, u: M.User) -> M.Status:
    s = db.get(M.Status, sid)
    if not s or s.user_id != u.id: raise HTTPException(404, "Vibe not found")
    return s

@router.get("/status/{sid}/replies")
def replies(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Newest first, at most 200. Only messages still in a chat I am in; never from a person blocked either way."""
    _on(db, u, "moodReplies"); s = _mine(db, sid, u)
    from .leaving import gone_for
    from .routes_chat import blocked_between, visible
    from .v2common import user_json
    C, X, now = M.Conv, M.ChatMsg, M.now_ms()
    mine = select(C.id).where(C.group.is_(False), cast(C.members, JSONB).contains([u.id]))
    rows = [m for m in db.scalars(select(X).where(X.conv_id.in_(mine), X.at >= s.at, X.sender != u.id, X.deleted.is_(False), X.meta["mood"].as_string() == s.id).order_by(X.at.desc(), X.id).limit(200))
            if visible(m, u, now)]
    who = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({m.sender for m in rows} or {""})))}
    hid = {i for i, x in who.items() if gone_for(u, x) or blocked_between(db, u.id, i)}
    return {"items": [{"id": m.id, "convId": m.conv_id, "user": user_json(who[m.sender]), "text": m.text.split("”: ", 1)[-1], "at": m.at} for m in rows if m.sender in who and m.sender not in hid]}


class WhoIn(BaseModel):
    audience: Literal["friends", "close", "selected", "me"]; audienceIds: list[str] = Field(default_factory=list, max_length=256)

@router.put("/status/{sid}/audience")
def set_audience(sid: str, b: WhoIn, u: M.User = Depends(write_limit("status")), db: Session = Depends(get_db)):
    """Who sees a Mood that is already up. Never to "everyone": that is chosen when it is posted. People it was hidden from stay out."""
    _on(db, u, "moodReplies"); s = _mine(db, sid, u); ids = None
    if b.audience == "selected":
        from .realtime import feature
        from .v2common import friends_of
        if not feature(db, u, "moodCircle"): raise HTTPException(403, "Choosing who sees a Mood is switched off")
        ids = list(dict.fromkeys(i for i in b.audienceIds if i != u.id))
        if not ids: raise HTTPException(400, "Pick at least one person")
        if not set(ids) <= set(friends_of(db, u.id)): raise HTTPException(400, "You can only pick people in your Squad")
    s.audience, s.audience_ids = b.audience, ids; db.commit()
    from .routes_chat import status_json
    return status_json(db, s, u)
