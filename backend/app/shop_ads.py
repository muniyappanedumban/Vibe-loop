"""Small-shop ads (owner, 14 Dec). One module on top of the campaign code: nothing here is a second kind of campaign, pause or price.

  GET  /business/ads/options                     what this person may use right now (switches, policy limits)
  POST /business/ads/easy                        one form -> an ordinary draft campaign with its picture or text, and its quote   (adsEasy)
  POST /business/campaigns/{cid}/hold            pause (ad_hold), and with `until` it starts again by itself                     (adsHold)
  POST /business/campaigns/{cid}/run-again       resume (the same gates as resume), end date kept or moved by the held time      (adsHold)

Every switch is OFF. The admin closes the app or the Ads website by itself in the ads policy (`shop`)."""
import logging, threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, object_session
from . import models as M, models_ads as A, ad_hold as HOLD
from .db import get_db
from .realtime import feature
from .security import audit, current_user

log = logging.getLogger("vibeloop.shopads")
router = APIRouter(tags=["ads-shop"])
DAY = 86_400_000
IST = 19_800_000
MOST_ADDED = 90      # days a campaign's end can move in all, on top of the 90 it may run
SWITCHES = {"easy": "adsEasy", "hold": "adsHold", "slots": "adsSlots", "slotPrices": "adsSlotPrices", "age": "adsAge", "gender": "adsGender",
            "device": "adsDevice", "readLang": "adsReadLang", "smallZones": "adsSmallZones", "raji": "adsRajiFill"}
DEFAULTS = {"app": True, "web": True, "minSlotMinutes": 30, "holdsPerDay": 5, "minPeople": 1000}
RANGES = {"minSlotMinutes": (15, 720), "holdsPerDay": (1, 50), "minPeople": (1000, 100_000)}
NO_AGE_GENDER = ("jobs", "property", "loans")


# ---------------- what is open ----------------
def settings(pol: dict) -> dict: return {**DEFAULTS, **(pol.get("shop") or {})}

def check_settings(old: dict, v) -> dict:
    if not isinstance(v, dict) or set(v) - set(DEFAULTS): raise HTTPException(400, f"shop: {', '.join(DEFAULTS)}")
    for k, x in v.items():
        if k in ("app", "web"):
            if not isinstance(x, bool): raise HTTPException(400, f"shop.{k} must be true/false")
        elif isinstance(x, bool) or not isinstance(x, int) or not RANGES[k][0] <= x <= RANGES[k][1]: raise HTTPException(400, f"shop.{k} must be {RANGES[k][0]}-{RANGES[k][1]}")
    return {**DEFAULTS, **old, **v}

def surface_open(pol: dict) -> bool:
    """The app and the Ads website each have their own admin switch. A request that names neither (a script) needs both."""
    from .feature_registry import CLIENT
    plat = (CLIENT.get() or {}).get("platform"); s = settings(pol)
    return s["app"] if plat in ("android", "ios") else s["web"] if plat == "web" else s["app"] and s["web"]

def on(db: Session, u: M.User | None, part: str) -> bool:
    from .routes_advertisers import policy
    return feature(db, u, SWITCHES[part]) is True and surface_open(policy(db))

def need(db: Session, u: M.User, part: str) -> None:
    if not on(db, u, part): raise HTTPException(404, "Not found")

