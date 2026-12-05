"""L998 Match Vibes (features.matchVibes, OFF): fan conversation around a match. NO betting, odds, predictions for money or fantasy points: there is
nothing to stake, nothing to win, and the room always says "No betting". Adults only for writing (adult.need_adult).
Staff (content.read / content.write, audited):
  GET  /admin/match-vibes                       the matches
  PUT  /admin/match-vibes {items:[{id?, sport, home, away, startAt (ms), venue?}]}   the whole list
  POST /admin/match-vibes/{mid}/ban {userId, on}   keep a person out of one room (or let them back)
  DELETE /admin/match-vibes/{mid}/messages/{msg}   remove a message
People:
  GET  /matches                                  matches whose room is open or opens within 7 days, newest start last
  GET  /matches/{mid}/room?after=                the room: 404 unknown, 409 before it opens or after it closes. Opens 60 min before startAt, closes 6 h after.
                                                 Messages from people in a block with me (either way) or leaving/suspended are left out (town_common's rule).
  POST /matches/{mid}/side {side: home|away}     my supporter badge in this room
  POST /matches/{mid}/react {emoji}              one of REACTIONS, counted for the room; one per person per emoji per minute (429; KV matchreacted <mid>:<uid>:<n> {by, at})
  POST /matches/{mid}/messages {text}            1-300 characters, rate-limited (write_limit message), safety_words.look as Town text; refused when banned
Storage is KV (no migration): match <mid> {sport, home, away, startAt, venue}, matchreact <mid> {counts}, matchban <mid>:<uid> {by staff, at},
matchside <mid>:<uid> {by, side, at} and matchmsg <mid>:<msgid> {by, text, side, at}: erased with the person and given in their download."""
import re, secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .ratelimit import write_limit

router = APIRouter(tags=["glow"])
MATCH, REACT, BAN, SIDE, MSG, REACTED = "match", "matchreact", "matchban", "matchside", "matchmsg", "matchreacted"
OPEN_BEFORE, OPEN_AFTER, SOON, SHOWN = 60 * 60_000, 6 * 3600_000, 7 * 86_400_000, 200
REACTIONS = ("🔥", "👏", "😮", "😢", "🎉", "💪")
SPORTS = ("cricket", "football", "kabaddi", "hockey", "badminton", "tennis", "chess", "other")
NO_BETTING = "No betting. No odds, no money predictions, no fantasy points: just fans talking."
BETTING = re.compile(r"\b(betting|satta|sattebaaz|bookie|fantasy\s*points|bet365|dream\s*11)\b", re.I)
AGE = "Match Vibes rooms are for people 18 and over"


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "matchVibes"): raise HTTPException(403, "Match Vibes is turned off")

def _match(db: Session, mid: str) -> dict:
    r = db.get(M.KV, (MATCH, mid[:24]))
    if not r or not isinstance(r.value, dict): raise HTTPException(404, "Match not found")
    return {"id": r.key, **r.value}

def window(m: dict) -> tuple[int, int]: return int(m["startAt"]) - OPEN_BEFORE, int(m["startAt"]) + OPEN_AFTER

def state(m: dict, now: int | None = None) -> str:
    now = now or M.now_ms(); a, b = window(m)
    return "soon" if now < a else "open" if now <= b else "closed"

def _open(db: Session, mid: str) -> dict:
    m = _match(db, mid); s = state(m)
    if s != "open": raise HTTPException(409, "The room opens an hour before the match" if s == "soon" else "This room is closed")
    return m

def _writer(db: Session, u: M.User, mid: str) -> dict:
    from .adult import need_adult
    _on(db, u); need_adult(u, AGE); m = _open(db, mid)
    if db.get(M.KV, (BAN, f"{m['id']}:{u.id}")): raise HTTPException(403, "You can't write in this room")
    return m

def _json(m: dict) -> dict:
    a, b = window(m)
    return {**{k: m.get(k) for k in ("id", "sport", "home", "away", "startAt", "venue")}, "opensAt": a, "closesAt": b, "state": state(m), "noBetting": NO_BETTING}


