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
  39 budgetGuard      the advertiser sets a share of the total budget for one India day (5-100 %); past it, the campaign sits out;
                      stopCpc: the most one click may cost (paise); dearer than that, the campaign rests until the advertiser changes it
                      until tomorrow (no pause is written, nothing to undo)
  37 footfallAds      a count, never a guess: people who clicked the campaign and then ordered from the advertiser's own shop
                      within 7 days

  GET|PUT /business/campaigns/{cid}/next     the advertiser's own choices for one campaign
  GET     /business/campaigns/{cid}/footfall
  GET|PUT /admin/ads/next                    {elections:[{state, from, to, source}], weather:{state: kind}, packs:[{id, name, states, langs}],
                                              festivalFactor, reason}   marketing.read / marketing.write, audited
  GET     /ads/packs                         the pack names an advertiser may pick"""
import re
from fastapi import APIRouter, Depends, HTTPException, Request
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


def resting(db: Session, c: A.Campaign, o: dict, today: str) -> str | None:
    """The advertiser's own two limits: too much of the budget in one day, or clicks dearer than they said (looked at once five such clicks could have been paid)."""
    E = A.AdEvent
    if o.get("guardPct") and c.budget:
        spent = db.scalar(select(func.coalesce(func.sum(E.cost), 0)).where(E.campaign_id == c.id, E.day == today)) or 0
        if spent * 100 >= c.budget * int(o["guardPct"]): return "budgetGuard"
    if most := int(o.get("stopCpc") or 0):
        spent, clicks = db.execute(select(func.coalesce(func.sum(E.cost), 0), func.count().filter(E.kind == "click")).where(E.campaign_id == c.id)).one()
        if spent >= 5 * most and spent > most * clicks: return "costGuard"
    return None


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
    if (o.get("guardPct") or o.get("stopCpc")) and _on(db, u, "budgetGuard") and (why := resting(db, c, o, today)): return why
    from .ads_plus import keep_more
    return keep_more(db, u, c, now, o)


def boost(db: Session, u: M.User, c: A.Campaign, now: int) -> float:
    """The festival factor times ads_plus's match and salary-week factors; never above 1.5."""
    from .ads_plus import boost_more
    return min(1.5, _fest(db, u, c, now) * boost_more(db, u, c, now, own(db, c.id)))


def _fest(db: Session, u: M.User, c: A.Campaign, now: int) -> float:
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
    guardPct: int | None = Field(None, ge=5, le=100); stopCpc: int | None = Field(None, ge=100, le=1_000_000); festivalBoost: bool = False
    webSlots: list[str] = Field(default_factory=list, max_length=10)
    pincodes: list[str] = Field(default_factory=list, max_length=200); matchMode: str | None = Field(None, pattern="^(pause|boost)$"); salaryWeek: bool = False
    shelfStore: str | None = Field(None, max_length=40); stockProduct: str | None = Field(None, max_length=40); rivals: list[str] = Field(default_factory=list, max_length=20)   # website placements this campaign may show in (webAds)
    holdoutPct: int | None = Field(None, ge=5, le=50); repeatOnly: bool = False
    keywords: list[str] = Field(default_factory=list, max_length=50); negatives: list[str] = Field(default_factory=list, max_length=50)   # adKeywords: search ads only      # marketing_plus: holdout share for lift; returning buyers only


