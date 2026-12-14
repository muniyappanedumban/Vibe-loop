"""R167-16 VibeStage (owner 5 Dec): an interactive staged session on a Glow live. The host prepares a running order of scenes and moves through
it while live; viewers see the scene that is on now and take part. Built on what a live already has (routes_live.py): a vote scene opens the
live's own vote, a question scene points at its own Q&A. Nothing here sends video, and it never makes a live look started: no live, no stage.
  scene kinds   talk    words on the screen
                vote    a question with 2-4 options (the live's vote)
                ask     questions from viewers (the live's Q&A)
                choose  viewers vote which of 2-4 later scenes comes next; the most votes win (a tie: the first one in the order)
  GET  /me/vibe-stage                  my running orders          PUT /me/vibe-stage {shows}
  POST /live/{lid}/stage {showId}      the host opens one         POST /live/{lid}/stage/next {sceneId?}
  POST /live/{lid}/stage/end           the host closes it         GET  /live/{lid}/stage   what is on now (notes only for the host)
Storage: KV vibestage <uid> (the orders) and vibestage_on <uid>:<live id> (a copy taken at the start, so an edit never changes a running show);
both go with the host. features.vibeStage (admin, strict OFF, targeting) and the person's own off (feature_center.may) on every call."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from . import models as M
from . import routes_live as L
from .db import get_db
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["vibeStage"])
KEY, NS, ON = "vibeStage", "vibestage", "vibestage_on"
SHOWS, SCENES = 10, 20


class Scene(BaseModel):
    id: str = Field(pattern=r"^[\w-]{1,20}$"); kind: Literal["talk", "vote", "ask", "choose"]; title: str = Field(min_length=3, max_length=120)
    note: str = Field(default="", max_length=500)                                   # only the host ever sees it
    options: list[str] = Field(default_factory=list, max_length=4)                  # vote: the answers. choose: ids of later scenes

    @model_validator(mode="after")
    def _ok(self):
        self.title, self.options = " ".join(self.title.split()), [" ".join(o.split()) for o in self.options]
        if len(self.title) < 3: raise ValueError("Give every scene a title")
        if self.kind in ("talk", "ask"): self.options = []
        elif len(self.options) < 2 or any(not 1 <= len(o) <= 60 for o in self.options) or len({o.lower() for o in self.options}) != len(self.options): raise ValueError("Give 2 to 4 different options")
        return self


class Show(BaseModel):
    id: str = Field(pattern=r"^[\w-]{1,20}$"); title: str = Field(min_length=3, max_length=80); scenes: list[Scene] = Field(min_length=1, max_length=SCENES)

    @model_validator(mode="after")
    def _ok(self):
        ids = [s.id for s in self.scenes]
        if len(set(ids)) != len(ids): raise ValueError("Two scenes have the same id")
        for i, s in enumerate(self.scenes):
            if s.kind == "choose" and any(o not in ids[i + 1:] for o in s.options): raise ValueError("Viewers can only choose a later scene")
            if s.kind == "choose" and len({x.title.lower()[:60] for x in self.scenes if x.id in s.options}) != len(s.options): raise ValueError("Scenes viewers choose from need different titles")
        return self


class ShowsIn(BaseModel): shows: list[Show] = Field(max_length=SHOWS)


def _gate(db: Session, u: M.User) -> None:
    from .feature_center import may
    if not may(db, u, KEY, "glow"): raise HTTPException(404, "Not available")


def _shows(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, (NS, uid)); return list(((r.value or {}) if r else {}).get("shows") or [])


@router.get("/me/vibe-stage")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); return {"shows": _shows(db, u.id), "maxShows": SHOWS, "maxScenes": SCENES}


@router.put("/me/vibe-stage")
def save(b: ShowsIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _gate(db, u)
    if len({s.id for s in b.shows}) != len(b.shows): raise HTTPException(400, "Two running orders have the same id")
    from .kvutil import kv_lock
    from .routes_trust import check_message
    words = " ".join(x for s in b.shows for x in (s.title, *(t for c in s.scenes for t in (c.title, *(c.options if c.kind == "vote" else ())))))
    if words: check_message(db, u, M.Conv(id="_", group=False, members=[u.id]), words)      # viewers read these: the same word rules as a message
    kv_lock(db, NS, u.id).value = {"shows": [s.model_dump() for s in b.shows]}
    db.commit(); return {"shows": _shows(db, u.id), "maxShows": SHOWS, "maxScenes": SCENES}


# ---------- on a live ----------
def _host(db: Session, lid: str, u: M.User) -> M.LiveEvent:
    _gate(db, u); v = L._get(db, lid)
    if v.author_id != u.id: raise HTTPException(403, "Only the host runs the stage")
    L._live_only(v); return v


def _row(db: Session, v: M.LiveEvent, lock: bool = False) -> M.KV | None:
    from .kvutil import kv_lock
    k = f"{v.author_id}:{v.id}"; r = db.get(M.KV, (ON, k))
    return kv_lock(db, ON, k) if r and lock else r


def _votes(db: Session, v: M.LiveEvent) -> dict:
    r = db.get(M.KV, ("live_vote", v.id), populate_existing=True); return dict(((r.value or {}) if r else {}).get("current") or {})


def _shut_vote(db: Session, v: M.LiveEvent, x: dict) -> dict:
    """Closes the vote this stage opened, if it still runs; a vote the host started by hand is left alone."""
    vt = _votes(db, v)
    if not x.get("voteId") or vt.get("id") != x["voteId"]: return {}
    if vt.get("open"):
        row = L._state(db, "live_vote", v.id); vt = {**dict((row.value or {}).get("current") or {}), "open": False}; row.value = {"current": vt}
    return vt


def _enter(db: Session, v: M.LiveEvent, x: dict, i: int) -> dict:
    """Scene i is on now. A vote (or a choice) opens the live's own vote, so viewers answer it where they always do."""
    s = x["scenes"][i]; vote = None
    if s["kind"] in ("vote", "choose"):
        names = s["options"] if s["kind"] == "vote" else [next(c["title"] for c in x["scenes"] if c["id"] == o)[:60] for o in s["options"]]
        vote = M.nid("lvv"); L._state(db, "live_vote", v.id).value = {"current": {"id": vote, "question": s["title"], "options": names, "ballots": {}, "open": True}}
    return {**x, "at": i, "seen": [*x.get("seen", []), s["id"]], "since": M.now_ms(), "voteId": vote}


