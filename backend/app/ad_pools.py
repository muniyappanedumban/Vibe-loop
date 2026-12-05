"""R170 part (a): house and external campaigns on the ONE ad engine (features.adPools, OFF). Design: .coord/R170_ENGINE_DESIGN_vibeloop3bg.md.

A campaign is "external" (every business campaign, as before) or "house": an owned product (VibeLoop, Dendo, NXA Ride, …: tab vibeloop4's
ProductRegistry, app_family.product) advertised by the platform itself. vibeloop1, 5 Dec: one platform Advertiser account per owned product, so
reports split by product and the engine stays unchanged.
  POST /admin/adpools/house-account {productId, ownerHandle, reason}   Super Admin's config perm: the product's own advertiser account, owned by an
                                                                       account staff name (its official account); verified, never charged
  POST /admin/adpools/campaigns {productId, name, startAt, endAt, placements, targeting?, budget?}   a house campaign (draft), then the normal review
  GET  /admin/adpools                                                  products with a house account, and their campaigns
Rules: a house campaign is never charged and never booked as ad revenue (the event and fixed-price charge paths skip it; what it delivered is
counted as usual, cost 0). A business can't make one: only these staff routes mark a campaign house (KV adpool/<campaignId>). Missing mark =
external. campaign_pool(db, cid) answers for tab vibeloop4's InstallTrack (house_cross vs paid). Inventory per placement and zones: parts (b), (c)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["ad-pools"])
STAFF = perm("config")
NS = "adpool"


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "adPools") is True


def campaign_pool(db: Session, cid: str) -> str:
    """'house' or 'external'. Cached on the session (asked per event)."""
    memo = db.info.setdefault("adpool", {})
    if cid not in memo:
        r = db.get(M.KV, (NS, cid)); memo[cid] = (r.value or {}).get("pool", "external") if r and isinstance(r.value, dict) else "external"
    return memo[cid]


def is_house(db: Session, c: A.Campaign) -> bool: return campaign_pool(db, c.id) == "house"


def product_of(db: Session, cid: str) -> str | None:
    """The owned product a house campaign advertises (None for a business's campaign)."""
    r = db.get(M.KV, (NS, cid)); return (r.value or {}).get("productId") if r and isinstance(r.value, dict) else None


def house_may_run(db: Session, c: A.Campaign) -> bool:
    """A house campaign runs only while its product is active, authorised for ads and not paused (tab vibeloop4's ProductRegistry: a Super Admin's
    quick stop is product.paused). A product the registry doesn't know (the stand-in here) runs while the switch is on. Cached per request."""
    memo = db.info.setdefault("adpool_ok", {})
    if c.id not in memo:
        r = db.get(M.KV, (NS, c.id)); pid = (r.value or {}).get("productId") if r and isinstance(r.value, dict) else None
        p = product(db, pid) if pid else None
        memo[c.id] = on(db) and bool(p) and not p.get("paused") and p.get("status", "active") == "active" and p.get("adAuthorised", True) is not False
    return memo[c.id]


def product(db: Session, pid: str) -> dict | None:
    """Tab vibeloop4's ProductRegistry when it is there; until then a product named by staff here (id and name only)."""
    try:
        from .app_family import product as reg
    except ModuleNotFoundError as e:
        if e.name not in ("app.app_family", "app_family"): raise      # vibeloop4: only a missing registry module falls back, never an error inside it
        r = db.get(M.KV, (NS, f"_product:{pid}")); return r.value if r and isinstance(r.value, dict) else None
    return reg(db, pid)


def house_account(db: Session, pid: str) -> A.Advertiser | None:
    r = db.get(M.KV, (NS, f"_house:{pid}")); aid = (r.value or {}).get("advertiserId") if r and isinstance(r.value, dict) else None
    return db.get(A.Advertiser, aid) if aid else None


class HouseAccountIn(BaseModel):
    productId: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,39}$"); productName: str = Field(default="", max_length=120)
    ownerHandle: str = Field(min_length=2, max_length=40); reason: str = Field(min_length=10, max_length=300)


@router.post("/admin/adpools/house-account")
def make_house_account(b: HouseAccountIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    from .v2common import find_by_handle
    p = product(db, b.productId)
    if p is None:
        if not b.productName.strip(): raise HTTPException(400, "Name the product (or add it to the product registry first)")
        p = {"id": b.productId, "name": b.productName.strip(), "ownership": "platform"}; db.merge(M.KV(ns=NS, key=f"_product:{b.productId}", value=p))
    if p.get("ownership", "platform") != "platform": raise HTTPException(400, "Only a platform-owned product runs house campaigns")
    if house_account(db, b.productId): raise HTTPException(409, "This product already has its house account")
    o = find_by_handle(db, b.ownerHandle)
    if not o or o.suspended: raise HTTPException(404, "No such account")
    if db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == o.id)): raise HTTPException(409, "That account already has a business account: name the product's own account")
    adv = A.Advertiser(owner_id=o.id, business_name=str(p.get("name") or b.productId)[:120], email="", category="other", status="verified",
                       review_note=f"house account of {b.productId}", reviewed_by=a.handle)
    db.add(adv); db.flush()
    db.merge(M.KV(ns=NS, key=f"_house:{b.productId}", value={"advertiserId": adv.id, "by": a.handle, "at": M.now_ms(), "reason": b.reason}))
    audit(db, a.handle, "adpools.house_account", f"{b.productId} {adv.id} {o.handle}: {b.reason}"[:500]); db.commit()
    return {"productId": b.productId, "advertiserId": adv.id}


