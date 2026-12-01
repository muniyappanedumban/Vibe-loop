"""R78 (owner, resumed 2 Dec: "give admin control, don't ask") — competitions, badges and the Gaming Passport, server side. vibeloop2.
Everything is OFF until the admin switches it on: features.competitions, features.gamingPassport. Wallet cash is NOT here (legal check).

Competitions (single elimination, solo or team):
  staff (perm config, reason + audit):  POST /admin/competitions {game, title, kind, teamMin, teamMax, entryMax, startsAt, adultsOnly}
                                        POST /admin/competitions/{id}/{open|start|cancel} {reason}
  people:  GET /competitions · GET /competitions/{id} (bracket) · POST /competitions/{id}/entries {name?} (solo: yourself; team: you are
           captain) · POST /competitions/{id}/entries/{eid}/join (a team member, up to teamMax) · DELETE /competitions/{id}/entries/mine
Every match is a normal JUDGED game session (chat_games + vibeloop6's game_rules, conv_id "comp:<id>"); the server's signed result is the
ONLY source of a win (chat_games calls on_result). A team plays through its captain. A bye advances on its own. The final's winner gets a
verified badge "comp_winner" (ref = the competition), every finisher "comp_player".
Fairness: never across a block inside one match; adultsOnly competitions refuse minors; a teens-only one (adultsOnly false) refuses adults.
Badges: granted only by the server (competition results) or staff (POST /admin/badges, reason, audited); never by the person.
Gaming Passport: GET /me/passport · GET /users/{id}/passport — games won/played in competitions, badges; the person chooses
public | friends | private (PUT /me/passport {visibility}); contact details are never part of it."""
import secrets
from typing import Literal
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, BigInteger, Boolean, ForeignKey, Index, Integer, String, UniqueConstraint, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .config_resolver import BASE
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["competitions"])
STAFF = perm("config")
BASE["features"].setdefault("competitions", False)
BASE["features"].setdefault("gamingPassport", False)   # one name with vibeloop5's r78_rewards KEYS
PREFIX = "comp:"


class Competition(Base):
    __tablename__ = "competitions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("cmp"))
    game: Mapped[str] = mapped_column(String(30)); title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(6), default="solo")                       # solo | team
    team_min: Mapped[int] = mapped_column(Integer, default=1); team_max: Mapped[int] = mapped_column(Integer, default=1)
    entry_max: Mapped[int] = mapped_column(Integer, default=64); adults_only: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(10), default="draft")                    # draft | open | running | done | cancelled
    starts_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    bracket: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by: Mapped[str] = mapped_column(String(40)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_competitions_status_at", "status", "at"),)


class CompetitionEntry(Base):
    __tablename__ = "competition_entries"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("cen"))
    competition_id: Mapped[str] = mapped_column(ForeignKey("competitions.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60)); captain_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    members: Mapped[list] = mapped_column(JSON, default=list); status: Mapped[str] = mapped_column(String(10), default="in")   # in | out | won
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("competition_id", "captain_id", name="uq_competition_entries_captain"),)


class CompetitionMatch(Base):
    __tablename__ = "competition_matches"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("cmt"))
    competition_id: Mapped[str] = mapped_column(ForeignKey("competitions.id", ondelete="CASCADE"), index=True)
    round: Mapped[int] = mapped_column(Integer); slot: Mapped[int] = mapped_column(Integer)
    a_entry: Mapped[str | None] = mapped_column(String(40), nullable=True); b_entry: Mapped[str | None] = mapped_column(String(40), nullable=True)
    session_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    winner_entry: Mapped[str | None] = mapped_column(String(40), nullable=True); result_sig: Mapped[str | None] = mapped_column(String(128), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("competition_id", "round", "slot", name="uq_competition_matches_slot"),)


class Badge(Base):
    __tablename__ = "badges"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("bdg"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(40)); source: Mapped[str] = mapped_column(String(12))    # competition | staff
    ref: Mapped[str] = mapped_column(String(60), default=""); verified_by: Mapped[str] = mapped_column(String(60))
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("user_id", "code", "ref", name="uq_badges_user_code_ref"),)


# ---------------------------------------------------------------- helpers
def _on(db: Session, u: M.User, flag: str = "competitions"):
    from .realtime import feature
    on = feature(db, u, "competitions") if flag == "competitions" else feature(db, u, "gamingPassport")   # literal names (switch scan)
    if not on: raise HTTPException(404, "Not available")


def _reason(b: dict) -> str:
    r = str((b or {}).get("reason") or "").strip()
    if not 5 <= len(r) <= 300: raise HTTPException(422, "A reason (5–300 characters) is required")
    return r


