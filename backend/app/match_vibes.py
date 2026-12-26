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
matchside <mid>:<uid> {by, side, at} and matchmsg <mid>:<msgid> {by, text, side, at}: erased with the person (erase_extra: matchmsg BY_OWNER by,
matchside and matchreacted BY_PERSON) and given in their download (matchreacted is not). A room keeps its newest 500 messages, shows 200, and its
messages go a day after it closes (swept when the match list is read). Betting words are found by betting(): look-alikes mapped, whole words only."""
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
REACTIONS = ("flame", "heart", "star", "bolt", "trophy", "smile")      # R135 no emojis: names of our own icons (components/Icon)
SPORTS = ("cricket", "football", "kabaddi", "hockey", "badminton", "tennis", "chess", "other")
NO_BETTING = "No betting. No odds, no money predictions, no fantasy points: just fans talking."
LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
CLOSED_KEEP, MOST = 86_400_000, 500     # a closed room's messages go a day after it closes; a room keeps its newest 500


def _squash(w: str) -> str: return re.sub(r"(.)\1+", r"\1", w)

def _words(text: str) -> list[str]:
    """Lower case, look-alikes mapped (0→o 1→i 3→e 4→a 5→s 7→t @→a $→s), everything but letters and spaces dropped; then repeats collapsed per word."""
    return [_squash(w) for w in re.sub(r"[^a-z\s]", "", text.lower().translate(LEET)).split()]

# Whole words only: "bet" refuses "I bet", never "alphabet", "better", "between", "abet"; "stakeholder", "oddly" pass.
# Accepted on purpose (refused though harmless): "at stake", "against all odds", "fantasy" in any sense: the room is for fans, not stakes.
ROOTS = {_squash(w) for w in ("bet", "bets", "betting", "bettor", "odds", "satta", "sattebaaz", "bookie", "bookies", "stake", "stakes", "fantasy",
                              "dreamii", "dreameleven", "betes")}      # dream11 → dreamii, bet365 → bet3(6)5 → betes

# Betting words in Indian scripts, matched on the raw lower-cased text before anything is stripped (Hindi/Marathi, Tamil, Telugu, Kannada,
# Malayalam, Bengali, Gujarati, Punjabi, Urdu): satta / sattebaazi / jua (gambling) / daav (wager) / bet.
NATIVE = ("सट्टा", "सट्टे", "सट्टेबाज", "जुआ", "दांव", "दाँव", "சூதாட்ட", "சூது", "பந்தய", "బెట్టింగ్", "జూదం", "ಬೆಟ್ಟಿಂಗ್", "ಜೂಜು", "ചൂതാട്ട", "ബെറ്റിംഗ്",
          "জুয়া", "সাট্টা", "સટ્ટો", "જુગાર", "ਸੱਟਾ", "ਜੂਆ", "سٹہ", "جوا")

def betting(text: str) -> bool:
    """Pure. Each word, each two neighbours joined, and every run of one- and two-letter words joined (alone and onto the word before): "b e t t i n g", "dream 1 1", "dream 11"."""
    low = (text or "").lower()
    if any(n in low for n in NATIVE): return True
    ws = _words(text); cands = set(ws) | {_squash(a + b) for a, b in zip(ws, ws[1:])}; i = 0      # and two words joined: "dream eleven"
    while i < len(ws):
        if len(ws[i]) > 2: i += 1; continue
        j = i
        while j < len(ws) and len(ws[j]) <= 2: j += 1
        run = "".join(ws[i:j]); cands.add(_squash(run))
        if i: cands.add(_squash(ws[i - 1] + run))
        i = j
    return bool(cands & ROOTS)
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

def _trim(db: Session, mid: str, keep: int = MOST) -> None:
    """A room keeps its newest `keep` messages: older ones go on write."""
    from .kvutil import kv_ms
    old = list(db.scalars(select(M.KV.key).where(M.KV.ns == MSG, M.KV.key.startswith(f"{mid}:", autoescape=True)).order_by(kv_ms("at").desc()).offset(keep)))
    if old: db.query(M.KV).filter(M.KV.ns == MSG, M.KV.key.in_(old)).delete(synchronize_session=False)

def stale(m: dict, now: int) -> bool: return now > window(m)[1] + CLOSED_KEEP and not m.get("swept")

def _sweep(db: Session, rows: list[dict], now: int) -> None:
    """Messages of a room closed more than a day ago go (lazily, when the list is read); the match is marked so this runs once."""
    for m in rows:
        if not stale(m, now): continue
        db.query(M.KV).filter(M.KV.ns == MSG, M.KV.key.startswith(f"{m['id']}:", autoescape=True)).delete(synchronize_session=False)
        if (r := db.get(M.KV, (MATCH, m["id"]))) and isinstance(r.value, dict): r.value = {**r.value, "swept": True}
    db.commit()

def _json(m: dict) -> dict:
    a, b = window(m)
    return {**{k: m.get(k) for k in ("id", "sport", "home", "away", "startAt", "venue")}, "states": m.get("states") or [], "opensAt": a, "closesAt": b, "state": state(m), "noBetting": NO_BETTING}


# ---- staff
class MatchIn(BaseModel):
    id: str | None = Field(default=None, max_length=24); sport: str = Field(max_length=20)
    home: str = Field(min_length=2, max_length=60); away: str = Field(min_length=2, max_length=60); startAt: int = Field(gt=0); venue: str = Field(default="", max_length=80)
    states: list[str] = Field(default_factory=list, max_length=6)       # next phase 49 (matchRooms, OFF): the teams' states, e.g. ["TN"] for a Chennai side
class MatchesIn(BaseModel): items: list[MatchIn] = Field(max_length=300)

@router.get("/admin/match-vibes")
def admin_list(_: M.User = Depends(perm("content.read")), db: Session = Depends(get_db)):
    _sweep(db, [{"id": r.key, **r.value} for r in db.scalars(select(M.KV).where(M.KV.ns == MATCH)).all() if isinstance(r.value, dict)], M.now_ms())
    rows = db.scalars(select(M.KV).where(M.KV.ns == MATCH)).all()
    return {"items": sorted([_json({"id": r.key, **r.value}) for r in rows if isinstance(r.value, dict)], key=lambda m: m["startAt"])}

@router.put("/admin/match-vibes")
def admin_save(b: MatchesIn, staff: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    keep = set()
    for x in b.items:
        if x.sport not in SPORTS: raise HTTPException(400, f"Sport is one of {', '.join(SPORTS)}")
        if x.home.strip().lower() == x.away.strip().lower(): raise HTTPException(400, "Two different teams")
        mid = x.id if x.id and db.get(M.KV, (MATCH, x.id)) else "mt_" + secrets.token_hex(5); keep.add(mid)
        db.merge(M.KV(ns=MATCH, key=mid, value={"sport": x.sport, "home": x.home.strip(), "away": x.away.strip(), "startAt": x.startAt, "venue": x.venue.strip(), "states": sorted({t.strip().upper()[:4] for t in x.states if t.strip()})}))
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

@router.get("/admin/match-vibes/{mid}/messages")
def admin_messages(mid: str, staff: M.User = Depends(perm("content.read")), db: Session = Depends(get_db)):
    """The room as its fans read it now, newest first, with who wrote each line: without it staff could not take one message out or keep somebody out."""
    from .kvutil import kv_ms
    m = _match(db, mid); of = lambda ns: M.KV.key.startswith(f"{m['id']}:", autoescape=True) & (M.KV.ns == ns)      # noqa: E731
    rows = db.scalars(select(M.KV).where(of(MSG)).order_by(kv_ms("at").desc()).limit(100)).all(); out = {k.partition(":")[2] for k in db.scalars(select(M.KV.key).where(of(BAN)))}
    who = dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_({r.value.get("by") or "" for r in rows} or {""}))).all())
    return {"items": [{"id": r.key.partition(":")[2], "by": r.value.get("by"), "handle": who.get(r.value.get("by")), "text": r.value.get("text"), "at": r.value.get("at"), "keptOut": r.value.get("by") in out} for r in rows]}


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
    _sweep(db, rows, now)
    out = [_json(m) for m in rows if state(m, now) == "open" or (state(m, now) == "soon" and window(m)[0] - now <= SOON)]
    from .realtime import feature
    st = (u.state or "").upper() if feature(db, u, "matchRooms") is True else ""      # next phase 49: my state's teams first, marked
    for m in out: m["myState"] = bool(st and st in m["states"])
    return {"items": sorted(out, key=lambda m: (not m["myState"], m["startAt"]))[:50], "noBetting": NO_BETTING}


@router.get("/matches/{mid}/room")
def room(mid: str, after: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); m = _open(db, mid)
    from .kvutil import kv_ms
    q = select(M.KV).where(M.KV.ns == MSG, M.KV.key.startswith(f"{m['id']}:", autoescape=True))
    if after: q = q.where(kv_ms("at") > after)
    rows = [r for r in db.scalars(q.order_by(kv_ms("at").desc()).limit(SHOWN)).all() if isinstance(r.value, dict)]
    rows.reverse()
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


class ReactIn(BaseModel): emoji: str = Field(max_length=12)      # an icon name from REACTIONS (the field keeps its name for older apps)

@router.post("/matches/{mid}/react")
def react(mid: str, b: ReactIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    m = _writer(db, u, mid)
    if b.emoji not in REACTIONS: raise HTTPException(400, "Pick one of the room's reactions")
    k = f"{m['id']}:{u.id}:{REACTIONS.index(b.emoji)}"; now = M.now_ms(); from .kvutil import kv_lock
    last = kv_lock(db, REACTED, k, {"by": u.id, "at": 0})      # inserted then locked: two first reactions at once can't both pass
    if isinstance(last.value, dict) and now - int(last.value.get("at") or 0) < 60_000: db.rollback(); raise HTTPException(429, "One of each reaction a minute")
    last.value = {"by": u.id, "at": now}
    r = kv_lock(db, REACT, m["id"], {"counts": {}}); counts = dict((r.value or {}).get("counts") or {})
    counts[b.emoji] = int(counts.get(b.emoji, 0)) + 1
    r.value = {"counts": counts}; db.commit()
    return {"emoji": b.emoji, "count": counts[b.emoji]}


class MsgIn(BaseModel): text: str = Field(min_length=1, max_length=300)

@router.post("/matches/{mid}/messages")
def say(mid: str, b: MsgIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    m = _writer(db, u, mid); text = b.text.strip()
    if not text: raise HTTPException(400, "Write something first")
    if betting(text): raise HTTPException(400, "No betting talk in Match Vibes")
    side = db.get(M.KV, (SIDE, f"{m['id']}:{u.id}")); now = M.now_ms(); msg = "m" + secrets.token_hex(6)
    db.add(M.KV(ns=MSG, key=f"{m['id']}:{msg}", value={"by": u.id, "text": text, "side": (side.value or {}).get("side") if side else None, "at": now}))
    from . import safety_words
    safety_words.look(db, u, "hush", text, f"match:{m['id']}:{msg}")      # as a public Hood's text (town_board)
    db.flush(); _trim(db, m["id"]); db.commit()
    return {"id": msg, "text": text, "at": now, "mine": True}
