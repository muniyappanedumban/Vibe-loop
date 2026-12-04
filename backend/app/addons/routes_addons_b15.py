"""VibeLoop add-ons, batch 15 (Hush) — each one switchable in User App Settings (addons.hush.*). Server enforces every rule.

  Expense Cards      reusable payee cards (name + UPI ID) you own; share them into a chat so members can copy; edits show everywhere.
  House Rules        group chats get a rules list kept by the group's rule-keepers; members acknowledge; who has / hasn't is visible.
  Place Note Drop    drop a short text note about where you are ("at the cafe until 6") with a time window; it expires on its own.
  Countdown Together a shared countdown in a chat to a moment; members react; everyone gets a push at zero.
  Wake-up Buddy      schedule a wake-up ping to a friend; they confirm they're awake; streak of on-time wakes.
  Gratitude Round    a weekly round in a group chat: each member names one thing they appreciate about another member;
                     entries stay sealed until everyone has taken part or the week ends.
"""
import logging
import threading
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, ForeignKey, UniqueConstraint, select, func
from sqlalchemy.orm import Session, Mapped, mapped_column
from ..db import get_db, SessionLocal
from ..v2common import by_itself
from .. import models as M
from ..models import Base, nid, now_ms
from ..security import current_user, require, audit
from ..routes_addons import on, need, push, push_always, who, conv_for, DAY

log = logging.getLogger("vibeloop.addons.b15")
router = APIRouter()
from ..perms import perm
STAFF = perm("moderation")
UID = lambda: ForeignKey("users.id", ondelete="CASCADE")  # noqa: E731
MIN = 60_000

F_CARD = "addons.hush.expenseCards"
F_RULE = "addons.hush.houseRules"
F_NOTE = "addons.hush.placeNoteDrop"
F_CD = "addons.hush.countdownTogether"
F_WAKE = "addons.hush.wakeUpBuddy"
F_GR = "addons.hush.gratitudeRound"

