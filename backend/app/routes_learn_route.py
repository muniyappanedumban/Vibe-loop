"""R186 Learn Route, Bucket 2 (tab vibeloop4): learning categories and listings, staff-managed and verified; nothing is made up.
Switches (all OFF, registered in config_resolver and feature_registry): learnRoute (master) AND the surface's own switch:
learnRouteMobile for X-Platform android/ios, learnRouteWeb for web; a request that names no platform gets nothing.
Then per part: learnRouteSearch (q), learnRoutePhysical / learnRouteOnline (kind), learnRouteFree / learnRoutePaid (price),
learnRouteNavigate (the maps link and the course link), learnRouteFeatured (the featured flag is shown).
  GET  /learn-route/categories                         published and enabled categories, in the admin's order
  GET  /learn-route/listings?category&kind&price&q     verified, published listings in this person's area
  GET  /learn-route/listings/{id}                      one of them; links only while learnRouteNavigate is on
  Staff (perm "content"), every change audited with a reason:
  GET/PUT /admin/learn-route/categories                the whole list (create, rename, reorder, publish, enable); a dropped id is archived
  POST /admin/learn-route/categories/starter           the owner's 20 categories, unpublished, once; never overwrites an edit
  GET/POST /admin/learn-route/listings, PUT /admin/learn-route/listings/{id}, POST .../{id}/verify|reject|archive
A listing shows only after a second step (verify) by staff; an edit puts it back to pending. Archive keeps the row (no silent deletion).
Stored: kv learnRoute/categories and kv learnRoute/l:<id>. No person's data is kept here."""
import hashlib, hmac, re, secrets
from typing import Literal
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["learn-route"])
NS, CATS = "learnRoute", "categories"
STAFF = perm("content")
MAX_LISTINGS, MAX_CATS = 2000, 60
STARTER = ["Schools and Colleges", "Universities", "Coaching Centres", "Training Institutes", "Skill Development Centres", "Coding and Technology",
           "Artificial Intelligence and Data Science", "Business and Entrepreneurship", "Digital Marketing", "Design and Creative Skills", "Languages",
           "Professional Certifications", "Career Development", "Workshops and Seminars", "Online Courses", "Free Learning Resources",
           "Paid Learning Resources", "Libraries and Study Centres", "Practical Training and Internships", "Other Learning Opportunities"]
HTTPS = re.compile(r"^https://[^\s/$.?#][^\s]{1,1990}$", re.I)
APP_LINK = re.compile(r"^[a-z][a-z0-9+.-]{1,30}://[^\s]{1,500}$", re.I)
PIN = re.compile(r"^\d{6}$")
NO_SCHEMES = {"javascript", "data", "file", "intent", "content", "vbscript", "about", "blob", "vibeloop", "loopvib", "http"}      # app links: an app's own scheme only


def _tag(uid: str) -> str:
    """Who added or edited a listing, as a one-way tag: enough to stop that person verifying it, never their id."""
    from .config import AI_HASH_KEY      # keyed: a guessed staff id cannot be hashed back to the tag without the server key
    return hmac.new(f"vl-learnroute:{AI_HASH_KEY}".encode(), uid.encode(), hashlib.sha256).hexdigest()[:16]


def _on(db: Session, u: M.User | None, key: str) -> bool:
    from .feature_center import may
    return may(db, u, key)


def _open(req: Request, db: Session, u: M.User) -> None:
    """The master and this surface's own switch, asked on the server: a hidden button is not the lock."""
    plat = (req.headers.get("x-platform") or "").lower()
    surface = "learnRouteMobile" if plat in ("android", "ios") else "learnRouteWeb" if plat == "web" else None
    if not surface or not (_on(db, u, "learnRoute") and _on(db, u, surface)): raise HTTPException(404, "Not found")


def _cats(db: Session) -> list[dict]:
    r = db.get(M.KV, (NS, CATS)); return list((r.value or {}).get("items") or []) if r else []


def _listing_rows(db: Session) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("l:%")).limit(MAX_LISTINGS)))


def _in_area(l: dict, u: M.User) -> bool:
    """Empty area = everywhere. Otherwise the person's own state, city or PIN (from their profile) must be on the listing's list."""
    a = l.get("area") or {}
    if not any(a.get(k) for k in ("states", "cities", "pins")): return True
    p = u.profile or {}
    mine = {"states": (getattr(u, "state", "") or "").strip().lower(), "cities": (getattr(u, "city", "") or "").strip().lower(), "pins": str(p.get("pin") or "")}
    return any(mine[k] and mine[k] in [x.lower() for x in (a.get(k) or [])] for k in ("states", "cities", "pins"))


