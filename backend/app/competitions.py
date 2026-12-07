"""R78 (owner, resumed 2 Dec: "give admin control, don't ask") — competitions, badges and the Gaming Passport, server side. vibeloop2.
Everything is OFF until the admin switches it on: features.competitions, features.gamingPassport. Wallet cash is NOT here (legal check).

Competitions (single elimination, solo or team):
  staff (perm config, reason + audit):  POST /admin/competitions {game, title, kind, teamMin, teamMax, entryMax, startsAt, adultsOnly}
                                        POST /admin/competitions/{id}/{open|start|cancel} {reason}
                                        GET /admin/competitions · GET /admin/competitions/{id} (the matches with their entries' ids)
  people:  GET /competitions · GET /competitions/{id} (bracket; while a team competition is open, its teams) · POST /competitions/{id}/entries {name?} (solo: yourself; team: you are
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
GAMES = {"chess", "carrom", "badminton", "volleyball", "footballmatch"}     # games of skill only, where the server checks or plays every move. Ludo and Moksha Patam use dice: not for competitions until the owner's lawyer has answered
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
    name: Mapped[str] = mapped_column(String(60)); captain_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    members: Mapped[list] = mapped_column(JSON, default=list); status: Mapped[str] = mapped_column(String(10), default="in")   # in | out | won | gone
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
    if b.game not in GAMES or b.game not in G.REG or not (G.judged(b.game) or b.game in G.REFEREES): raise HTTPException(422, "Pick chess, carrom, badminton, volleyball or football match")
    if b.kind == "solo" and (b.teamMin, b.teamMax) != (1, 1): raise HTTPException(422, "A solo competition has teams of one")
    if b.teamMin > b.teamMax: raise HTTPException(422, "teamMin is more than teamMax")
    c = Competition(game=b.game, title=" ".join(b.title.split()), kind=b.kind, team_min=b.teamMin, team_max=b.teamMax, entry_max=b.entryMax,
                    starts_at=b.startsAt, adults_only=b.adultsOnly, created_by=a.handle)
    db.add(c); db.flush(); audit(db, a.handle, "competition.create", f"{c.id} {b.reason}"[:300]); db.commit(); return comp_json(db, c)


@router.get("/admin/competitions")
def staff_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {"items": [comp_json(db, c) for c in db.scalars(select(Competition).order_by(Competition.at.desc()).limit(100))]}


@router.get("/admin/competitions/{cid}")
def staff_one(cid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    c = db.get(Competition, cid)
    if not c: raise HTTPException(404, "Competition not found")
    es = {e.id: e for e in db.scalars(select(CompetitionEntry).where(CompetitionEntry.competition_id == c.id))}
    side = lambda i: {"id": i, "name": es[i].name} if i in es else None   # noqa: E731
    ms = db.scalars(select(CompetitionMatch).where(CompetitionMatch.competition_id == c.id).order_by(CompetitionMatch.round, CompetitionMatch.slot))
    return {**comp_json(db, c), "matches": [{"id": m.id, "round": m.round, "slot": m.slot, "a": side(m.a_entry), "b": side(m.b_entry), "winner": side(m.winner_entry),
                                             "state": "decided" if m.winner_entry else m.result_sig or ("playing" if m.session_id else "waiting")} for m in ms]}


@router.post("/admin/competitions/{cid}/{action}")
def act(cid: str, action: str, b: dict = Body(default={}), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if action not in ("open", "start", "cancel"): raise HTTPException(404, "Unknown action")
    reason = _reason(b); c = db.get(Competition, cid, with_for_update=True)
    if not c: raise HTTPException(404, "Competition not found")
    allowed = {"open": ("draft",), "start": ("open",), "cancel": ("draft", "open", "running")}[action]
    if c.status not in allowed: raise HTTPException(409, f"Can't {action} a competition that is {c.status}")
    if action != "cancel" and c.game not in GAMES: raise HTTPException(409, "This game can't be played as a competition any more: cancel it")
    if action == "start": _seed(db, c)
    else: c.status = "open" if action == "open" else "cancelled"
    audit(db, a.handle, f"competition.{action}", f"{c.id} {reason}"[:300]); db.commit(); return comp_json(db, c)


EMPTY, STAFF_SIG = "empty", "needs_staff"   # result_sig markers: a slot nobody reached / a pairing staff must decide (a block between the two)


def _blocks(db: Session, entries: list) -> set:
    """Every block between entrants, read once (not per pair per draw)."""
    from sqlalchemy import Text, cast  # noqa: F401
    ids = list({x for e in entries for x in (e.members or [e.captain_id])}) or [""]
    rows = db.execute(select(M.Edge.user_id, M.Edge.target).where(M.Edge.kind == "block", M.Edge.user_id.in_(ids), M.Edge.target.in_(ids))).all()
    return {(a, b) for a, b in rows} | {(b, a) for a, b in rows}


def _blocked_pair(db: Session, a: "CompetitionEntry | None", b: "CompetitionEntry | None", blocks: set | None = None) -> bool:
    if not a or not b: return False
    bl = blocks if blocks is not None else _blocks(db, [a, b])
    return any((x, y) in bl for x in (a.members or [a.captain_id]) for y in (b.members or [b.captain_id]))


def _seed(db: Session, c: Competition):
    """Single elimination. EVERY round and slot is created now; byes come only from round-1 seats. Round 1 is drawn with the server's RNG
    so that no two blocked people meet (up to 200 draws); later rounds can still bring two blocked people together: that match waits for staff."""
    entries = [e for e in db.scalars(select(CompetitionEntry).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.status == "in"))
               if len(e.members or []) >= c.team_min]
    if len(entries) < 2: raise HTTPException(409, "At least 2 complete entries are needed")
    size = 1
    while size < len(entries): size *= 2
    rng = secrets.SystemRandom(); seats = None; blocks = _blocks(db, entries); byes = size - len(entries)
    for _ in range(200):
        rng.shuffle(entries); it = iter(entries)
        pairs = [(next(it), None) if i < byes else (next(it), next(it)) for i in range(size // 2)]   # at most one empty seat per pair: byes spread out
        rng.shuffle(pairs)
        if not any(_blocked_pair(db, x, y, blocks) for x, y in pairs): seats = [s for p in pairs for s in p]; break
    if seats is None: raise HTTPException(409, "No draw keeps people who blocked each other apart; remove an entry or decide by hand")
    rounds = size.bit_length() - 1
    c.status = "running"; c.bracket = {"size": size, "rounds": rounds}
    for r in range(1, rounds + 1):
        for slot in range(size >> r): db.add(CompetitionMatch(competition_id=c.id, round=r, slot=slot))
    db.flush()
    for slot in range(size // 2):
        m = _match(db, c.id, 1, slot); m.a_entry = seats[slot * 2].id if seats[slot * 2] else None; m.b_entry = seats[slot * 2 + 1].id if seats[slot * 2 + 1] else None
    db.flush()
    for slot in range(size // 2): _settle(db, c, _match(db, c.id, 1, slot))


def _match(db: Session, cid: str, r: int, slot: int, lock: bool = False) -> "CompetitionMatch":
    q = select(CompetitionMatch).where(CompetitionMatch.competition_id == cid, CompetitionMatch.round == r, CompetitionMatch.slot == slot)
    return db.scalar(q.with_for_update() if lock else q)


def _decided(m: "CompetitionMatch") -> bool: return bool(m.winner_entry) or m.result_sig == EMPTY


def _entry(db: Session, eid: str | None) -> "CompetitionEntry | None":
    e = db.get(CompetitionEntry, eid) if eid else None
    return e if e and e.status != "gone" else None


def _settle(db: Session, c: Competition, m: "CompetitionMatch"):
    """Called once both feeders of m are decided (or m is in round 1): both sides → a judged game (or staff, across a block);
    one side → it goes through (a bye or a walkover); no side → the slot is empty and that is passed on."""
    from . import chat_games as G
    a, b = _entry(db, m.a_entry), _entry(db, m.b_entry)
    if a and b:
        if _blocked_pair(db, a, b): m.result_sig = STAFF_SIG; return
        players = [a.captain_id, b.captain_id]
        g = M.GameSession(conv_id=f"{PREFIX}{c.id}:{m.id}"[:40], game=c.game, players=players, state=G.REFEREES[c.game].start(players, M.now_ms()) if c.game in G.REFEREES else G.new_state(c.game, players), turn=players[0],
                          created_by=players[0], expires_at=M.now_ms() + 7 * 86_400_000)
        db.add(g); db.flush(); m.session_id = g.id
    elif a or b: _advance(db, c, m, (a or b).id, "bye")
    else: m.result_sig = EMPTY; _pass_on(db, c, m)


def _advance(db: Session, c: Competition, m: "CompetitionMatch", winner: str, sig: str):
    m.winner_entry, m.result_sig = winner, sig
    loser = m.b_entry if winner == m.a_entry else m.a_entry
    if loser and (le := _entry(db, loser)):
        le.status = "out"
        for x in le.members or []: _grant(db, x, "comp_player", c.id, "competition", "server")
    _pass_on(db, c, m)


def _pass_on(db: Session, c: Competition, m: "CompetitionMatch"):
    rounds = int((c.bracket or {}).get("rounds", 1))
    if m.round >= rounds:                                                   # the final is decided
        we = _entry(db, m.winner_entry)
        if we:
            we.status = "won"
            for x in we.members or []: _grant(db, x, "comp_winner", c.id, "competition", "server"); _grant(db, x, "comp_player", c.id, "competition", "server")
        c.status = "done"; return
    nxt = _match(db, c.id, m.round + 1, m.slot // 2, lock=True)
    if m.winner_entry:
        if m.slot % 2 == 0: nxt.a_entry = m.winner_entry
        else: nxt.b_entry = m.winner_entry
    sib = _match(db, c.id, m.round, m.slot ^ 1)
    if _decided(m) and _decided(sib) and not nxt.session_id and not _decided(nxt) and nxt.result_sig != STAFF_SIG: _settle(db, c, nxt)


def on_result(db: Session, g: M.GameSession):
    """chat_games calls this when a judged session in a competition ends. Only a result the rules signed counts (verified here);
    a draw replays the match; an entry gone meanwhile (erasure) gives the other a walkover."""
    if not g.conv_id.startswith(PREFIX): return
    from . import chat_games as G
    if G.refereed(g):
        from . import game_history; game_history.note(db, g)                        # a match played in moves is noted by chat_games
    cid, _, mid = g.conv_id[len(PREFIX):].partition(":")
    c = db.get(Competition, cid, with_for_update=True); m = db.get(CompetitionMatch, mid, with_for_update=True)
    if not c or not m or c.status != "running" or m.winner_entry or m.session_id != g.id or not (G.judged(g.game) or G.refereed(g)): return
    res = dict((g.state or {}).get("result") or {}); sig = res.pop("sig", None)
    if not sig or not G._GR.verify_result(g.id, g.version, res, sig): return       # not the server's own result: nothing moves
    a, b = _entry(db, m.a_entry), _entry(db, m.b_entry)
    if not a or not b: return _walkover(db, c, m)
    w = res.get("winner")
    if w == a.captain_id: _advance(db, c, m, a.id, sig)
    elif w == b.captain_id: _advance(db, c, m, b.id, sig)
    else: m.session_id = None; _settle(db, c, m)                             # a draw: the two play again


def _walkover(db: Session, c: Competition, m: "CompetitionMatch"):
    a, b = _entry(db, m.a_entry), _entry(db, m.b_entry)
    if a or b: _advance(db, c, m, (a or b).id, "walkover")
    else: m.result_sig = EMPTY; _pass_on(db, c, m)


def forfeit(db: Session, g: M.GameSession, leaver: str):
    """chat_games: a player left a competition game — the other side goes through (server-decided, recorded as a forfeit)."""
    if not g.conv_id.startswith(PREFIX): return
    cid, _, mid = g.conv_id[len(PREFIX):].partition(":")
    c = db.get(Competition, cid, with_for_update=True); m = db.get(CompetitionMatch, mid, with_for_update=True)
    if not c or not m or c.status != "running" or m.winner_entry or m.session_id != g.id: return
    a, b = _entry(db, m.a_entry), _entry(db, m.b_entry)
    other = b if a and a.captain_id == leaver else a if b and b.captain_id == leaver else None
    if other: _advance(db, c, m, other.id, "forfeit")


class DecideIn(BaseModel): winnerEntry: str = Field(max_length=40); reason: str = Field(min_length=5, max_length=300)


@router.post("/admin/competitions/{cid}/matches/{mid}/decide")
def decide(cid: str, mid: str, b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """A match that can't be played (a block between the two, a game that expired): staff decide it, with a reason; audited."""
    c = db.get(Competition, cid, with_for_update=True); m = db.get(CompetitionMatch, mid, with_for_update=True)
    if not c or not m or m.competition_id != c.id or c.status != "running": raise HTTPException(404, "Match not found")
    if m.winner_entry or m.result_sig == EMPTY: raise HTTPException(409, "This match is already decided")
    if not (m.session_id or m.result_sig == STAFF_SIG) or not (m.a_entry and m.b_entry):
        raise HTTPException(409, "Only a match that has both sides and is stuck (playing too long, or across a block) can be decided")
    if b.winnerEntry not in (m.a_entry, m.b_entry) or not _entry(db, b.winnerEntry): raise HTTPException(422, "The winner must be one of the two entries, still in")
    m.session_id = None; _advance(db, c, m, b.winnerEntry, f"staff:{a.handle}")
    audit(db, a.handle, "competition.decide", f"{c.id} {m.id} {b.winnerEntry} {b.reason}"[:300]); db.commit(); return {"ok": True}