# =====================================================================
# Models
# =====================================================================
class B15PayCard(Base):
    __tablename__ = "b15_pay_cards"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pc"))
    owner_id: Mapped[str] = mapped_column(UID(), index=True)
    name: Mapped[str] = mapped_column(String(60)); upi: Mapped[str] = mapped_column(String(80)); note: Mapped[str] = mapped_column(String(80), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B15CardShare(Base):
    __tablename__ = "b15_card_shares"
    __table_args__ = (UniqueConstraint("card_id", "conv_id", name="uq_b15_card_conv"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pcs"))
    card_id: Mapped[str] = mapped_column(ForeignKey("b15_pay_cards.id", ondelete="CASCADE"), index=True)
    conv_id: Mapped[str] = mapped_column(String(40), index=True); shared_by: Mapped[str] = mapped_column(UID(), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B15RuleBook(Base):
    __tablename__ = "b15_rule_books"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("hr"))
    conv_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    rules: Mapped[list] = mapped_column(JSON, default=list); keepers: Mapped[list] = mapped_column(JSON, default=list)
    acks: Mapped[dict] = mapped_column(JSON, default=dict)  # {userId: version acknowledged}
    version: Mapped[int] = mapped_column(Integer, default=0); updated_by: Mapped[str] = mapped_column(String(40), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B15PlaceNote(Base):
    __tablename__ = "b15_place_notes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pn"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    place: Mapped[str] = mapped_column(String(80)); note: Mapped[str] = mapped_column(String(140), default="")
    until_at: Mapped[int] = mapped_column(BigInteger, index=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B15Countdown(Base):
    __tablename__ = "b15_countdowns"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cd"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); created_by: Mapped[str] = mapped_column(UID(), index=True)
    title: Mapped[str] = mapped_column(String(80)); target_at: Mapped[int] = mapped_column(BigInteger, index=True)
    reactions: Mapped[dict] = mapped_column(JSON, default=dict)  # {userId: emoji}
    fired: Mapped[bool] = mapped_column(Boolean, default=False, index=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B15WakeCall(Base):
    __tablename__ = "b15_wake_calls"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("wk"))
    from_id: Mapped[str] = mapped_column(UID(), index=True); to_id: Mapped[str] = mapped_column(UID(), index=True)
    due_at: Mapped[int] = mapped_column(BigInteger, index=True); note: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)  # pending · rung · awake · missed · cancelled
    on_time: Mapped[bool] = mapped_column(Boolean, default=False)
    rung_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); woke_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B15Appreciation(Base):
    __tablename__ = "b15_appreciations"
    __table_args__ = (UniqueConstraint("conv_id", "week", "from_id", name="uq_b15_appr_week_from"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ap"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); week: Mapped[str] = mapped_column(String(8), index=True)
    from_id: Mapped[str] = mapped_column(UID(), index=True); to_id: Mapped[str] = mapped_column(UID(), index=True)
    text: Mapped[str] = mapped_column(String(200)); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

def gone(x, name: str):
    if not x: raise HTTPException(404, f"{name} not found")
    return x
def others(c: M.Conv, me: str) -> list[str]: return [m for m in c.members if m != me]
def group_only(c: M.Conv, name: str):
    if not c.group: raise HTTPException(400, f"{name} is for group chats")
def restricted(u: M.User):
    from ..routes_trust import assert_not_restricted
    assert_not_restricted(u)

# =====================================================================
# Expense Cards
# =====================================================================
UPI_RE = r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}@[A-Za-z][A-Za-z0-9]{1,31}$"
class CardIn(BaseModel):
    name: str = Field(min_length=1, max_length=60); upi: str = Field(min_length=4, max_length=80, pattern=UPI_RE); note: str = Field(default="", max_length=80)
class CardPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60); upi: str | None = Field(default=None, min_length=4, max_length=80, pattern=UPI_RE)
    note: str | None = Field(default=None, max_length=80)
class ShareIn(BaseModel): cardId: str = Field(min_length=1, max_length=40)

NS_SETTLED = "b15_settled"   # R72 (vibeloop1, 5 Dec): a hand-made "settled" mark on a card shared in a chat; key = the share's id. No money, no balance.

def erase_settled(db: Session, uid: str) -> None:
    """Account erasure: the marks this person made go. value["by"] has no index (not in models.KV_BY): fine while the namespace is small (one row per marked share); add one with a migration if it grows."""
    for k in db.scalars(select(M.KV).where(M.KV.ns == NS_SETTLED, M.KV.value["by"].as_string() == uid)).all(): db.delete(k)

def settled_on(db: Session, u: M.User) -> bool:
    from ..realtime import feature
    return feature(db, u, "expenseSettled") is True

def card_json(db: Session, c: B15PayCard, me: M.User, share: B15CardShare | None = None) -> dict:
    out = {"id": c.id, "name": c.name, "upi": c.upi, "note": c.note, "owner": who(db, c.owner_id), "mine": c.owner_id == me.id, "at": c.at}
    if share:
        out["sharedAt"] = share.at
        if settled_on(db, me) and (k := db.get(M.KV, (NS_SETTLED, share.id))) and isinstance(k.value, dict):
            from ..v2common import blocked_between
            by = k.value.get("by"); hide = by and by != me.id and blocked_between(db, me.id, by)      # vibeloop5 LOW 3: no name across a block
            out["settled"] = {"by": None if hide else who(db, by), "at": k.value.get("at")}
    return out

def my_card(db: Session, card_id: str, u: M.User) -> B15PayCard:
    c = db.get(B15PayCard, card_id)
    if not c or c.owner_id != u.id: raise HTTPException(404, "Card not found")
    return c

@router.get("/addons/b15/cards")
def cards_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARD, "Expense Cards")
    rows = db.scalars(select(B15PayCard).where(B15PayCard.owner_id == u.id).order_by(B15PayCard.at.desc())).all()
    return {"cards": [card_json(db, c, u) for c in rows], "max": on(db, u, "addons.hush.expenseCardsMax")}

@router.post("/addons/b15/cards")
def card_create(b: CardIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARD, "Expense Cards"); restricted(u)
    n = db.scalar(select(func.count()).select_from(B15PayCard).where(B15PayCard.owner_id == u.id)) or 0
    if n >= (cap := on(db, u, "addons.hush.expenseCardsMax")): raise HTTPException(429, f"You can keep up to {cap} cards — remove one first")
    c = B15PayCard(owner_id=u.id, name=b.name.strip(), upi=b.upi.strip().lower(), note=b.note.strip()); db.add(c); db.commit()
    return card_json(db, c, u)

@router.patch("/addons/b15/cards/{card_id}")
def card_edit(card_id: str, b: CardPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARD, "Expense Cards"); restricted(u); c = my_card(db, card_id, u)
    if b.name is not None: c.name = b.name.strip()
    was = c.upi
    if b.upi is not None and b.upi.strip().lower() != was:      # every change tells the whole chat
        from ..ratelimit import limiter
        if limiter.hit(f"cardupi:{u.id}", 5, 86_400): db.rollback(); raise HTTPException(429, "You can change a UPI ID 5 times a day")
        c.upi = b.upi.strip().lower()
    if b.note is not None: c.note = b.note.strip()
    chats = db.scalars(select(B15CardShare.conv_id).where(B15CardShare.card_id == c.id)).all() if c.upi != was else []
    db.commit()
    for conv in filter(None, (db.get(M.Conv, x) for x in chats)):      # a card people trust must not quietly lead to another account
        for m in others(conv, u.id): push_always(m, "A shared payee card changed", f"{c.name} has a new UPI ID. Ask the person before you pay.", "ExpenseCards", {"convId": conv.id})
    return card_json(db, c, u)

@router.delete("/addons/b15/cards/{card_id}")
def card_delete(card_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARD, "Expense Cards"); c = my_card(db, card_id, u)
    for sid in db.scalars(select(B15CardShare.id).where(B15CardShare.card_id == c.id)).all():      # its "settled" marks go with it
        if (k := db.get(M.KV, (NS_SETTLED, sid))): db.delete(k)
    db.delete(c); db.commit(); return {"ok": True}

@router.get("/addons/b15/convs/{cid}/cards")
def cards_in_chat(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARD, "Expense Cards"); c = conv_for(db, cid, u)
    from ..v2common import blocked_between
    rows = db.execute(select(B15CardShare, B15PayCard).join(B15PayCard, B15PayCard.id == B15CardShare.card_id)
                      .where(B15CardShare.conv_id == c.id).order_by(B15CardShare.at.desc())).all()
    return [card_json(db, card, u, s) for s, card in rows if card.owner_id in c.members and (card.owner_id == u.id or not blocked_between(db, u.id, card.owner_id))]

@router.post("/addons/b15/convs/{cid}/cards")
def card_share(cid: str, b: ShareIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARD, "Expense Cards"); c = conv_for(db, cid, u); restricted(u); card = my_card(db, b.cardId, u)
    s = db.scalar(select(B15CardShare).where(B15CardShare.card_id == card.id, B15CardShare.conv_id == c.id))
    if s: raise HTTPException(409, "This card is already shared here")
    s = B15CardShare(card_id=card.id, conv_id=c.id, shared_by=u.id); db.add(s); db.commit()
    for m in others(c, u.id): push(m, f"{u.name} shared a payee card", f"{card.name} · tap to copy the UPI ID", "ExpenseCards", {"convId": c.id})
    return card_json(db, card, u, s)

class SettledIn(BaseModel): settled: bool

@router.post("/addons/b15/convs/{cid}/cards/{card_id}/settled")
def card_settled(cid: str, card_id: str, b: SettledIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Anyone in the chat marks a shared card settled, or takes the mark back. Everyone there sees who and when. Nothing is paid or counted."""
    need(db, u, F_CARD, "Expense Cards")
    if not settled_on(db, u): raise HTTPException(404, "Not found")
    c = conv_for(db, cid, u); restricted(u)
    s = gone(db.scalar(select(B15CardShare).where(B15CardShare.card_id == card_id, B15CardShare.conv_id == c.id)), "Shared card")
    card = db.get(B15PayCard, s.card_id)
    from ..v2common import blocked_between
    if not card or card.owner_id not in c.members or (card.owner_id != u.id and blocked_between(db, u.id, card.owner_id)): raise HTTPException(404, "Shared card not found")
    k = db.get(M.KV, (NS_SETTLED, s.id))
    if b.settled: db.merge(M.KV(ns=NS_SETTLED, key=s.id, value={"by": u.id, "at": now_ms(), "conv": c.id}))
    elif k: db.delete(k)
    audit(db, u.handle, "b15.card_settled", f"{s.id} {b.settled}"); db.commit()
    return card_json(db, card, u, s)

@router.delete("/addons/b15/convs/{cid}/cards/{card_id}")
def card_unshare(cid: str, card_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARD, "Expense Cards"); c = conv_for(db, cid, u); card = my_card(db, card_id, u)
    s = gone(db.scalar(select(B15CardShare).where(B15CardShare.card_id == card.id, B15CardShare.conv_id == c.id)), "Shared card")
    if (k := db.get(M.KV, (NS_SETTLED, s.id))): db.delete(k)      # the mark goes with the share
    db.delete(s); db.commit(); return {"ok": True}

# =====================================================================
# House Rules
# =====================================================================
class RulesIn(BaseModel): rules: list[str] = Field(min_length=1, max_length=50)
class KeeperIn(BaseModel): userId: str = Field(min_length=1, max_length=40); keeper: bool

def book_for(db: Session, c: M.Conv, create: bool = True) -> B15RuleBook:
    """The chat's rule book; reads get an unsaved blank one so a GET never writes."""
    b = db.scalar(select(B15RuleBook).where(B15RuleBook.conv_id == c.id))
    if not b:
        b = B15RuleBook(conv_id=c.id, rules=[], keepers=[c.created_by] if c.created_by in c.members else [], acks={}, version=0, updated_by="", at=now_ms())
        if create: db.add(b); db.flush()
    return b

def keepers_of(b: B15RuleBook, c: M.Conv) -> list[str]:
    """Rule-keepers still in the chat. If none remain, the group's creator — or, if they left, the longest-standing member — keeps the rules."""
    k = [x for x in (b.keepers or []) if x in c.members]
    if k: return k
    if c.created_by in c.members: return [c.created_by]
    return c.members[:1]

def rules_json(db: Session, b: B15RuleBook, c: M.Conv, u: M.User) -> dict:
    acks = b.acks or {}; keep = keepers_of(b, c)
    done = [m for m in c.members if b.version and acks.get(m) == b.version]
    return {"rules": b.rules or [], "version": b.version, "updatedBy": who(db, b.updated_by) if b.updated_by else None, "updatedAt": b.at if b.version else None,
            "isKeeper": u.id in keep, "keepers": [who(db, k) for k in keep], "acked": u.id in done,
            "acknowledged": [who(db, m) for m in done], "pending": [who(db, m) for m in c.members if m not in done],
            "members": [{"user": who(db, m), "keeper": m in keep} for m in c.members]}

@router.get("/addons/b15/convs/{cid}/rules")
def rules_get(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RULE, "House Rules"); c = conv_for(db, cid, u); group_only(c, "House Rules")
    return rules_json(db, book_for(db, c, create=False), c, u)

@router.put("/addons/b15/convs/{cid}/rules")
def rules_set(cid: str, body: RulesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RULE, "House Rules"); c = conv_for(db, cid, u); group_only(c, "House Rules")
    restricted(u); b = book_for(db, c)
    if u.id not in keepers_of(b, c): raise HTTPException(403, "Only the group's rule-keepers can change the rules")
    rules = [r.strip() for r in body.rules if r.strip()]
    if not rules: raise HTTPException(400, "Add at least one rule")
    if len(rules) > (cap := on(db, u, "addons.hush.houseRulesMax")): raise HTTPException(400, f"Keep it to {cap} rules or fewer")
    if any(len(r) > 200 for r in rules): raise HTTPException(400, "Each rule can be up to 200 characters")
    b.rules = rules; b.version = (b.version or 0) + 1; b.updated_by = u.id; b.at = now_ms()
    b.acks = {**(b.acks or {}), u.id: b.version}  # the author has obviously read them
    db.commit()
    for m in others(c, u.id): push(m, f"House rules updated in {c.title or 'your group'}", "Take a look and tap “Got it”", "HouseRules", {"convId": c.id})
    return rules_json(db, b, c, u)

@router.post("/addons/b15/convs/{cid}/rules/ack")
def rules_ack(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RULE, "House Rules"); c = conv_for(db, cid, u); group_only(c, "House Rules")
    b = book_for(db, c)
    if not b.version: raise HTTPException(409, "This group has no rules yet")
    b.acks = {**(b.acks or {}), u.id: b.version}; db.commit(); return rules_json(db, b, c, u)

@router.post("/addons/b15/convs/{cid}/rules/keepers")
def rules_keeper(cid: str, body: KeeperIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RULE, "House Rules"); c = conv_for(db, cid, u); group_only(c, "House Rules")
    b = book_for(db, c); keep = keepers_of(b, c)
    if u.id not in keep: raise HTTPException(403, "Only rule-keepers can add or remove rule-keepers")
    if body.userId not in c.members: raise HTTPException(404, "That person isn't in this group")
    if body.keeper: keep = keep + [body.userId] if body.userId not in keep else keep
    else:
        if body.userId not in keep: raise HTTPException(409, "They aren't a rule-keeper")
        if len(keep) == 1: raise HTTPException(409, "A group needs at least one rule-keeper")
        keep = [k for k in keep if k != body.userId]
    b.keepers = keep; db.commit()
    if body.keeper and body.userId != u.id: push(body.userId, "You're now a rule-keeper", f"{u.name} asked you to help keep the house rules", "HouseRules", {"convId": c.id})
    return rules_json(db, b, c, u)

# =====================================================================
# Place Note Drop
# =====================================================================
class PlaceIn(BaseModel):
    place: str = Field(min_length=1, max_length=80); note: str = Field(default="", max_length=140); minutes: int = Field(ge=5, le=24 * 60)

def place_json(db: Session, n: B15PlaceNote, me: M.User) -> dict:
    return {"id": n.id, "place": n.place, "note": n.note, "untilAt": n.until_at, "at": n.at, "user": who(db, n.user_id), "mine": n.user_id == me.id,
            "minutesLeft": max(0, (n.until_at - now_ms() + MIN - 1) // MIN)}

@router.get("/addons/b15/convs/{cid}/place-notes")
def place_list(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NOTE, "Place Note Drop"); c = conv_for(db, cid, u)
    rows = db.scalars(select(B15PlaceNote).where(B15PlaceNote.conv_id == c.id, B15PlaceNote.until_at > now_ms()).order_by(B15PlaceNote.at.desc())).all()
    return {"notes": [place_json(db, n, u) for n in rows if n.user_id in c.members], "maxHours": on(db, u, "addons.hush.placeNoteMaxHours")}

@router.post("/addons/b15/convs/{cid}/place-notes")
def place_drop(cid: str, b: PlaceIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NOTE, "Place Note Drop"); c = conv_for(db, cid, u); restricted(u)
    if b.minutes > (h := on(db, u, "addons.hush.placeNoteMaxHours")) * 60: raise HTTPException(400, f"A note can stay up for at most {h} hours")
    t = now_ms()
    for old in db.scalars(select(B15PlaceNote).where(B15PlaceNote.conv_id == c.id, B15PlaceNote.user_id == u.id, B15PlaceNote.until_at > t)).all():
        old.until_at = t  # one live note per person per chat — the new one replaces it
    n = B15PlaceNote(conv_id=c.id, user_id=u.id, place=b.place.strip(), note=b.note.strip(), until_at=t + b.minutes * MIN); db.add(n); db.commit()
    for m in others(c, u.id): push(m, f"{u.name} dropped a place note", n.note or "Tap to see where", "PlaceNoteDrop", {"convId": c.id})
    return place_json(db, n, u)

@router.delete("/addons/b15/place-notes/{note_id}")
def place_end(note_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NOTE, "Place Note Drop"); n = gone(db.get(B15PlaceNote, note_id), "Note"); conv_for(db, n.conv_id, u)
    if n.user_id != u.id: raise HTTPException(403, "Only the person who dropped the note can take it down")
    db.delete(n); db.commit(); return {"ok": True}

# =====================================================================
# Countdown Together
# =====================================================================
CD_EMOJI = ["🎉", "🔥", "😍", "😭", "🙌", "⏳"]
class CountdownIn(BaseModel): title: str = Field(min_length=1, max_length=80); targetAt: int
class ReactIn(BaseModel): emoji: str = Field(min_length=1, max_length=8)

def cd_json(db: Session, d: B15Countdown, me: M.User) -> dict:
    r = d.reactions or {}; t = now_ms()
    return {"id": d.id, "title": d.title, "targetAt": d.target_at, "done": d.target_at <= t, "msLeft": max(0, d.target_at - t), "at": d.at,
            "createdBy": who(db, d.created_by), "mine": d.created_by == me.id, "myReaction": r.get(me.id),
            "reactions": [{"emoji": e, "count": sum(1 for v in r.values() if v == e)} for e in CD_EMOJI if any(v == e for v in r.values())]}

@router.get("/addons/b15/convs/{cid}/countdowns")
def cd_list(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CD, "Countdown Together"); c = conv_for(db, cid, u); fire_due(db, [c.id])
    rows = db.scalars(select(B15Countdown).where(B15Countdown.conv_id == c.id, B15Countdown.target_at > now_ms() - 7 * DAY).order_by(B15Countdown.target_at)).all()
    return {"countdowns": [cd_json(db, d, u) for d in rows], "emoji": CD_EMOJI}

@router.post("/addons/b15/convs/{cid}/countdowns")
def cd_create(cid: str, b: CountdownIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CD, "Countdown Together"); c = conv_for(db, cid, u); restricted(u)
    days = on(db, u, "addons.hush.countdownMaxDays")
    if not now_ms() + MIN <= b.targetAt <= now_ms() + days * DAY: raise HTTPException(400, f"Pick a moment between a minute and {days} days from now")
    live = db.scalar(select(func.count()).select_from(B15Countdown).where(B15Countdown.conv_id == c.id, B15Countdown.fired == False)) or 0  # noqa: E712
    if live >= (cap := on(db, u, "addons.hush.countdownsPerChat")): raise HTTPException(429, f"This chat already has {cap} running countdowns")
    d = B15Countdown(conv_id=c.id, created_by=u.id, title=b.title.strip(), target_at=b.targetAt, reactions={}); db.add(d); db.commit()
    for m in others(c, u.id): push(m, f"Countdown: {d.title}", f"{u.name} started a countdown in the chat", "CountdownTogether", {"convId": c.id})
    return cd_json(db, d, u)

@router.post("/addons/b15/countdowns/{cd_id}/react")
def cd_react(cd_id: str, b: ReactIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CD, "Countdown Together"); d = gone(db.get(B15Countdown, cd_id), "Countdown"); conv_for(db, d.conv_id, u)
    if b.emoji not in CD_EMOJI: raise HTTPException(400, "Pick one of the countdown reactions")
    r = dict(d.reactions or {})
    if r.get(u.id) == b.emoji: r.pop(u.id)  # same emoji again clears it
    else: r[u.id] = b.emoji
    d.reactions = r; db.commit(); return cd_json(db, d, u)

@router.delete("/addons/b15/countdowns/{cd_id}")
def cd_delete(cd_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CD, "Countdown Together"); d = gone(db.get(B15Countdown, cd_id), "Countdown"); conv_for(db, d.conv_id, u)
    if d.created_by != u.id: raise HTTPException(403, "Only the person who started the countdown can remove it")
    db.delete(d); db.commit(); return {"ok": True}

@by_itself
def fire_due(db: Session, conv_ids: list[str] | None = None) -> int:
    """Countdowns that reached zero: push every member once. Called on read and from the batch loop."""
    q = select(B15Countdown).where(B15Countdown.fired == False, B15Countdown.target_at <= now_ms())  # noqa: E712
    if conv_ids is not None: q = q.where(B15Countdown.conv_id.in_(conv_ids or ["-"]))
    from ..v2common import blocked_pair
    rows = db.scalars(q.limit(500).with_for_update(skip_locked=True).execution_options(populate_existing=True)).all()      # two at once (a reader and the job): one push
    for d in rows:
        d.fired = True
        c = db.get(M.Conv, d.conv_id)
        if c and not blocked_pair(db, c):
            for m in [x for x in c.members if on(db, db.get(M.User, x), F_CD)]: push(m, f"⏳ {d.title} — it's time!", "The countdown just hit zero", "CountdownTogether", {"convId": c.id})
    if rows: db.commit()
    return len(rows)

# =====================================================================
# Wake-up Buddy
# =====================================================================
class WakeIn(BaseModel): to: str = Field(min_length=1, max_length=60); dueAt: int; note: str = Field(default="", max_length=120)

def wake_json(db: Session, w: B15WakeCall, me: M.User) -> dict:
    return {"id": w.id, "dueAt": w.due_at, "note": w.note, "status": w.status, "onTime": w.on_time, "wokeAt": w.woke_at, "at": w.at,
            "from": who(db, w.from_id), "to": who(db, w.to_id), "sentByMe": w.from_id == me.id,
            "canConfirm": w.to_id == me.id and w.status in ("pending", "rung") and w.due_at <= now_ms(),
            "canCancel": w.status == "pending" and me.id in (w.from_id, w.to_id)}

def streak_of(db: Session, uid: str) -> dict:
    rows = db.scalars(select(B15WakeCall).where(B15WakeCall.to_id == uid, B15WakeCall.status.in_(("awake", "missed"))).order_by(B15WakeCall.due_at.desc()).limit(400)).all()
    cur = 0
    for w in rows:
        if w.status == "awake" and w.on_time: cur += 1
        else: break
    best = run = 0
    for w in reversed(rows):
        run = run + 1 if w.status == "awake" and w.on_time else 0; best = max(best, run)
    return {"streak": cur, "best": best, "onTime": sum(1 for w in rows if w.status == "awake" and w.on_time), "total": len(rows)}

@router.get("/addons/b15/wake")
def wake_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_WAKE, "Wake-up Buddy"); ring_due(db)
    since = now_ms() - 14 * DAY
    got = db.scalars(select(B15WakeCall).where(B15WakeCall.to_id == u.id, B15WakeCall.due_at > since).order_by(B15WakeCall.due_at.desc()).limit(50)).all()
    sent = db.scalars(select(B15WakeCall).where(B15WakeCall.from_id == u.id, B15WakeCall.due_at > since).order_by(B15WakeCall.due_at.desc()).limit(50)).all()
    from ..v2common import blocked_between
    return {"me": streak_of(db, u.id), "graceMinutes": on(db, u, "addons.hush.wakeGraceMinutes"),
            "received": [wake_json(db, w, u) for w in got if not blocked_between(db, u.id, w.from_id)],
            "sent": [{**wake_json(db, w, u), "buddyStreak": streak_of(db, w.to_id)["streak"]} for w in sent if not blocked_between(db, u.id, w.to_id)]}

@router.post("/addons/b15/wake")
def wake_create(b: WakeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_WAKE, "Wake-up Buddy"); restricted(u)
    from ..v2common import are_friends, blocked_between, find_by_handle
    t = db.get(M.User, b.to) or find_by_handle(db, b.to)
    if not t or t.suspended or t.id == u.id: raise HTTPException(404, "Pick one of your friends")
    if blocked_between(db, u.id, t.id) or not are_friends(db, u.id, t.id): raise HTTPException(403, "You can only set wake-ups for friends")
    if not now_ms() + MIN <= b.dueAt <= now_ms() + 2 * DAY: raise HTTPException(400, "Pick a time in the next 48 hours")
    n = db.scalar(select(func.count()).select_from(B15WakeCall).where(B15WakeCall.from_id == u.id, B15WakeCall.at > now_ms() - DAY)) or 0
    if n >= (cap := on(db, u, "addons.hush.wakePerDay")): raise HTTPException(429, f"You can set {cap} wake-ups a day")
    clash = db.scalar(select(B15WakeCall).where(B15WakeCall.to_id == t.id, B15WakeCall.status == "pending",
                                                 B15WakeCall.due_at.between(b.dueAt - 10 * MIN, b.dueAt + 10 * MIN)))
    if clash: raise HTTPException(409, "They already have a wake-up within 10 minutes of that")
    w = B15WakeCall(from_id=u.id, to_id=t.id, due_at=b.dueAt, note=b.note.strip()); db.add(w); db.commit()
    push(t.id, f"{u.name} will wake you up", datetime.fromtimestamp(b.dueAt / 1000, timezone.utc).strftime("Scheduled for %d %b %H:%M UTC"), "WakeUpBuddy")
    return wake_json(db, w, u)

@router.post("/addons/b15/wake/{wid}/awake")
def wake_confirm(wid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_WAKE, "Wake-up Buddy"); w = db.get(B15WakeCall, wid)
    if not w or w.to_id != u.id: raise HTTPException(404, "Wake-up not found")
    if w.status not in ("pending", "rung"): raise HTTPException(409, "This wake-up is already closed")
    t = now_ms()
    if w.due_at > t: raise HTTPException(409, "It isn't time yet — sleep a little more")
    w.status, w.woke_at = "awake", t
    w.on_time = t <= w.due_at + on(db, u, "addons.hush.wakeGraceMinutes") * MIN
    w.rung_at = w.rung_at or t; db.commit()
    push(w.from_id, f"{u.name} is up {'☀️' if w.on_time else '(a bit late)'}", f"Flame: {streak_of(db, u.id)['streak']} on-time wakes", "WakeUpBuddy")
    return {**wake_json(db, w, u), "me": streak_of(db, u.id)}

@router.post("/addons/b15/wake/{wid}/cancel")
def wake_cancel(wid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_WAKE, "Wake-up Buddy"); w = db.get(B15WakeCall, wid)
    if not w or u.id not in (w.from_id, w.to_id): raise HTTPException(404, "Wake-up not found")
    if w.status != "pending": raise HTTPException(409, "Only upcoming wake-ups can be cancelled")
    w.status = "cancelled"; db.commit(); return wake_json(db, w, u)

@by_itself
def ring_due(db: Session) -> int:
    """Pending wake-ups that are due ring their sleeper; rung ones nobody confirmed within 12 hours become missed."""
    from ..v2common import blocked_between
    t = now_ms(); n = 0
    for w in db.scalars(select(B15WakeCall).where(B15WakeCall.status == "pending", B15WakeCall.due_at <= t).limit(500).with_for_update(skip_locked=True).execution_options(populate_existing=True)).all():
        n += 1
        if blocked_between(db, w.from_id, w.to_id): w.status = "cancelled"; continue   # blocked since it was set
        if not on(db, db.get(M.User, w.to_id), F_WAKE): w.status = "cancelled"; continue      # off for the sleeper: its time passes without a push
        w.status, w.rung_at = "rung", t
        f = db.get(M.User, w.from_id)
        push(w.to_id, f"⏰ Wake up! — {f.name if f else 'your buddy'}", w.note or "Tap “I'm up” to keep your streak", "WakeUpBuddy")
    for w in db.scalars(select(B15WakeCall).where(B15WakeCall.status == "rung", B15WakeCall.due_at <= t - 12 * 3_600_000).limit(500)).all():
        w.status = "missed"; n += 1
    if n: db.commit()
    return n

# =====================================================================
# Gratitude Round
# =====================================================================
class ApprIn(BaseModel): toId: str = Field(min_length=1, max_length=40); text: str = Field(min_length=2, max_length=200)

def week_of(ms: int | None = None) -> str:
    d = datetime.fromtimestamp((ms if ms is not None else now_ms()) / 1000, timezone.utc).isocalendar(); return f"{d[0]}-W{d[1]:02d}"
def week_end(week: str) -> int:
    y, w = int(week[:4]), int(week[6:])
    return int((datetime.fromisocalendar(y, w, 1).replace(tzinfo=timezone.utc) + timedelta(days=7)).timestamp() * 1000)

def round_json(db: Session, c: M.Conv, u: M.User, week: str) -> dict:
    rows = [a for a in db.scalars(select(B15Appreciation).where(B15Appreciation.conv_id == c.id, B15Appreciation.week == week).order_by(B15Appreciation.at)).all()
            if a.from_id in c.members]
    given = {a.from_id for a in rows}; ends = week_end(week)
    revealed = ends <= now_ms() or (len(c.members) > 1 and all(m in given for m in c.members))
    mine = next((a for a in rows if a.from_id == u.id), None)
    ej = lambda a: {"id": a.id, "from": who(db, a.from_id), "to": who(db, a.to_id), "text": a.text, "at": a.at, "aboutMe": a.to_id == u.id}  # noqa: E731
    past = list(db.scalars(select(B15Appreciation.week).where(B15Appreciation.conv_id == c.id, B15Appreciation.week != week).distinct().order_by(B15Appreciation.week.desc()).limit(12)))
    return {"week": week, "meId": u.id, "current": week == week_of(), "endsAt": ends, "revealed": revealed, "members": [who(db, m) for m in c.members],
            "taken": [who(db, m) for m in c.members if m in given], "waitingOn": [who(db, m) for m in c.members if m not in given],
            "mine": ej(mine) if mine else None, "entries": [ej(a) for a in rows] if revealed else [], "pastWeeks": past}

@router.get("/addons/b15/convs/{cid}/gratitude")
def gr_get(cid: str, week: str | None = Query(None, pattern=r"^\d{4}-W\d{2}$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_GR, "Gratitude Round"); c = conv_for(db, cid, u); group_only(c, "Gratitude Round")
    wk = week or week_of()
    try: week_end(wk)
    except ValueError: raise HTTPException(400, "That week doesn't exist")
    if wk > week_of(): raise HTTPException(400, "That round hasn't started yet")
    return round_json(db, c, u, wk)

@router.post("/addons/b15/convs/{cid}/gratitude")
def gr_give(cid: str, b: ApprIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_GR, "Gratitude Round"); c = conv_for(db, cid, u); group_only(c, "Gratitude Round"); restricted(u)
    if b.toId == u.id: raise HTTPException(400, "Pick someone other than yourself")
    if b.toId not in c.members: raise HTTPException(404, "That person isn't in this group")
    wk = week_of(); before = round_json(db, c, u, wk)
    if before["revealed"]: raise HTTPException(409, "This week's round is already revealed")
    a = db.scalar(select(B15Appreciation).where(B15Appreciation.conv_id == c.id, B15Appreciation.week == wk, B15Appreciation.from_id == u.id))
    if a: a.to_id = b.toId; a.text = b.text.strip(); a.at = now_ms()  # one each per week — sending again edits it while sealed
    else: db.add(B15Appreciation(conv_id=c.id, week=wk, from_id=u.id, to_id=b.toId, text=b.text.strip()))
    db.commit()
    out = round_json(db, c, u, wk)
    if out["revealed"]:
        for m in c.members: push(m, "Gratitude Round revealed 💛", f"Everyone in {c.title or 'your group'} took part — see what they said", "GratitudeRound", {"convId": c.id})
    elif not before["taken"]:
        for m in others(c, u.id): push(m, "This week's Gratitude Round is open", f"{u.name} just shared — who do you appreciate?", "GratitudeRound", {"convId": c.id})
    return out

# =====================================================================
# Background: ring wake-ups, fire countdowns, clean up expired place notes
# =====================================================================
def tick(db: Session) -> int:
    n = ring_due(db) + fire_due(db)
    old = db.scalars(select(B15PlaceNote).where(B15PlaceNote.until_at < now_ms() - DAY).limit(500)).all()
    for x in old: db.delete(x)
    if old: db.commit()
    return n + len(old)

def b15_loop(stop: threading.Event, every_sec: int = 30):
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: tick(db)
        except Exception: log.exception("b15 tick failed"); db.rollback()
        finally: db.close()

# started by main.start_loops, under the leader lock

# =====================================================================
# Staff
# =====================================================================
@router.get("/admin/addons/b15/cards")
def admin_cards(q: str = Query("", max_length=60), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    s = select(B15PayCard).order_by(B15PayCard.at.desc()).limit(100)
    if q.strip(): s = s.where(func.lower(B15PayCard.upi).contains(q.strip().lower()) | func.lower(B15PayCard.name).contains(q.strip().lower()))
    return [{"id": c.id, "name": c.name, "upi": c.upi, "note": c.note, "owner": who(db, c.owner_id), "at": c.at,
             "shares": db.scalar(select(func.count()).select_from(B15CardShare).where(B15CardShare.card_id == c.id)) or 0} for c in db.scalars(s)]

@router.delete("/admin/addons/b15/cards/{card_id}")
def admin_card_remove(card_id: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if c := db.get(B15PayCard, card_id): db.delete(c)
    audit(db, a.handle, "addons.b15.card_remove", card_id); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b15/place-notes/{note_id}")
def admin_place_remove(note_id: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if n := db.get(B15PlaceNote, note_id): db.delete(n)
    audit(db, a.handle, "addons.b15.place_note_remove", note_id); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b15/countdowns/{cd_id}")
def admin_cd_remove(cd_id: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if d := db.get(B15Countdown, cd_id): db.delete(d)
    audit(db, a.handle, "addons.b15.countdown_remove", cd_id); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b15/appreciations/{ap_id}")
def admin_appr_remove(ap_id: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if x := db.get(B15Appreciation, ap_id): db.delete(x)
    audit(db, a.handle, "addons.b15.appreciation_remove", ap_id); db.commit(); return {"ok": True}

@router.get("/admin/addons/b15")
def admin_b15(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    wk = now_ms() - 7 * DAY
    c = lambda model: db.scalar(select(func.count()).select_from(model).where(model.at > wk)) or 0  # noqa: E731
    items = [("Expense Cards", "expenseCards", c(B15PayCard) + c(B15CardShare)), ("House Rules", "houseRules", c(B15RuleBook)),
             ("Place Note Drop", "placeNoteDrop", c(B15PlaceNote)), ("Countdown Together", "countdownTogether", c(B15Countdown)),
             ("Wake-up Buddy", "wakeUpBuddy", c(B15WakeCall)), ("Gratitude Round", "gratitudeRound", c(B15Appreciation))]
    return {"title": "Hush Extras · Batch 15", "module": "hush",
            "items": [{"name": n, "flag": f"addons.hush.{k}", "on": bool(on(db, None, f"addons.hush.{k}")), "week": w} for n, k, w in items]}
