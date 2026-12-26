"""Street problems (features.streetIssues, OFF; owner yes 26 Dec 2026, engine 20): a broken street light, a hole in the road, rubbish or a water leak, with a photo and a place. People of
the same town say "I see it too"; when enough of them say it is repaired, it is repaired. The app writes a ready message for the office in charge; LoopVib itself reports nothing to anybody.
  GET    /street/issues?state=open|fixed        my town's
  POST   /street/issues {kind, words, place, photo?, lat?, lng?} · GET|DELETE /street/issues/{i}      one's own can be taken back
  PUT    /street/issues/{i}/say {what: here|fixed|none}      one voice for each person; the newest one counts
  Staff: GET|PUT /admin/street/settings {kinds, review} · GET /admin/street/issues?state= · POST /admin/street/issues/{i} {ok, note}
No live place is read: the town is the one in the profile and the street is typed. An exact point is taken, kept and given only through the one place gate (location_gate.allowed), and it is
the place of the problem, never of the person. Not a word about who said what: only numbers. Reports go 60 days after the last voice.
KV street {i} {by, town, kind, words, place, photo, lat, lng, at, last, state: wait|open|fixed|no, here, fixed, note}; streetsay {i}:{uid} {what, at}; streetcfg cfg {kinds, review}."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock, kv_ms, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

KEY, NS, SAY, CFG = "streetIssues", "street", "streetsay", "streetcfg"
KINDS = {"light": "Street light", "road": "Hole in the road", "rubbish": "Rubbish", "water": "Water leak", "drain": "Open or blocked drain", "tree": "Fallen tree or wire", "other": "Something else"}
KEEP = 60 * N.DAY
router = APIRouter(tags=["street-issues"])


def cfg(db: Session) -> dict: v = N.get(db, CFG, "cfg"); return {"kinds": [k for k in KINDS if k in (v.get("kinds") or KINDS)], "review": v.get("review", True) is True}
def _in(db: Session, u: M.User) -> str: N.need(db, u, KEY); return N.town(u)
def _fix(db: Session, u: M.User | None) -> int:
    from .user_app import limit
    return limit(db, "limits.streetFixedFrom", 3, 1, 50)

def _may_point(db: Session, u: M.User) -> bool:
    from .location_gate import allowed
    return allowed(db, u)

def _point(db: Session, u: M.User, v: dict) -> dict: return {"lat": v["lat"], "lng": v["lng"]} if v.get("lat") is not None and _may_point(db, u) else {}

def _j(db: Session, u: M.User, i: str, v: dict, mine: dict | None = None) -> dict:
    me = N.get(db, SAY, f"{i}:{u.id}") if mine is None else mine.get(f"{i}:{u.id}") or {}
    return {"id": i, "kind": v["kind"], "kindName": KINDS.get(v["kind"], ""), "words": v["words"], "place": v["place"], "town": u.city if N.same_town(u, v["town"]) else v["town"].split("|")[-1].title(), "photo": v.get("photo"), "at": v["at"], "state": v["state"], "here": v["here"], "fixed": v["fixed"], "fixedFrom": _fix(db, u),
            "mine": v["by"] == u.id, "say": me.get("what"), "note": v.get("note") if v["by"] == u.id else None, **_point(db, u, v)}

def _seen(db: Session, u: M.User, v: dict) -> bool:
    """Everybody of the town, but not across a block; one's own also while it waits."""
    from .leaving import blocked_between
    return v["by"] == u.id or v["state"] in ("open", "fixed") and N.same_town(u, v["town"]) and not blocked_between(db, u.id, v["by"])

def _one(db: Session, u: M.User, i: str) -> dict:
    v = N.get(db, NS, i)
    if not v or not _seen(db, u, v): raise HTTPException(404, "Not found")
    return v