def _out(v: M.LiveEvent, x: dict | None, host: bool) -> dict:
    if not x or x.get("ended") or v.status != "live": return {"on": False}
    s = x["scenes"][x["at"]]
    return {"on": True, "title": x["title"], "scene": {"id": s["id"], "kind": s["kind"], "title": s["title"]}, "n": len(x["seen"]), "since": x["since"], "voteId": x.get("voteId"),
            **({"note": s["note"], "last": x["at"] == len(x["scenes"]) - 1, "order": [{"id": c["id"], "kind": c["kind"], "title": c["title"], "seen": c["id"] in x["seen"]} for c in x["scenes"]]} if host else {})}


class OpenIn(BaseModel): showId: str = Field(max_length=20)


@router.post("/live/{lid}/stage")
def open_stage(lid: str, b: OpenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    v = _host(db, lid, u); show = next((s for s in _shows(db, u.id) if s["id"] == b.showId), None)
    if not show: raise HTTPException(404, "Running order not found")
    r = kv_lock(db, ON, f"{u.id}:{v.id}")
    if r.value and not r.value.get("ended"): raise HTTPException(409, "The stage is already open")
    r.value = _enter(db, v, {"title": show["title"], "scenes": show["scenes"], "seen": []}, 0)
    audit(db, u.handle, "vibestage.open", v.id); db.commit(); return _out(v, r.value, True)


class NextIn(BaseModel):
    sceneId: str | None = Field(default=None, max_length=20)     # the host's own pick; empty: the viewers' choice, else the next one in the order
    was: str | None = Field(default=None, max_length=20)         # the scene the host's screen shows: a double tap moves once


@router.post("/live/{lid}/stage/next")
def next_scene(lid: str, b: NextIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _host(db, lid, u); r = _row(db, v, lock=True); x = dict((r.value or {}) if r else {})
    if not x or x.get("ended"): raise HTTPException(409, "The stage isn't open")
    s = x["scenes"][x["at"]]
    if b.was and b.was != s["id"]: db.rollback(); return _out(v, x, True)
    vt = _shut_vote(db, v, x); ids = [c["id"] for c in x["scenes"]]; i = x["at"] + 1
    if b.sceneId:
        if b.sceneId not in ids: raise HTTPException(404, "Scene not found")
        i = ids.index(b.sceneId)
    elif s["kind"] == "choose" and vt.get("ballots"):
        got = [0] * len(s["options"])
        for k in vt["ballots"].values(): got[k] += 1
        i = ids.index(s["options"][got.index(max(got))])
    if i >= len(ids): raise HTTPException(409, "That was the last scene")
    r.value = _enter(db, v, x, i); db.commit(); return _out(v, r.value, True)


@router.post("/live/{lid}/stage/end")
def end_stage(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The host closes the stage; the live goes on. Works with the switch off too."""
    v = L._get(db, lid)
    if v.author_id != u.id: raise HTTPException(403, "Only the host runs the stage")
    r = _row(db, v, lock=True)
    if r and r.value and not r.value.get("ended"):
        _shut_vote(db, v, r.value); r.value = {**r.value, "ended": M.now_ms()}; audit(db, u.handle, "vibestage.end", v.id)
    db.commit(); return {"on": False}


@router.get("/live/{lid}/stage")
def now(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); v = L._get(db, lid); L._may_watch(db, v, u)
    r = _row(db, v); return _out(v, (r.value or {}) if r else None, v.author_id == u.id)