def erase(db: Session, uid: str):
    """Account erasure: the person leaves every team (a team without members is gone: its matches become walkovers)."""
    from sqlalchemy import Text, cast, or_
    who = (CompetitionEntry.status.in_(("in", "out", "won")), or_(CompetitionEntry.captain_id == uid, cast(CompetitionEntry.members, Text).like(f'%"{uid}"%')))
    # Same lock order as every other path (competition row first, then entries/matches), so erasure never deadlocks with them
    for cid in sorted(set(db.scalars(select(CompetitionEntry.competition_id).where(*who)))): db.get(Competition, cid, with_for_update=True)
    mine = db.scalars(select(CompetitionEntry).where(*who).order_by(CompetitionEntry.id).with_for_update()).all()
    for e in db.scalars(select(CompetitionEntry).where(CompetitionEntry.captain_id == uid).order_by(CompetitionEntry.id)):
        c = db.get(Competition, e.competition_id)
        if not c or c.kind != "team" or e.name.startswith("@"): e.name = "Team" if c and c.kind == "team" else "Player"      # a solo entry is called by the player's @ID
    for e in mine:
        if uid not in (e.members or []) and e.captain_id != uid: continue
        was_captain = e.captain_id == uid
        e.members = [x for x in (e.members or []) if x != uid]
        if not e.members: e.status = "gone"
        elif was_captain: e.captain_id = e.members[0]
        if was_captain:                                                       # a live game still lists them: the other side goes through
            for m in db.scalars(select(CompetitionMatch).where(CompetitionMatch.session_id.isnot(None), CompetitionMatch.winner_entry.is_(None),
                                                               or_(CompetitionMatch.a_entry == e.id, CompetitionMatch.b_entry == e.id)).with_for_update()):
                c = db.get(Competition, m.competition_id, with_for_update=True)
                other = m.b_entry if m.a_entry == e.id else m.a_entry
                if c and c.status == "running" and _entry(db, other): m.session_id = None; _advance(db, c, m, other, "walkover")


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
    es = {e.id: e for e in db.scalars(select(CompetitionEntry).where(CompetitionEntry.competition_id == c.id))}
    own = next((e for e in es.values() if e.status != "gone" and u.id in (e.members or [])), None); teams = []
    from .leaving import gone_for
    caps = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({e.captain_id for e in es.values()})))} if es else {}
    def nm(i):
        """Who plays, as this viewer may see it: somebody leaving, erased or suspended isn't named."""
        e = es.get(i); x = caps.get(e.captain_id) if e else None
        if not e or e is own or not gone_for(u, x) or (c.kind == "team" and not e.name.startswith("@")): return e.name if e else None
        return "Team" if c.kind == "team" else "Player"
    if c.kind == "team" and c.status == "open":
        from .routes_feed import blocked_ids
        hide = blocked_ids(db, u)      # as in join(): a team with a blocked person in it isn't there
        teams = [{"id": e.id, "name": nm(e.id), "members": len(e.members or []), "mine": e is own} for e in es.values() if e.status == "in" and not hide.intersection(e.members or [])]
    cap = lambda i: es[i].captain_id if i in es else None   # noqa: E731
    return {**comp_json(db, c, u), "in": own is not None, "myName": own.name if own else None, "teams": teams, "matches": [{"id": m.id, "round": m.round, "slot": m.slot, "a": nm(m.a_entry), "b": nm(m.b_entry), "winner": nm(m.winner_entry),
                                                "state": "decided" if m.winner_entry else m.result_sig or ("playing" if m.session_id else "waiting"),
                                                "sessionId": m.session_id if u.id in (cap(m.a_entry), cap(m.b_entry)) else None} for m in ms]}


