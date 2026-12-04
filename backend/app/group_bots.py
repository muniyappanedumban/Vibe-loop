"""R164 bots in groups, only through VibeLoop's own API (tab vibeloop9). Switch features.groupBots, OFF. No migration: kv ns "groupBot".

A person makes up to MAX_PER_OWNER bots. Each gets a token shown once ("vlb_<id>_<secret>"); only an HMAC of it is kept (hmac_keys sub-key
"bot.token"), so a leaked database gives no working token. A group's owner or admins add a bot to their group (Conv.state._g.bots); the bot
can then post text there, and nowhere else, at most limits.botPerMinute messages a minute (shared rate limiter, every server agrees).
A bot reads nothing: it can't list members or messages. Not in end-to-end encrypted groups (they promise that the server sees no words), and not
once its owner is suspended, erased or leaving; erasing the owner removes the bots (erase_extra BY_OWNER). The tokens are HMACs under the
hmac_keys sub-key "bot.token": if HMAC_ROOT_KEY is ever changed, every bot token stops working and owners make new ones (admin note). Its messages are marked ref {"type": "bot"} so the app shows them as a bot's."""
import hashlib, hmac, secrets
from fastapi import APIRouter, Body, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .security import current_user

BASE["features"].setdefault("groupBots", False); META["groupBots"] = ("hush", "vibeloop9", "normal", [])
router = APIRouter()
NS, MAX_PER_OWNER, MAX_TEXT = "groupBot", 5, 4000


def _on(db: Session, u: M.User | None) -> bool:
    if u is None:
        from .config_resolver import resolve
        return resolve(db, None)["features"].get("groupBots") is True
    from .realtime import feature
    return feature(db, u, "groupBots")


def _mac(secret: str) -> str:
    from .hmac_keys import subkey
    return hmac.new(subkey("bot.token"), secret.encode(), hashlib.sha256).hexdigest()


def _mine(db: Session, uid: str) -> list:
    r = db.get(M.KV, (NS, f"owner:{uid}")); return list(r.value.get("ids", [])) if r else []


def _bot(db: Session, bid: str) -> dict | None:
    r = db.get(M.KV, (NS, bid)); return dict(r.value) if r else None


def _new_token(db: Session, bid: str, b: dict) -> str:
    secret = secrets.token_urlsafe(32); b["mac"] = _mac(secret); db.merge(M.KV(ns=NS, key=bid, value=b)); return f"vlb_{bid}_{secret}"


def _public(bid: str, b: dict) -> dict: return {"id": bid, "name": b["name"], "owner": b["owner"], "at": b["at"]}


def sealed(db: Session, c: M.Conv) -> bool:
    """Is this group end-to-end encrypted? Marked on its first sealed message (routes_chat). Groups sealed before that mark existed are
    found once by one query on their messages and marked then (sealChecked: asked once, never again per message)."""
    g = dict((c.state or {}).get("_g") or {})
    if g.get("sealedAt"): return True
    if g.get("sealChecked"): return False
    from sqlalchemy import select as _sel
    hit = db.scalar(_sel(M.ChatMsg.at).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.enc.is_not(None)).limit(1))
    from .routes_groups import save
    g["sealedAt" if hit else "sealChecked"] = hit or M.now_ms(); save(c, g); db.commit()
    return bool(hit)


@router.post("/bots")
def make(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(403, "Bots are turned off")
    name = str(b.get("name") or "").strip()
    if not 2 <= len(name) <= 32: raise HTTPException(400, "A bot's name is 2-32 characters")
    ids = _mine(db, u.id)
    if len(ids) >= MAX_PER_OWNER: raise HTTPException(409, f"Up to {MAX_PER_OWNER} bots each")
    bid = secrets.token_hex(6); bot = {"name": name, "owner": u.id, "at": M.now_ms()}
    token = _new_token(db, bid, bot); db.merge(M.KV(ns=NS, key=f"owner:{u.id}", value={"ids": ids + [bid]})); db.commit()
    return {**_public(bid, bot), "token": token}


@router.get("/bots")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"on": _on(db, u), "items": [_public(i, b) for i in _mine(db, u.id) if (b := _bot(db, i))]}


