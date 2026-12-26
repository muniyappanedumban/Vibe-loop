"""LoopVib add-ons, batch 14 (Hush) — each one switchable in User App Settings (addons.hush.*). Server enforces every rule.

  Night Owl Mode        your own quiet window: messages still arrive, but chat pushes are held (counted on the server) and
                        handed back as one digest once the window ends (push on the next wake-up, GET digest any time).
  Group Roles           the group admin (whoever started the group) gives members a role label ("Treasurer"); shown on the members list.
  Shared Shopping List  a chat list with quantities; anyone checks an item off (records who bought it); clear bought items.
  Polls with Deadlines  a chat poll that closes itself at its deadline and drops a result summary into the chat.
  Voice Note Notes      add a written summary to your own voice-note messages; everyone in the chat can read it.
  Chat Streak           consecutive days on which BOTH people in a 1:1 sent at least one message — computed from the messages.
"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, String, Integer, BigInteger, Boolean, JSON, ForeignKey, UniqueConstraint, select, func, delete
from sqlalchemy.orm import Session, Mapped, mapped_column
from ..db import get_db
from ..v2common import by_itself
from .. import models as M
from ..models import Base, nid, now_ms
from ..security import current_user, require, audit
from ..kvutil import insert_once
from ..routes_addons import on, need, push, who, conv_for, DAY

router = APIRouter()
from ..perms import perm
STAFF = perm("moderation")
UID = lambda: ForeignKey("users.id", ondelete="CASCADE")  # noqa: E731
MIN = 60_000

# =====================================================================
# Models
# =====================================================================
class B14NightOwl(Base):
    __tablename__ = "b14_night_owl"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("no"))
    user_id: Mapped[str] = mapped_column(UID(), unique=True, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    start_min: Mapped[int] = mapped_column(Integer); end_min: Mapped[int] = mapped_column(Integer)  # local minutes of the day
    tz_offset: Mapped[int] = mapped_column(Integer, default=330)  # minutes east of UTC
    held: Mapped[int] = mapped_column(Integer, default=0); held_since: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    last_digest: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B14GroupRole(Base):
    __tablename__ = "b14_group_roles"
    __table_args__ = (UniqueConstraint("conv_id", "user_id", name="uq_b14_group_role"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("gr"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    label: Mapped[str] = mapped_column(String(24)); assigned_by: Mapped[str] = mapped_column(UID(), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B14ShopItem(Base):
    __tablename__ = "b14_shop_items"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("si"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); added_by: Mapped[str] = mapped_column(UID(), index=True)
    name: Mapped[str] = mapped_column(String(60)); qty: Mapped[int] = mapped_column(Integer, default=1); unit: Mapped[str] = mapped_column(String(12), default="")
    bought_by: Mapped[str | None] = mapped_column(String(40), nullable=True); bought_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B14Poll(Base):
    __tablename__ = "b14_polls"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("dp"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); created_by: Mapped[str] = mapped_column(UID(), index=True)
    question: Mapped[str] = mapped_column(String(140)); options: Mapped[list] = mapped_column(JSON, default=list)
    votes: Mapped[dict] = mapped_column(JSON, default=dict); closes_at: Mapped[int] = mapped_column(BigInteger, index=True)
    closed: Mapped[bool] = mapped_column(Boolean, default=False, index=True); result: Mapped[dict] = mapped_column(JSON, default=dict)
    summary_msg_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B14VoiceNote(Base):
    __tablename__ = "b14_voice_notes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("vn"))
    msg_id: Mapped[str] = mapped_column(ForeignKey("chat_messages.id", ondelete="CASCADE"), unique=True, index=True)
    conv_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    text: Mapped[str] = mapped_column(String(1000)); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B14StreakBest(Base):
    __tablename__ = "b14_streak_bests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("sb"))
    conv_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    best: Mapped[int] = mapped_column(Integer, default=0); best_end: Mapped[str] = mapped_column(String(10), default="")
    current: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

def gone(x, name: str):
    if not x: raise HTTPException(404, f"{name} not found")
    return x
def others(c: M.Conv, me: str): return [m for m in c.members if m != me]

# =====================================================================
# Night Owl Mode
# =====================================================================
F_NO = "addons.hush.nightOwl"
class OwlIn(BaseModel):
    enabled: bool = True
    startMin: int = Field(ge=0, le=1439); endMin: int = Field(ge=0, le=1439)
    tzOffsetMin: int = Field(default=330, ge=-720, le=840)

def _local(r: B14NightOwl, t: int) -> datetime: return datetime.fromtimestamp(t / 1000, timezone.utc) + timedelta(minutes=r.tz_offset)

def owl_window(r: B14NightOwl, t: int | None = None) -> tuple[int, int, bool]:
    """(start_ms, end_ms, active) of the window that contains t, else the one that most recently ended before t."""
    t = t or now_ms(); loc = _local(r, t)
    midnight = int((loc.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(minutes=r.tz_offset)).timestamp() * 1000)
    length = ((r.end_min - r.start_min) % 1440) * MIN
    best = None
    for d in (-2, -1, 0, 1):
        s = midnight + d * DAY + r.start_min * MIN; e = s + length
        if s <= t < e: return s, e, True
        if e <= t and (best is None or e > best[1]): best = (s, e)
    return best[0], best[1], False

def owl_active(r: B14NightOwl | None, t: int | None = None) -> bool: return bool(r and r.enabled and owl_window(r, t)[2])

@by_itself
def owl_digest(db: Session, r: B14NightOwl, deliver: bool) -> dict | None:
    """Window over with held pushes → build the digest from the real messages that came in, reset the counter, push it once."""
    if not r.held or owl_active(r): return None
    since = r.held_since or (now_ms() - DAY); until = now_ms()
    convs = db.scalars(select(M.Conv).where(M.has_member(M.Conv.members, r.user_id))).all()
    rows = []
    for c in convs:
        q = select(func.count(), func.max(M.ChatMsg.at)).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender != r.user_id, M.ChatMsg.deleted == False,  # noqa: E712
                                                             M.ChatMsg.at >= since, M.ChatMsg.at <= until)
        n, last = db.execute(q).one()
        if n:
            title = c.title if c.group else next((x["name"] for x in (who(db, i) for i in others(c, r.user_id)) if x), "Chat")
            rows.append({"convId": c.id, "title": title, "group": c.group, "count": n, "last": last})
    rows.sort(key=lambda x: -(x["last"] or 0))
    dg = {"held": r.held, "since": since, "until": until, "at": until, "convs": rows[:30], "messages": sum(x["count"] for x in rows)}
    r.last_digest = dg; r.held = 0; r.held_since = None; db.commit()
    if deliver:
        push(r.user_id, "Night Owl digest", f"{dg['held']} notification{'s' if dg['held'] != 1 else ''} held · {dg['messages']} new message{'s' if dg['messages'] != 1 else ''} in {len(rows)} chat{'s' if len(rows) != 1 else ''}",
             "HushNightOwl")
    return dg

def owl_json(db: Session, r: B14NightOwl | None) -> dict:
    if not r: return {"set": False, "enabled": False, "active": False, "held": 0, "heldSince": None, "lastDigest": None}
    s, e, act = owl_window(r)
    return {"set": True, "enabled": r.enabled, "startMin": r.start_min, "endMin": r.end_min, "tzOffsetMin": r.tz_offset, "active": act and r.enabled,
            "windowStart": s, "windowEnd": e, "held": r.held, "heldSince": r.held_since, "lastDigest": r.last_digest or None}

def _mine_owl(db: Session, uid: str) -> B14NightOwl | None: return db.scalar(select(B14NightOwl).where(B14NightOwl.user_id == uid))

@router.get("/addons/b14/night-owl")
def owl_get(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NO, "Night Owl Mode"); r = _mine_owl(db, u.id)
    if r: owl_digest(db, r, deliver=True)
    return owl_json(db, r)

@router.put("/addons/b14/night-owl")
def owl_set(b: OwlIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NO, "Night Owl Mode")
    length = (b.endMin - b.startMin) % 1440
    if not length: raise HTTPException(400, "Start and end can't be the same time")
    if length > (mx := on(db, u, "addons.hush.nightOwlMaxHours")) * 60: raise HTTPException(400, f"A quiet window can be at most {mx} hours")
    r = _mine_owl(db, u.id)
    if not r: r = B14NightOwl(user_id=u.id, held=0, last_digest={}); db.add(r)
    r.enabled, r.start_min, r.end_min, r.tz_offset, r.at = b.enabled, b.startMin, b.endMin, b.tzOffsetMin, now_ms()
    db.commit()
    if not owl_active(r): owl_digest(db, r, deliver=True)  # switching off / moving the window releases anything held
    return owl_json(db, r)

@router.delete("/addons/b14/night-owl")
def owl_remove(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NO, "Night Owl Mode")
    if r := _mine_owl(db, u.id): db.delete(r); db.commit()
    return {"ok": True}

@router.get("/addons/b14/night-owl/digest")
def owl_digest_get(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NO, "Night Owl Mode"); r = _mine_owl(db, u.id)
    if not r: return {"pending": 0, "active": False, "digest": None}
    fresh = owl_digest(db, r, deliver=False)
    return {"pending": r.held, "active": owl_active(r), "heldSince": r.held_since, "digest": fresh or r.last_digest or None}

def install_push_gate():
    """Wrap push.hush_gate (looked up at call time inside push._send) so chat pushes inside a Night Owl window are held."""
    from .. import push as P
    if getattr(P.hush_gate, "_b14", False): return
    base = P.hush_gate
    def gate(db, u, kind, data):
        res = base(db, u, kind, data)
        if res is False or kind not in ("message", "mention"): return res
        try:
            r = _mine_owl(db, u.id)
            if r and r.enabled and on(db, u, F_NO):
                if owl_active(r):
                    r.held = (r.held or 0) + 1; r.held_since = r.held_since or now_ms(); db.commit(); return False
                if r.held: owl_digest(db, r, deliver=True)  # first push after the window: hand over the digest too
        except Exception:
            db.rollback()
        return res
    gate._b14 = True  # type: ignore[attr-defined]
    P.hush_gate = gate
install_push_gate()

# =====================================================================
# Group Roles
# =====================================================================
F_GR = "addons.hush.groupRoles"
class RoleIn(BaseModel): label: str = Field(min_length=1, max_length=24, pattern=r"^[\w][\w &'.\-]*$")

def group_admin(c: M.Conv) -> str | None:
    from ..routes_groups import settings  # HGV2-08: one owner for the group (handed over on leave/transfer)
    return settings(c)["owner"]

def group_conv(db: Session, cid: str, u: M.User) -> M.Conv:
    c = conv_for(db, cid, u)
    if not c.group: raise HTTPException(400, "Group Roles are for group chats")
    return c

def roles_json(db: Session, c: M.Conv, u: M.User) -> dict:
    rows = {r.user_id: r for r in db.scalars(select(B14GroupRole).where(B14GroupRole.conv_id == c.id))}
    adm = group_admin(c)
    members = [{"user": who(db, m), "role": rows[m].label if m in rows else None, "isAdmin": m == adm, "me": m == u.id} for m in c.members]
    members.sort(key=lambda x: (not x["isAdmin"], x["role"] is None, (x["user"] or {}).get("name") or ""))
    return {"convId": c.id, "title": c.title, "iAmAdmin": adm == u.id, "admin": who(db, adm) if adm else None, "members": members,
            "labels": sorted({r.label for k, r in rows.items() if k in c.members})}

@router.get("/addons/b14/convs/{cid}/roles")
def roles_get(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_GR, "Group Roles"); return roles_json(db, group_conv(db, cid, u), u)

@router.put("/addons/b14/convs/{cid}/roles/{uid}")
def roles_set(cid: str, uid: str, b: RoleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_GR, "Group Roles"); c = group_conv(db, cid, u)
    if group_admin(c) != u.id: raise HTTPException(403, "Only the group admin can hand out roles")
    if uid not in c.members: raise HTTPException(404, "That person isn't in this group")
    label = " ".join(b.label.split())
    r = db.scalar(select(B14GroupRole).where(B14GroupRole.conv_id == c.id, B14GroupRole.user_id == uid))
    if not r:
        n = db.scalar(select(func.count()).select_from(B14GroupRole).where(B14GroupRole.conv_id == c.id)) or 0
        if n >= (mx := on(db, u, "addons.hush.groupRolesMax")): raise HTTPException(400, f"A group can have up to {mx} roles")
        r = B14GroupRole(conv_id=c.id, user_id=uid, label=label, assigned_by=u.id); db.add(r)
    else: r.label, r.assigned_by, r.at = label, u.id, now_ms()
    db.commit()
    if uid != u.id: push(uid, f"You're now {label}", f"{u.name} gave you a role in {c.title or 'the group'}", "HushGroupRoles", {"convId": c.id})
    return roles_json(db, c, u)

@router.delete("/addons/b14/convs/{cid}/roles/{uid}")
def roles_remove(cid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_GR, "Group Roles"); c = group_conv(db, cid, u)
    if group_admin(c) != u.id and uid != u.id: raise HTTPException(403, "Only the group admin can remove someone else's role")
    db.execute(delete(B14GroupRole).where(B14GroupRole.conv_id == c.id, B14GroupRole.user_id == uid)); db.commit()
    return roles_json(db, c, u)

# =====================================================================
# Shared Shopping List
# =====================================================================
F_SL = "addons.hush.shopList"
class ShopIn(BaseModel):
    name: str = Field(min_length=1, max_length=60); qty: int = Field(default=1, ge=1, le=999); unit: str = Field(default="", max_length=12)
class ShopPatch(BaseModel):
    qty: int | None = Field(default=None, ge=1, le=999); bought: bool | None = None

def shop_json(db: Session, s: B14ShopItem, u: M.User) -> dict:
    return {"id": s.id, "name": s.name, "qty": s.qty, "unit": s.unit, "addedBy": who(db, s.added_by), "mine": s.added_by == u.id,
            "bought": s.bought_by is not None, "boughtBy": who(db, s.bought_by) if s.bought_by else None, "boughtAt": s.bought_at, "at": s.at}

def shop_list_json(db: Session, c: M.Conv, u: M.User) -> dict:
    rows = db.scalars(select(B14ShopItem).where(B14ShopItem.conv_id == c.id).order_by(B14ShopItem.bought_at.is_not(None), B14ShopItem.at.desc()).limit(300)).all()
    items = [shop_json(db, s, u) for s in rows]
    return {"items": items, "toBuy": sum(1 for i in items if not i["bought"]), "bought": sum(1 for i in items if i["bought"])}

@router.get("/addons/b14/convs/{cid}/shop")
def shop_get(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SL, "Shared Shopping List"); return shop_list_json(db, conv_for(db, cid, u), u)

@router.post("/addons/b14/convs/{cid}/shop")
def shop_add(cid: str, b: ShopIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SL, "Shared Shopping List"); c = conv_for(db, cid, u)
    name = " ".join(b.name.split()); unit = b.unit.strip()
    if not name: raise HTTPException(400, "Name the item")
    same = db.scalar(select(B14ShopItem).where(B14ShopItem.conv_id == c.id, B14ShopItem.bought_by.is_(None), func.lower(B14ShopItem.name) == name.lower(), B14ShopItem.unit == unit))
    if same: same.qty = min(999, same.qty + b.qty)  # already on the list → bump the quantity instead of a duplicate row
    else:
        n = db.scalar(select(func.count()).select_from(B14ShopItem).where(B14ShopItem.conv_id == c.id, B14ShopItem.bought_by.is_(None))) or 0
        if n >= (mx := on(db, u, "addons.hush.shopListMaxItems")): raise HTTPException(400, f"The list holds up to {mx} items to buy")
        db.add(B14ShopItem(conv_id=c.id, added_by=u.id, name=name, qty=b.qty, unit=unit))
    db.commit(); return shop_list_json(db, c, u)

@router.patch("/addons/b14/shop/{sid}")
def shop_patch(sid: str, b: ShopPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SL, "Shared Shopping List"); s = gone(db.get(B14ShopItem, sid), "Item"); c = conv_for(db, s.conv_id, u)
    if b.qty is not None:
        if s.bought_by: raise HTTPException(400, "Already bought — untick it to change the quantity")
        s.qty = b.qty
    if b.bought is True and not s.bought_by: s.bought_by, s.bought_at = u.id, now_ms()
    elif b.bought is False and s.bought_by:
        if s.bought_by != u.id and s.added_by != u.id: raise HTTPException(403, "Only the buyer or whoever added it can untick it")
        s.bought_by, s.bought_at = None, None
    db.commit(); return shop_list_json(db, c, u)

@router.delete("/addons/b14/shop/{sid}")
def shop_delete(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SL, "Shared Shopping List"); s = gone(db.get(B14ShopItem, sid), "Item"); c = conv_for(db, s.conv_id, u)
    if s.added_by != u.id: raise HTTPException(403, "Only whoever added the item can remove it")
    db.delete(s); db.commit(); return shop_list_json(db, c, u)

@router.post("/addons/b14/convs/{cid}/shop/clear")
def shop_clear(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SL, "Shared Shopping List"); c = conv_for(db, cid, u)
    n = db.execute(delete(B14ShopItem).where(B14ShopItem.conv_id == c.id, B14ShopItem.bought_by.is_not(None))).rowcount or 0
    db.commit(); return {**shop_list_json(db, c, u), "cleared": n}

# =====================================================================
# Polls with Deadlines
# =====================================================================
F_DP = "addons.hush.deadlinePolls"
class DPollIn(BaseModel):
    question: str = Field(min_length=1, max_length=140); options: list[str] = Field(min_length=2, max_length=10); closesAt: int
class DVote(BaseModel): option: int = Field(ge=0, le=9)

@by_itself
def close_poll(db: Session, p: B14Poll) -> None:
    counts = [sum(1 for v in (p.votes or {}).values() if v == i) for i in range(len(p.options))]
    total = sum(counts); top = max(counts) if counts else 0
    winners = [i for i, n in enumerate(counts) if n == top] if total else []
    if not total: line = "no votes"
    elif len(winners) == 1: line = f"{p.options[winners[0]]} wins with {top} of {total} vote{'s' if total != 1 else ''}"
    else: line = f"tie between {' & '.join(p.options[i] for i in winners)} ({top} each, {total} votes)"
    p.closed = True; p.result = {"counts": counts, "total": total, "winners": winners, "line": line, "closedAt": now_ms()}
    c = db.get(M.Conv, p.conv_id); author = db.get(M.User, p.created_by)
    msg = None
    from ..v2common import blocked_between, blocked_pair
    if c and author and author.id in c.members and not blocked_pair(db, c):   # in a chat of two who blocked each other it only closes
        from ..routes_chat import add_message
        msg = add_message(db, c, author, "text", f"Poll closed · {p.question} → {line}", ref={"type": "b14.poll", "id": p.id})
        p.summary_msg_id = msg.id
    db.commit()
    if c and msg:
        try:
            from ..routes_chat import publish_msg
            publish_msg(db, c, msg)
        except Exception: pass
        for m in [x for x in others(c, p.created_by) if not blocked_between(db, x, p.created_by)]: push(m, "Poll closed", f"{p.question} → {line}", "HushDeadlinePolls", {"convId": c.id})

def sweep_polls(db: Session, conv_id: str | None = None) -> int:
    q = select(B14Poll).where(B14Poll.closed == False, B14Poll.closes_at <= now_ms())  # noqa: E712
    if conv_id: q = q.where(B14Poll.conv_id == conv_id)
    n = 0; last = ""
    while n < 200 and (page := db.scalars(q.where(B14Poll.id > last).order_by(B14Poll.id).limit(200)).all()):
        last = page[-1].id
        for p in page:
            if on(db, db.get(M.User, p.created_by), F_DP): close_poll(db, p); n += 1      # off for whoever made it: it waits
    return n

def dpoll_json(db: Session, p: B14Poll, u: M.User) -> dict:
    v = p.votes or {}
    return {"id": p.id, "question": p.question, "createdBy": who(db, p.created_by), "mine": p.created_by == u.id, "closesAt": p.closes_at,
            "closed": p.closed, "myVote": v.get(u.id), "voters": len(v), "result": p.result or None, "summaryMsgId": p.summary_msg_id,
            "options": [{"i": i, "text": t, "votes": sum(1 for x in v.values() if x == i)} for i, t in enumerate(p.options)], "at": p.at}

@router.get("/addons/b14/convs/{cid}/polls")
def dpoll_list(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DP, "Polls with Deadlines"); c = conv_for(db, cid, u); sweep_polls(db, c.id)
    rows = db.scalars(select(B14Poll).where(B14Poll.conv_id == c.id).order_by(B14Poll.closed, B14Poll.closes_at.desc()).limit(50)).all()
    return [dpoll_json(db, p, u) for p in rows]

@router.post("/addons/b14/convs/{cid}/polls")
def dpoll_create(cid: str, b: DPollIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DP, "Polls with Deadlines"); c = conv_for(db, cid, u)
    opts = list({o.strip()[:60].lower(): o.strip()[:60] for o in reversed(b.options) if o.strip()}.values())[::-1]
    if len(opts) < 2: raise HTTPException(400, "Give at least two different options")
    mx = on(db, u, "addons.hush.deadlinePollMaxDays")
    if not now_ms() + 5 * MIN <= b.closesAt <= now_ms() + mx * DAY: raise HTTPException(400, f"Set a deadline between 5 minutes and {mx} days from now")
    p = B14Poll(conv_id=c.id, created_by=u.id, question=" ".join(b.question.split()), options=opts, votes={}, closes_at=b.closesAt, result={})
    db.add(p); db.commit()
    for m in others(c, u.id): push(m, "New poll", f"{u.name}: {p.question}", "HushDeadlinePolls", {"convId": c.id})
    return dpoll_json(db, p, u)

@router.post("/addons/b14/polls/{pid}/vote")
def dpoll_vote(pid: str, b: DVote, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DP, "Polls with Deadlines"); p = gone(db.get(B14Poll, pid), "Poll"); conv_for(db, p.conv_id, u)
    if not p.closed and p.closes_at <= now_ms(): close_poll(db, p)
    if p.closed: raise HTTPException(409, "This poll has closed")
    if b.option >= len(p.options): raise HTTPException(400, "No such option")
    p.votes = {**(p.votes or {}), u.id: b.option}; db.commit(); return dpoll_json(db, p, u)

@router.post("/addons/b14/polls/{pid}/close")
def dpoll_close(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DP, "Polls with Deadlines"); p = gone(db.get(B14Poll, pid), "Poll"); conv_for(db, p.conv_id, u, takes_away=True)
    if p.created_by != u.id: raise HTTPException(403, "Only whoever asked can close it early")
    if p.closed: raise HTTPException(409, "Already closed")
    close_poll(db, p); return dpoll_json(db, p, u)

# =====================================================================
# Voice Note Notes
# =====================================================================
F_VN = "addons.hush.voiceNoteNotes"
class VNoteIn(BaseModel): text: str = Field(min_length=1, max_length=1000)

def voice_msg(db: Session, mid: str, u: M.User) -> tuple[M.ChatMsg, M.Conv]:
    from ..routes_chat import visible
    m = db.get(M.ChatMsg, mid)
    if not m or m.deleted or m.kind != "voice": raise HTTPException(404, "Voice note not found")
    c = conv_for(db, m.conv_id, u)
    if not visible(m, u, now_ms()): raise HTTPException(404, "Voice note not found")
    return m, c

def vnote_row(db: Session, m: M.ChatMsg, n: B14VoiceNote | None, u: M.User) -> dict:
    att = m.attachment or {}
    return {"msgId": m.id, "from": who(db, m.sender), "mine": m.sender == u.id, "at": m.at, "durationSec": att.get("durationSec"),
            "note": {"text": n.text, "at": n.at} if n else None}

@router.get("/addons/b14/convs/{cid}/voice-notes")
def vnote_list(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_VN, "Voice Note Notes"); c = conv_for(db, cid, u)
    from ..routes_chat import visible
    t = now_ms()
    msgs = [m for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.kind == "voice", M.ChatMsg.deleted == False, M.ChatMsg.at <= now_ms())  # noqa: E712
                                 .order_by(M.ChatMsg.at.desc()).limit(60)) if visible(m, u, t)]
    notes = {n.msg_id: n for n in db.scalars(select(B14VoiceNote).where(B14VoiceNote.msg_id.in_([m.id for m in msgs] or ["-"])))}
    return [vnote_row(db, m, notes.get(m.id), u) for m in msgs]

@router.put("/addons/b14/messages/{mid}/voice-note")
def vnote_set(mid: str, b: VNoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_VN, "Voice Note Notes"); m, c = voice_msg(db, mid, u)
    if m.sender != u.id: raise HTTPException(403, "You can only add notes to your own voice notes")
    text = b.text.strip()
    if not text: raise HTTPException(400, "Write a short summary")
    if len(text) > (mx := on(db, u, "addons.hush.voiceNoteNoteMaxChars")): raise HTTPException(400, f"Keep it under {mx} characters")
    n = db.scalar(select(B14VoiceNote).where(B14VoiceNote.msg_id == m.id))
    if n: n.text, n.at = text, now_ms()
    else: n = B14VoiceNote(msg_id=m.id, conv_id=c.id, user_id=u.id, text=text); db.add(n)
    db.commit(); return vnote_row(db, m, n, u)

@router.delete("/addons/b14/messages/{mid}/voice-note")
def vnote_remove(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_VN, "Voice Note Notes"); m, c = voice_msg(db, mid, u)
    if m.sender != u.id: raise HTTPException(403, "You can only remove notes from your own voice notes")
    db.execute(delete(B14VoiceNote).where(B14VoiceNote.msg_id == m.id)); db.commit(); return vnote_row(db, m, None, u)

# =====================================================================
# Chat Streak
# =====================================================================
F_CS = "addons.hush.chatStreak"

def _runs(days: list, frozen=()) -> tuple[int, str]:
    best, end, run, prev = 0, "", 0, None
    for d in days:
        run = run + 1 if prev is not None and all(prev + timedelta(days=k) in frozen for k in range(1, (d - prev).days)) else 1; prev = d      # a day under a freeze pass breaks nothing and counts nothing
        if run >= best: best, end = run, d.isoformat()
    return best, end

def streak_for(db: Session, c: M.Conv, u: M.User, tz: int) -> dict:
    a, b = (c.members + ["-", "-"])[:2]
    since = now_ms() - 400 * DAY
    rows = db.execute(select(M.ChatMsg.sender, M.ChatMsg.at).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False, M.ChatMsg.kind != "system",  # noqa: E712
                                                                  M.ChatMsg.at >= since, M.ChatMsg.at <= now_ms(),
                                                                  or_(M.ChatMsg.send_at.is_(None), M.ChatMsg.send_at <= now_ms()))).all()   # a held or planned message hasn't been sent: it keeps no streak
    day = lambda t: (datetime.fromtimestamp(t / 1000, timezone.utc) + timedelta(minutes=tz)).date()  # noqa: E731
    sent: dict[str, set] = {a: set(), b: set()}
    for s, t in rows:
        if s in sent: sent[s].add(day(t))
    both = sent[a] & sent[b]
    today = day(now_ms()); yday = today - timedelta(days=1)
    from ..realtime import feature
    plus = feature(db, u, "flamePage"); frozen: dict = {}
    if plus:
        from ..engine_chat import frozen_days
        frozen = {datetime.fromisoformat(k).date(): v for k, v in frozen_days(db, c).items()}
    def alive(d) -> int:
        n = 0
        while d in both or d in frozen: n += d in both; d -= timedelta(days=1)
        return n
    cur = alive(today if today in both else yday)
    best, best_end = _runs(sorted(both), frozen)
    rec = db.scalar(select(B14StreakBest).where(B14StreakBest.conv_id == c.id))
    if not rec:      # the app asks twice when the screen opens
        insert_once(db, B14StreakBest, conv_id=c.id); rec = db.scalars(select(B14StreakBest).where(B14StreakBest.conv_id == c.id)).one()
    if best > rec.best: rec.best, rec.best_end = best, best_end  # kept even after old messages fade away
    rec.current, rec.at = cur, now_ms()
    db.commit()
    other = b if a == u.id else a
    grid = []
    for i in range(13, -1, -1):
        dd = today - timedelta(days=i)
        st = "both" if dd in both else "frozen" if dd in frozen else "me" if dd in sent.get(u.id, set()) else "them" if dd in sent.get(other, set()) else "none"
        grid.append({"day": dd.isoformat(), "state": st})
    return {"convId": c.id, "with": who(db, other), "current": cur, "best": max(rec.best, cur), "bestEnd": rec.best_end or None,
            "todayDone": today in both, "iSentToday": today in sent.get(u.id, set()), "theySentToday": today in sent.get(other, set()),
            "atRisk": cur > 0 and today not in both, "days": grid, **(_freeze_facts(db, u, both, frozen, today, alive, tz) if plus else {})}


def _freeze_facts(db: Session, u: M.User, both: set, frozen: dict, today, alive, tz: int) -> dict:
    """flamePage: how long today still lasts for this person, and whether a freeze pass would keep the flame (yesterday missed, alive the day before)."""
    from ..engine_chat import passes
    from ..adult import is_minor
    yday = today - timedelta(days=1); need_one = yday not in both and yday not in frozen and alive(yday - timedelta(days=1)) > 0
    left, most = passes(db, u, yday.isoformat()[:7]); end = datetime(today.year, today.month, today.day, tzinfo=timezone.utc) + timedelta(days=1) - timedelta(minutes=tz)
    return {**({} if is_minor(u) else {"endsAt": int(end.timestamp() * 1000)}), "frozen": yday in frozen and today not in both, "freeze": {"day": yday.isoformat() if need_one else None, "keeps": alive(yday - timedelta(days=1)) if need_one else 0, "left": left, "most": most}}

IST = timedelta(minutes=330)
WARN_FROM, WARN_TO = 20, 23     # India time: evening, while there is still time to send something


def flame_warn(db: Session, now: int | None = None) -> int:
    """L1567 streak-expiry push (features.flameExpiryPush, OFF, per person): once a day, in the evening (India time), whoever in a
    one-to-one chat with a live Chat Flame hasn't sent anything today is told it ends tonight. Each person's own switches decide
    (Chat Flame and this push); a block or a leaving account sends nothing. Run by the 10-minute housekeeping loop."""
    from ..realtime import feature
    from ..leaving import blocked_between, gone_for
    from ..config_resolver import resolve
    from ..adult import is_minor
    from ..routes_chat import my_state, is_muted
    now = now or now_ms()
    # markers older than two days are no longer needed (one a day per person and chat)
    for kv in db.scalars(select(M.KV).where(M.KV.ns == "flamewarn")).all():
        if ((kv.value or {}).get("at") or 0) < now - 2 * DAY: db.delete(kv)
    db.commit()
    if resolve(db, None)["features"].get("flameExpiryPush") is not True: return 0     # off for the platform: nothing is scanned
    local = datetime.fromtimestamp(now / 1000, timezone.utc) + IST
    if not (WARN_FROM <= local.hour < WARN_TO): return 0
    start = int((datetime(local.year, local.month, local.day, tzinfo=timezone.utc) - IST).timestamp() * 1000)
    day = local.date().isoformat(); sent = 0
    for rec in db.scalars(select(B14StreakBest).where(B14StreakBest.current > 0, B14StreakBest.at >= now - 2 * DAY)).all():
        c = db.get(M.Conv, rec.conv_id)
        if not c or c.group or len(c.members) != 2: continue
        a, b = (db.get(M.User, x) for x in c.members)
        if not a or not b or blocked_between(db, a.id, b.id): continue
        today = set(db.scalars(select(M.ChatMsg.sender).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False, M.ChatMsg.kind != "system", M.ChatMsg.at >= start)))  # noqa: E712
        if {a.id, b.id} <= today: continue
        for me, other in ((a, b), (b, a)):
            if me.id in today or gone_for(me, other) or not feature(db, me, "flameExpiryPush") or not on(db, me, F_CS): continue   # an add-on: its setting, not a feature switch (feature() never knew it)
            st = my_state(c, me.id)
            if is_muted(st) or st.get("archived"): continue          # a chat they muted or put away sends no push (vibeloop8 MED)
            if is_minor(me): continue                                # no streak pressure on under-18s, until the owner decides otherwise
            key = f"{me.id}:{c.id}:{day}"
            if db.get(M.KV, ("flamewarn", key)): continue
            db.add(M.KV(ns="flamewarn", key=key, value={"at": now})); db.commit()
            from ..push import queue      # its own push kind: both switches above already decide (no add-on screen to map)
            # as a chat add-on push: Hush notification switches, hidden senders and previews, locked chats and quiet hours all apply
            queue(me.id, "addon", f"Your {rec.current}-day Flame with {other.name} ends tonight", "Send something before midnight to keep it.", {"route": "ChatRoom", "params": {"id": c.id, "convId": c.id}}); sent += 1
    return sent


@router.get("/addons/b14/convs/{cid}/streak")
def streak_get(cid: str, tz: int = Query(330, ge=-720, le=840), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CS, "Chat Flame"); c = conv_for(db, cid, u)
    if c.group or len(c.members) != 2: raise HTTPException(400, "Chat Flame is for one-to-one chats")
    return streak_for(db, c, u, tz)

@router.get("/addons/b14/streaks")
def streaks_all(tz: int = Query(330, ge=-720, le=840), badges: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CS, "Chat Flame")
    from ..adult import is_minor
    if badges and is_minor(u): return []      # L1567 friend badges: no streak pressure on under-18s, as for the Flame push (until the owner decides)
    convs = db.scalars(select(M.Conv).where(M.Conv.group == False, M.has_member(M.Conv.members, u.id)).limit(60)).all()  # noqa: E712
    out = [s for s in (streak_for(db, c, u, tz) for c in convs if len(c.members) == 2) if s["current"] or s["best"]]
    out.sort(key=lambda s: (-s["current"], -s["best"]))
    return [{k: s[k] for k in ("convId", "with", "current", "best", "todayDone", "atRisk")} for s in out]

# =====================================================================
# Admin
# =====================================================================
ITEMS = [("Night Owl Mode", "nightOwl", B14NightOwl), ("Group Roles", "groupRoles", B14GroupRole), ("Shared Shopping List", "shopList", B14ShopItem),
         ("Polls with Deadlines", "deadlinePolls", B14Poll), ("Voice Note Notes", "voiceNoteNotes", B14VoiceNote), ("Chat Flame", "chatStreak", B14StreakBest)]

@router.get("/admin/addons/b14")
def admin_b14(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    since = now_ms() - 7 * DAY
    return {"title": "Hush · Chat helpers", "module": "hush",
            "items": [{"name": n, "flag": f"addons.hush.{k}", "on": bool(on(db, None, f"addons.hush.{k}")),
                       "week": db.scalar(select(func.count()).select_from(T).where(T.at > since)) or 0} for n, k, T in ITEMS],
            "openPolls": db.scalar(select(func.count()).select_from(B14Poll).where(B14Poll.closed == False)) or 0,  # noqa: E712
            "heldPushes": db.scalar(select(func.coalesce(func.sum(B14NightOwl.held), 0))) or 0}

@router.post("/admin/addons/b14/sweep")
def admin_b14_sweep(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Close every poll past its deadline and hand over every Night Owl digest whose window has ended."""
    polls = sweep_polls(db); digests = 0
    for r in db.scalars(select(B14NightOwl).where(B14NightOwl.held > 0)).all():
        if owl_digest(db, r, deliver=True): digests += 1
    audit(db, a.handle, "addons.b14_sweep", f"polls={polls} digests={digests}"); db.commit()
    return {"pollsClosed": polls, "digestsSent": digests}
