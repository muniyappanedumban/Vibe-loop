"""Indian film songs under a music company's licence (owner, 16 Dec; features.filmSongs, OFF until a licence exists). Nothing new is stored twice: a film song is an
ordinary library sound with an ordinary rights record (rights.py: filed by one person, approved by another, only good between its dates). This file adds what was missing:
  a batch     one licence for many songs: the music company, the licence paper (contract number or link), start and end date, states, platforms
  the gate    allowed(): the switch, the two dates, the platform asking and the person's state; a limit that can't be checked means no. It holds even when the registry's "enforce" is off
  the end     the dates are asked at every use, so a batch stops by itself on its end date
A film song counts only by its batch: another rights record for the same sound never opens it.
  GET  /admin/film-songs · POST /admin/film-songs/batches · POST /admin/film-songs/batches/{id}/{approve|stop}   (perm rights; audited)
Stored: kv song_batch/<id> {company, paper, startsAt, expiresAt, states, platforms, assets} and kv film_song/<sound id> {batch, asset}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import CLIENT, META
from .india_states import hit
from .models_sounds import Sound
from .perms import perm
from .security import audit

router = APIRouter(tags=["film-songs"])
KEY, BATCH, SONG = "filmSongs", "song_batch", "film_song"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop7", "normal", ["sounds"])
RIGHTS = perm("rights")
PLATFORMS = ("android", "ios", "web")


def film_ids(db: Session) -> set[str]: return set(db.scalars(select(M.KV.key).where(M.KV.ns == SONG)))

def allowed(db: Session, u: M.User | None) -> set[str]:
    """Film songs this person may use now. u unknown: only songs licensed for all of India."""
    from .rights import MediaAsset, _in_term
    from .realtime import feature
    if (feature(db, u, KEY) if u else BASE["features"].get(KEY) or _base_on(db)) is not True: return set()
    plat, state, now = (CLIENT.get() or {}).get("platform"), (u.state if u else "") or "", M.now_ms()
    ok = {b.key for b in db.scalars(select(M.KV).where(M.KV.ns == BATCH)) if (v := b.value)
          and v["startsAt"] <= now < v["expiresAt"] and (not v.get("states") or hit(state, v["states"])) and (not v.get("platforms") or plat in v["platforms"])}
    if not ok: return set()
    songs = {r.key: r.value["asset"] for r in db.scalars(select(M.KV).where(M.KV.ns == SONG)) if r.value.get("batch") in ok}
    good = {a.id for a in db.scalars(select(MediaAsset).where(MediaAsset.id.in_(set(songs.values())), MediaAsset.status == "APPROVED", MediaAsset.perm_in_app == True)) if _in_term(a, now)}  # noqa: E712
    return {s for s, a in songs.items() if a in good}

def _base_on(db: Session) -> bool:
    from .config_resolver import resolve
    return (resolve(db, None).get("features") or {}).get(KEY) is True

def blocked(db: Session, u: M.User | None) -> set[str]:
    """Film songs that may not be used now. Empty, at the price of one small question, while there are none."""
    films = film_ids(db); return films - allowed(db, u) if films else films

def missing(db: Session, a) -> list[str]:
    """What a film song's record still needs before it can be approved (asked by rights.problems)."""
    r = db.get(M.KV, (SONG, a.ref_id)) if a.ref_id else None
    if not r or r.value.get("asset") != a.id: return []
    return [w for bad, w in ((not a.evidence_ref.strip(), "the licence paper is required"), (not a.starts_at, "a start date is required"), (not a.expires_at, "an end date is required")) if bad]


class BatchIn(BaseModel):
    company: str = Field(min_length=2, max_length=160); paper: str = Field(min_length=3, max_length=300)
    startsAt: int = Field(gt=0); expiresAt: int = Field(gt=0)
    states: list[str] = Field(default_factory=list, max_length=40); platforms: list[str] = Field(default_factory=list, max_length=3)
    soundIds: list[str] = Field(min_length=1, max_length=500); mayTrim: bool = False; reason: str = Field(min_length=5, max_length=300)

def _state(db: Session, v: dict, now: int) -> str:
    from .rights import MediaAsset
    st = set(db.scalars(select(MediaAsset.status).where(MediaAsset.id.in_(v["assets"]))))
    if now >= v["expiresAt"]: return "ended"
    if st != {"APPROVED"}: return "stopped" if "SUSPENDED" in st else "waiting"
    return "live" if now >= v["startsAt"] else "not started"

def _bj(db: Session, r: M.KV) -> dict:
    v = r.value; ids = list(db.scalars(select(M.KV.key).where(M.KV.ns == SONG, M.KV.value["batch"].as_string() == r.key)))
    return {"id": r.key, **{k: v.get(k) for k in ("company", "paper", "startsAt", "expiresAt", "states", "platforms", "by", "at")}, "state": _state(db, v, M.now_ms()),
            "songs": [{"id": s.id, "title": s.title, "artist": s.artist} for s in db.scalars(select(Sound).where(Sound.id.in_(ids)).order_by(Sound.title))]}