def _maps_url(address: str) -> str:
    return "https://www.google.com/maps/search/?api=1&query=" + quote(address, safe="")


def _public(db: Session, u: M.User, l: dict, full: bool) -> dict:
    out = {"id": l["id"], "category": l["category"], "kind": l["kind"], "name": l["name"], "summary": l.get("summary", ""), "price": l["price"],
           "languages": l.get("languages") or []}
    if l["kind"] == "physical": out["address"] = l.get("address", "")
    if _on(db, u, "learnRouteFeatured"): out["featured"] = bool(l.get("featured"))
    if full:
        out["description"] = l.get("description", "")
        if l.get("priceText"): out["priceText"] = l["priceText"]
        if l.get("lat") is not None and _on(db, u, "learnRouteMap"): out["point"] = {"lat": l["lat"], "lng": l["lng"]}
        if _on(db, u, "learnRouteNavigate"):      # only verified listings get here, so every link is one staff checked
            if l["kind"] == "physical" and l.get("address"): out["navigate"] = _maps_url(l["address"])
            if l.get("url"): out["open"] = l["url"]
            if l.get("appLink"): out["appLink"] = l["appLink"]
        if _on(db, u, "learnRouteHush"): out["share"] = True      # the app draws "Send in Hush" only when this says so
    return out


def _shown(db: Session, u: M.User, l: dict, cats: dict) -> bool:
    if l.get("status") != "verified" or not l.get("published"): return False
    c = cats.get(l.get("category"))
    if not c or not c.get("published") or not c.get("enabled") or c.get("archived"): return False
    if l["kind"] == "physical" and not _on(db, u, "learnRoutePhysical"): return False
    if l["kind"] == "online" and not _on(db, u, "learnRouteOnline"): return False
    if l["price"] == "free" and not _on(db, u, "learnRouteFree"): return False
    if l["price"] in ("paid", "external") and not _on(db, u, "learnRoutePaid"): return False
    return _in_area(l, u)


