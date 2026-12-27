"""Small-shop ads (owner, 14 Dec). One module on top of the campaign code: nothing here is a second kind of campaign, pause or price.

  GET  /business/ads/options                     what this person may use right now (switches, policy limits)
  POST /business/ads/easy                        one form -> an ordinary draft campaign with its picture or text, and its quote   (adsEasy)
  POST /business/campaigns/{cid}/hold            pause (ad_hold), and with `until` it starts again by itself                     (adsHold)
  POST /business/campaigns/{cid}/run-again       resume (the same gates as resume), end date kept or moved by the held time      (adsHold)

Every switch is OFF. The admin closes the app or the Ads website by itself in the ads policy (`shop`)."""
import datetime as dt, logging, re, threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, object_session
from . import models as M, models_ads as A, ad_hold as HOLD
from .db import get_db
from .realtime import feature
from .security import audit, current_user
from .ratelimit import write_limit

log = logging.getLogger("vibeloop.shopads")
router = APIRouter(tags=["ads-shop"])
DAY = 86_400_000
IST = 19_800_000
MOST_ADDED = 90      # days a campaign's end can move in all
NS = "ad_shop"       # KV ad_shop/<campaign>, written by the server only: {easy, days: what its owner chose on the easy form, end: the end date before any hold moved it}
SWITCHES = {"easy": "adsEasy", "hold": "adsHold", "slots": "adsSlots", "slotPrices": "adsSlotPrices", "age": "adsAge", "gender": "adsGender",
            "device": "adsDevice", "readLang": "adsReadLang", "smallZones": "adsSmallZones", "raji": "adsRajiFill", "circle": "adsCircle", "parts": "adsDayReports", "formatPage": "adsFormatPage", "groups": "adGroups",
            "festival": "adsFestival", "offer": "adsOffer", "reach": "adsReach", "versions": "adsVersions"}      # owner 16 Dec: ad_tools.py
DEFAULTS = {"app": True, "web": True, "minSlotMinutes": 30, "holdsPerDay": 5, "minPeople": 1000, "looksFor": {}, "versionViews": 1000, "versionDays": 14}
WHO_LOOKS = ("professional", "organisation", "verified")      # who may use a way an ad looks; none named for it = every business
RANGES = {"minSlotMinutes": (15, 720), "holdsPerDay": (1, 50), "minPeople": (1000, 100_000), "versionViews": (200, 100_000), "versionDays": (2, 30)}
NO_AGE_GENDER = ("jobs", "property", "loans", "finance_risky")


# ---------------- what is open ----------------
def settings(pol: dict) -> dict: return {**DEFAULTS, **(pol.get("shop") or {})}

def check_settings(old: dict, v) -> dict:
    if not isinstance(v, dict) or set(v) - set(DEFAULTS): raise HTTPException(400, f"shop: {', '.join(DEFAULTS)}")
    for k, x in v.items():
        if k in ("app", "web"):
            if not isinstance(x, bool): raise HTTPException(400, f"shop.{k} must be true/false")
        elif k == "looksFor":
            from .routes_ad_creatives import FORMATS
            if not isinstance(x, dict) or set(x) - set(FORMATS) or not all(isinstance(w, list) and set(map(str, w)) <= set(WHO_LOOKS) for w in x.values()):
                raise HTTPException(400, f"shop.looksFor: an ad format and any of {', '.join(WHO_LOOKS)}")
            v = {**v, k: {f: [w for w in WHO_LOOKS if w in l] for f, l in x.items() if l}}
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

def look_for(db: Session, u: M.User | None, fmt: str) -> bool:
    """Whether the admin lets this kind of business use this look (15 Dec). Which looks are on at all is promo_settings.format_on."""
    from .ad_pricing import account_types
    from .routes_advertisers import policy
    who = settings(policy(db))["looksFor"].get(fmt)
    return not who or bool(set(who) & set(account_types(db, u)))

def need(db: Session, u: M.User, part: str) -> None:
    if not on(db, u, part): raise HTTPException(404, "Not found")

