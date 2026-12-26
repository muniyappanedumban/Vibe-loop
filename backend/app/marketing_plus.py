"""Performance marketing in the Ads Manager (owner "YES DO IT" 21 Dec on preview QBc6KnC55NSD18dhRzjsUB; inventory .coord/MARKETING_INVENTORY.md).
Extends routes_ad_measure (pixel, conversion API, last-touch attribution, A/B with significance: already complete), ads_plus and next_ads.
Every part has its own switch, all OFF; the Feature Center adds per person and per state, and the admin matrix below adds city, plan and
placement. The ads emergency stop (reach_stop) still stops everything. Numbers come from stored events only; anything estimated says so.
Never: ads in Hush chats, Hush messages for targeting, paid tools.

  mkOptimise   GET/POST /business/campaigns/{cid}/optimise {targetPaise}   cost per result vs target; apply sets a ranking factor 0.8-1.2 (logged)
  mkAutoPlaces GET/POST /business/campaigns/{cid}/auto-places              results per placement; apply keeps the places that work (owner's tap)
  mkFunnel     GET /business/campaigns/{cid}/funnel                        seen > clicked > lead > add to cart > purchase (people counts)
  mkAnalytics  GET /business/measure/analytics?days=                       own events by day and by source
  mkEvents     GET/PUT /business/measure/events {items:[{name, value}]}    events without code: the pixel and API accept these names; a site snippet
  mkAttribution GET /business/measure/attribution?model=first|last|linear|decay; GET /business/campaigns/{cid}/utm; holdout via campaign choice
  mkRaji       GET /business/ads/advice                                    RAJI's plain suggestions from the numbers (rules, no paid model)
  mkSeo        GET /seo/business-sitemap.xml, /seo/llms.txt, /seo/business/{oid}.json   public business pages for search and AI assistants
  mkLanding    GET/PUT /business/campaigns/{cid}/landing-page; GET /landing/{cid} (public)   a simple page tied to a campaign and a lead form
  mkRetention  campaign choice repeatOnly: only people who ordered twice or more from the advertiser's own stores; GET /business/ads/repeat
  mkMetrics    GET /business/ads/metrics?days=                             CTR, CPC, CPM, CPA, ROAS, CAC, LTV (LTV labelled as an estimate)
  mkFatigue    GET /business/campaigns/{cid}/fatigue                       CTR by how many times a person saw the ad
Admin: GET/PUT /admin/marketing {matrix:{key:{cities,plans,placements}}, caps:{key:paise}, fees:{key:bps}} (marketing.*), audited."""
import hashlib, re
from fastapi import APIRouter, Depends, HTTPException, Query, Response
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
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter(tags=["marketing-plus"])
KEYS = ("mkOptimise", "mkAutoPlaces", "mkFunnel", "mkAnalytics", "mkEvents", "mkAttribution", "mkRaji", "mkSeo", "mkLanding", "mkRetention", "mkMetrics", "mkFatigue")
for _k in KEYS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("ads", "vibeloop4", "normal", []))
SPENDS = ("mkOptimise", "mkAttribution", "mkRetention")      # the parts that change what a campaign spends (_uses): only these can have a limit or a fee
NS = "mkPlus"; DAY = 86_400_000


def _kv(db: Session, key: str) -> dict: r = db.get(M.KV, (NS, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}
def cfg(db: Session) -> dict: return {"matrix": {}, "caps": {}, "fees": {}, **_kv(db, "cfg")}


def allowed(db: Session, u: M.User | None, k: str, c: A.Campaign | None = None) -> bool:
    """The switch (global, state, person) and the admin matrix (city, plan, placement). An empty list in the matrix means all."""
    if feature(db, u, k) is not True: return False
    m = cfg(db)["matrix"].get(k) or {}
    if u is not None and m.get("cities"):
        from .promotions import district_of
        if district_of(u) not in m["cities"]: return False
    if u is not None and m.get("plans") and str((u.settings or {}).get("plan") or getattr(u, "plan", "") or "free") not in m["plans"]: return False
    if c is not None and m.get("placements") and not set(c.placements or []) & set(m["placements"]): return False
    return True


def _need(db: Session, u: M.User, k: str, c: A.Campaign | None = None) -> None:
    if not allowed(db, u, k, c): raise HTTPException(404, "Not available")


def _camp(db: Session, u: M.User, cid: str, k: str) -> A.Campaign:
    from .next_ads import _mine
    c = _mine(db, u, cid); _need(db, u, k, c); return c


def _adv(db: Session, u: M.User) -> A.Advertiser:
    a = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == u.id))
    if not a: raise HTTPException(404, "Set up your business first")
    return a