@router.get("/street/issues")
def board(state: str = Query("open", pattern="^(open|fixed)$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _in(db, u); c = cfg(db)
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["town"].as_string() == t).order_by(kv_ms("last").desc()).limit(300)) if (r.value["state"] == state or state == "open" and r.value["by"] == u.id and r.value["state"] in ("wait", "no")) and _seen(db, u, r.value)][:80]
    mine = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == SAY, M.KV.key.in_([f"{r.key}:{u.id}" for r in rows])))} if rows else {}
    return {"town": u.city, "kinds": [{"id": k, "name": KINDS[k]} for k in c["kinds"]], "review": c["review"], "point": _may_point(db, u), "items": [_j(db, u, r.key, r.value, mine) for r in rows]}

class IssueIn(BaseModel):
    kind: str = Field(max_length=12); words: str = Field("", max_length=200); place: str = Field(min_length=3, max_length=100); photo: str | None = Field(None, max_length=200)
    lat: float | None = Field(None, ge=-90, le=90); lng: float | None = Field(None, ge=-180, le=180)

@router.post("/street/issues")
def report(b: IssueIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    t = _in(db, u); c = cfg(db); now = M.now_ms(); photo = None
    if b.kind not in c["kinds"]: raise HTTPException(422, "Choose what is wrong")
    place = N.place(b.place); words = N.words(b.words) if b.words.strip() else ""
    if b.photo:
        from .town_common import own_file
        if own_file(db, u, b.photo).kind != "image": raise HTTPException(400, "Only a photo can go with it")
        photo = b.photo.split("?")[0]
    from .safety_rules import check
    check(db, u, "glow", f"{words} {place}", [], "post")
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["town"].as_string() == t, M.KV.value["kind"].as_string() == b.kind, M.KV.value["state"].as_string() == "open").limit(300)):
        if N.norm(r.value["place"]) == N.norm(place) and _seen(db, u, r.value): _voice(db, u, r.key, "here"); return {**_j(db, u, r.key, N.get(db, NS, r.key)), "already": True}      # the same lamp twice is one lamp with two voices
    N.once_more(db, "streetday", u.id, N.count(db, u, "limits.streetDay", 5, 1, 50), "You reported enough for today. Go on tomorrow")
    i = M.nid("st"); pt = {"lat": round(b.lat, 5), "lng": round(b.lng, 5)} if b.lat is not None and b.lng is not None and _may_point(db, u) else {}
    db.add(M.KV(ns=NS, key=i, value={"by": u.id, "town": t, "kind": b.kind, "words": words, "place": place, "photo": photo, "at": now, "last": now, "state": "wait" if c["review"] else "open", "here": 1, "fixed": 0, **pt}))
    db.add(M.KV(ns=SAY, key=f"{i}:{u.id}", value={"what": "here", "at": now})); audit(db, u.handle, "street.report", i); db.commit(); return _j(db, u, i, N.get(db, NS, i))

@router.get("/street/issues/{i}")
def look(i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _in(db, u); return _j(db, u, i, _one(db, u, i))

@router.delete("/street/issues/{i}")
def take_back(i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = N.get(db, NS, i)
    if not v or v["by"] != u.id: raise HTTPException(404, "Not found")
    drop(db, i); db.commit(); return {"ok": True}

def drop(db: Session, i: str) -> None:
    db.execute(delete(M.KV).where(M.KV.ns == SAY, M.KV.key.startswith(f"{i}:", autoescape=True))); db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == i))

def _voice(db: Session, u: M.User, i: str, what: str) -> bool:
    """One voice for each person. True when this voice made it repaired."""
    r = kv_lock(db, NS, i, {}); v = dict(r.value or {})
    if not v: db.rollback(); raise HTTPException(404, "Not found")
    k = (SAY, f"{i}:{u.id}"); old = db.get(M.KV, k); was = (old.value or {}).get("what") if old else None; now = M.now_ms()
    if was == what: db.rollback(); return False
    if was: v[was] = max(0, v[was] - 1)
    if what == "none": db.delete(old) if old else None
    else: v[what] += 1; db.merge(M.KV(ns=SAY, key=k[1], value={"what": what, "at": now}))
    done = v["state"] == "open" and v["fixed"] >= _fix(db, None) and v["fixed"] >= v["here"] / 2; back = v["state"] == "fixed" and what == "here" and v["here"] > v["fixed"]
    v["state"] = "fixed" if done else "open" if back else v["state"]; r.value = {**v, "last": now}; db.commit(); return done