def raji_answers(db: Session, u: M.User) -> bool:
    """RAJI's own gate, asked without counting a use: off by the admin or by the person, no button for it."""
    from .rji_ai import gate
    try: gate(db, u, "ads", count=False); return True
    except HTTPException: return False

@router.get("/business/ads/options")
def options(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ad_pricing import account_types, price
    from .routes_advertisers import policy, radius_policy
    pol = policy(db); s = settings(pol); rp = radius_policy(db); cpm = price(pol, {}, db, places(pol), account_types(db, u))["cpm"]
    is_on = {k: on(db, u, k) for k in SWITCHES}; is_on["slotPrices"] = is_on["slots"] and is_on["slotPrices"]
    is_on["raji"] = is_on["raji"] and is_on["easy"] and raji_answers(db, u)
    slots = [{k: x[k] for k in ("id", "name", "from", "to")} | {"cpm": cpm * x["bps"] // 10000 if is_on["slotPrices"] else None} for x in table(pol)] if is_on["slots"] else []
    from .ad_kinds import rule
    from .promo_settings import format_on
    from .routes_ad_creatives import FORMATS, format_limits
    return {"on": is_on, "about": rule(pol), "storyPages": format_limits(db)["blink"]["mediaMax"], "looks": [f for f in FORMATS if format_on(db, f) and look_for(db, u, f)] if is_on["formatPage"] else [], "slots": slots, "minBudget": pol["minBudget"], "cpm": cpm,
            "radius": {k: rp[k] for k in ("enabled", "minKm", "maxKm")}, "minSlotMinutes": s["minSlotMinutes"], "maxZones": 5, "maxPins": 100,
            "holdsPerDay": s["holdsPerDay"], "minPeople": s["minPeople"], "noAgeGender": list(NO_AGE_GENDER)}


# ---------------- time slots (adsSlots) and their price (adsSlotPrices) ----------------
# targeting.slots, as kept: {ids, list: [{id, name, from, to}], own: [{from, to}], days}. The admin's slot is copied in when the ad is saved, so a later change
# of the table never moves an ad that was approved. All times are India time by the server's clock. to < from: past midnight, and it belongs to the day it starts.
TZ = dt.timezone(dt.timedelta(milliseconds=IST)); DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun"); HHMM = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
_m = lambda s: int(s[:2]) * 60 + int(s[3:])
def minutes(x: dict) -> int: return (_m(x["to"]) - _m(x["from"])) % 1440

def _time(v): return isinstance(v, str) and HHMM.fullmatch(v) is not None

def check_slots(v) -> list:
    """The admin's slot table (policy `slots`). bps 10000 = the normal price; dayBps: another price on that day of the week."""
    if not isinstance(v, list) or len(v) > 12: raise HTTPException(400, "slots: a list of at most 12")
    seen: set = set(); out = []; ok = lambda b: isinstance(b, int) and not isinstance(b, bool) and 1000 <= b <= 100_000
    for x in v:
        if not isinstance(x, dict) or set(x) - {"id", "name", "from", "to", "on", "bps", "dayBps"}: raise HTTPException(400, "slots: {id, name, from, to, on, bps, dayBps}")
        if not re.fullmatch(r"[a-z0-9_-]{2,30}", str(x.get("id", ""))) or x["id"] in seen: raise HTTPException(400, "slots: each needs its own id (a-z, 0-9, - or _)")
        seen.add(x["id"])
        if not isinstance(x.get("name"), str) or not 2 <= len(x["name"].strip()) <= 40: raise HTTPException(400, "slots: a name of 2-40 characters")
        if not _time(x.get("from")) or not _time(x.get("to")) or minutes(x) < 15: raise HTTPException(400, f"slots: {x['name']}: from and to like 17:00, at least 15 minutes apart")
        if not isinstance(x.get("on", True), bool) or not ok(x.get("bps", 10000)): raise HTTPException(400, f"slots: {x['name']}: the price is 10 % to 1000 % of the normal price")
        d = x.get("dayBps") or {}
        if not isinstance(d, dict) or set(d) - set(DAYS) or not all(ok(b) for b in d.values()): raise HTTPException(400, f"slots: {x['name']}: a day price is 10 % to 1000 % of the normal price")
        out.append({"id": x["id"], "name": x["name"].strip(), "from": x["from"], "to": x["to"], "on": x.get("on", True), "bps": x.get("bps", 10000), **({"dayBps": d} if d else {})})
    return out

def table(pol: dict) -> list[dict]: return [x for x in pol.get("slots") or [] if x.get("on") is not False]

def clean_slots(db: Session, u: M.User | None, t: dict) -> None:
    """targeting.slots checked and filled in from the admin's table. slotPrices is the server's own note: whatever is sent is dropped."""
    from .routes_advertisers import policy
    t.pop("slotPrices", None)
    if not (v := t.get("slots")): t.pop("slots", None); return
    if not on(db, u, "slots"): raise HTTPException(400, "Choosing times is turned off by LoopVib")
    if t.get("hours"): raise HTTPException(400, "Use times of day or hours, not both")
    pol = policy(db); least = settings(pol)["minSlotMinutes"]
    ids, own, days = (v.get("ids") or [], v.get("own") or [], v.get("days") or []) if isinstance(v, dict) and not set(v) - {"ids", "list", "own", "days"} else (None, None, None)
    if not all(isinstance(x, list) for x in (ids, own, days)) or len(own) > 5: raise HTTPException(400, "slots: {ids, own: at most 5 of {from, to}, days}")
    if any(d not in DAYS for d in days): raise HTTPException(400, "slots: days are mon to sun")
    have = {x["id"]: x for x in table(pol)}
    if any(not isinstance(i, str) or i not in have for i in ids): raise HTTPException(400, "One of the times isn't offered now. Choose the times again")
    for x in own:
        if not isinstance(x, dict) or set(x) - {"from", "to"} or not _time(x.get("from")) or not _time(x.get("to")): raise HTTPException(400, "Your own time needs a start and an end, like 17:00 and 20:30")
        if minutes(x) < least: raise HTTPException(400, f"A time must be at least {least} minutes long")
    if not ids and not own:
        if not days: t.pop("slots"); return
        own = [{"from": "00:00", "to": "23:59"}]      # only days were chosen: the whole of those days
    ids = list(dict.fromkeys(ids))
    t["slots"] = {"ids": ids, "list": [{k: have[i][k] for k in ("id", "name", "from", "to")} for i in ids], "own": own, "days": [d for d in DAYS if d in days]}

def _within(x: dict, now: int) -> int | None:
    """The weekday (0 = Monday) the slot started on when `now` falls in it, else None. The end minute is outside; 23:59 means to the end of the day."""
    n = dt.datetime.fromtimestamp(now / 1000, TZ); k = n.hour * 60 + n.minute; a, z = _m(x["from"]), _m(x["to"]); z = 1440 if x["to"] == "23:59" else z
    if a < z: return n.weekday() if a <= k < z else None
    return n.weekday() if k >= a else (n.weekday() - 1) % 7 if k < z else None

def in_slot(t: dict, now: int) -> bool:
    """May an ad with these times be shown now? No times chosen: always."""
    if not (s := (t or {}).get("slots")): return True
    days = s.get("days") or DAYS
    return any((d := _within(x, now)) is not None and DAYS[d] in days for x in [*(s.get("list") or []), *(s.get("own") or [])])

def next_start(t: dict, now: int, end: int) -> int | None:
    """The next minute the ad may be shown, or None before its end."""
    s = t["slots"]; day = now - (now + IST) % DAY
    at = sorted(day + i * DAY + _m(x["from"]) * 60_000 for i in range(9) for x in [*(s.get("list") or []), *(s.get("own") or [])])
    return next((a for a in at if now < a < end and in_slot(t, a)), None)

def check_days(t: dict, start: int, end: int) -> None:
    """An ad whose times never come between its start and its end would be paid for and never shown."""
    at = max(start, M.now_ms())
    if t.get("slots") and end > at and not in_slot(t, at) and next_start(t, at, end) is None: raise HTTPException(400, "The days and times you chose never come between the start and the end of this ad")

def bps_at(t: dict, prices: list | None, now: int) -> int:
    """The price of this minute, 10000 = normal. Two slots at once: the dearer one of those the ad chose."""
    ids = ((t or {}).get("slots") or {}).get("ids") or []; got = []
    for x in prices or []:
        if (d := _within(x, now)) is not None: got.append((x["id"] in ids, int((x.get("dayBps") or {}).get(DAYS[d], x["bps"]))))
    mine = [b for chosen, b in got if chosen]
    return max(mine or [b for _, b in got], default=10000)

def keep_prices(db: Session, c: A.Campaign, agreed: bool) -> None:
    """At the approval: the slot prices of that day, kept on the ad. A company with its own agreed price has no slot prices."""
    from .routes_advertisers import policy
    t = {k: v for k, v in (c.targeting or {}).items() if k != "slotPrices"}; a = db.get(A.Advertiser, c.advertiser_id); who = db.get(M.User, a.owner_id) if a else None
    if not agreed and c.pricing == "cpm" and (tb := slot_prices(db, who, policy(db))): t["slotPrices"] = tb
    if t != (c.targeting or {}): c.targeting = t

def slot_prices(db: Session, u: M.User | None, pol: dict) -> list[dict]:
    """The table that prices an ad now: none while either switch is OFF."""
    if feature(db, u, "adsSlots") is not True or feature(db, u, "adsSlotPrices") is not True: return []
    return [{k: x[k] for k in ("id", "name", "from", "to", "bps", "dayBps") if k in x} for x in table(pol)]

def range_of(t: dict, prices: list, cpm: int) -> tuple[int, int]:
    """The lowest and highest price per 1,000 over the minutes of a week in which the ad may be shown (the price only changes at a slot's edge)."""
    s = (t or {}).get("slots") or {}; edges = {0, *(_m(x[k]) for x in [*prices, *(s.get("list") or []), *(s.get("own") or [])] for k in ("from", "to"))}
    base = 4 * DAY - IST      # a Monday, 00:00 in India
    got = {bps_at(t, prices, n) for d in range(7) for e in edges if in_slot(t, n := base + d * DAY + e * 60_000)} or {10000}
    return cpm * min(got) // 10000, cpm * max(got) // 10000

def of_campaign(c: A.Campaign, now: int) -> int:
    t = c.targeting or {}; return bps_at(t, t["slotPrices"], now) if t.get("slotPrices") else 10000


# ---------------- easy ad ----------------
def places(pol: dict) -> list[str]:
    """Where an easy ad runs: the Glow places the admin sells (a photo and a text ad both fit there)."""
    return [p for p in ("feed", "explore") if p in pol["placements"]]

class Place(BaseModel):
    lat: float | None = Field(default=None, ge=-90, le=90); lng: float | None = Field(default=None, ge=-180, le=180); km: float | None = Field(default=None, gt=0, le=500)
    pins: list[str] | None = Field(default=None, min_length=1, max_length=100); label: str = Field(default="", max_length=80)

class EasyIn(BaseModel):
    key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{8,60}$")      # the same try sent again gives the same draft
    line: str = Field(min_length=3, max_length=80)
    photo: str | None = Field(default=None, max_length=200, pattern=r"^/media/[\w-]+(\.\w+)?$")
    url: str | None = Field(default=None, max_length=300, pattern=r"^https://\S+$")      # none: a photo ad opens a chat with the business
    place: Place
    budget: int = Field(default=0, ge=0, le=1_000_000_000)
    free: bool = False; giftId: str | None = Field(default=None, max_length=40)      # owner 26 Dec: a free ad (ads_free.py) or a gift from staff, no budget then
    days: int = Field(ge=1, le=90)
    slots: list[str] | None = Field(default=None, max_length=12)      # ids from options.slots; none = all day
    category: str | None = Field(default=None, max_length=40)
    targeting: dict | None = None      # who it is for, when chosen already: age, gender, devices, langs, interests, category
    brandId: str | None = Field(default=None, max_length=40)      # a company that keeps its budgets per brand names one

    @model_validator(mode="after")
    def _budget(self):
        self.free = self.free or bool(self.giftId)
        if not self.free and self.budget < 100: raise ValueError("budget: at least 100 paise")
        if self.free and self.budget: raise ValueError("A free ad has no budget")
        return self

def place_targeting(p: Place) -> dict:
    point = [x is not None for x in (p.lat, p.lng, p.km)]
    if p.pins and any(point): raise HTTPException(400, "Choose a circle on the map or PIN codes, not both")
    if p.pins: return {"countries": ["IN"], "zone": {"pins": p.pins}}
    if not all(point): raise HTTPException(400, "Choose where to show the ad: a circle on the map, or PIN codes")
    return {"countries": ["IN"], "radius": {"lat": p.lat, "lng": p.lng, "km": p.km, "label": p.label}}

@router.post("/business/ads/easy")
def easy(b: EasyIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    """An ordinary draft: everything the long form checks is checked here by the same code. Nothing is sent for review or charged."""
    from . import routes_ad_creatives as CRV
    from .ads_quote import QuoteIn, quote
    from .promo_settings import format_on
    from .routes_advertisers import CampaignIn, cmp_json, drafts_open, make_campaign, my_adv, policy
    need(db, u, "easy"); drafts_open(db, u)
    price = lambda c: None if c.pricing == "free" else quote(QuoteIn(budget=c.budget, startAt=c.start_at, endAt=c.end_at, placements=c.placements, targeting=dict(c.targeting or {})), u, db)
    adv = my_adv(db, u); row = None; pics = {}; mid = b.photo.split("/")[-1].split(".")[0] if b.photo else ""
    if mid and not (b.key and db.get(M.KV, ("adtry", f"{adv.id}:{b.key}"))):      # the picture is looked at before anything is locked or written (adsPictureArea, OFF); only one of their own
        from .ad_place_rules import look
        mf = db.get(M.MediaFile, mid); pics = look(db, [{"mediaId": mid}]) if mf and mf.owner_id in (u.id, adv.owner_id) else {}
    if b.key:
        from .kvutil import kv_lock
        row = kv_lock(db, "adtry", f"{adv.id}:{b.key}"); old = db.get(A.Campaign, (row.value or {}).get("id") or "")
        if old and old.advertiser_id == adv.id: return {"campaign": cmp_json(old), "quote": price(old)}
    line = b.line.strip(); where = places(policy(db))
    kinds = None
    if b.free:
        from .ads_free import rules_for
        fr = rules_for(db, adv, None, b.giftId); where = [p for p in where if p in fr["places"]]; kinds = fr["formats"]
        if not where: raise HTTPException(409, "Free ads aren't shown in the feed right now. Use the long form to choose another place")
    if not where: raise HTTPException(409, "Ads aren't shown in the feed right now. Try again later")
    if not b.photo and len(line) < 10: raise HTTPException(400, "Write at least 10 letters, or add a photo")
    t = place_targeting(b.place)
    if b.targeting:
        if (bad := set(b.targeting) - {"age", "gender", "devices", "langs", "interests", "category"}): raise HTTPException(400, f"Not on the easy form: {', '.join(sorted(bad))}. Use the long form for it")
        t |= b.targeting
    if b.category: t["category"] = b.category
    if b.slots: t["slots"] = {"ids": b.slots}
    now = M.now_ms()
    k = CampaignIn(name=line, type="profile_promotion", budget=b.budget, pricing="free" if b.free else "cpm", giftId=b.giftId, startAt=now, endAt=now + b.days * DAY, targeting=t, placements=where, creative={"brandId": b.brandId} if b.brandId else {})
    c = make_campaign(db, u, adv, k); note(db, c.id, easy=True, days=b.days)
    chat = kinds is None or "click_to_chat" in kinds      # a free ad may be of the kinds staff opened for it; a picture without a page then opens the business's profile
    if b.photo and not b.url and chat and not format_on(db, "click_to_chat"): raise HTTPException(400, "Add your website address: opening a chat from an ad is switched off right now")
    if b.photo and not b.url and not chat and not CRV.more_buttons(db, db.get(M.User, adv.owner_id)): raise HTTPException(400, "Add your website address, or leave the photo out: a free ad can't open a chat right now")
    pic = [{"mediaId": mid}] if mid else []
    words = CRV.CreativeIn(format="text", title=adv.business_name[:80], body=line, url=b.url or "") if not pic else CRV.CreativeIn(format="image", title=line, media=pic, url=b.url) if b.url \
        else CRV.CreativeIn(format="click_to_chat", title=line, media=pic, cta="Message us") if chat else CRV.CreativeIn(format="image", title=line, media=pic, cta="View profile")
    cr = CRV.AdCreative(campaign_id=c.id, advertiser_id=adv.id, format=words.format)
    CRV._apply(db, adv, c, cr, words); cr.safety = {"pictures": pics} if pics else cr.safety; db.add(cr); db.flush(); CRV.send(db, u, adv, c, cr)
    if row is not None: row.value = {"id": c.id, "at": M.now_ms()}
    audit(db, u.handle, "campaign.easy", c.id); db.commit()
    return {"campaign": cmp_json(c), "quote": price(c)}

def note(db: Session, cid: str, **kw) -> dict:
    """Read the server's own note about a campaign; with kw also change it (None removes)."""
    from .kvutil import kv_put
    r = db.get(M.KV, (NS, cid), populate_existing=True); v = dict(r.value or {}) if r else {}
    if kw: v = {k: x for k, x in {**v, **kw}.items() if x is not None}; kv_put(db, NS, cid, v)
    return v

def edited(db: Session, cid: str) -> None:
    """Saved in the long form: its own dates count from now on."""
    if note(db, cid): note(db, cid, days=None, end=None)

def start_now(db: Session, c: A.Campaign) -> None:
    """At the approval: an easy ad gets the number of days its owner chose, counted from now, not from when the form was filled."""
    v = note(db, c.id); n = v.get("days"); now = M.now_ms()
    if n and now > c.start_at: c.start_at, c.end_at = now, now + n * DAY
    if v.get("end"): note(db, c.id, end=None)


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

def count_hold(db: Session, u: M.User, cid: str) -> None:
    """One more hold today, whichever button it came from. The campaign's row is locked."""
    from .routes_advertisers import policy
    n = settings(policy(db))["holdsPerDay"]
    if _today(db, cid) >= n: raise HTTPException(409, f"This ad was put on hold {n} times today already. Try again tomorrow")
    audit(db, u.handle, "campaign.hold", cid)

def moved_end(db: Session, c: A.Campaign, since: int | None, now: int) -> int:
    """The end date moved by the time it was held (only the part after its start), at most MOST_ADDED days after the end it had before any hold."""
    held = max(0, now - max(since or now, c.start_at)); first = note(db, c.id).get("end") or note(db, c.id, end=c.end_at)["end"]
    return max(c.end_at, min(c.end_at + held, first + MOST_ADDED * DAY))

@router.post("/business/campaigns/{cid}/hold")
def hold(cid: str, b: HoldIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    from .kvutil import kv_put
    from .routes_advertisers import act_campaign, cmp_json
    need(db, u, "hold"); a, c = _open(db, u, cid); now = M.now_ms()
    if c.status == "paused" and HOLD.by(db, c) not in HOLD.BUSINESS_MAY: raise HTTPException(403, "LoopVib has stopped this ad. Ask support to have it looked at")
    if b.until is not None:
        if not b.endDate: raise HTTPException(400, "Choose: keep the end date, or add the held days")
        if not now + 60_000 <= b.until <= now + MOST_ADDED * DAY: raise HTTPException(400, f"Pick a time after now, at most {MOST_ADDED} days ahead")
        since = HOLD.kept(db, cid).get("at") if c.status == "paused" else now
        if b.until >= (c.end_at if b.endDate == "keep" else moved_end(db, c, since, b.until)): raise HTTPException(400, "The ad ends before that time. Pick an earlier time, or add the held days to the end date")
    count_hold(db, u, cid)
    if c.status != "paused": act_campaign(db, u, a, c, "pause")      # held already: only the time changes
    v = {**HOLD.kept(db, cid), "by": "business"}; v.pop("until", None); v.pop("endDate", None); v.setdefault("at", now)
    if b.until is not None: v |= {"until": b.until, "endDate": b.endDate}
    kv_put(db, HOLD.NS, cid, v); db.commit(); db.refresh(c); return cmp_json(c)

def _run(db: Session, u: M.User, a: A.Advertiser, c: A.Campaign, end: str) -> None:
    """Locked; the caller commits. Every gate of an ordinary resume, then the end date."""
    from .enterprise_budgets import branded
    from .routes_advertisers import act_campaign
    if c.status != "paused": raise HTTPException(409, "Only an ad on hold can run again")
    now = M.now_ms(); to = moved_end(db, c, HOLD.kept(db, c.id).get("at"), now) if end == "add" else c.end_at
    if now >= to: raise HTTPException(409, "This ad's end date has passed" + (". Add the held days, or make a new ad" if end == "keep" else ". Make a new ad"))
    branded(db, a.id, c.creative, c.id); act_campaign(db, u, a, c, "resume")
    c.end_at = to

@router.post("/business/campaigns/{cid}/run-again")
def run_again(cid: str, b: RunIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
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
        owner = db.get(M.User, a.owner_id)
        if owner is None or owner.suspended: raise HTTPException(403, "This account can't advertise at the moment")
        _run(db, owner, a, c, k.get("endDate") or "keep")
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

def say(c: A.Campaign) -> dict:
    """Owner 26 Dec, ads text §18: the state of every campaign in one plain word, with the reason, on every list. {key, label, reason?, by?, from?}"""
    db = object_session(c); st = c.status; now = M.now_ms(); why = (c.review_note or "").strip()
    def s(key: str, label: str, **kw) -> dict: return {"key": key, "label": label, **{k: v for k, v in kw.items() if v}}
    if st == "changes": return s("changes", "Needs changes", reason=why or "Our team asked for a change")
    if st == "rejected": return s("rejected", "Not approved", reason=why or "Ask us why in Help")
    if st == "paused" and db is not None:
        by = HOLD.by(db, c)
        if by == "money": return s("money", "On hold: not enough money", by="money")
        if by not in HOLD.BUSINESS_MAY or HOLD.off(db, c.advertiser_id): return s("suspended", "On hold by LoopVib", by="loopvib", reason=why or "Ask us why in Help")
        return s("paused", "On hold", by="you")
    if st in ("approved", "active"):
        if now >= c.end_at: return s("ended", "Ended")
        return s("scheduled", "Scheduled", **{"from": c.start_at}) if now < c.start_at else s("running", "Running")
    return s(*{"draft": ("draft", "Draft"), "pending": ("review", "Being checked"), "completed": ("ended", "Ended"), "cancelled": ("cancelled", "Stopped"), "archived": ("archived", "Archived")}.get(st, (st, st.replace("_", " ").capitalize())))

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
        if note(db, c.id).get("easy") and not _checked(db, c.id): return s("review", "Approved. Its picture and words are still being checked")
        if now < c.start_at: return s("waiting", "Starts later", nextAt=c.start_at)
        if not in_slot(c.targeting or {}, now): return s("waiting", "Waiting for its next time", nextAt=next_start(c.targeting, now, c.end_at))
        return s("running", "Running")
    return s("ended", "Ended")