@router.get("/learn-route/categories")
def categories(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(req, db, u)
    items = sorted((c for c in _cats(db) if c.get("published") and c.get("enabled") and not c.get("archived")), key=lambda c: c.get("order", 0))
    return {"items": [{"id": c["id"], "name": c["name"]} for c in items]}


@router.get("/learn-route/listings")
def listings(req: Request, category: str | None = Query(None, max_length=40), kind: Literal["physical", "online"] | None = None,
             price: Literal["free", "paid", "external"] | None = None, q: str | None = Query(None, max_length=80),
             u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(req, db, u)
    if q and not _on(db, u, "learnRouteSearch"): raise HTTPException(404, "Not found")
    cats = {c["id"]: c for c in _cats(db)}; needle = (q or "").strip().lower()
    out = []
    for r in _listing_rows(db):
        l = r.value or {}
        if not _shown(db, u, l, cats): continue
        if category and l.get("category") != category: continue
        if kind and l["kind"] != kind: continue
        if price and l["price"] != price: continue
        if needle and needle not in (l["name"] + " " + l.get("summary", "") + " " + l.get("description", "")).lower(): continue
        out.append(l)
    out.sort(key=lambda l: (not l.get("featured"), l["name"].lower()))
    return {"items": [_public(db, u, l, False) for l in out[:200]]}


@router.get("/learn-route/listings/{lid}")
def listing(lid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(req, db, u)
    r = db.get(M.KV, (NS, f"l:{lid[:40]}")); l = (r.value or {}) if r else {}
    if not l or not _shown(db, u, l, {c["id"]: c for c in _cats(db)}): raise HTTPException(404, "Not found")
    return _public(db, u, l, True)


# ---------------- staff ----------------
class DecideIn(BaseModel): reason: str = Field(min_length=3, max_length=300)


class CatIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]{1,39}$"); name: str = Field(min_length=2, max_length=80)
    published: bool = False; enabled: bool = True


class CatsIn(BaseModel):
    items: list[CatIn] = Field(max_length=MAX_CATS); reason: str = Field(min_length=3, max_length=300)


def _slug(name: str, taken: set) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or "category"; s = base
    while s in taken: s = f"{base}-{secrets.token_hex(2)}"
    return s


@router.get("/admin/learn-route/categories")
def admin_categories(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {"items": sorted(_cats(db), key=lambda c: (bool(c.get("archived")), c.get("order", 0)))}


@router.put("/admin/learn-route/categories")
def admin_put_categories(b: CatsIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, CATS, {"items": []}); old = {c["id"]: c for c in (r.value or {}).get("items") or []}
    names = [" ".join(i.name.split()).lower() for i in b.items]
    if len(set(names)) != len(names): raise HTTPException(400, "Each category needs its own name")
    out, seen = [], set()
    for n, i in enumerate(b.items):
        cid = i.id if i.id in old else _slug(i.name, set(old) | seen)
        if cid in seen: raise HTTPException(400, f"{cid}: listed twice")
        seen.add(cid)
        out.append({**old.get(cid, {}), "id": cid, "name": " ".join(i.name.split()), "order": n, "published": i.published, "enabled": i.enabled, "archived": False})
    for cid, c in old.items():      # dropped from the list: archived, never deleted (listings and saved places keep their category)
        if cid not in seen: out.append({**c, "archived": True, "published": False, "order": len(out)})
    r.value = {"items": out}
    audit(db, a.handle, "learnRoute.categories", f"{len(seen)} kept, {sum(1 for c in out if c['archived'])} archived: {b.reason}"[:500]); db.commit()
    return {"items": out}


@router.post("/admin/learn-route/categories/starter")
def admin_starter(b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, CATS, {"items": []}); cur = list((r.value or {}).get("items") or [])
    have = {c["name"].lower() for c in cur}; taken = {c["id"] for c in cur}; added = 0
    for name in STARTER:
        if name.lower() in have: continue
        cid = _slug(name, taken); taken.add(cid)
        cur.append({"id": cid, "name": name, "order": len(cur), "published": False, "enabled": True, "archived": False}); added += 1
    r.value = {"items": cur}
    audit(db, a.handle, "learnRoute.starter", f"{added} starter categories added, unpublished: {b.reason}"[:500]); db.commit()
    return {"added": added, "items": cur}


class AreaIn(BaseModel):
    states: list[str] = Field(default_factory=list, max_length=40); cities: list[str] = Field(default_factory=list, max_length=100)
    pins: list[str] = Field(default_factory=list, max_length=200)


class ListingIn(BaseModel):
    category: str = Field(min_length=2, max_length=40); kind: Literal["physical", "online"]
    name: str = Field(min_length=2, max_length=120); summary: str = Field(default="", max_length=200); description: str = Field(default="", max_length=2000)
    address: str = Field(default="", max_length=300); url: str = Field(default="", max_length=2000); appLink: str = Field(default="", max_length=500)
    price: Literal["free", "paid", "external"]; priceText: str = Field(default="", max_length=80)
    languages: list[str] = Field(default_factory=list, max_length=12); area: AreaIn = Field(default_factory=AreaIn)
    published: bool = False; featured: bool = False; reason: str = Field(min_length=3, max_length=300)
    business: str = Field(default="", max_length=60)      # the business that runs it (its id or the owner's @ID): only that one may advertise it (learn_route_ads.py)
    lat: float | None = None; lng: float | None = None      # the place on the map, optional (learnRouteMap); inside India only


def _business(db: Session, v: str) -> dict:
    """The business staff named, as its id; by its owner's @ID too. Nobody by that name: refused, never guessed."""
    v = v.strip()
    if not v: return {"business": ""}
    from . import models_ads as A
    a = db.get(A.Advertiser, v[:40]) or db.scalar(select(A.Advertiser).join(M.User, M.User.id == A.Advertiser.owner_id).where(M.User.handle == "@" + v.lstrip("@").lower()))
    if not a: raise HTTPException(400, "No business account with that ID")
    return {"business": a.id, "businessName": a.business_name}


def _clean(b: ListingIn, cats: dict) -> dict:
    c = cats.get(b.category)
    if not c or c.get("archived"): raise HTTPException(400, "Pick a category that exists")
    if b.kind == "physical" and len(b.address.strip()) < 8: raise HTTPException(400, "A place needs its full address")
    if b.kind == "online" and not b.url: raise HTTPException(400, "An online course needs the exact course or resource link")
    if b.url and not HTTPS.match(b.url.strip()): raise HTTPException(400, "Links must be full https addresses")
    if b.appLink and not APP_LINK.match(b.appLink.strip()): raise HTTPException(400, "The app link is not a link")
    if b.appLink and b.appLink.strip().split(":", 1)[0].lower() in NO_SCHEMES: raise HTTPException(400, "That kind of link can't be used")
    if b.appLink and not b.url: raise HTTPException(400, "An app link needs a website link to fall back to")
    if (b.lat is None) != (b.lng is None): raise HTTPException(400, "A map point needs both numbers")
    if b.lat is not None and (b.kind != "physical" or not (6.0 <= b.lat <= 37.6 and 68.0 <= b.lng <= 97.5)): raise HTTPException(400, "The map point must be a place inside India")
    pins = [p.strip() for p in b.area.pins if p.strip()]
    if any(not PIN.match(p) for p in pins): raise HTTPException(400, "PIN codes have six digits")
    trim = lambda xs: [" ".join(x.split())[:60] for x in xs if x.strip()]
    return {"category": b.category, "kind": b.kind, "name": " ".join(b.name.split()), "summary": b.summary.strip(), "description": b.description.strip(),
            "address": " ".join(b.address.split()) if b.kind == "physical" else "", "url": b.url.strip(), "appLink": b.appLink.strip(),
            "price": b.price, "priceText": b.priceText.strip(), "languages": trim(b.languages)[:12],
            "area": {"states": trim(b.area.states), "cities": trim(b.area.cities), "pins": pins}, "published": b.published, "featured": b.featured,
            **({"lat": round(b.lat, 5), "lng": round(b.lng, 5)} if b.lat is not None else {})}


@router.get("/admin/learn-route/listings")
def admin_listings(status: Literal["pending", "verified", "rejected", "archived"] | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = [{k: v for k, v in r.value.items() if k != "by"} for r in _listing_rows(db) if r.value and (status is None or r.value.get("status") == status)]
    return {"items": sorted(rows, key=lambda l: -(l.get("at") or 0))}


@router.post("/admin/learn-route/listings")
def admin_add_listing(b: ListingIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if len(_listing_rows(db)) >= MAX_LISTINGS: raise HTTPException(400, f"At most {MAX_LISTINGS} listings")
    l = {"id": "lr_" + secrets.token_hex(6), **_clean(b, {c["id"]: c for c in _cats(db)}), **_business(db, b.business), "status": "pending", "by": _tag(a.id), "at": M.now_ms()}
    db.add(M.KV(ns=NS, key=f"l:{l['id']}", value=l))
    audit(db, a.handle, "learnRoute.listing_add", f"{l['id']} {l['name']}: {b.reason}"[:500]); db.commit()
    return l


def _locked(db: Session, lid: str) -> M.KV:
    r = db.get(M.KV, (NS, f"l:{lid[:40]}"), with_for_update=True)
    if not r or not r.value: raise HTTPException(404, "No such listing")
    return r


@router.put("/admin/learn-route/listings/{lid}")
def admin_edit_listing(lid: str, b: ListingIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = _locked(db, lid); cur = r.value
    if cur.get("status") == "archived": raise HTTPException(409, "Bring it back from the archive first")
    r.value = {**cur, **_clean(b, {c["id"]: c for c in _cats(db)}), **({"businessName": "", **_business(db, b.business)} if "business" in b.model_fields_set else {}), "status": "pending", "by": _tag(a.id), "at": M.now_ms()}      # an edit is checked again, by somebody else
    audit(db, a.handle, "learnRoute.listing_edit", f"{lid}: {b.reason}"[:500]); db.commit()
    return r.value


def _decide(lid: str, b: DecideIn, a: M.User, db: Session, to: str, allowed: tuple) -> dict:
    r = _locked(db, lid); cur = r.value
    if cur.get("status") not in allowed: raise HTTPException(409, f"This listing is {cur.get('status')}")
    if to == "verified" and cur.get("by") == _tag(a.id): raise HTTPException(403, "Somebody else checks it: you added or last edited this listing")
    r.value = {**cur, "status": to, "decidedAt": M.now_ms()}
    audit(db, a.handle, f"learnRoute.listing_{to}", f"{lid} {cur.get('name', '')}: {b.reason}"[:500])
    from .routes_learn_route_more import tell_savers; tell_savers(db, {**r.value}, was=cur.get("status"))
    db.commit()
    return r.value


@router.post("/admin/learn-route/listings/{lid}/verify")
def admin_verify(lid: str, b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _decide(lid, b, a, db, "verified", ("pending", "rejected"))


@router.post("/admin/learn-route/listings/{lid}/reject")
def admin_reject(lid: str, b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _decide(lid, b, a, db, "rejected", ("pending", "verified"))


@router.post("/admin/learn-route/listings/{lid}/archive")
def admin_archive(lid: str, b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _decide(lid, b, a, db, "archived", ("pending", "verified", "rejected"))


@router.post("/admin/learn-route/listings/{lid}/restore")
def admin_restore(lid: str, b: DecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _decide(lid, b, a, db, "pending", ("archived",))