def _count(db: Session, cid: str, kind: str, since: int = 0, people: bool = False) -> int:
    col = func.count(func.distinct(A.AdEvent.user_id)) if people else func.count()
    q = select(col).select_from(A.AdEvent).where(A.AdEvent.campaign_id == cid, A.AdEvent.kind == kind)
    if since: q = q.where(A.AdEvent.at >= since)
    return db.scalar(q) or 0


def _conv(db: Session, cid: str | None = None, adv: str | None = None, event: str | None = None, since: int = 0, what=None):
    from .routes_ad_measure import AdConversion as C
    q = select(what if what is not None else func.count()).select_from(C)
    if cid: q = q.where(C.campaign_id == cid)
    if adv: q = q.where(C.advertiser_id == adv)
    if event: q = q.where(C.event == event)
    if since: q = q.where(C.at >= since)
    return db.scalar(q) or 0


# ---------------------------------------------------------------- hooks used by next_ads / ads_plus / routes_ad_measure
def _uses(o: dict) -> set[str]:
    return {k for k, on in (("mkAttribution", o.get("holdoutPct")), ("mkRetention", o.get("repeatOnly")), ("mkOptimise", o.get("optFactor"))) if on}


def keep_more(db: Session, u: M.User, c: A.Campaign, o: dict) -> str | None:
    caps = cfg(db)["caps"]
    if (cap := min((int(caps[k]) for k in _uses(o) if caps.get(k)), default=0)):      # admin budget cap: the campaign's spend today
        from .next_ads import _ist
        spent = db.scalar(select(func.coalesce(func.sum(A.AdEvent.cost), 0)).where(A.AdEvent.campaign_id == c.id, A.AdEvent.day == _ist(M.now_ms()))) or 0
        if spent >= cap: return "mkCap"
    if o.get("holdoutPct") and allowed(db, u, "mkAttribution", c) and in_holdout(c.id, u.id, int(o["holdoutPct"])): return "holdout"
    if o.get("repeatOnly") and allowed(db, u, "mkRetention", c) and u.id not in repeat_buyers(db, c.advertiser_id): return "repeatOnly"
    return None


def factor(db: Session, u: M.User, c: A.Campaign, o: dict) -> float:
    f = o.get("optFactor")
    return max(0.8, min(1.2, float(f))) if f and allowed(db, u, "mkOptimise", c) else 1.0


def in_holdout(cid: str, uid: str, pct: int) -> bool: return int(hashlib.sha256(f"hold:{cid}:{uid}".encode()).hexdigest()[:8], 16) % 100 < pct


def custom_event(db: Session, adv_id: str, ev: dict) -> bool:
    """mkEvents: an event name the advertiser defined is accepted like "custom"; its default value fills a missing value."""
    if feature(db, None, "mkEvents") is not True: return False
    d = next((x for x in (_kv(db, "ev:" + adv_id).get("items") or []) if x["name"] == ev.get("event")), None)
    if d and not ev.get("value"): ev["value"] = d.get("value", 0)
    return d is not None


