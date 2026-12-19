"""WhatsApp/Telegram gap (owner 19 Dec evening): channel numbers for the channel owner. features.channelStats, OFF;
it needs broadcastChannels. Counts only, no names; nothing is invented (there is no view counter, so none is shown).

  GET /channels/{cid}/stats   channel owner -> subscribers, joined 7/30 days, muted, posts, reactions, top posts"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .models import now_ms
from .models_channels import HushChannel, ChannelSub, ChannelPost, ChannelReaction
from .security import current_user
from . import routes_channels as RC

BASE["features"].setdefault("channelStats", False); META["channelStats"] = ("hush", "vibeloop3", "normal", ["broadcastChannels"])
router = APIRouter(tags=["channels"])
DAY = 86_400_000


@router.get("/channels/{cid}/stats")
def stats(cid: str, db: Session = Depends(get_db), u: M.User = Depends(current_user)):
    from .feature_center import need
    RC._on(db, u); need(db, u, "channelStats")
    c = db.get(HushChannel, cid)
    if not c or c.owner_id != u.id: raise HTTPException(404, "Not found")
    n, t = (lambda q: db.scalar(q) or 0), now_ms()
    subs = select(func.count()).select_from(ChannelSub).where(ChannelSub.channel_id == cid)
    live = (ChannelPost.channel_id == cid) & (ChannelPost.deleted.is_(False))
    rc = (select(ChannelReaction.post_id, func.count().label("k")).join(ChannelPost, ChannelPost.id == ChannelReaction.post_id)
          .where(live).group_by(ChannelReaction.post_id).order_by(func.count().desc()).limit(5))
    top = [{"post": pid, "reactions": k} for pid, k in db.execute(rc).all()]
    return {"subscribers": n(subs), "joined7": n(subs.where(ChannelSub.at >= t - 7 * DAY)),
            "joined30": n(subs.where(ChannelSub.at >= t - 30 * DAY)), "muted": n(subs.where(ChannelSub.muted.is_(True))),
            "posts": n(select(func.count()).select_from(ChannelPost).where(live)),
            "reactions": n(select(func.count()).select_from(ChannelReaction).join(ChannelPost, ChannelPost.id == ChannelReaction.post_id).where(live)),
            "top": top}