# ---- staff
class MatchIn(BaseModel):
    id: str | None = Field(default=None, max_length=24); sport: str = Field(max_length=20)
    home: str = Field(min_length=2, max_length=60); away: str = Field(min_length=2, max_length=60); startAt: int = Field(gt=0); venue: str = Field(default="", max_length=80)
class MatchesIn(BaseModel): items: list[MatchIn] = Field(max_length=300)

@router.get("/admin/match-vibes")
def admin_list(_: M.User = Depends(perm("content.read")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == MATCH)).all()
    return {"items": sorted([_json({"id": r.key, **r.value}) for r in rows if isinstance(r.value, dict)], key=lambda m: m["startAt"])}

@router.put("/admin/match-vibes")
def admin_save(b: MatchesIn, staff: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    keep = set()
    for x in b.items:
        if x.sport not in SPORTS: raise HTTPException(400, f"Sport is one of {', '.join(SPORTS)}")
        if x.home.strip().lower() == x.away.strip().lower(): raise HTTPException(400, "Two different teams")
        mid = x.id if x.id and db.get(M.KV, (MATCH, x.id)) else "mt_" + secrets.token_hex(5); keep.add(mid)
        db.merge(M.KV(ns=MATCH, key=mid, value={"sport": x.sport, "home": x.home.strip(), "away": x.away.strip(), "startAt": x.startAt, "venue": x.venue.strip()}))
    for r in db.scalars(select(M.KV).where(M.KV.ns == MATCH)).all():
        if r.key not in keep:          # a match taken off the list goes with its room
            for ns in (SIDE, MSG, BAN, REACTED): db.query(M.KV).filter(M.KV.ns == ns, M.KV.key.startswith(f"{r.key}:", autoescape=True)).delete(synchronize_session=False)
            if (x := db.get(M.KV, (REACT, r.key))): db.delete(x)
            db.delete(r)
    audit(db, staff.handle, "match_vibes.save", f"{len(keep)} matches"); db.commit()
    return admin_list(staff, db)

class BanIn(BaseModel): userId: str = Field(min_length=3, max_length=40); on: bool = True

@router.post("/admin/match-vibes/{mid}/ban")
def admin_ban(mid: str, b: BanIn, staff: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    m = _match(db, mid); k = f"{m['id']}:{b.userId}"
    if b.on: db.merge(M.KV(ns=BAN, key=k, value={"staff": staff.handle, "at": M.now_ms()}))
    elif (r := db.get(M.KV, (BAN, k))): db.delete(r)
    audit(db, staff.handle, "match_vibes.ban" if b.on else "match_vibes.unban", k); db.commit(); return {"ok": True}

@router.delete("/admin/match-vibes/{mid}/messages/{msg}")
def admin_remove(mid: str, msg: str, staff: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (MSG, f"{mid[:24]}:{msg[:20]}"))
    if not r: raise HTTPException(404, "Message not found")
    db.delete(r); audit(db, staff.handle, "match_vibes.message_delete", f"{mid} {msg}"); db.commit(); return {"ok": True}


# ---- people
@router.get("/matches")
def matches(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); now = M.now_ms()
    rows = [{"id": r.key, **r.value} for r in db.scalars(select(M.KV).where(M.KV.ns == MATCH)).all() if isinstance(r.value, dict)]
    out = [_json(m) for m in rows if state(m, now) == "open" or (state(m, now) == "soon" and window(m)[0] - now <= SOON)]
    return {"items": sorted(out, key=lambda m: m["startAt"])[:50], "noBetting": NO_BETTING}


@router.get("/matches/{mid}/room")
def room(mid: str, after: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); m = _open(db, mid)
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == MSG, M.KV.key.startswith(f"{m['id']}:", autoescape=True))).all() if isinstance(r.value, dict) and (r.value.get("at") or 0) > after]
    rows = sorted(rows, key=lambda r: r.value.get("at") or 0)[-SHOWN:]
    from .v2common import blocked_with
    from .leaving import gone_for
    ids = {r.value.get("by") for r in rows} - {None}
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    away = blocked_with(db, u.id, ids) | {i for i in ids if gone_for(u, people.get(i))}
    sides = {"home": 0, "away": 0}
    for r in db.scalars(select(M.KV).where(M.KV.ns == SIDE, M.KV.key.startswith(f"{m['id']}:", autoescape=True))).all():
        if isinstance(r.value, dict) and r.value.get("side") in sides: sides[r.value["side"]] += 1
    mine = db.get(M.KV, (SIDE, f"{m['id']}:{u.id}")); rx = db.get(M.KV, (REACT, m["id"]))
    msgs = [{"id": r.key.split(":", 1)[1], "text": r.value.get("text"), "at": r.value.get("at"), "side": r.value.get("side"), "mine": r.value.get("by") == u.id,
             "user": {"id": p.id, "name": p.name, "hue": p.hue} if (p := people.get(r.value.get("by"))) else None} for r in rows if r.value.get("by") not in away]
    return {"match": _json(m), "sides": sides, "mySide": (mine.value or {}).get("side") if mine else None,
            "reactions": {e: int(((rx.value or {}).get("counts") or {}).get(e, 0)) for e in REACTIONS} if rx else {e: 0 for e in REACTIONS},
            "messages": msgs, "canWrite": not db.get(M.KV, (BAN, f"{m['id']}:{u.id}"))}