class HouseCampaignIn(BaseModel):
    productId: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,39}$"); name: str = Field(min_length=1, max_length=120)
    startAt: int; endAt: int; placements: list[str] = Field(default_factory=lambda: ["feed"], min_length=1, max_length=8)
    targeting: dict = Field(default_factory=dict); postId: str | None = Field(default=None, max_length=40); budget: int = Field(default=0, ge=0)


@router.post("/admin/adpools/campaigns")
def make_house_campaign(b: HouseCampaignIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """A house campaign of the product's house account, sent at once to the same review as any campaign. budget 0 = no cap on delivery
    (nothing is charged); a number caps impressions the same way a budget does (in paise of the list price, never charged)."""
    if not on(db): raise HTTPException(404, "Not found")
    from . import ad_zones as ZN
    from .ads_auction import PLACEMENTS
    adv = house_account(db, b.productId)
    if not adv: raise HTTPException(404, "Make the product's house account first")
    if b.endAt <= b.startAt: raise HTTPException(400, "endAt must be after startAt")
    if any(p not in PLACEMENTS or p.startswith("hush_") for p in b.placements): raise HTTPException(400, "House campaigns run on public Glow placements only")
    c = A.Campaign(advertiser_id=adv.id, name=b.name.strip(), type="sponsored_post" if b.postId else "profile_promotion", objective="reach", post_id=b.postId,
                   creative={}, pricing="cpm", budget=b.budget or 1_000_000_000, daily_cap=None, start_at=b.startAt, end_at=b.endAt,
                   targeting=ZN.clean(dict(b.targeting or {})), placements=list(dict.fromkeys(b.placements)))
    c.status = "pending"      # straight to the same review as any campaign (no wallet, nothing to pay)
    db.add(c); db.flush()
    db.merge(M.KV(ns=NS, key=c.id, value={"pool": "house", "productId": b.productId, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "adpools.house_campaign", f"{b.productId} {c.id} {c.name}"); db.commit()
    return {"id": c.id, "status": c.status, "pool": "house", "productId": b.productId}


@router.get("/admin/adpools")
def list_pools(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    houses = {r.key.split(":", 1)[1]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("\\_house:%", escape="\\")))}
    marks = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.not_like("\\_%", escape="\\")))}
    cs = db.scalars(select(A.Campaign).where(A.Campaign.id.in_(list(marks)))).all() if marks else []
    return {"on": on(db), "products": [{"productId": pid, "advertiserId": v.get("advertiserId")} for pid, v in houses.items()],
            "houseCampaigns": [{"id": c.id, "name": c.name, "status": c.status, "productId": marks[c.id].get("productId"), "impressions": c.impressions, "clicks": c.clicks} for c in cs]}


# ---------------- R170 (b): which pool each placement serves ----------------
POOLS = ("external", "house", "mixed")
INV = "adinv"      # KV adinv/<placement> = {pool, by, at, reason, proposed?: {pool: "mixed", by, at, reason}}


def place_pool(db: Session, place: str) -> str:
    """What a placement serves: 'external' (every placement until staff change it, as before), 'house', or 'mixed' (both in one auction, only
    after a second staff member confirmed it). With the switch off: 'external' plus house campaigns never exist, so nothing changes."""
    memo = db.info.setdefault("adinv", {})
    if place not in memo:
        r = db.get(M.KV, (INV, place)); v = r.value if r and isinstance(r.value, dict) else {}
        memo[place] = v.get("pool") if v.get("pool") in POOLS else "external"
    return memo[place]


def serves(db: Session, place: str, house: bool) -> bool:
    """May a campaign of this pool fill this placement? House inventory left unused never passes to external ads, and the other way round."""
    p = place_pool(db, place)
    return p == "mixed" or (p == "house") == house


class InventoryIn(BaseModel):
    pool: str = Field(pattern="^(external|house|mixed)$"); reason: str = Field(min_length=10, max_length=300)


@router.put("/admin/adpools/inventory/{place}")
def put_inventory(place: str, b: InventoryIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """House or external takes effect at once. Mixed needs two people: the first asks, a different staff member confirms with the same choice."""
    from .ads_auction import PLACEMENTS
    if not on(db): raise HTTPException(404, "Not found")
    if place not in PLACEMENTS or place.startswith("hush_"): raise HTTPException(400, "Pools are for public Glow placements")
    from .kvutil import kv_lock
    r = kv_lock(db, INV, place); v = dict(r.value or {})
    if b.pool == "mixed" and v.get("pool") != "mixed":
        prop = v.get("proposed") or {}
        if not prop or prop.get("pool") != "mixed":
            v["proposed"] = {"pool": "mixed", "by": a.id, "handle": a.handle, "at": M.now_ms(), "reason": b.reason}; r.value = v
            audit(db, a.handle, "adpools.inventory.ask", f"{place} mixed: {b.reason}"[:500]); db.commit()
            return {"place": place, "pool": v.get("pool", "external"), "waitingFor": "a second staff member to confirm mixing"}
        if prop.get("by") == a.id: raise HTTPException(409, "A second staff member confirms mixing")
    v = {"pool": b.pool, "by": a.handle, "at": M.now_ms(), "reason": b.reason, **({"confirmedFrom": v["proposed"]["handle"]} if b.pool == "mixed" and v.get("proposed") else {})}
    r.value = v; db.info.pop("adinv", None)
    audit(db, a.handle, "adpools.inventory", f"{place} -> {b.pool}: {b.reason}"[:500]); db.commit()
    return {"place": place, "pool": b.pool}


@router.get("/admin/adpools/inventory")
def get_inventory(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .ads_auction import PLACEMENTS
    return {p: {"pool": place_pool(db, p), **({"proposed": (db.get(M.KV, (INV, p)).value or {}).get("proposed")} if db.get(M.KV, (INV, p)) else {})}
            for p in PLACEMENTS if not p.startswith("hush_")}