@router.post("/bots/{bid}/token")
def rotate(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b = _bot(db, bid)
    if not b or b["owner"] != u.id: raise HTTPException(404, "Bot not found")
    t = _new_token(db, bid, b); db.commit(); return {"token": t}      # the old token stops working now


@router.delete("/bots/{bid}")
def delete(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b = _bot(db, bid)
    if not b or b["owner"] != u.id: raise HTTPException(404, "Bot not found")
    if (r := db.get(M.KV, (NS, bid))): db.delete(r)
    db.merge(M.KV(ns=NS, key=f"owner:{u.id}", value={"ids": [i for i in _mine(db, u.id) if i != bid]})); db.commit(); return {"deleted": bid}


@router.put("/conv/{cid}/bots/{bid}")
def add_to_group(cid: str, bid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"on": bool}: the group's owner or admins add or remove a bot."""
    if not _on(db, u): raise HTTPException(403, "Bots are turned off")
    from .routes_groups import group, need_admin, save, changed
    c = group(db, cid, u); need_admin(c, u); bot = _bot(db, bid)
    if b.get("on") and sealed(db, c): raise HTTPException(409, "This group is end-to-end encrypted: bots can't be added")
    if not bot: raise HTTPException(404, "Bot not found")
    g = dict((c.state or {}).get("_g") or {}); have = [x for x in (g.get("bots") or []) if x != bid]
    if b.get("on"): have.append(bid)
    if len(have) > 20: raise HTTPException(409, "Up to 20 bots in a group")
    g["bots"] = have; save(c, g); changed(db, c, u, f"{u.name} {'added' if b.get('on') else 'removed'} the bot {bot['name']}")
    return {"bots": have}


class BotSendIn(BaseModel):
    convId: str = Field(min_length=1, max_length=40); text: str = Field(min_length=1, max_length=MAX_TEXT)


@router.post("/bot/send")
def bot_send(body: BotSendIn, authorization: str = Header(""), db: Session = Depends(get_db)):
    """Authorization: Bot vlb_<id>_<secret>. Body {"convId", "text"}. Only to groups that added this bot."""
    if not _on(db, None): raise HTTPException(403, "Bots are turned off")
    tok = authorization.removeprefix("Bot ").strip(); parts = tok.split("_", 2)
    bot = _bot(db, parts[1]) if len(parts) == 3 and parts[0] == "vlb" else None
    if not bot or not hmac.compare_digest(bot.get("mac", ""), _mac(parts[2])): raise HTTPException(401, "Bad bot token")
    from .leaving import gone_for
    if gone_for(None, db.get(M.User, bot["owner"])): raise HTTPException(403, "This bot's owner is no longer here")      # suspended, erased or leaving
    bid = parts[1]; c = db.get(M.Conv, body.convId); text = body.text.strip()
    if c and c.group and sealed(db, c): raise HTTPException(409, "This group is end-to-end encrypted: a bot can't post in it")
    if not c or not c.group or bid not in ((((c.state or {}).get("_g") or {}).get("bots")) or []): raise HTTPException(403, "This bot isn't in that group")
    if not 0 < len(text) <= MAX_TEXT: raise HTTPException(400, f"Text is 1-{MAX_TEXT} characters")
    from .user_app import limit
    from .ratelimit import limiter
    per = limit(db, "limits.botPerMinute", 20, 1, 600)      # admin setting (user_app SETTINGS)
    if (retry := limiter.hit(f"bot:{bid}", per, 60)): raise HTTPException(429, f"Too fast: try again in {retry} s")
    from .routes_groups import closed
    if closed(c): raise HTTPException(409, "This group is closed")
    m = M.ChatMsg(conv_id=c.id, sender=f"bot_{bid}", kind="text", text=text, ref={"type": "bot", "id": bid, "name": bot["name"]})
    db.add(m); db.commit()
    from .routes_chat import publish_msg
    publish_msg(db, c, m); return {"id": m.id}
