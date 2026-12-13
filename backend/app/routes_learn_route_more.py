"""R186 Learn Route, the parts that had a switch and no code (audit 13 Dec, vibeloop5). Same rules as routes_learn_route: the master
and the surface switch first, only verified and published listings, nothing made up. Each part has its own switch, all OFF:
  learnRouteSaved    GET /learn-route/saved, PUT and DELETE /learn-route/saved/{id}     a person's own saved listings (100 at most)
  learnRoutePlanner  GET and PUT /learn-route/plan                                     up to 10 places in the person's own order, with one
                     maps link through all of them (only while learnRouteNavigate is on). No distances or times: none are measured here.
  learnRouteMap      a verified place's point on the map, when staff entered one (read in routes_learn_route._public)
  learnRouteLanding  GET /public/learn-route/categories                                category names for the public site, no account
Stored per person: kv learnRouteSaved/<user id> and kv learnRoutePlan/<user id>; both go when the account is erased (erase_extra.BY_PERSON)."""
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .security import current_user
from . import routes_learn_route as LR

router = APIRouter(tags=["learn-route"])
SAVED_NS, PLAN_NS, MAX_SAVED, MAX_STOPS = "learnRouteSaved", "learnRoutePlan", 100, 10


def _part(req: Request, db: Session, u: M.User, key: str) -> None:
    LR._open(req, db, u)
    if not LR._on(db, u, key): raise HTTPException(404, "Not found")


def _ids(db: Session, ns: str, uid: str) -> list[str]:
    r = db.get(M.KV, (ns, uid)); return [str(x) for x in ((r.value or {}).get("ids") or [])] if r else []


def _still_shown(db: Session, u: M.User, ids: list[str]) -> list[dict]:
    """The listings of these ids that this person may still see, in the given order. One that was archived or switched off just drops out."""
    cats = {c["id"]: c for c in LR._cats(db)}; out = []
    for lid in ids:
        r = db.get(M.KV, (LR.NS, f"l:{lid[:40]}")); l = (r.value or {}) if r else {}
        if l and LR._shown(db, u, l, cats): out.append(l)
    return out


def _one(db: Session, u: M.User, lid: str) -> dict:
    got = _still_shown(db, u, [lid])
    if not got: raise HTTPException(404, "Not found")
    return got[0]


@router.get("/learn-route/saved")
def saved(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _part(req, db, u, "learnRouteSaved")
    return {"items": [LR._public(db, u, l, False) for l in _still_shown(db, u, _ids(db, SAVED_NS, u.id))]}


@router.put("/learn-route/saved/{lid}")
def save(lid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _part(req, db, u, "learnRouteSaved"); l = _one(db, u, lid)
    r = kv_lock(db, SAVED_NS, u.id, {"ids": []}); ids = [x for x in ((r.value or {}).get("ids") or []) if x != l["id"]]
    if len(ids) >= MAX_SAVED: raise HTTPException(400, f"You can save up to {MAX_SAVED}. Remove one first.")
    r.value = {"ids": [l["id"], *ids]}; db.commit()
    return {"saved": True}


@router.delete("/learn-route/saved/{lid}")
def unsave(lid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _part(req, db, u, "learnRouteSaved")
    r = kv_lock(db, SAVED_NS, u.id, {"ids": []}); r.value = {"ids": [x for x in ((r.value or {}).get("ids") or []) if x != lid[:40]]}; db.commit()
    return {"saved": False}


class PlanIn(BaseModel): stops: list[str] = Field(max_length=MAX_STOPS)


def _plan_json(db: Session, u: M.User, ids: list[str]) -> dict:
    stops = [l for l in _still_shown(db, u, ids) if l["kind"] == "physical"]; out = {"stops": [LR._public(db, u, l, True) for l in stops]}
    places = [l["address"] for l in stops if l.get("address")]
    if len(places) >= 2 and LR._on(db, u, "learnRouteNavigate"):      # one link through every stop, in the person's order; the maps app works out the way
        out["route"] = ("https://www.google.com/maps/dir/?api=1&destination=" + quote(places[-1], safe="")
                        + "&waypoints=" + quote("|".join(places[:-1]), safe=""))
    return out


@router.get("/learn-route/plan")
def plan(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _part(req, db, u, "learnRoutePlanner")
    return _plan_json(db, u, _ids(db, PLAN_NS, u.id))


@router.put("/learn-route/plan")
def set_plan(b: PlanIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _part(req, db, u, "learnRoutePlanner")
    ids = list(dict.fromkeys(s[:40] for s in b.stops))
    for lid in ids:
        if _one(db, u, lid)["kind"] != "physical": raise HTTPException(400, "Only places can be stops. An online course has no address.")
    r = kv_lock(db, PLAN_NS, u.id, {"ids": []}); r.value = {"ids": ids}; db.commit()
    return _plan_json(db, u, ids)


@router.get("/public/learn-route/categories")
def public_categories(db: Session = Depends(get_db)):
    """For the public site: names only, and only while the master and learnRouteLanding are on for everyone. No listing, no link, no person."""
    if not (LR._on(db, None, "learnRoute") and LR._on(db, None, "learnRouteLanding")): raise HTTPException(404, "Not found")
    items = sorted((c for c in LR._cats(db) if c.get("published") and c.get("enabled") and not c.get("archived")), key=lambda c: c.get("order", 0))
    return {"items": [{"id": c["id"], "name": c["name"]} for c in items]}