@router.get("/business/ads/options")
def options(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ad_pricing import account_types, price
    from .routes_advertisers import policy, radius_policy
    pol = policy(db); s = settings(pol); rp = radius_policy(db)
    return {"on": {k: on(db, u, k) for k in SWITCHES}, "slots": [], "minBudget": pol["minBudget"], "cpm": price(pol, {}, db, places(pol), account_types(db, u))["cpm"],
            "radius": {k: rp[k] for k in ("enabled", "minKm", "maxKm")}, "minSlotMinutes": s["minSlotMinutes"], "maxZones": 5, "maxPins": 100,
            "holdsPerDay": s["holdsPerDay"], "minPeople": s["minPeople"], "noAgeGender": list(NO_AGE_GENDER)}


# ---------------- easy ad ----------------
def places(pol: dict) -> list[str]:
    """Where an easy ad runs: the Glow places the admin sells (a photo and a text ad both fit there)."""
    return [p for p in ("feed", "explore") if p in pol["placements"]]

class Place(BaseModel):
    lat: float | None = Field(default=None, ge=-90, le=90); lng: float | None = Field(default=None, ge=-180, le=180); km: float | None = Field(default=None, gt=0, le=500)
    pins: list[str] | None = Field(default=None, min_length=1, max_length=100); label: str = Field(default="", max_length=80)

class EasyIn(BaseModel):
    line: str = Field(min_length=3, max_length=80)
    photo: str | None = Field(default=None, max_length=200, pattern=r"^/media/[\w-]+(\.\w+)?$")
    url: str | None = Field(default=None, max_length=300, pattern=r"^https://\S+$")      # none: a photo ad opens a chat with the business
    place: Place
    budget: int = Field(ge=100, le=1_000_000_000)
    days: int = Field(ge=1, le=90)
    category: str | None = Field(default=None, max_length=40)
    brandId: str | None = Field(default=None, max_length=40)      # a company that keeps its budgets per brand names one

def place_targeting(p: Place) -> dict:
    point = [x is not None for x in (p.lat, p.lng, p.km)]
    if p.pins and any(point): raise HTTPException(400, "Choose a circle on the map or PIN codes, not both")
    if p.pins: return {"countries": ["IN"], "zone": {"pins": p.pins}}
    if not all(point): raise HTTPException(400, "Choose where to show the ad: a circle on the map, or PIN codes")
    return {"countries": ["IN"], "radius": {"lat": p.lat, "lng": p.lng, "km": p.km, "label": p.label}}

@router.post("/business/ads/easy")
def easy(b: EasyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """An ordinary draft: everything the long form checks is checked here by the same code. Nothing is sent for review or charged."""
    from . import routes_ad_creatives as CRV
    from .ads_quote import QuoteIn, quote
    from .promo_settings import format_on
    from .routes_advertisers import CampaignIn, cmp_json, drafts_open, make_campaign, my_adv, policy
    need(db, u, "easy"); drafts_open(db, u)
    adv = my_adv(db, u); line = b.line.strip(); where = places(policy(db))
    if not where: raise HTTPException(409, "Ads aren't shown in the feed right now. Try again later")
    if not b.photo and len(line) < 10: raise HTTPException(400, "Write at least 10 letters, or add a photo")
    t = place_targeting(b.place)
    if b.category: t["category"] = b.category
    now = M.now_ms()
    k = CampaignIn(name=line, type="profile_promotion", budget=b.budget, startAt=now, endAt=now + b.days * DAY, targeting=t, placements=where, creative={"easyDays": b.days, **({"brandId": b.brandId} if b.brandId else {})})
    c = make_campaign(db, u, adv, k)
    if b.photo and not b.url and not format_on(db, "click_to_chat"): raise HTTPException(400, "Add your website address: opening a chat from an ad is switched off right now")
    pic = [{"mediaId": b.photo.split("/")[-1].split(".")[0]}] if b.photo else []
    words = CRV.CreativeIn(format="text", title=adv.business_name[:80], body=line, url=b.url or "") if not pic else CRV.CreativeIn(format="image", title=line, media=pic, url=b.url) if b.url \
        else CRV.CreativeIn(format="click_to_chat", title=line, media=pic, cta="Message us")
    cr = CRV.AdCreative(campaign_id=c.id, advertiser_id=adv.id, format=words.format)
    CRV._apply(db, adv, c, cr, words); db.add(cr); db.flush(); CRV.send(db, u, adv, c, cr)
    audit(db, u.handle, "campaign.easy", c.id); db.commit()
    q = quote(QuoteIn(budget=c.budget, startAt=c.start_at, endAt=c.end_at, placements=c.placements, targeting=dict(c.targeting or {})), u, db)
    return {"campaign": cmp_json(c), "quote": q}

def start_now(c: A.Campaign) -> None:
    """At the approval: an easy ad gets the number of days its owner chose, counted from now, not from when the form was filled."""
    n = (c.creative or {}).get("easyDays"); now = M.now_ms()
    if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 90 and now > c.start_at: c.start_at, c.end_at = now, now + n * DAY


# ---------------- hold and run again ----------------
class HoldIn(BaseModel):
    until: int | None = None
    endDate: Literal["keep", "add"] | None = None

class RunIn(BaseModel): endDate: Literal["keep", "add"]

def _open(db: Session, u: M.User, cid: str):
    """Company, then campaign: the order every other change takes them in."""
    from .enterprise_budgets import lock_company
    from .routes_advertisers import owned_campaign
    a, _ = owned_campaign(db, u, cid); lock_company(db, a.id); return a, HOLD.locked(db, cid)

def _today(db: Session, cid: str) -> int:
    now = M.now_ms(); start = now - (now + IST) % DAY      # midnight in India
    return db.scalar(select(func.count()).select_from(M.Audit).where(M.Audit.at >= start, M.Audit.action == "campaign.hold", M.Audit.detail == cid)) or 0

def moved_end(c: A.Campaign, since: int | None, now: int) -> int:
    """The end date moved by the time it was held (only the part after its start), at most MOST_ADDED days in all."""
    held = max(0, now - max(since or now, c.start_at))
    return max(c.end_at, min(c.end_at + held, c.start_at + (90 + MOST_ADDED) * DAY))

@router.post("/business/campaigns/{cid}/hold")
def hold(cid: str, b: HoldIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_put
    from .routes_advertisers import act_campaign, cmp_json, policy
    need(db, u, "hold"); a, c = _open(db, u, cid); now = M.now_ms()
    if c.status == "paused" and HOLD.by(db, c) not in HOLD.BUSINESS_MAY: raise HTTPException(403, "LoopVib has stopped this ad. Ask support to have it looked at")
    if b.until is not None:
        if not b.endDate: raise HTTPException(400, "Choose: keep the end date, or add the held days")
        if not now + 60_000 <= b.until <= now + MOST_ADDED * DAY: raise HTTPException(400, f"Pick a time after now, at most {MOST_ADDED} days ahead")
        since = HOLD.kept(db, cid).get("at") if c.status == "paused" else now
        if b.until >= (c.end_at if b.endDate == "keep" else moved_end(c, since, b.until)): raise HTTPException(400, "The ad ends before that time. Pick an earlier time, or add the held days to the end date")
    n = settings(policy(db))["holdsPerDay"]
    if _today(db, cid) >= n: raise HTTPException(409, f"This ad was put on hold {n} times today already. Try again tomorrow")
    if c.status != "paused": act_campaign(db, u, a, c, "pause")      # held already: only the time changes
    v = {**HOLD.kept(db, cid), "by": "business"}; v.pop("until", None); v.pop("endDate", None); v.setdefault("at", now)
    if b.until is not None: v |= {"until": b.until, "endDate": b.endDate}
    kv_put(db, HOLD.NS, cid, v); audit(db, u.handle, "campaign.hold", cid); db.commit(); db.refresh(c); return cmp_json(c)

def _run(db: Session, u: M.User, a: A.Advertiser, c: A.Campaign, end: str) -> None:
    """Locked; the caller commits. Every gate of an ordinary resume, then the end date."""
    from .enterprise_budgets import branded
    from .routes_advertisers import act_campaign
    if c.status != "paused": raise HTTPException(409, "Only an ad on hold can run again")
    now = M.now_ms(); to = moved_end(c, HOLD.kept(db, c.id).get("at"), now) if end == "add" else c.end_at
    if now >= to: raise HTTPException(409, "This ad's end date has passed" + (". Add the held days, or make a new ad" if end == "keep" else ". Make a new ad"))
    branded(db, a.id, c.creative, c.id); act_campaign(db, u, a, c, "resume"); c.end_at = to

@router.post("/business/campaigns/{cid}/run-again")
def run_again(cid: str, b: RunIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import cmp_json
    need(db, u, "hold"); a, c = _open(db, u, cid)
    _run(db, u, a, c, b.endDate); db.commit(); return cmp_json(c)

def _tell(db: Session, a: A.Advertiser, title: str, body: str) -> None:
    db.add(M.Notice(user_id=a.owner_id, kind="business", title=title[:200], body=body[:300], route="Business"))

def lift(db: Session, cid: str) -> bool:
    """One hold whose time has come. A gate says no (no money, verification, switch off): it stays on hold, and the business is told why."""
    from .enterprise_budgets import lock_company
    c0 = db.get(A.Campaign, cid)
    if c0 is None: return False
    def take():
        a = db.get(A.Advertiser, c0.advertiser_id); lock_company(db, a.id); c = HOLD.locked(db, cid); k = HOLD.kept(db, cid)
        due = c is not None and c.status == "paused" and k.get("by") == "business" and isinstance(k.get("until"), int) and k["until"] <= M.now_ms()
        return a, c, k, due
    a, c, k, due = take()
    if not due: db.rollback(); return False
    try:
        if feature(db, None, "adsHold") is not True: raise HTTPException(409, "Starting again by itself is switched off")
        _run(db, db.get(M.User, a.owner_id), a, c, k.get("endDate") or "keep")
        _tell(db, a, f"Your ad is running again: {c.name}", "The hold is over."); db.commit(); return True
    except HTTPException as e: why = str(e.detail); db.rollback()
    a, c, k, due = take()
    if due:
        from .kvutil import kv_put
        kv_put(db, HOLD.NS, cid, {x: y for x, y in k.items() if x not in ("until", "endDate")})
        _tell(db, a, f"Your ad is still on hold: {c.name}", f"It could not start again: {why}"); audit(db, "system:ads", "campaign.hold_stays", f"{cid} {why}"[:300])
    db.commit(); return False

def lift_due(db: Session) -> int:
    from .kvutil import kv_ms
    until = kv_ms("until")
    ids = list(db.scalars(select(M.KV.key).where(M.KV.ns == HOLD.NS, until <= M.now_ms()).order_by(until).limit(500))); n = 0; db.rollback()
    for cid in ids:
        try: n += lift(db, cid)
        except Exception: log.exception("hold %s", cid); db.rollback()
    return n

def loop(stop: threading.Event, every_sec: int = 60):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        with SessionLocal() as db:
            try: lift_due(db)
            except Exception: log.exception("holds"); db.rollback()


# ---------------- one state, in plain words ----------------
def _checked(db: Session, cid: str) -> bool:
    from .routes_ad_creatives import AdCreative
    return db.scalar(select(AdCreative.id).where(AdCreative.campaign_id == cid, AdCreative.status == "approved").limit(1)) is not None

def state_of(c: A.Campaign) -> dict:
    """{"state": ...} on every campaign answer while adsHold is ON; nothing otherwise."""
    db = object_session(c)
    if db is None or feature(db, None, "adsHold") is not True: return {}
    now = M.now_ms(); st = c.status; why = (c.review_note or "").strip()
    s = lambda key, label, **kw: {"state": {"key": key, "label": label, **{k: v for k, v in kw.items() if v is not None and v != ""}}}
    if st == "draft": return s("draft", "Draft")
    if st == "pending": return s("review", "Being checked")
    if st == "changes": return s("changes", "Changes needed", reason=why)
    if st == "rejected": return s("changes", "Not approved. Change it and send it again", reason=why)
    if st == "paused":
        by = HOLD.by(db, c); k = HOLD.kept(db, c.id); held = now - k["at"] if k.get("at") else None
        if by == "money": return s("held", "On hold: not enough money in the ad wallet", by="money", heldMs=held)
        if by not in HOLD.BUSINESS_MAY or HOLD.off(db, c.advertiser_id): return s("stopped", "Stopped by LoopVib", by="loopvib", reason=why if by == "staff" else None)
        if k.get("until"): return s("held_until", "On hold, starts again by itself", by="you", until=k["until"], heldMs=held)
        return s("held", "On hold", by="you", heldMs=held)
    if st in ("approved", "active") and now < c.end_at:
        if (c.creative or {}).get("easyDays") and not _checked(db, c.id): return s("review", "Approved. Its picture and words are still being checked")
        return s("waiting", "Starts later", nextAt=c.start_at) if now < c.start_at else s("running", "Running")
    return s("ended", "Ended")