@router.get("/business/campaigns/{cid}/next")
def get_own(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _mine(db, u, cid); o = own(db, cid)
    return {**o, "resting": resting(db, c, o, _ist(M.now_ms())) if _on(db, u, "budgetGuard") else None, "on": {k: _on(db, u, k) for k in ("weatherAds", "regionalAdPacks", "districtAds", "budgetGuard", "festivalBooster", "footfallAds", "webAds", "pincodeAds", "matchMode", "salaryWeek", "shelfAds", "stockPause", "rivalBlock", "mkAttribution", "mkRetention", "adKeywords")}, "webOpen": web_cfg(db)["slots"] if _on(db, u, "webAds") else {}, "webFits": for_everybody(c, o)}


@router.put("/business/campaigns/{cid}/next")
def put_own(cid: str, b: OwnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mine(db, u, cid)
    from .ads_plus import check_own; check_own(db, u, b)
    if any(x not in WEB_SLOTS for x in b.webSlots): raise HTTPException(400, f"Website places: {', '.join(WEB_SLOTS)}")
    if b.weather and b.weather not in WEATHER: raise HTTPException(400, "Pick rain, hot or cold")
    if b.pack and not any(p.get("id") == b.pack for p in cfg(db)["packs"]): raise HTTPException(400, "That audience pack is not offered")
    v = {k: x for k, x in b.model_dump().items() if x not in (None, [], False)}
    for k in ("keywords", "negatives"): v[k] = sorted({w.strip().lower()[:40] for w in getattr(b, k) if len(w.strip()) >= 2}) or None
    v["districts"] = sorted({d.strip()[:90] for d in b.districts if d.strip()}) or None
    v = {k: x for k, x in v.items() if x is not None}
    if "stopCpc" not in b.model_fields_set and (most := own(db, cid).get("stopCpc")): v["stopCpc"] = most      # a phone that doesn't know this limit must not take it away
    v = {**{k: x for k, x in own(db, cid).items() if k in ("targetCpr", "optFactor", "optLog")}, **v}      # marketing_plus keeps its own keys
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
    from .ad_numbers import few
    return {"clicked": few(db, len(first)), "ordered": few(db, came), "stores": len(stores), "days": 7}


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


# ---- Website ads (owner via vl10, 21 Dec): the public website pages show advertisers' campaigns (opted in per campaign with
# webSlots) and staff house ads, in the same campaign system. Main switch webAds + per-slot admin switch, all OFF. Visitors are
# not signed in, so website views and clicks are counted (per slot, per campaign, one per visitor per hour) but never charged.
WEB_SLOTS = ("web_watch", "web_trending", "web_categories", "web_communities", "web_landing")
WEB, WEBC = "npAds", "npWeb"
BASE["features"].setdefault("webAds", False); META.setdefault("webAds", ("ads", "vibeloop4", "normal", []))


def web_cfg(db: Session) -> dict:
    v = kv_get(db, WEB, "web") or {}
    return {"slots": {k: bool((v.get("slots") or {}).get(k)) for k in WEB_SLOTS}, "house": bool(v.get("house", True)), "advertisers": bool(v.get("advertisers", True))}


def _web_open(db: Session, slot: str) -> bool:
    from .reach_stop import stopped
    from .promo_settings import live
    return slot in WEB_SLOTS and feature(db, None, "webAds") is True and web_cfg(db)["slots"][slot] and live(db) and not stopped(db)      # live: the one stop for everything we promote


def _visitor(req) -> str:
    from .hmac_keys import mac
    from .ratelimit import client_ip
    return mac("ads.web", f"{client_ip(req)}|{req.headers.get('user-agent', '')[:120]}".encode(), 8)      # behind our own website server every reader comes from its address


OF_SOME = ("zone", "zones", "radius", "polygon", "areas", "cities", "langs", "appVersion", "age", "gender", "devices", "interests", "reach", "adultsOnly")      # nobody is signed in here and nobody is guessed at: an ad for some people or places only isn't shown
OWN_OF_SOME = ("weather", "pack", "districts", "pincodes", "keywords", "repeatOnly")      # the same, from the campaign's own rules
WEB_FORMATS = ("image", "video", "carousel", "text", "banner_ad", "audio")      # the ones that open a page; a form, a chat, a group, a job or an item needs the app


def for_everybody(c: A.Campaign, o: dict) -> bool:
    from .routes_advertisers import RESTRICTED, norm_cat
    t = c.targeting or {}; return not (any(t.get(k) for k in OF_SOME) or any(o.get(k) for k in OWN_OF_SOME) or norm_cat(t.get("category")) in RESTRICTED)


def _web_may(db: Session, c: A.Campaign, slot: str, now: int, w: dict) -> bool:
    """The app's own rules (routes_advertisers.eligible and campaign_for_slot) as far as they don't need to know who is looking. Views here are never charged, but an ad whose money is over rests here too."""
    if (kv_get(db, "adv_kind", c.advertiser_id) or {}).get("kind") == "political": return False      # it rests by state while people vote, and the state isn't known here
    from . import ad_pools as AP, ad_seen as SEEN, ad_targeting as AT, ads_plus as PLUS, routes_ad_billing as BILL, routes_advertisers as RA
    from .routes_money import feature_on
    from .shop_ads import in_slot
    t, o, house = c.targeting or {}, own(db, c.id), AP.is_house(db, c)
    if c.status != "active" or not c.start_at <= now < c.end_at or c.pricing == "free" or RA.prohibited(t.get("category")) or not for_everybody(c, o) or not in_slot(t, now) or not SEEN.same(db, c): return False
    adv = db.get(A.Advertiser, c.advertiser_id); who = db.get(M.User, adv.owner_id) if adv else None
    if not who or not AT.allowed(who, t, now, None): return False      # its hours of the day; the rest of that rule is about a person, and such an ad isn't here
    if house: return bool(w["house"]) and AP.house_may_run(db, c) and not RA.spent_out(db, c, now)
    if not w["advertisers"] or slot not in (o.get("webSlots") or []) or not feature_on(db, who, "ads") or RA._no_sale(db, c) or RA._ent_stopped(db, c.advertiser_id): return False
    if PLUS.rests(db, who, c, now, o) or ((o.get("guardPct") or o.get("stopCpc")) and _on(db, who, "budgetGuard") and resting(db, c, o, _ist(now))): return False
    over = c.pricing == "cpm" and (c.spent >= c.budget or BILL.can_spend(db, c.advertiser_id, 1, now, c.id) < 1) or (c.daily_cap and RA.spent_on(db, c.id, RA.day(now)) >= c.daily_cap)
    return not over or RA.day_is_paid(db, c, now)      # a fixed price was taken whole at the start, a flat day is bought whole


def _web_words(db: Session, c: A.Campaign, now: int) -> dict | None:
    """What the ad says: an approved version of it, else its own words, else its public post. Never the name the business gave the campaign for itself. None: nothing to show."""
    import random
    from . import ads_dates as DATES, ads_words as WORDS, routes_ad_creatives as CRV
    from .business_brands import sponsor_name
    from .promo_settings import format_on
    from .public_site import _post_ok
    adv = db.get(A.Advertiser, c.advertiser_id); who = db.get(M.User, adv.owner_id); old = c.creative or {}; name = sponsor_name(db, adv, old)
    if CRV.has_creatives(db, c.id):
        ok = [x for x in db.scalars(select(CRV.AdCreative).where(CRV.AdCreative.campaign_id == c.id, CRV.AdCreative.status == "approved")) if x.format in WEB_FORMATS and format_on(db, x.format) and CRV._still_valid(db, x) and DATES.now_ok(x, now)]
        if not ok: return None
        cr = random.choice(ok); d = CRV.cr_json(db, cr, full=False); pic = next((m["url"] for m in d["media"] if m["kind"] == "image"), ""); said = WORDS.shown(db, (cr.lead_form or {}).get("words"), who)
        v = {k: d.get(k) or old.get(k) for k in ("cta", "url")} | ({"title": cr.title, "body": cr.body} if cr.title or cr.body else {k: old.get(k) for k in ("title", "body")})
    else: v = {k: old.get(k) for k in ("title", "body", "cta", "url")}; pic = old.get("mediaUrl"); said = WORDS.shown(db, old, who)
    if not v["title"] and not v["body"] and _post_ok(p := db.get(M.Post, c.post_id or "")) and p.author_id == adv.owner_id: v["body"] = (p.text or "")[:200]; pic = pic or (p.media_url if p.media_kind == "image" else "")
    pic = pic if re.fullmatch(r"/media/[\w-]+\.(jpe?g|png|webp|gif)", pic or "") else ""      # our own picture only: one from elsewhere would tell that address who reads this page
    if not (v["title"] or v["body"] or pic or said.get("tagline")): return None
    if v["cta"] in ("Call now", "Message us", "Join group", *CRV.PROFILE_CTAS) or not str(v["url"] or "").startswith("https://"): v |= {"cta": "", "url": ""}      # these open something in the app
    return {"title": v["title"] or name, "body": v["body"] or "", "cta": v["cta"] or "", "url": v["url"] or "", "mediaUrl": pic, "sponsor": name, **{k: said[k] for k in ("tagline", "offer", "alt", "terms") if said.get(k)}}


@router.get("/ads/web/{slot}")
def web_serve(slot: str, db: Session = Depends(get_db)):
    """One ad for a public website slot, or none. No sign-in; no personal targeting."""
    if not _web_open(db, slot): return {"ad": None}
    import random
    from .hmac_keys import mac
    from .routes_advertisers import running
    w, now = web_cfg(db), M.now_ms(); pick = [c for c in running(db) if _web_may(db, c, slot, now, w)]; random.shuffle(pick)
    for c in pick:
        if said := _web_words(db, c, now): return {"ad": {"id": c.id, "slot": slot, "label": "Sponsored", **said, "token": mac("ads.web", f"{c.id}|{slot}".encode(), 12)}}
    return {"ad": None}


class WebEv(BaseModel):
    type: str = Field(pattern="^(impression|click)$"); token: str = Field(max_length=64)


@router.post("/ads/web/{slot}/{cid}/event")
def web_event(slot: str, cid: str, b: WebEv, request: Request, db: Session = Depends(get_db)):
    import hmac as _h
    from .hmac_keys import mac
    if not _web_open(db, slot) or not _h.compare_digest(b.token, mac("ads.web", f"{cid}|{slot}".encode(), 12)): return {"counted": False}
    row = db.get(M.KV, (WEBC, cid), with_for_update=True)
    v = dict(row.value) if row and isinstance(row.value, dict) else {}
    hour = M.now_ms() // 3_600_000; seen = v.get("seen") if v.get("h") == hour else []
    key = f"{b.type[0]}{slot}{_visitor(request)}"
    if key in seen or (b.type == "click" and f"i{slot}{_visitor(request)}" not in seen): db.rollback(); return {"counted": False}
    n = dict(v.get(slot) or {}); n[b.type] = int(n.get(b.type, 0)) + 1
    v.update({slot: n, "h": hour, "seen": [*seen, key][-5000:]}); kv_put(db, WEBC, cid, v); db.commit()
    return {"counted": True}


class WebSeen(WebEv): slot: str = Field(max_length=20); id: str = Field(max_length=40)


@router.post("/ads/web/event")
@router.post("/_site/ad", include_in_schema=False)
def web_seen(b: WebSeen, request: Request, db: Session = Depends(get_db)):
    """The same count with nothing in the address: the website's own server lets only addresses it knows whole through. /_site/ad: from the public pages, on whichever address they are open."""
    return web_event(b.slot, b.id, b, request, db)


@router.get("/business/campaigns/{cid}/web")
def web_report(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mine(db, u, cid); v = kv_get(db, WEBC, cid) or {}
    return {"slots": [{"slot": s, "impressions": (v.get(s) or {}).get("impression", 0), "clicks": (v.get(s) or {}).get("click", 0)} for s in WEB_SLOTS], "charged": False}


class WebCfgIn(BaseModel):
    slots: dict[str, bool] = Field(default_factory=dict); house: bool = True; advertisers: bool = True; reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/ads/web")
def web_admin_get(a: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)):
    return {**web_cfg(db), "on": feature(db, None, "webAds") is True, "counts": {r.key: {s: r.value.get(s) for s in WEB_SLOTS if isinstance(r.value, dict) and r.value.get(s)} for r in db.scalars(select(M.KV).where(M.KV.ns == WEBC))}}


@router.put("/admin/ads/web")
def web_admin_put(b: WebCfgIn, a: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    if any(k not in WEB_SLOTS for k in b.slots): raise HTTPException(400, f"Slots: {', '.join(WEB_SLOTS)}")
    kv_put(db, WEB, "web", {"slots": {k: bool(b.slots.get(k)) for k in WEB_SLOTS}, "house": b.house, "advertisers": b.advertisers, "by": a.handle, "at": M.now_ms()})
    audit(db, a.handle, "ads.web.cfg", b.reason[:200]); db.commit()
    return web_admin_get(a, db)