class SideIn(BaseModel): side: str = Field(pattern=r"^(home|away)$")

@router.post("/matches/{mid}/side")
def pick_side(mid: str, b: SideIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    m = _writer(db, u, mid)
    db.merge(M.KV(ns=SIDE, key=f"{m['id']}:{u.id}", value={"by": u.id, "side": b.side, "at": M.now_ms()})); db.commit()
    return {"side": b.side, "team": m[b.side]}


class ReactIn(BaseModel): emoji: str = Field(max_length=8)

@router.post("/matches/{mid}/react")
def react(mid: str, b: ReactIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    m = _writer(db, u, mid)
    if b.emoji not in REACTIONS: raise HTTPException(400, "Pick one of the room's reactions")
    k = f"{m['id']}:{u.id}:{REACTIONS.index(b.emoji)}"; now = M.now_ms(); last = db.get(M.KV, (REACTED, k), with_for_update=True)
    if last and isinstance(last.value, dict) and now - int(last.value.get("at") or 0) < 60_000: raise HTTPException(429, "One of each reaction a minute")
    db.merge(M.KV(ns=REACTED, key=k, value={"by": u.id, "at": now}))
    r = db.get(M.KV, (REACT, m["id"]), with_for_update=True); counts = dict(((r.value or {}).get("counts") or {}) if r else {})
    counts[b.emoji] = int(counts.get(b.emoji, 0)) + 1
    db.merge(M.KV(ns=REACT, key=m["id"], value={"counts": counts})); db.commit()
    return {"emoji": b.emoji, "count": counts[b.emoji]}


class MsgIn(BaseModel): text: str = Field(min_length=1, max_length=300)

@router.post("/matches/{mid}/messages")
def say(mid: str, b: MsgIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    m = _writer(db, u, mid); text = b.text.strip()
    if not text: raise HTTPException(400, "Write something first")
    if BETTING.search(text): raise HTTPException(400, "No betting talk in Match Vibes")
    side = db.get(M.KV, (SIDE, f"{m['id']}:{u.id}")); now = M.now_ms(); msg = "m" + secrets.token_hex(6)
    db.add(M.KV(ns=MSG, key=f"{m['id']}:{msg}", value={"by": u.id, "text": text, "side": (side.value or {}).get("side") if side else None, "at": now}))
    from . import safety_words
    safety_words.look(db, u, "hush", text, f"match:{m['id']}:{msg}")      # as a public Hood's text (town_board)
    db.commit()
    return {"id": msg, "text": text, "at": now, "mine": True}