class SayIn(BaseModel): what: str = Field(pattern="^(here|fixed|none)$")

@router.put("/street/issues/{i}/say")
def say(i: str, b: SayIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _in(db, u); v = _one(db, u, i)
    if v["state"] in ("wait", "no"): raise HTTPException(409, "This report isn't open yet")
    if _voice(db, u, i, b.what): N.tell(v["by"], "It is repaired", f"{KINDS.get(v['kind'], '')}, {v['place']}: people of your town say so", "StreetIssues", {"id": i})
    return _j(db, u, i, N.get(db, NS, i))


# ---------------------------------------------------------------- staff
class CfgIn(BaseModel): kinds: list[str] = Field(min_length=1, max_length=20); review: bool; reason: str = Field(min_length=5, max_length=200)

@router.get("/admin/street/settings")
def settings(a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)): return {**cfg(db), "all": [{"id": k, "name": n} for k, n in KINDS.items()]}

@router.put("/admin/street/settings")
def set_settings(b: CfgIn, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    if bad := [k for k in b.kinds if k not in KINDS]: raise HTTPException(422, f"Unknown kind: {bad[0][:20]}")
    kv_put(db, CFG, "cfg", {"kinds": b.kinds, "review": b.review}); audit(db, a.handle, "street.settings", b.reason); db.commit(); return settings(a, db)

@router.get("/admin/street/issues")
def admin_list(state: str = Query("wait", pattern="^(wait|open|fixed|no)$"), a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    from .routes_addons import who
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == state).order_by(kv_ms("last").desc()).limit(200))
    return {"items": [{"id": r.key, "by": who(db, r.value["by"]), "town": r.value["town"].split("|")[-1].title(), "kind": KINDS.get(r.value["kind"], ""), **{k: r.value.get(k) for k in ("words", "place", "photo", "at", "state", "here", "fixed", "note")}} for r in rows]}

class DecideIn(BaseModel): ok: bool; note: str = Field(min_length=3, max_length=200)

@router.post("/admin/street/issues/{i}")
def decide(i: str, b: DecideIn, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    """Opens a report that waits, or takes one away that is wrong or shows somebody. The person reads the note."""
    r = kv_lock(db, NS, i, {})
    if not r.value: db.rollback(); raise HTTPException(404, "Not found")
    v = r.value = {**r.value, "state": "open" if b.ok else "no", "note": b.note, "last": M.now_ms()}; audit(db, a.handle, "street.decided", f"{i} {'yes' if b.ok else 'no'}: {b.note}"); db.commit()
    N.tell(v["by"], "Your street report is open" if b.ok else "Your street report was not shown", b.note, "StreetIssues", {"id": i}); return {"state": v["state"]}

def sweep(db: Session) -> int:
    ids = list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, kv_ms("last") < M.now_ms() - KEEP).limit(200)))
    for i in ids: drop(db, i)
    db.commit(); return len(ids)

def _report_target():
    from .routes_speakup import register_target
    def info(db, i): v = N.get(db, NS, i); return {"label": f"{KINDS.get(v['kind'], '')}, {v['place']}: {v['words']}"[:200], "userId": v["by"], "hidden": v["state"] == "no"} if v else None
    def remove(db, i):
        r = kv_lock(db, NS, i[:40], {})
        if not r.value: return None
        r.value = {**r.value, "state": "no", "note": "Taken away after a report"}; return f"took away the street report {i}"
    register_target("street", others_only=True, keep=True, info=info, visible=lambda db, u, i: bool((v := N.get(db, NS, i)) and _seen(db, u, v)), remove=remove)
_report_target()
