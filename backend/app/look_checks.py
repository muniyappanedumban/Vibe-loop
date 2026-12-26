"""Checks with what to do about it, in the one shape {key, ok, says, todo}: finished films, invented people, festival looks and the 3D workshop. `todo` is there only when ok is false.
The checks before posting are media_checks.py; this file adds the step after a finding and the numbers for staff.
  GET  /admin/look-checks?days=30              counts of the last days, festivals to mend, every invented person with rights and checks, own avatars as numbers
  POST /admin/look-checks/seen                 a named member of staff has looked at a festival's look; a changed colour, effect or icon asks again
  GET  /admin/look-checks/people/{id}/picture  a picture of an invented person (they are in the app anyway)
Counts hold no name, no account and no file."""
import datetime as dt, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M, rights as R
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

router = APIRouter(tags=["look-checks"]); READ, WRITE = perm("config.read"), perm("config")
NS, SEEN, KEEP_DAYS = "look_checks", "look_seen", 90
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
FILM = {"length": "Look at the end of the film, then save it again.", "size": "Choose the quality again and save.", "black": "Put a picture or a clip there, or cut that part out.",
        "sound": "Turn the music or the voice up or down and save again.", "words": "Make these captions shorter or choose other letters, then save again."}
SHAPES = {"petals": 16, "rain": 16, "confetti": 16, "stars": 16, "diyas": 6, "grain": 40}; MOST_SHAPES = 40      # what falls over the screen (mobile/src/lib/layers.ts); a test reads that file


def row(key: str, ok: bool, says: str, todo: str = "") -> dict: return {"key": key, "ok": bool(ok), "says": says, **({"todo": todo} if todo and not ok else {})}


# ---------- films and files ----------
def film(rows: list[dict] | None) -> list[dict]:
    """The findings of studio_render.look_over with the next step, also for films finished before this was written."""
    return [row(x["key"], x["ok"], x["says"], x.get("todo") or FILM.get(x["key"], "")) for x in rows or []]


def file(db: Session, job: dict) -> list[dict]:
    """About the finished file itself. Why staff look at it is never said here."""
    from . import near_copies
    out = []; mid = str(job.get("out") or "").split("/")[-1].split(".")[0]; mf = db.get(M.MediaFile, mid) if mid else None
    if mf and mf.scan_status != "clean" and near_copies.held(db, mid): out.append(row("copy", False, "Our staff look at this file first", "Nothing to do. You get it when they are done."))
    if job.get("ai"): out.append(row("label", True, "It carries the mark that a computer made it"))
    return out


def day(ms: int | None = None) -> str: return dt.datetime.fromtimestamp((ms or M.now_ms()) / 1000, IST).strftime("%Y-%m-%d")


def count(db: Session, kind: str, rows: list[dict]) -> None:
    """One finished check: for each key how often it was fine and how often somebody should look. Commit is the caller's."""
    if not rows: return
    d = day(); new = db.get(M.KV, (NS, d)) is None; r = kv_lock(db, NS, d, {}); v = {k: {a: list(b) for a, b in x.items()} for k, x in (r.value or {}).items()}; at = v.setdefault(kind, {})
    for x in rows: n = at.setdefault(x["key"], [0, 0]); n[0 if x["ok"] else 1] += 1
    r.value = v
    if new: db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key < day(M.now_ms() - KEEP_DAYS * 86_400_000)).execution_options(synchronize_session=False))


# ---------- festivals ----------
def _look(x: dict) -> dict: return {"look": list(x.get("look") or x.get("colors") or []), "fall": x.get("fall") or "", "icon": x.get("icon") or ""}


def festival(v: dict, x: dict, d, seen: dict | None) -> list[dict]:
    """The findings of festival_looks.problems, how much falls over the screen, and whether a named person has looked at it as it is now."""
    from . import festival_looks as F
    out = [row(p.get("key") or f"look{i + 1}", False, p["what"], p["fix"]) for i, p in enumerate(F.problems(v, x, d))]
    if f := x.get("fall"): out.append(row("weight", SHAPES.get(f, 999) <= MOST_SHAPES, "Little enough moves for a small phone" if f in SHAPES else "It is not known how much moves here", "Choose an effect from the list"))
    same = bool(seen) and all(seen.get(k) == w for k, w in _look(x).items())
    out.append(row("person", same and seen.get("ok") is True, f"{seen['by']} has looked at it" if same and seen["ok"] else f"{seen['by']} said: {seen.get('note') or 'to be mended'}" if same else "Nobody has looked at it as it is now", "Mend it, then look again." if same else "Look at it on the page Festivals, then say here that you did."))
    return out


def festivals(db: Session) -> dict | None:
    """None: the festival looks are not in this version."""
    try: from . import festival_looks as F
    except ImportError: return None
    v = F._by_id(F.pack(db)); d = F.today(); seen = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == SEEN, M.KV.key.startswith("festival:")))}; all_ = [f["id"] for f in F.book()["festivals"]]; mend = []
    for i in all_:
        x = F.row(v, i); bad = [r for r in festival(v, x, d, seen.get(f"festival:{i}")) if not r["ok"]]
        if bad: mend.append({"id": i, "name": x["name"], "look": _look(x), "rows": bad})
    return {"all": len(all_), "looked": len(all_) - sum(any(r["key"] == "person" for r in m["rows"]) for m in mend), "toMend": sorted(mend, key=lambda m: (-len(m["rows"]), m["name"]))}