@router.get("/admin/film-songs")
def listing(a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    rows = sorted(db.scalars(select(M.KV).where(M.KV.ns == BATCH)), key=lambda r: -r.value.get("at", 0)); taken = film_ids(db)
    free = db.scalars(select(Sound).where(Sound.source == "library", Sound.status == "active").order_by(Sound.at.desc()).limit(500))
    return {"on": _base_on(db), "batches": [_bj(db, r) for r in rows[:200]], "free": [{"id": s.id, "title": s.title, "artist": s.artist} for s in free if s.id not in taken]}

@router.post("/admin/film-songs/batches")
def add(b: BatchIn, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    from .rights import MediaAsset, _event
    if b.expiresAt <= b.startsAt: raise HTTPException(400, "The end date must be after the start date")
    if b.expiresAt <= M.now_ms(): raise HTTPException(400, "This licence has already ended")
    if bad := [p for p in b.platforms if p not in PLATFORMS]: raise HTTPException(400, f"Unknown platform: {bad[0]}")
    states = sorted({s.strip().upper() for s in b.states if s.strip()})
    if any(len(s) != 2 or not s.isalpha() for s in states): raise HTTPException(400, "Write states as two letters, such as TN or KL")
    ids = list(dict.fromkeys(b.soundIds)); snds = {s.id: s for s in db.scalars(select(Sound).where(Sound.id.in_(ids), Sound.source == "library").with_for_update())}
    if len(snds) != len(ids): raise HTTPException(400, "Choose songs from the Sound Library")
    now = M.now_ms(); bid = M.nid("sb"); assets = []
    for sid in ids:
        old = db.get(M.KV, (SONG, sid)); ob = db.get(M.KV, (BATCH, old.value["batch"])) if old else None
        if ob and _state(db, ob.value, now) not in ("ended", "stopped"): raise HTTPException(409, f"{snds[sid].title} is already under a licence")
        side = {"holder": b.company.strip(), "license": "Company licence", "evidenceRef": b.paper.strip()}
        x = MediaAsset(type="sound", ref_id=sid, title=snds[sid].title[:160], rights_holder=b.company.strip(), source="licensed", license_name="Company licence", evidence_ref=b.paper.strip(),
                       perm_commercial=True, perm_edit=b.mayTrim, perm_in_app=True, territory="IN", starts_at=b.startsAt, expires_at=b.expiresAt, composition=side, recording=side, created_by=a.id, created_handle=a.handle)
        db.add(x); db.flush(); assets.append(x.id); _event(db, x, "create", a.handle, {"batch": bid})
        db.merge(M.KV(ns=SONG, key=sid, value={"batch": bid, "asset": x.id}))
    r = M.KV(ns=BATCH, key=bid, value={"company": b.company.strip(), "paper": b.paper.strip(), "startsAt": b.startsAt, "expiresAt": b.expiresAt, "states": states, "platforms": b.platforms, "assets": assets, "by": a.handle, "at": now})
    db.add(r); audit(db, a.handle, "filmsongs.batch", f"{bid} {b.company} {len(ids)} songs ({b.reason})"[:300]); db.commit(); return _bj(db, r)

class WhyIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/film-songs/batches/{bid}/{action}")
def act(bid: str, action: str, b: WhyIn, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    from .rights import MediaAsset, _event, problems
    r = db.get(M.KV, (BATCH, bid[:40]), with_for_update=True)
    if not r or action not in ("approve", "stop"): raise HTTPException(404, "Not found")
    rows = list(db.scalars(select(MediaAsset).where(MediaAsset.id.in_(r.value["assets"])).with_for_update()))
    if action == "approve":
        mine = {a.handle, *db.scalars(select(M.HandleChange.old).where(M.HandleChange.user_id == a.id))}
        if r.value["by"] in mine or any(x.created_by == a.id for x in rows): raise HTTPException(403, "Another rights reviewer must approve what you filed")
        if p := list(dict.fromkeys(w for x in rows for w in problems(db, x))): raise HTTPException(400, {"message": "Can't approve: " + "; ".join(p), "problems": p})
    for x in rows:
        if action == "stop" and x.status not in ("APPROVED", "PENDING_REVIEW"): continue
        x.status = "APPROVED" if action == "approve" else "SUSPENDED"; x.reviewer, x.reviewed_at, x.reason = a.handle, M.now_ms(), b.reason.strip(); _event(db, x, "approve" if action == "approve" else "suspend", a.handle, {"batch": r.key, "reason": x.reason})
    audit(db, a.handle, f"filmsongs.{action}", f"{r.key} {r.value['company']} ({b.reason})"[:300]); db.commit(); return _bj(db, r)