def repeat_buyers(db: Session, adv_id: str) -> set[str]:
    from .models_shop import ShopOrder, ShopOrderPart, ShopStore
    owner = db.scalar(select(A.Advertiser.owner_id).where(A.Advertiser.id == adv_id))
    rows = db.execute(select(ShopOrder.buyer_id).join(ShopOrderPart, ShopOrderPart.order_id == ShopOrder.id).join(ShopStore, ShopStore.id == ShopOrderPart.store_id)
                      .where(ShopStore.owner_id == owner, ShopOrderPart.state == "delivered").group_by(ShopOrder.buyer_id).having(func.count(func.distinct(ShopOrder.id)) >= 2)).all()
    return {r[0] for r in rows}


# ---------------------------------------------------------------- optimise and auto places
def _cpr(db: Session, c: A.Campaign) -> dict:
    results = _conv(db, cid=c.id) or _count(db, c.id, "click")
    return {"spent": c.spent, "results": results, "costPerResult": c.spent // results if results else None, "resultIs": "conversions" if _conv(db, cid=c.id) else "clicks"}


class OptIn(BaseModel): targetPaise: int = Field(ge=100, le=10_000_000); apply: bool = False


@router.get("/business/campaigns/{cid}/optimise")
def optimise(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _camp(db, u, cid, "mkOptimise"); from .next_ads import own
    o = own(db, cid); r = _cpr(db, c); t = o.get("targetCpr"); now = float(o.get("optFactor") or 1.0); sug = now
    if t and r["costPerResult"]:
        sug = round(max(0.8, min(1.2, now * (1.05 if r["costPerResult"] < t else 0.95))), 2)
    from .ad_numbers import few
    if (n := few(db, r["results"])) != r["results"]: r = {**r, "results": n, "costPerResult": c.spent // n if n else None}
    return {**r, "target": t, "factor": now, "suggested": sug, "log": (o.get("optLog") or [])[-10:],
            "note": "The factor changes how often the ad wins a place, between 0.8 and 1.2. It never changes your bid or budget."}


@router.post("/business/campaigns/{cid}/optimise/set")
def optimise_set(cid: str, b: OptIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _camp(db, u, cid, "mkOptimise"); from .next_ads import OWN, own
    o = own(db, cid); o["targetCpr"] = b.targetPaise
    if b.apply:
        s = optimise(cid, u, db)["suggested"]; o["optFactor"] = s; o["optLog"] = [*(o.get("optLog") or []), {"at": M.now_ms(), "factor": s}][-50:]
    kv_put(db, OWN, cid, o); audit(db, u.handle, "mk.optimise", f"{cid} target={b.targetPaise} apply={b.apply}"); db.commit()
    return optimise(cid, u, db)


@router.get("/business/campaigns/{cid}/auto-places")
def auto_places(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _camp(db, u, cid, "mkAutoPlaces"); v = (db.get(M.KV, ("ads", f"place:{c.id}")) or M.KV(value={})).value or {}
    rows = []
    for pl in c.placements or []:
        x = v.get(pl) or {}; imp, clk = int(x.get("impressions", 0)), int(x.get("clicks", 0))
        rows.append({"placement": pl, "impressions": imp, "clicks": clk, "ctr": round(clk * 100 / imp, 2) if imp else None})
    good = [r for r in rows if r["ctr"] is not None and r["impressions"] >= 200]
    best = max((r["ctr"] for r in good), default=None)
    keep = [r["placement"] for r in rows if r["ctr"] is None or r["impressions"] < 200 or best is None or r["ctr"] >= best * 0.4]
    from .ad_numbers import campaign, on
    if on(db):      # too few to say; a place that isn't judged yet has no numbers either
        none = campaign(db, c.id)["reach"] is None; rows = [{**r, "impressions": None, "clicks": None, "ctr": None} if none or r["impressions"] < 200 else r for r in rows]
    return {"places": rows, "keep": keep or [p for p in c.placements], "note": "A place needs 200 views before it is judged."}


@router.post("/business/campaigns/{cid}/auto-places/apply")
def auto_places_apply(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _camp(db, u, cid, "mkAutoPlaces"); k = auto_places(cid, u, db)["keep"]
    c.placements = list(dict.fromkeys(k)); audit(db, u.handle, "mk.autoplaces", f"{cid} {k}"); db.commit(); return {"placements": c.placements}


# ---------------------------------------------------------------- funnel, analytics, metrics, fatigue
@router.get("/business/campaigns/{cid}/funnel")
def funnel(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _camp(db, u, cid, "mkFunnel")
    from .routes_ad_measure import AdConversion as C
    def ppl(ev): return _conv(db, cid=c.id, event=ev, what=func.count(func.distinct(C.user_id)))
    steps = [("Saw the ad", _count(db, c.id, "impression", people=True)), ("Tapped", _count(db, c.id, "click", people=True)),
             ("Left details", ppl("lead")), ("Added to cart", ppl("add_to_cart")), ("Bought", ppl("purchase"))]
    from .ad_numbers import few
    return {"steps": [{"step": n, "people": few(db, v)} for n, v in steps], "note": "People LoopVib could match; others are counted in totals only."}


@router.get("/business/measure/analytics")
def analytics(days: int = Query(30, ge=1, le=90), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "mkAnalytics"); a = _adv(db, u)
    from .routes_ad_measure import AdConversion as C
    since = M.now_ms() - days * DAY
    by_ev = dict(db.execute(select(C.event, func.count()).where(C.advertiser_id == a.id, C.at >= since).group_by(C.event)).all())
    by_src = dict(db.execute(select(C.source, func.count()).where(C.advertiser_id == a.id, C.at >= since).group_by(C.source)).all())
    from .activity import today
    by_day: dict[str, int] = {}
    for at, in db.execute(select(C.at).where(C.advertiser_id == a.id, C.at >= since).limit(50_000)): d = today(at); by_day[d] = by_day.get(d, 0) + 1
    return {"days": days, "byEvent": by_ev, "bySource": by_src, "byDay": [{"day": d, "events": n} for d, n in sorted(by_day.items())]}


@router.get("/business/ads/metrics")
def metrics(days: int = Query(30, ge=1, le=365), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "mkMetrics"); a = _adv(db, u); since = M.now_ms() - days * DAY
    from .routes_ad_measure import AdConversion as C
    ids = select(A.Campaign.id).where(A.Campaign.advertiser_id == a.id)
    def n(kind): return db.scalar(select(func.count()).select_from(A.AdEvent).where(A.AdEvent.campaign_id.in_(ids), A.AdEvent.kind == kind, A.AdEvent.at >= since)) or 0
    spend = db.scalar(select(func.coalesce(func.sum(A.AdEvent.cost), 0)).where(A.AdEvent.campaign_id.in_(ids), A.AdEvent.at >= since)) or 0
    imp, clk = n("impression"), n("click")
    from .ad_numbers import few
    if few(db, heads := db.scalar(select(func.count(func.distinct(A.AdEvent.user_id))).where(A.AdEvent.campaign_id.in_(ids), A.AdEvent.kind == "impression", A.AdEvent.at >= since)) or 0) is None and heads: imp = clk = None
    conv = _conv(db, adv=a.id, since=since, what=func.count()); value = _conv(db, adv=a.id, event="purchase", since=since, what=func.coalesce(func.sum(C.value), 0))
    buyers = _conv(db, adv=a.id, event="purchase", since=since, what=func.count(func.distinct(C.user_id)))
    orders = _conv(db, adv=a.id, event="purchase", since=since)
    aov = value // orders if orders else None; per = orders / buyers if buyers else None
    r = lambda x, y, k=1: round(x * k / y, 2) if y and x is not None else None   # noqa: E731
    return {"days": days, "spend": spend, "impressions": imp, "clicks": clk, "conversions": conv, "purchaseValue": value,
            "ctr": r(clk, imp, 100), "cpc": r(spend, clk), "cpm": r(spend, imp, 1000), "cpa": r(spend, conv), "roas": r(value, spend),
            "cac": r(spend, buyers), "ltv": round(aov * per) if aov and per else None,
            "ltvNote": "Estimate: average order value times orders per buyer in this period, from your own purchase events.",
            "ltvToCac": r(round(aov * per), r(spend, buyers)) if aov and per and buyers and spend else None}


@router.get("/business/campaigns/{cid}/fatigue")
def fatigue(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _camp(db, u, cid, "mkFatigue")
    seen = dict(db.execute(select(A.AdEvent.user_id, func.count()).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "impression").group_by(A.AdEvent.user_id)).all())
    tapped = set(db.scalars(select(A.AdEvent.user_id).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "click")))
    b: dict[str, list[int]] = {"1": [0, 0], "2": [0, 0], "3": [0, 0], "4+": [0, 0]}
    for uid, k in seen.items(): x = b["4+" if k >= 4 else str(k)]; x[0] += 1; x[1] += uid in tapped
    from .ad_numbers import few
    rows = [{"seen": k, "people": (n := few(db, p)), "tapRate": round(t * 100 / p, 2) if n else None} for k, (p, t) in b.items()]
    first, last = rows[0]["tapRate"], rows[-1]["tapRate"]
    tired = bool(first and last is not None and (rows[-1]["people"] or 0) >= 50 and last < first * 0.5)
    return {"byTimesSeen": rows, "tired": tired, "advice": "People who saw it 4 times or more tap much less: try a new picture or words." if tired else None}


# ---------------------------------------------------------------- events without code, attribution, utm
class EvItem(BaseModel): name: str = Field(pattern=r"^[a-z][a-z0-9_]{1,13}$"); value: int = Field(0, ge=0, le=100_000_000)
class EvIn(BaseModel): items: list[EvItem] = Field(default_factory=list, max_length=30)


@router.get("/business/measure/events")
def events(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "mkEvents"); a = _adv(db, u); from .routes_ad_measure import _keys
    items = _kv(db, "ev:" + a.id).get("items") or []; pid = (_keys(db, a.id) or {}).get("pixel", "<pixel id>")
    snippet = ("<script>(function(){var r=" + repr([[i["name"], "/thanks"] for i in items][:1] or [["custom", "/thanks"]]).replace("'", '"') +
               ";r.forEach(function(x){if(location.pathname.indexOf(x[1])===0){new Image().src='" + (__import__("app.config", fromlist=["PUBLIC_API_URL"]).PUBLIC_API_URL or "https://api.loopvib.com") + "/measure/px.gif?p=" + str(pid) +
               "&e='+x[0]+'&eid='+Date.now()+Math.random().toString(36).slice(2)+'&vlclid='+(new URLSearchParams(location.search).get('vlclid')||'')}})})();</script>")
    return {"items": items, "snippet": snippet, "note": "Put the snippet on your site and change /thanks to the page where the event happens."}


@router.put("/business/measure/events")
def events_put(b: EvIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "mkEvents"); a = _adv(db, u); from .routes_ad_measure import EVENTS
    if any(i.name in EVENTS for i in b.items): raise HTTPException(400, "That name is already a standard event")
    kv_put(db, NS, "ev:" + a.id, {"items": [i.model_dump() for i in b.items]}); audit(db, u.handle, "mk.events", str(len(b.items))); db.commit(); return events(u, db)


@router.get("/business/measure/attribution")
def attribution(model: str = Query("last", pattern="^(first|last|linear|decay)$"), days: int = Query(30, ge=1, le=90), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Credit for matched conversions across the advertiser's campaigns tapped in the 7 days before. Unmatched ones are counted apart."""
    _need(db, u, "mkAttribution"); a = _adv(db, u); since = M.now_ms() - days * DAY
    from .routes_ad_measure import AdConversion as C
    ids = select(A.Campaign.id).where(A.Campaign.advertiser_id == a.id); credit: dict[str, float] = {}; none = 0
    for uid, at in db.execute(select(C.user_id, C.at).where(C.advertiser_id == a.id, C.at >= since).limit(5000)).all():
        taps = db.execute(select(A.AdEvent.campaign_id, A.AdEvent.at).where(A.AdEvent.user_id == uid, A.AdEvent.kind == "click", A.AdEvent.campaign_id.in_(ids),
                                                                         A.AdEvent.at <= at, A.AdEvent.at >= at - 7 * DAY).order_by(A.AdEvent.at)).all() if uid else []
        if not taps: none += 1; continue
        if model == "first": w = {taps[0][0]: 1.0}
        elif model == "last": w = {taps[-1][0]: 1.0}
        elif model == "linear": w = {}; [w.__setitem__(t[0], w.get(t[0], 0) + 1 / len(taps)) for t in taps]
        else:
            raw = [(t[0], 0.5 ** ((at - t[1]) / DAY)) for t in taps]; s = sum(x for _, x in raw) or 1; w = {}
            for k, x in raw: w[k] = w.get(k, 0) + x / s
        for k, x in w.items(): credit[k] = credit.get(k, 0) + x
    from .ad_numbers import few
    names = dict(db.execute(select(A.Campaign.id, A.Campaign.name).where(A.Campaign.id.in_(list(credit)))).all()) if credit else {}
    return {"model": model, "days": days, "campaigns": [{"campaignId": k, "name": names.get(k, k), "conversions": round(v, 2) if few(db, int(v)) == int(v) else few(db, int(v))} for k, v in sorted(credit.items(), key=lambda x: -x[1])], "notMatched": none}


@router.get("/business/campaigns/{cid}/utm")
def utm(cid: str, url: str = Query(min_length=8, max_length=500), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _camp(db, u, cid, "mkAttribution")
    if not re.match(r"^https?://", url): raise HTTPException(400, "Start the link with https://")
    slug = re.sub(r"[^a-z0-9]+", "-", c.name.lower()).strip("-")[:40] or c.id
    return {"url": url + ("&" if "?" in url else "?") + f"utm_source=loopvib&utm_medium=paid&utm_campaign={slug}&utm_content={c.id}",
            "note": "LoopVib also adds vlclid when a person taps the ad, so your pixel can match it."}


@router.get("/business/campaigns/{cid}/lift")
def lift(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _camp(db, u, cid, "mkAttribution"); from .next_ads import own
    pct = int(own(db, cid).get("holdoutPct") or 0)
    if not pct: return {"holdoutPct": 0, "note": "Choose a holdout share first."}
    from .routes_ad_measure import AdConversion as C
    reach = _count(db, c.id, "impression", people=True)
    conv_users = set(db.scalars(select(C.user_id).where(C.advertiser_id == c.advertiser_id, C.user_id.is_not(None), C.at >= c.start_at)))
    seen = set(db.scalars(select(A.AdEvent.user_id).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "impression")))
    held = {x for x in conv_users if in_holdout(c.id, x, pct)}; exposed = len(conv_users & seen)
    held_size = round(reach * pct / (100 - pct)) if pct < 100 else 0
    re_, rh = (exposed / reach if reach else None), (len(held) / held_size if held_size else None)
    from .ad_numbers import few
    if few(db, exposed) is None or few(db, len(held)) is None: re_ = rh = None      # a share of a known number of people is a count
    return {"holdoutPct": pct, "exposedRate": re_, "holdoutRate": rh, "lift": round((re_ - rh) / rh, 3) if re_ is not None and rh else None,
            "note": "Estimate: the holdout group's size is worked out from the share, not counted person by person."}


# ---------------------------------------------------------------- RAJI helper
@router.get("/business/ads/advice")
def advice(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "mkRaji"); a = _adv(db, u); out = []
    for c in db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == a.id, A.Campaign.status.in_(("active", "approved"))).limit(20)):
        imp, clk = _count(db, c.id, "impression"), _count(db, c.id, "click")
        if imp >= 500 and clk * 100 < imp * 0.5: out.append({"campaignId": c.id, "text": f"\"{c.name}\": few people tap it. Try a clearer picture and fewer words."})
        if c.budget and c.spent >= c.budget * 0.9: out.append({"campaignId": c.id, "text": f"\"{c.name}\" has almost used its budget. Add more, or let it end."})
        if imp == 0 and c.status == "active": out.append({"campaignId": c.id, "text": f"\"{c.name}\" has no views yet. Check its places and audience."})
    return {"from": "RAJI", "items": out[:10] or [{"campaignId": None, "text": "Nothing needs your attention right now."}]}


# ---------------------------------------------------------------- SEO and AI search (public)
def _at(oid: str) -> str:
    from .public_site import site_base
    return f"{site_base() or 'https://loopvib.com'}/b/{oid}"


def _pages(db: Session) -> list[tuple[str, str, str]]:
    from .business_site import businesses, mine
    if feature(db, None, "mkSeo") is not True: return []
    return [(a.id, a.business_name, mine(db, a.id).get("about", "")) for a, _ in db.execute(businesses("").limit(5000)) if mine(db, a.id).get("on")]


@router.get("/seo/business-sitemap.xml")
def sitemap(db: Session = Depends(get_db)):
    rows = _pages(db)
    if not rows and feature(db, None, "mkSeo") is not True: raise HTTPException(404, "Not available")
    body = "".join(f"<url><loc>{_at(oid)}</loc></url>" for oid, _, _ in rows)
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + body + "</urlset>", media_type="application/xml")


@router.get("/seo/llms.txt")
def llms(db: Session = Depends(get_db)):
    if feature(db, None, "mkSeo") is not True: raise HTTPException(404, "Not available")
    lines = ["# LoopVib businesses", "", "Verified businesses with a public page on LoopVib.", ""] + [f"- [{n}]({_at(oid)}): {a[:160]}" for oid, n, a in _pages(db)]
    return Response("\n".join(lines) + "\n", media_type="text/plain")


@router.get("/seo/business/{oid}.json")
def schema(oid: str, db: Session = Depends(get_db)):
    row = next((r for r in _pages(db) if r[0] == oid), None)
    if not row: raise HTTPException(404, "No public page")
    return {"@context": "https://schema.org", "@type": "LocalBusiness", "name": row[1], "description": row[2], "url": _at(oid)}


# ---------------------------------------------------------------- landing page
class LandIn(BaseModel):
    title: str = Field(min_length=3, max_length=80); body: str = Field("", max_length=1000); image: str = Field("", max_length=400)
    formId: str | None = Field(None, max_length=40); button: str = Field("Send", max_length=30)


@router.put("/business/campaigns/{cid}/landing-page")
def land_put(cid: str, b: LandIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _camp(db, u, cid, "mkLanding")
    from .routes_meetings import check_words
    check_words(b.title); b.body and check_words(b.body)
    if b.formId:
        from .routes_leadforms import LeadForm
        f = db.get(LeadForm, b.formId)
        if not f or f.owner_id != u.id: raise HTTPException(400, "Pick one of your own lead forms")
    kv_put(db, NS, "land:" + cid, {**b.model_dump(), "at": M.now_ms()}); audit(db, u.handle, "mk.landing", cid); db.commit(); return land_get(cid, db)


@router.get("/business/campaigns/{cid}/landing-page")
def land_mine(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _camp(db, u, cid, "mkLanding"); return _kv(db, "land:" + cid) or None


@router.get("/landing/{cid}")
def land_get(cid: str, db: Session = Depends(get_db)):
    """Public: the campaign's page, only while the switch is on and the campaign runs."""
    c = db.get(A.Campaign, cid); v = _kv(db, "land:" + cid)
    if not v or not c or c.status not in ("active", "approved") or feature(db, None, "mkLanding") is not True: raise HTTPException(404, "Not available")
    return {"title": v["title"], "body": v["body"], "image": v["image"], "formId": v.get("formId"), "button": v.get("button", "Send"), "label": "Sponsored"}


@router.get("/business/ads/repeat")
def repeat(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "mkRetention"); a = _adv(db, u); n = len(repeat_buyers(db, a.id))
    return {"repeatBuyers": n, "note": "People who received two or more orders from your own stores. Only the count is shown."}


# ---------------------------------------------------------------- admin
class Cell(BaseModel): cities: list[str] = Field(default_factory=list, max_length=200); plans: list[str] = Field(default_factory=list, max_length=20); placements: list[str] = Field(default_factory=list, max_length=20)
class CfgIn(BaseModel):
    matrix: dict[str, Cell] = Field(default_factory=dict); caps: dict[str, int] = Field(default_factory=dict); fees: dict[str, int] = Field(default_factory=dict)
    reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/marketing")
def admin_get(a: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)):
    from .feature_center import switch_lines
    v = cfg(db); lines = switch_lines()
    return {**v, "names": {k: n for k in KEYS if (n := (lines.get(k) or {}).get("name"))}, **{f: {k: x for k, x in v[f].items() if k in SPENDS} for f in ("caps", "fees")}, "limitKeys": list(SPENDS), "keys": list(KEYS), "on": {k: feature(db, None, k) is True for k in KEYS}}


@router.put("/admin/marketing")
def admin_put(b: CfgIn, a: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    bad = [k for k in [*b.matrix, *b.caps, *b.fees] if k not in KEYS]
    if bad: raise HTTPException(400, f"Unknown part: {', '.join(bad)}")
    if any(v < 0 for v in [*b.caps.values(), *b.fees.values()]) or any(v > 10_000 for v in b.fees.values()): raise HTTPException(400, "Caps 0 or more; fees 0 to 10000 basis points")
    if none := sorted({k for d in (b.caps, b.fees) for k, x in d.items() if x and k not in SPENDS}): raise HTTPException(400, f"{', '.join(none)} spends no money, so a limit or a fee would do nothing. Only {', '.join(SPENDS)} can have one")
    kv_put(db, NS, "cfg", {"matrix": {k: v.model_dump() for k, v in b.matrix.items()}, "caps": b.caps, "fees": b.fees, "by": a.handle, "at": M.now_ms()})
    audit(db, a.handle, "mk.cfg", b.reason[:200]); db.commit(); return admin_get(a, db)


# ---------------------------------------------------------------- fees, test mode only (owner 22 Dec: "charges in test mode only, no real money")
def fees_for(db: Session, c: A.Campaign, days: int = 30) -> dict:
    """What the admin's fee per part would come to on this campaign's real spend. Shown as TEST: nothing is taken from any wallet."""
    from .next_ads import own
    fees = cfg(db)["fees"]; used = sorted(k for k in _uses(own(db, c.id)) if fees.get(k))
    spent = int(db.scalar(select(func.coalesce(func.sum(A.AdEvent.cost), 0)).where(A.AdEvent.campaign_id == c.id, A.AdEvent.at >= M.now_ms() - days * DAY)) or 0) if used else 0
    lines = [{"part": k, "bps": int(fees[k]), "paise": spent * int(fees[k]) // 10_000} for k in used]
    return {"mode": "test", "charged": False, "days": days, "spentPaise": spent, "lines": lines, "totalPaise": sum(x["paise"] for x in lines),
            "note": "Test only. No money is taken; the owner decides on real charges later."}


@router.get("/business/campaigns/{cid}/fees")
def campaign_fees(cid: str, days: int = Query(30, ge=1, le=365), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .next_ads import _mine
    return fees_for(db, _mine(db, u, cid), days)


@router.get("/admin/marketing/fees")
def admin_fees(days: int = Query(30, ge=1, le=365), a: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)):
    if not cfg(db)["fees"]: return {"mode": "test", "items": [], "totalPaise": 0}
    rows = [fees_for(db, c, days) | {"campaign": c.id, "name": c.name} for c in db.scalars(select(A.Campaign).where(A.Campaign.status.in_(("active", "paused"))).limit(500))]
    rows = [r for r in rows if r["lines"]]
    return {"mode": "test", "charged": False, "items": rows, "totalPaise": sum(r["totalPaise"] for r in rows)}
