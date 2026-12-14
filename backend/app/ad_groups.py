"""L1549 ad groups (features.adGroups, OFF). A campaign's creatives can be put in groups; a group only NARROWS the campaign, never widens it:
its own on/off, a subset of the campaign's placements, its own language / city / hours / interest choices, its own place (a circle) and its own budget for a day, on top of the campaign's (15 Dec).
Budget, pricing, review and billing stay with the campaign (one engine); a creative in no group runs as before. Kept in KV ad_groups/<campaign id>.

  GET /business/campaigns/{cid}/groups      campaigns.read
  PUT /business/campaigns/{cid}/groups      {groups: [{id?, name, on, placements[], targeting{langs?, cities?, hours?, interests?}, creatives[]}]}  ≤ 10, audited
Delivery (routes_ad_creatives.for_slot): a creative in a group shows only while the group is on, in its placements, and to a viewer the group's
choices allow. City and interest choices follow the campaign rules: known adults only; interests only with personalized ads on."""
import re, secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from . import ad_targeting as AT
from .db import get_db
from .security import audit, current_user

router = APIRouter(tags=["ad-groups"])
NS = "ad_groups"
GID = re.compile(r"^g_[a-z0-9]{6,12}$")


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "adGroups") is True


def groups(db: Session, cid: str) -> list[dict]:
    k = ("adgroups", cid)
    if k not in db.info:
        r = db.get(M.KV, (NS, cid)); db.info[k] = list((r.value or {}).get("groups") or []) if r and isinstance(r.value, dict) else []
    return db.info[k]


def creative_ok(db: Session, c: A.Campaign, crid: str, place: str, u: M.User, now: int) -> bool:
    """Whether a creative may show here and to this viewer, given its group (True when groups are off or it is in none)."""
    if not on(db): return True
    g = next((x for x in groups(db, c.id) if crid in (x.get("creatives") or [])), None)
    if g is None: return True
    if not g.get("on"): return False
    if g.get("placements") and place not in g["placements"]: return False
    t = g.get("targeting") or {}
    from .adult import is_known_adult
    if t.get("cities") and not is_known_adult(u): return False
    if not AT.allowed(u, t, now, db.info.get("app_version")): return False
    if t.get("radius"):      # its own circle: the same checks as a campaign's (known adults, their area or PIN code, never who said no)
        from . import ad_people as PPL
        if not is_known_adult(u) or not (PPL._near(t, db.info.get("viewer_at")) or PPL._pin_near(db, u, t)): return False
    if g.get("dayCap") and left_today(db, c, crid, _day(now)) == 0: return False
    if t.get("interests"):
        from .ads_auction import personalized
        from .interests import for_ads
        if not personalized(u, db) or not (for_ads(u) & set(t["interests"])): return False
    return True


def _day(now: int) -> str:
    from .activity import today
    return today(now)

def left_today(db: Session, c: A.Campaign, crid: str | None, d: str) -> int | None:
    """Paise the ad's group may still spend today; None = no group or no budget of its own."""
    if not crid or not on(db): return None
    g = next((x for x in groups(db, c.id) if crid in (x.get("creatives") or [])), None)
    if not g or not g.get("dayCap"): return None
    from .ad_parts import spent_by
    return max(0, int(g["dayCap"]) - spent_by(db, c.id, g["creatives"], d))


class GroupIn(BaseModel):
    id: str | None = Field(default=None, max_length=20); name: str = Field(min_length=1, max_length=60); on: bool = True
    placements: list[str] = Field(default_factory=list, max_length=12); targeting: dict = Field(default_factory=dict)
    creatives: list[str] = Field(default_factory=list, max_length=50); dayCap: int | None = Field(default=None, ge=100, le=100_000_000)      # paise


class GroupsIn(BaseModel):
    groups: list[GroupIn] = Field(max_length=10)


def _owned(db: Session, u: M.User, cid: str) -> A.Campaign:
    if not on(db): raise HTTPException(404, "Not found")
    from .routes_advertisers import owned_campaign
    return owned_campaign(db, u, cid)[1]


@router.get("/business/campaigns/{cid}/groups")
def get_groups(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _owned(db, u, cid); return {"groups": groups(db, c.id)}


@router.put("/business/campaigns/{cid}/groups")
def put_groups(cid: str, b: GroupsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _owned(db, u, cid)
    if c.status in ("completed", "cancelled", "rejected", "archived"): raise HTTPException(409, "This campaign has ended")
    from .routes_ad_creatives import AdCreative
    mine = set(db.scalars(select(AdCreative.id).where(AdCreative.campaign_id == c.id)))
    out, seen_cr, seen_id = [], set(), set()
    for g in b.groups:
        gid = g.id if g.id and GID.match(g.id) else "g_" + secrets.token_hex(4)
        if gid in seen_id: raise HTTPException(400, "Two groups have the same id")
        seen_id.add(gid)
        if any(p not in (c.placements or []) for p in g.placements): raise HTTPException(400, f"{g.name}: a group can only use the campaign's own placements")
        t = dict(g.targeting)
        if set(t) - {"langs", "cities", "hours", "interests", "radius"}: raise HTTPException(400, f"{g.name}: a group can choose languages, cities, hours, interests and a place")
        ints = t.pop("interests", None); spot = t.pop("radius", None); t = AT.clean(t)
        if spot:
            from .routes_advertisers import check_radius
            t["radius"] = check_radius(db, spot)
        if g.dayCap and g.dayCap > c.budget: raise HTTPException(400, f"{g.name}: the budget for a day can't be more than the campaign's budget")
        if ints is not None:
            if not isinstance(ints, list) or len(ints) > 20 or any(not isinstance(x, str) or not 1 <= len(x.strip()) <= 40 for x in ints): raise HTTPException(400, f"{g.name}: interests, up to 20 words")
            t["interests"] = sorted({x.strip().lower() for x in ints})
        crs = list(dict.fromkeys(g.creatives))
        if set(crs) - mine: raise HTTPException(400, f"{g.name}: only this campaign's creatives")
        if set(crs) & seen_cr: raise HTTPException(400, "A creative can be in one group only")
        seen_cr |= set(crs)
        out.append({"id": gid, "name": g.name.strip(), "on": g.on, "placements": sorted(set(g.placements)), "targeting": t, "creatives": crs, **({"dayCap": g.dayCap} if g.dayCap else {})})
    db.merge(M.KV(ns=NS, key=c.id, value={"groups": out})); db.info.pop(("adgroups", c.id), None)
    audit(db, u.handle, "ads.groups", f"{c.id}: {len(out)} groups, {sum(1 for g in out if g['on'])} on"); db.commit()
    return {"groups": out}
