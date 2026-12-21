"""Next phase, Ads lane (owner yes 21 Dec; next_phase.IDEAS 37, 38, 39, 44, 53, 54 and the district radius, idea 7 of vibeloop1's list).
Every part is its own switch in next_phase.py, OFF, per person and per state through the Feature Center; RAJI may only suggest them.
Nothing here charges, holds or moves money: it only narrows who sees a campaign, orders the auction a little, or counts real events.
It extends routes_advertisers.slot (one check per candidate) and ads_auction.run (one factor on the rank); no second ad system.

  54 electionSafe     the admin names a state and dates (the Election Commission's quiet period, typed with its source); political
                      advertisers' campaigns do not serve to people in that state on those days
  38 weatherAds       the advertiser picks rain / hot / cold; the admin (or a free source later) sets today's weather per state;
                      a campaign that picked a weather serves only where that weather is set today
  44 festivalBooster  a campaign that opts in ranks up to the admin's factor (at most 1.5) on a CHECKED festival day of the viewer's
                      state (ad_tools festivals: a person checked the date and its source)
  53 regionalAdPacks  the admin keeps ready audiences (states + languages); a campaign that names one serves only inside it
   7 district radius  a campaign may list districts; it then serves only to people whose district is known and listed
  39 budgetGuard      the advertiser sets a share of the total budget for one India day (5-100 %); past it, the campaign sits out
                      until tomorrow (no pause is written, nothing to undo)
  37 footfallAds      a count, never a guess: people who clicked the campaign and then ordered from the advertiser's own shop
                      within 7 days

  GET|PUT /business/campaigns/{cid}/next     the advertiser's own choices for one campaign
  GET     /business/campaigns/{cid}/footfall
  GET|PUT /admin/ads/next                    {elections:[{state, from, to, source}], weather:{state: kind}, packs:[{id, name, states, langs}],
                                              festivalFactor, reason}   marketing.read / marketing.write, audited
  GET     /ads/packs                         the pack names an advertiser may pick"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from . import models_ads as A
from .db import get_db
from .kvutil import kv_put
from .perms import perm
from .realtime import feature
from .security import audit, current_user

router = APIRouter(tags=["next-ads"])
from .config_resolver import BASE  # noqa: E402
from .feature_registry import META  # noqa: E402
BASE["features"].setdefault("districtAds", False); META["districtAds"] = ("both", "vibeloop4", "normal", [])   # idea 7: districts on a campaign
NS, OWN = "npAds", "npAdsC"
WEATHER = ("rain", "hot", "cold")
DAY = 86_400_000


def _ist(now: int) -> str: from .activity import today; return today(now)
def kv_get(db: Session, ns: str, key: str) -> dict | None: r = db.get(M.KV, (ns, key)); return r.value if r and isinstance(r.value, dict) else None
def cfg(db: Session) -> dict: return {"elections": [], "weather": {}, "packs": [], "festivalFactor": 1.2, **(kv_get(db, NS, "cfg") or {})}
def own(db: Session, cid: str) -> dict: return kv_get(db, OWN, cid) or {}
def _on(db: Session, u: M.User | None, k: str) -> bool: return feature(db, u, k) is True
def _lang(u: M.User) -> str: return str(((u.settings or {}).get("lang") or (u.settings or {}).get("language") or "")).lower()[:5]


def keep(db: Session, u: M.User, c: A.Campaign, now: int) -> str | None:
    """None when the campaign may serve to this person now; else the reason it sits out (shown in ads_delivery's outcome)."""
    o, st, today = own(db, c.id), (u.state or "").upper(), _ist(now)
    if _on(db, u, "electionSafe") and st:
        kind = (kv_get(db, "adv_kind", c.advertiser_id) or {}).get("kind")
        if kind == "political" and any(e.get("state") == st and e.get("from", "") <= today <= e.get("to", "") for e in cfg(db)["elections"]): return "electionQuiet"
    if o.get("weather") and _on(db, u, "weatherAds") and cfg(db)["weather"].get(st) != o["weather"]: return "weather"
    if o.get("pack") and _on(db, u, "regionalAdPacks"):
        p = next((x for x in cfg(db)["packs"] if x.get("id") == o["pack"]), None)
        if not p or (p.get("states") and st not in p["states"]) or (p.get("langs") and _lang(u) not in p["langs"]): return "pack"
    if o.get("districts") and _on(db, u, "districtAds"):
        from .promotions import district_of
        if district_of(u) not in o["districts"]: return "district"
    if o.get("guardPct") and _on(db, u, "budgetGuard") and c.budget:
        spent = db.scalar(select(func.coalesce(func.sum(A.AdEvent.cost), 0)).where(A.AdEvent.campaign_id == c.id, A.AdEvent.day == today)) or 0
        if spent * 100 >= c.budget * int(o["guardPct"]): return "budgetGuard"
    return None


def boost(db: Session, u: M.User, c: A.Campaign, now: int) -> float:
    """1.0, or the admin's festival factor (at most 1.5) on a checked festival day of the viewer's state for a campaign that opted in."""
    if not own(db, c.id).get("festivalBoost") or not _on(db, u, "festivalBooster"): return 1.0
    from .ad_tools import _checks
    today, st = _ist(now), (u.state or "").upper()
    if any(key.split("|")[0] == today and (not v.get("states") or st in v["states"]) for key, v in _checks(db).items()):
        return max(1.0, min(1.5, float(cfg(db).get("festivalFactor") or 1.0)))
    return 1.0


def _mine(db: Session, u: M.User, cid: str) -> A.Campaign:
    c = db.get(A.Campaign, cid); a = c and db.get(A.Advertiser, c.advertiser_id)
    if not a or a.owner_id != u.id: raise HTTPException(404, "Not found")
    return c


class OwnIn(BaseModel):
    weather: str | None = None; pack: str | None = Field(None, max_length=40); districts: list[str] = Field(default_factory=list, max_length=60)
    guardPct: int | None = Field(None, ge=5, le=100); festivalBoost: bool = False


@router.get("/business/campaigns/{cid}/next")
def get_own(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mine(db, u, cid)
    return {**own(db, cid), "on": {k: _on(db, u, k) for k in ("weatherAds", "regionalAdPacks", "districtAds", "budgetGuard", "festivalBooster", "footfallAds")}}


@router.put("/business/campaigns/{cid}/next")
def put_own(cid: str, b: OwnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mine(db, u, cid)
    if b.weather and b.weather not in WEATHER: raise HTTPException(400, "Pick rain, hot or cold")
    if b.pack and not any(p.get("id") == b.pack for p in cfg(db)["packs"]): raise HTTPException(400, "That audience pack is not offered")
    v = {k: x for k, x in b.model_dump().items() if x not in (None, [], False)}
    v["districts"] = sorted({d.strip()[:90] for d in b.districts if d.strip()}) or None
    v = {k: x for k, x in v.items() if x is not None}
    kv_put(db, OWN, cid, v); audit(db, u.handle, "ads.next.own", f"{cid} {sorted(v)}"); db.commit()
    return get_own(cid, u, db)


@router.get("/business/campaigns/{cid}/footfall")
def footfall(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """People who clicked, then ordered from a shop the advertiser's owner runs within 7 days of their first click. Counts only."""
    c = _mine(db, u, cid)
    if not _on(db, u, "footfallAds"): raise HTTPException(404, "Not found")
    from . import models_shop as S
    owner = db.get(A.Advertiser, c.advertiser_id).owner_id
    stores = set(db.scalars(select(S.ShopStore.id).where(S.ShopStore.owner_id == owner)))
    first = dict(db.execute(select(A.AdEvent.user_id, func.min(A.AdEvent.at)).where(A.AdEvent.campaign_id == cid, A.AdEvent.kind == "click").group_by(A.AdEvent.user_id)).all())
    came = 0
    if stores and first:
        rows = db.execute(select(S.ShopOrder.buyer_id, S.ShopOrder.at).join(S.ShopOrderPart, S.ShopOrderPart.order_id == S.ShopOrder.id)
                          .where(S.ShopOrderPart.store_id.in_(stores), S.ShopOrder.buyer_id.in_(list(first)))).all()
        came = len({b for b, at in rows if first[b] <= at <= first[b] + 7 * DAY})
    return {"clicked": len(first), "ordered": came, "stores": len(stores), "days": 7}


class Election(BaseModel): state: str = Field(min_length=2, max_length=4); from_: str = Field(alias="from", pattern=r"^\d{4}-\d{2}-\d{2}$"); to: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); source: str = Field(min_length=4, max_length=200)
class Pack(BaseModel): id: str = Field(pattern=r"^[a-z0-9-]{2,40}$"); name: str = Field(min_length=2, max_length=60); states: list[str] = Field(default_factory=list, max_length=40); langs: list[str] = Field(default_factory=list, max_length=12)
class CfgIn(BaseModel):
    elections: list[Election] = Field(default_factory=list, max_length=60); weather: dict[str, str] = Field(default_factory=dict)
    packs: list[Pack] = Field(default_factory=list, max_length=40); festivalFactor: float = Field(1.2, ge=1.0, le=1.5); reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/ads/next")
def admin_get(a: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)): return cfg(db)


@router.put("/admin/ads/next")
def admin_put(b: CfgIn, a: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    from .geo_india import STATES
    ok = {s[0] for s in STATES}
    bad = [s for s in [*(e.state.upper() for e in b.elections), *(k.upper() for k in b.weather), *(s.upper() for p in b.packs for s in p.states)] if s not in ok]
    if bad: raise HTTPException(400, f"Unknown state: {', '.join(sorted(set(bad)))}")
    if any(v not in WEATHER for v in b.weather.values()): raise HTTPException(400, "Weather is rain, hot or cold")
    if any(e.to < e.from_ for e in b.elections): raise HTTPException(400, "An end date is before its start")
    v = {"elections": [{"state": e.state.upper(), "from": e.from_, "to": e.to, "source": e.source.strip()} for e in b.elections],
         "weather": {k.upper(): x for k, x in b.weather.items()}, "festivalFactor": b.festivalFactor,
         "packs": [{"id": p.id, "name": p.name.strip(), "states": sorted({s.upper() for s in p.states}), "langs": sorted({x.lower()[:5] for x in p.langs})} for p in b.packs],
         "by": a.handle, "at": M.now_ms()}
    kv_put(db, NS, "cfg", v); audit(db, a.handle, "ads.next.cfg", b.reason[:200]); db.commit()
    return cfg(db)


@router.get("/ads/packs")
def packs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "regionalAdPacks"): return {"items": []}
    return {"items": [{"id": p["id"], "name": p["name"], "states": p["states"], "langs": p["langs"]} for p in cfg(db)["packs"]]}