class EntryIn(BaseModel): name: str | None = Field(default=None, min_length=2, max_length=60)


@router.post("/competitions/{cid}/entries")
def enter(cid: str, b: EntryIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    from .leaving import leaving
    if leaving(u): raise HTTPException(403, "Your account is being deleted: cancel that to enter competitions")   # leaving.py: nothing new starts while the deletion waits
    c = db.get(Competition, cid, with_for_update=True)
    if not c or c.status != "open" or not _band_ok(c, u): raise HTTPException(404, "Competition not found")
    if db.scalar(select(func.count()).select_from(CompetitionEntry).where(CompetitionEntry.competition_id == c.id, CompetitionEntry.status == "in")) >= c.entry_max:
        raise HTTPException(409, "This competition is full")
    if _member_of(db, c.id, u.id): raise HTTPException(409, "You're already in this competition")
    _one_each(db, c.id, u)
    name = " ".join((b.name or u.handle).split()) if c.kind == "team" else u.handle
    e = CompetitionEntry(competition_id=c.id, name=name[:60], captain_id=u.id, members=[u.id]); db.add(e); db.commit()
    return {"id": e.id, "name": e.name, "members": len(e.members)}


def _one_each(db: Session, cid: str, u: M.User) -> None:
    """One place per person, also with two accounts. Only accounts that proved the address count: nobody is kept out by a stranger who typed theirs."""
    from .signup_proof import theirs
    mine = {a.id for a in theirs(db, u.email)} if u.email else set()
    if u.id in mine and any(_member_of(db, cid, x) for x in mine - {u.id}): raise HTTPException(409, "Another account of yours is already in this competition")


def _member_of(db: Session, cid: str, uid: str) -> CompetitionEntry | None:
    return next((e for e in db.scalars(select(CompetitionEntry).where(CompetitionEntry.competition_id == cid, CompetitionEntry.status == "in")) if uid in (e.members or [])), None)


@router.post("/competitions/{cid}/entries/{eid}/join")
def join(cid: str, eid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .v2common import blocked_between
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    from .leaving import leaving
    if leaving(u): raise HTTPException(403, "Your account is being deleted: cancel that to enter competitions")
    c = db.get(Competition, cid, with_for_update=True); e = db.get(CompetitionEntry, eid, with_for_update=True)   # the competition row: one team per person
    if not c or c.status != "open" or c.kind != "team" or not e or e.competition_id != c.id or not _band_ok(c, u): raise HTTPException(404, "Team not found")
    if _member_of(db, c.id, u.id): raise HTTPException(409, "You're already in this competition")
    _one_each(db, c.id, u)
    if len(e.members or []) >= c.team_max: raise HTTPException(409, "This team is full")
    if any(blocked_between(db, u.id, x) for x in e.members or []): raise HTTPException(404, "Team not found")
    e.members = [*(e.members or []), u.id]; db.commit(); return {"id": e.id, "members": len(e.members)}


@router.delete("/competitions/{cid}/entries/mine")
def leave(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    c = db.get(Competition, cid, with_for_update=True)   # never at the same time as start
    if not c or c.status != "open": raise HTTPException(409, "You can leave only before it starts")
    e = _member_of(db, cid, u.id)
    if not e: raise HTTPException(404, "You're not in this competition")
    e.members = [x for x in e.members if x != u.id]
    if not e.members: db.delete(e)
    elif e.captain_id == u.id:
        e.captain_id = e.members[0]              # the team stays; the next member leads it
        if e.name.startswith("@"): e.name = "Team"      # it was called by the @ID of the one who left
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