def _band_ok(c: Competition, u: M.User) -> bool:
    from .adult import is_minor, is_known_adult
    return is_known_adult(u) if c.adults_only else is_minor(u)


def comp_json(db: Session, c: Competition, me: M.User | None = None) -> dict:
    n = db.scalar(select(func.count()).select_from(CompetitionEntry).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.status != "out")) or 0
    mine = db.scalar(select(CompetitionEntry.id).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.captain_id == (me.id if me else "-")))
    return {"id": c.id, "game": c.game, "title": c.title, "kind": c.kind, "teamMin": c.team_min, "teamMax": c.team_max, "entryMax": c.entry_max,
            "adultsOnly": c.adults_only, "status": c.status, "startsAt": c.starts_at, "entries": n, "myEntry": mine}


def _grant(db: Session, uid: str, code: str, ref: str, source: str, by: str):
    if not db.scalar(select(Badge.id).where(Badge.user_id == uid, Badge.code == code, Badge.ref == ref)):
        db.add(Badge(user_id=uid, code=code, source=source, ref=ref, verified_by=by))


# ---------------------------------------------------------------- staff
class CompIn(BaseModel):
    game: str = Field(min_length=2, max_length=30); title: str = Field(min_length=3, max_length=120)
    kind: Literal["solo", "team"] = "solo"; teamMin: int = Field(default=1, ge=1, le=200); teamMax: int = Field(default=1, ge=1, le=200)
    entryMax: int = Field(default=64, ge=2, le=1024); startsAt: int | None = Field(default=None, ge=0); adultsOnly: bool = True
    reason: str = Field(min_length=5, max_length=300)