# ---------- invented people ----------
def recipe_of(x: dict) -> str: return x["recipe"]["file"].split("/")[-1].rsplit(".", 1)[0]
def line_of(pid: str) -> dict | None: return next((x for x in R.shipped()["assets"] if x["type"] == "avatar" and x["id"] == pid), None)
STATE = {"APPROVED": "Its rights are approved", "PENDING_REVIEW": "Its rights wait for a reviewer", "REJECTED": "Its rights were rejected", "SUSPENDED": "Its rights are suspended", "RETIRED": "It is retired"}


def people(db: Session) -> list[dict]:
    """Every person in the written list: the checks made when they were drawn; what a newer drawing of the workshop says replaces them line by line, once a person called that drawing good."""
    from . import people3d as P
    rec = {a.ref_id: a for a in db.scalars(select(R.MediaAsset).where(R.MediaAsset.type == "avatar", R.MediaAsset.created_by == R.SYS))}; usable = R.usable_ids(db, "avatar"); newest = P.newest(db); out = []
    for x in R.shipped()["assets"]:
        if x["type"] != "avatar": continue
        a = rec.get(x["id"]); j = newest.get(recipe_of(x)); st = a.status if a else "PENDING_REVIEW"; later = j and day(j["doneAt"]) >= str(x.get("checked") or "") and j.get("recipe") == x["recipe"]["sha256"]
        rows = [row("rights", x["id"] in usable, STATE[st] if a else "No rights record yet", "Someone with the rights role opens Rights records and decides." if a else "Press “File records for library items that have none” on Rights records."),
                row("spoken", bool(x["says"]), "It is described in words for people who don't see it", "Write what can be seen into its recipe."), *{c["key"]: c for c in [*x["checks"], *(j["checks"] if later else [])]}.values()]
        v = R.version_of(db, a) if a else None; out.append({"id": x["id"], "person": recipe_of(x), "age": x["age"], "says": x["says"], "status": st if a else None, "version": (v or {}).get("n"), "record": a.id if a else None, "pictures": len(R.pictures_of(x)), "checked": x.get("checked"), "fromWorkshop": bool(later), "rows": rows})
    return out


@router.get("/admin/look-checks")
def board(days: int = Query(30, ge=1, le=KEEP_DAYS), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .avatar_parts import listed
    from .my_avatar import counts
    since = day(M.now_ms() - days * 86_400_000); rs = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key > since).order_by(M.KV.key.desc()))
    return {"days": [{"day": r.key, "kinds": r.value} for r in rs if re.fullmatch(r"\d{4}-\d\d-\d\d", r.key)], "festivals": festivals(db), "people": people(db), "own": counts(a, db)["words"], "rule": R.shipped()["rule"], "written": bool(R.shipped()["assets"]),
            "records": [{k: x[k] for k in ("id", "type", "title", "licence", "note")} | {"files": len(x["files"])} for x in R.shipped()["assets"] if x["type"] != "avatar"], "enforced": R.settings(db)["enforce"], "parts": listed()}


class LookIn(BaseModel): look: list[str] = Field(max_length=12); fall: str = Field(max_length=40); icon: str = Field(max_length=60)      # as it was on the screen
class SeenIn(BaseModel): kind: Literal["festival"]; id: str = Field(max_length=40); look: LookIn; ok: bool; note: str = Field("", max_length=200)

@router.post("/admin/look-checks/seen")
def seen(b: SeenIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A person's word that they looked, not that it is right. Kept with name, day and what they saw."""
    try: from . import festival_looks as F
    except ImportError: raise HTTPException(404, "The festival looks are not in this version")
    if b.id not in F.book()["by"]: raise HTTPException(404, "No such festival")
    if not b.ok and len(b.note.strip()) < 3: raise HTTPException(400, "Say what should be mended")
    v = F._by_id(F.pack(db)); x = F.row(v, b.id)
    if b.look.model_dump() != _look(x): raise HTTPException(409, "It was changed meanwhile. Look at it again")
    r = kv_lock(db, SEEN, f"festival:{b.id}", {}); r.value = {"by": a.handle, "at": M.now_ms(), "ok": b.ok, "note": b.note.strip(), **_look(x)}
    from .routes_config import bump
    bump(db)      # a look put on by hand or planned waits for this word (festival_looks.looked)
    audit(db, a.handle, "look.seen", f"festival {b.id}: {'fine' if b.ok else b.note.strip()}"[:200]); db.commit(); return {"rows": festival(v, x, F.today(), r.value)}


@router.get("/admin/look-checks/people/{pid}/picture")
def person_picture(pid: str, n: int = Query(0, ge=0, le=50), a: M.User = Depends(READ)):
    if not (x := line_of(pid)): raise HTTPException(404, "No such person")
    return R.shipped_picture(x, n)