@router.post("/admin/competitions")
def create(b: CompIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import chat_games as G
    if b.game not in G.REG or not G.judged(b.game): raise HTTPException(422, "Pick a game the server judges (chess, ludo, mokshapatam, carrom)")
    if b.kind == "solo" and (b.teamMin, b.teamMax) != (1, 1): raise HTTPException(422, "A solo competition has teams of one")
    if b.teamMin > b.teamMax: raise HTTPException(422, "teamMin is more than teamMax")
    c = Competition(game=b.game, title=" ".join(b.title.split()), kind=b.kind, team_min=b.teamMin, team_max=b.teamMax, entry_max=b.entryMax,
                    starts_at=b.startsAt, adults_only=b.adultsOnly, created_by=a.handle)
    db.add(c); db.flush(); audit(db, a.handle, "competition.create", f"{c.id} {b.reason}"[:300]); db.commit(); return comp_json(db, c)


@router.post("/admin/competitions/{cid}/{action}")
def act(cid: str, action: str, b: dict = Body(default={}), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if action not in ("open", "start", "cancel"): raise HTTPException(404, "Unknown action")
    reason = _reason(b); c = db.get(Competition, cid, with_for_update=True)
    if not c: raise HTTPException(404, "Competition not found")
    allowed = {"open": ("draft",), "start": ("open",), "cancel": ("draft", "open", "running")}[action]
    if c.status not in allowed: raise HTTPException(409, f"Can't {action} a competition that is {c.status}")
    if action == "start": _seed(db, c)
    else: c.status = "open" if action == "open" else "cancelled"
    audit(db, a.handle, f"competition.{action}", f"{c.id} {reason}"[:300]); db.commit(); return comp_json(db, c)


def _seed(db: Session, c: Competition):
    """Single elimination. Entries shuffled with the server's RNG; the bracket is padded with byes to a power of two."""
    entries = [e for e in db.scalars(select(CompetitionEntry).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.status == "in"))
               if len(e.members or []) >= c.team_min]
    if len(entries) < 2: raise HTTPException(409, "At least 2 complete entries are needed")
    rng = secrets.SystemRandom(); rng.shuffle(entries)
    size = 1
    while size < len(entries): size *= 2
    seats = [e.id for e in entries] + [None] * (size - len(entries))
    c.status = "running"; c.bracket = {"size": size, "rounds": size.bit_length() - 1}
    for slot in range(size // 2):
        m = CompetitionMatch(competition_id=c.id, round=1, slot=slot, a_entry=seats[slot * 2], b_entry=seats[slot * 2 + 1])
        db.add(m); db.flush(); _begin(db, c, m)


def _begin(db: Session, c: Competition, m: CompetitionMatch):
    """A match with both sides becomes a judged session; one side alone (a bye) advances at once."""
    from . import chat_games as G
    if m.a_entry and m.b_entry:
        a, b = db.get(CompetitionEntry, m.a_entry), db.get(CompetitionEntry, m.b_entry)
        players = [a.captain_id, b.captain_id]
        g = M.GameSession(conv_id=f"{PREFIX}{c.id}:{m.id}"[:40], game=c.game, players=players, state=G.new_state(c.game, players), turn=players[0],
                          created_by=players[0], expires_at=M.now_ms() + 7 * 86_400_000)
        db.add(g); db.flush(); m.session_id = g.id
    elif m.a_entry or m.b_entry: _advance(db, c, m, m.a_entry or m.b_entry, "bye")


def _advance(db: Session, c: Competition, m: CompetitionMatch, winner: str, sig: str):
    m.winner_entry, m.result_sig = winner, sig
    loser = m.b_entry if winner == m.a_entry else m.a_entry
    if loser and (le := db.get(CompetitionEntry, loser)): le.status = "out"; [_grant(db, x, "comp_player", c.id, "competition", "server") for x in le.members or []]
    rounds = int((c.bracket or {}).get("rounds", 1))
    if m.round >= rounds:                                                   # the final
        we = db.get(CompetitionEntry, winner); we.status = "won"; c.status = "done"
        for x in we.members or []: _grant(db, x, "comp_winner", c.id, "competition", "server"); _grant(db, x, "comp_player", c.id, "competition", "server")
        return
    nxt = db.scalar(select(CompetitionMatch).where(CompetitionMatch.competition_id == c.id, CompetitionMatch.round == m.round + 1,
                                                    CompetitionMatch.slot == m.slot // 2).with_for_update())
    if not nxt:
        nxt = CompetitionMatch(competition_id=c.id, round=m.round + 1, slot=m.slot // 2); db.add(nxt); db.flush()
    if m.slot % 2 == 0: nxt.a_entry = winner
    else: nxt.b_entry = winner
    sib = db.scalar(select(CompetitionMatch).where(CompetitionMatch.competition_id == c.id, CompetitionMatch.round == m.round, CompetitionMatch.slot == m.slot ^ 1))
    if nxt.a_entry and nxt.b_entry: _begin(db, c, nxt)
    elif sib is None or (sib.winner_entry is None and not sib.a_entry and not sib.b_entry): _begin(db, c, nxt)   # the other side is empty: a bye


def on_result(db: Session, g: M.GameSession):
    """chat_games calls this when a judged session in a competition ends. The signed result decides; a draw replays the match."""
    if not g.conv_id.startswith(PREFIX): return
    cid, _, mid = g.conv_id[len(PREFIX):].partition(":")
    c = db.get(Competition, cid, with_for_update=True); m = db.get(CompetitionMatch, mid, with_for_update=True)
    if not c or not m or c.status != "running" or m.winner_entry or m.session_id != g.id: return
    res = (g.state or {}).get("result") or {}
    a, b = db.get(CompetitionEntry, m.a_entry), db.get(CompetitionEntry, m.b_entry)
    w = res.get("winner")
    if w == a.captain_id: _advance(db, c, m, a.id, res.get("sig") or "")
    elif w == b.captain_id: _advance(db, c, m, b.id, res.get("sig") or "")
    else: m.session_id = None; _begin(db, c, m)                              # a draw: the two play again


# ---------------------------------------------------------------- people
@router.get("/competitions")
def listing(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    rows = db.scalars(select(Competition).where(Competition.status.in_(("open", "running", "done"))).order_by(Competition.at.desc()).limit(50)).all()
    return {"items": [comp_json(db, c, u) for c in rows if _band_ok(c, u)]}


@router.get("/competitions/{cid}")
def one(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = db.get(Competition, cid)
    if not c or c.status == "draft" or not _band_ok(c, u): raise HTTPException(404, "Competition not found")
    ms = db.scalars(select(CompetitionMatch).where(CompetitionMatch.competition_id == c.id).order_by(CompetitionMatch.round, CompetitionMatch.slot)).all()
    names = {e.id: e.name for e in db.scalars(select(CompetitionEntry).where(CompetitionEntry.competition_id == c.id))}
    return {**comp_json(db, c, u), "matches": [{"round": m.round, "slot": m.slot, "a": names.get(m.a_entry), "b": names.get(m.b_entry),
                                                "winner": names.get(m.winner_entry), "sessionId": m.session_id if u.id in _players(db, m) else None} for m in ms]}


def _players(db: Session, m: CompetitionMatch) -> set:
    out = set()
    for e in (m.a_entry, m.b_entry):
        if e and (x := db.get(CompetitionEntry, e)): out.add(x.captain_id)
    return out


class EntryIn(BaseModel): name: str | None = Field(default=None, min_length=2, max_length=60)


@router.post("/competitions/{cid}/entries")
def enter(cid: str, b: EntryIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    c = db.get(Competition, cid, with_for_update=True)
    if not c or c.status != "open" or not _band_ok(c, u): raise HTTPException(404, "Competition not found")
    if db.scalar(select(func.count()).select_from(CompetitionEntry).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.status == "in")) >= c.entry_max:
        raise HTTPException(409, "This competition is full")
    if _member_of(db, c.id, u.id): raise HTTPException(409, "You're already in this competition")
    name = " ".join((b.name or u.handle).split()) if c.kind == "team" else u.handle
    e = CompetitionEntry(competition_id=c.id, name=name[:60], captain_id=u.id, members=[u.id]); db.add(e); db.commit()
    return {"id": e.id, "name": e.name, "members": len(e.members)}


def _member_of(db: Session, cid: str, uid: str) -> CompetitionEntry | None:
    return next((e for e in db.scalars(select(CompetitionEntry).where(CompetitionEntry.competition_id == cid, CompetitionEntry.status == "in")) if uid in (e.members or [])), None)


@router.post("/competitions/{cid}/entries/{eid}/join")
def join(cid: str, eid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .v2common import blocked_between
    c = db.get(Competition, cid); e = db.get(CompetitionEntry, eid, with_for_update=True)
    if not c or c.status != "open" or c.kind != "team" or not e or e.competition_id != c.id or not _band_ok(c, u): raise HTTPException(404, "Team not found")
    if _member_of(db, c.id, u.id): raise HTTPException(409, "You're already in this competition")
    if len(e.members or []) >= c.team_max: raise HTTPException(409, "This team is full")
    if any(blocked_between(db, u.id, x) for x in e.members or []): raise HTTPException(404, "Team not found")
    e.members = [*(e.members or []), u.id]; db.commit(); return {"id": e.id, "members": len(e.members)}


@router.delete("/competitions/{cid}/entries/mine")
def leave(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Competition, cid)
    if not c or c.status != "open": raise HTTPException(409, "You can leave only before it starts")
    e = _member_of(db, cid, u.id)
    if not e: raise HTTPException(404, "You're not in this competition")
    if e.captain_id == u.id: db.delete(e)
    else: e.members = [x for x in e.members if x != u.id]
    db.commit(); return {"ok": True}


# ---------------------------------------------------------------- badges + passport
class BadgeIn(BaseModel): userId: str = Field(max_length=40); code: str = Field(pattern=r"^[a-z][a-z0-9_]{2,39}$"); ref: str = Field(default="", max_length=60); reason: str = Field(min_length=5, max_length=300)


@router.post("/admin/badges")
def staff_badge(b: BadgeIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not db.get(M.User, b.userId): raise HTTPException(404, "User not found")
    _grant(db, b.userId, b.code, b.ref, "staff", a.handle); audit(db, a.handle, "badge.grant", f"{b.userId} {b.code} {b.reason}"[:300]); db.commit()
    return {"ok": True}


def passport(db: Session, uid: str) -> dict:
    """From the person's own badges only (indexed by user): bounded at any scale."""
    bs = db.scalars(select(Badge).where(Badge.user_id == uid).order_by(Badge.at.desc()).limit(200)).all()
    return {"badges": [{"code": x.code, "ref": x.ref, "source": x.source, "verified": True, "at": x.at} for x in bs],
            "competitions": {"finished": len({x.ref for x in bs if x.code == "comp_player"}), "won": len({x.ref for x in bs if x.code == "comp_winner"})}}


VIS = ("public", "friends", "private")


@router.get("/me/passport")
def my_passport(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "passport")
    return {**passport(db, u.id), "visibility": ((u.settings or {}).get("passport") or {}).get("visibility", "private")}


class VisIn(BaseModel): visibility: Literal["public", "friends", "private"]


@router.put("/me/passport")
def set_visibility(b: VisIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "passport")
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = dict(u.settings or {}); s["passport"] = {**(s.get("passport") or {}), "visibility": b.visibility}; u.settings = s; db.commit()
    return {"visibility": b.visibility}


@router.get("/users/{uid}/passport")
def their_passport(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "passport")
    from .leaving import gone_for
    from .v2common import are_friends
    t = db.get(M.User, uid)
    if not t or t.suspended or gone_for(u, t): raise HTTPException(404, "Not found")
    vis = ((t.settings or {}).get("passport") or {}).get("visibility", "private")
    if t.id != u.id and not (vis == "public" or (vis == "friends" and are_friends(db, u.id, t.id))): raise HTTPException(404, "Not found")
    return passport(db, t.id)
