"""Free ads (owner 26 Dec, ads text §2). adsFree, OFF; and gifts from staff (§6), adsGift, OFF. Both are ordinary campaigns of the one Ads Manager with pricing "free" and budget 0:
the same draft, review, words check, pictures, targeting and reports. What differs is only here.
  GET  /ads/allowed                          what this person may make now (free, paid, link kinds, tagline)
  POST /business/campaigns/{cid}/renew       a finished free ad once more, as often as staff allow
  GET|PUT /admin/ads/free                    the rules        GET|POST /admin/ads/gift      one ad given to a business or person, two staff people
MONEY: a free ad never touches the wallet, orders, invoices or income. Its events cost 0 (routes_advertisers.ad_event charges pricing "cpm" only), no outcome is billed
(ad_outcomes.bill), wallet_add refuses a "spend" of one, and it is counted apart (never as house or paid). tests/test_ads_free.py walks a whole life and compares every money table.
LIMITS are fixed when an ad is sent (KV adfree/<cid>), so a changed rule counts for the next ads; the switch stops the running ones at once. KV adfreeuse/<advertiser> = {m, ids}: sent this month.
KV adgift/<advertiser>:<id>. "No limit" is only ever said where staff set 0."""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import ads_sets as SETS, ads_who as WHO, models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .security import audit, current_user

KEY, GIFT, NAME, NS, USE, GNS, DAY = "adsFree", "adsGift", "free", "adfree", "adfreeuse", "adgift", 86_400_000
for _k in (KEY, GIFT): BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-free"]); READ, WRITE = perm("adreview"), perm("config")
FREE_PLACES = ("feed", "explore", "search", "flicks", "blinks", "video_pre", "video_post")      # never Hush
RULES = {"perMonth": 1, "running": 1, "days": 7, "viewsADay": 500, "renewals": 0, "formats": ["image", "text"], "places": ["feed"], "states": [], "review": True, "checked": True}
LIVE = ("pending", "approved", "active", "paused")


def is_free(c) -> bool: return getattr(c, "pricing", None) == "free"
def rules(db: Session) -> dict: return SETS.load(db, NAME, RULES)
def kept(db: Session, cid: str) -> dict: r = db.get(M.KV, (NS, cid)); return r.value if r and isinstance(r.value, dict) else {}
def _on(db: Session, u: M.User | None, key: str = KEY) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True

def _month(ms: int | None = None) -> str: return dt.datetime.fromtimestamp((ms or M.now_ms()) / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m")
def _next_month() -> str:
    n = dt.datetime.fromtimestamp(M.now_ms() / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))); d = dt.date(n.year + n.month // 12, n.month % 12 + 1, 1)
    return f"{d.day} {d:%B}"


# ---------------- gifts ----------------
def gifts(db: Session, adv_id: str, open_only: bool = True) -> list[dict]:
    rows = db.scalars(select(M.KV).where(M.KV.ns == GNS, M.KV.key.like(f"{adv_id}:%")).limit(100)); now = M.now_ms()
    out = [{"id": r.key.split(":", 1)[1], **r.value} for r in rows]
    return sorted((g for g in out if not open_only or (not g.get("campaignId") and g["until"] > now)), key=lambda g: -g["at"])

def _gift(db: Session, adv_id: str, gid: str, cid: str | None = None) -> dict:
    """The gift this ad uses. Used by another ad, over or taken back: refused."""
    r = db.get(M.KV, (GNS, f"{adv_id}:{gid}")); v = r.value if r else None
    if not v or v.get("campaignId") not in (None, cid) or (not v.get("campaignId") and v["until"] <= M.now_ms()): raise HTTPException(409, "This gift was used already or its time is over")
    return v


# ---------------- what an account may do ----------------
def _used(db: Session, adv_id: str, but: str | None = None) -> int:
    """Sent this month and not sent back: an ad we refused doesn't use one up."""
    r = db.get(M.KV, (USE, adv_id)); v = r.value if r else {}
    ids = [i for i in (v.get("ids") or []) if i != but] if v.get("m") == _month() else []
    return (db.scalar(select(func.count()).select_from(A.Campaign).where(A.Campaign.id.in_(ids), A.Campaign.status.not_in(("draft", "changes", "rejected")))) or 0) if ids else 0

def _running(db: Session, adv_id: str, but: str | None = None) -> int:
    ids = db.scalars(select(A.Campaign.id).where(A.Campaign.advertiser_id == adv_id, A.Campaign.pricing == "free", A.Campaign.status.in_(LIVE), A.Campaign.id != (but or "")))
    return sum(1 for i in ids if not kept(db, i).get("gift"))

def for_account(db: Session, u: M.User, adv) -> tuple[bool, str, dict]:
    """(open, why not, the rules with this account's own numbers). u: the business owner, or the person without a business account."""
    r = rules(db)
    if not _on(db, u): return False, "Free ads aren't open for you yet.", r
    if WHO.on(db, u):
        ks = WHO.kinds(db, u, adv); r = WHO.limits(db, ks, r)
        if not WHO.says(db, ks, "free"): return False, "Free ads aren't open for your kind of account.", r
    return True, "", r

def _now(db: Session, adv, r: dict, but: str | None = None) -> str:
    """Why this account can't send one more free ad now ("" = it can)."""
    if adv is None: return "Set up your business page first. It is free."
    if r["checked"] and adv.status != "verified": return "We check your business first. Then you can send a free ad."
    if r["perMonth"] and _used(db, adv.id, but) >= r["perMonth"]: return f"You have used your free ads for this month. The next one can start on {_next_month()}."
    if _running(db, adv.id, but) >= r["running"]: return "One free ad can run at a time. Wait until it ends, or stop it." if r["running"] == 1 else f"{r['running']} free ads can run at a time. Wait until one ends, or stop one."
    return ""

def allowed(db: Session, u: M.User) -> dict:
    from .ad_limits import person_open
    from . import ads_dates as DATES, ads_help as HELP, ads_links as LINKS, ads_taglines as TL
    from .ads_links import kinds as link_kinds
    from .ads_words import access as access_on, on as words_on
    from .routes_ad_creatives import MORE_CTAS, more_buttons
    from .biz_access import role_in
    a, _ = role_in(db, u); own = db.get(M.User, a.owner_id) if a else u; ks = WHO.kinds(db, own, a)
    open_, why, r = for_account(db, own, a)
    if open_: why = _now(db, a, r)
    from .routes_money import feature_on
    paid = "Paid ads aren't open for your kind of account." if not WHO.paid_ok(db, own, a) else "" if feature_on(db, u, "ads") else "Paid ads aren't open yet. You can prepare one; it is kept as a draft."
    try: person_open(db, u)
    except HTTPException as e: paid = why = str(e.detail); open_ = False
    return {"account": ks[0], "accountName": WHO.NAMES[ks[0]], "kinds": ks,
            "free": {"open": open_, "ok": open_ and not why, "why": why, "leftThisMonth": max(0, r["perMonth"] - (_used(db, a.id) if a else 0)) if r["perMonth"] else None, "days": r["days"], "viewsADay": r["viewsADay"] or None,
                     "running": r["running"], "renewals": r["renewals"], "formats": r["formats"], "places": r["places"], "states": r["states"], "review": r["review"]},
            "paid": {"ok": not paid, "why": paid, "draft": WHO.paid_ok(db, own, a)}, "links": link_kinds(db, own), "linkNames": {k: LINKS.NAMES[k] for k in link_kinds(db, own)}, "linkCheck": LINKS.on(db, own),
            "tagline": words_on(db, own), "taglines": _on(db, u, TL.KEY), "access": access_on(db, own), "moreButtons": list(MORE_CTAS) if more_buttons(db, own) else [], "help": _on(db, u, HELP.KEY), "versionDates": DATES.on(db, u),
            "gifts": [{k: g.get(k) for k in ("id", "days", "viewsADay", "places", "until", "note")} for g in gifts(db, a.id)] if a and _on(db, own, GIFT) else []}

@router.get("/ads/allowed")
def get_allowed(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return allowed(db, u)


# ---------------- a free campaign, step by step ----------------
def rules_for(db: Session, adv, cid: str | None, gid: str | None) -> dict:
    """The rules this ad stands under, or a refusal in plain words."""
    own = db.get(M.User, adv.owner_id)
    if gid:
        if not _on(db, own, GIFT): raise HTTPException(403, "Gifts from LoopVib aren't open right now. Your draft is kept.")
        g = _gift(db, adv.id, gid, cid); return {**rules(db), "days": g["days"], "viewsADay": g["viewsADay"], "places": g["places"], "states": [], "review": True, "formats": None}
    ok, why, r = for_account(db, own, adv)
    if not ok: raise HTTPException(403, why)
    return r

def validate(db: Session, adv, b, cid: str | None = None) -> None:
    """Called by routes_advertisers.validate_campaign for pricing "free", in the place of the budget checks."""
    r = rules_for(db, adv, cid, b.giftId)
    if b.budget or b.dailyCap: raise HTTPException(400, "A free ad has no budget")
    if b.endAt - b.startAt > r["days"] * DAY + 60_000: raise HTTPException(400, f"A free ad runs at most {r['days']} day{'' if r['days'] == 1 else 's'}")
    if (bad := [p for p in b.placements if p not in r["places"]]): raise HTTPException(400, f"A free ad can be shown in: {', '.join(r['places'])}. Not in: {', '.join(bad)}")
    if (b.targeting or {}).get("slotPrices"): raise HTTPException(400, "A free ad has no prices")

def format_ok(db: Session, adv, c, fmt: str) -> None:
    if not is_free(c): return
    f = rules_for(db, adv, c.id, (c.creative or {}).get("giftId"))["formats"]
    if f is not None and fmt not in f: raise HTTPException(400, f"A free ad can be: {', '.join(x.replace('_', ' ') for x in f)}")

def sent(db: Session, u: M.User, adv, c, again: bool = False) -> None:
    """submit (and renew): the last look at the limits, with the account's line locked so that two sent at once can't both take the last one. Sets the status."""
    from .routes_ad_creatives import AdCreative
    gid = (c.creative or {}).get("giftId"); use = kv_lock(db, USE, adv.id); r = rules_for(db, adv, c.id, gid)
    if gid:
        g = kv_lock(db, GNS, f"{adv.id}:{gid}"); g.value = {**g.value, "campaignId": c.id, "usedAt": M.now_ms()}
    else:
        if why := _now(db, adv, {**r, "perMonth": 0} if again else r, c.id): raise HTTPException(409, why)
        if not again:
            v = use.value or {}; ids = v.get("ids") or [] if v.get("m") == _month() else []
            use.value = {"m": _month(), "ids": [*[i for i in ids if i != c.id], c.id]}
            if r["formats"] is not None:
                for f in db.scalars(select(AdCreative.format).where(AdCreative.campaign_id == c.id)):
                    if f not in r["formats"]: raise HTTPException(400, f"A free ad can be: {', '.join(x.replace('_', ' ') for x in r['formats'])}")
    old = kept(db, c.id)
    kv_put(db, NS, c.id, {"days": r["days"], "viewsADay": r["viewsADay"], "states": r["states"], "renewals": r["renewals"], "renewed": old.get("renewed", 0) + int(again), "gift": gid, "at": M.now_ms(), "length": c.end_at - c.start_at})
    c.status = "pending" if r["review"] or adv.status != "verified" else "approved"
    if c.status == "approved":      # staff chose no waiting: the text and link checks ran, the picture and its words are still looked at by us before they show
        from . import ad_seen as SEEN
        SEEN.keep(db, c); opened(db, c); audit(db, "system:ads", "campaign.free_open", c.id)

def opened(db: Session, c) -> None:
    """At the approval: the days it waited for us are not lost."""
    v = kept(db, c.id); now = M.now_ms()
    if v.get("length") and now > c.start_at: c.start_at, c.end_at = now, now + v["length"]
    c.cpm_rate = 0

def resume(db: Session, adv, c) -> None: rules_for(db, adv, c.id, (c.creative or {}).get("giftId"))

def serving(db: Session, viewer: M.User | None) -> bool:
    """May free ads be shown to this person while paid ads are closed? Only where they are closed for the money (first_release), never where staff switched ads off."""
    from .config_resolver import resolve
    from .first_release import no_payments
    f = resolve(db, viewer)["features"]
    return (f.get(KEY) is True or f.get(GIFT) is True) and f.get("adsManager") is True and (f.get("ads") is True or (no_payments() and f.get("adsManagerApp") is True))

def may_show(db: Session, viewer: M.User, c, now: int) -> bool:
    """The switch of its owner, the most views a day, and the states staff opened. Asked for every slot."""
    from .cache import cache
    from .routes_advertisers import day
    v = kept(db, c.id)
    if not v: return False
    def look() -> dict:
        adv = db.get(A.Advertiser, c.advertiser_id); own = db.get(M.User, adv.owner_id) if adv else None
        return {"free": bool(own) and _on(db, own), "gift": bool(own) and _on(db, own, GIFT)}
    if not cache.get_or_set(f"adfree:{c.advertiser_id}", 30, look)["gift" if v.get("gift") else "free"]: return False
    if v.get("states"):
        from .adult import is_known_adult
        if not is_known_adult(viewer) or (viewer.state or "").upper() not in v["states"]: return False      # places never choose an ad for somebody under 18
    return not v.get("viewsADay") or _views(db, c.id, day(now)) < v["viewsADay"]

def _views(db: Session, cid: str, d) -> int:
    return db.scalar(select(func.count()).select_from(A.AdEvent).where(A.AdEvent.campaign_id == cid, A.AdEvent.day == d, A.AdEvent.kind == "impression")) or 0

def pick(db: Session, u: M.User, cands: list, cfg: dict, now: int, outcome: dict | None = None) -> dict | None:
    """Free ads don't bid: whoever was shown least today, measured against its own limit, comes first; then the older one."""
    from . import ads_auction as AU
    from .routes_advertisers import day
    out = {} if outcome is None else outcome; line = []
    for c in cands:
        if AU.freq_capped(db, c, AU.bid_of(db, c), u, cfg, now): out[c.id] = "freqCapped"; continue
        line.append((_views(db, c.id, day(now)) / (kept(db, c.id).get("viewsADay") or 1_000_000), c.at, c.id, c))
    line.sort(key=lambda x: x[:3]); out.update({x[2]: "outranked" if i else "won" for i, x in enumerate(line)})
    return {"campaign": line[0][3], "bid": AU.AdBid(campaign_id=line[0][2], bid_type="free", max_bid=0, pacing="asap"), "price": 0, "clearEcpm": 0, "runnerUp": 0, "competitors": len(line)} if line else None

def of(db: Session | None, c) -> dict:
    """What a free ad's own page and list show, on every campaign answer."""
    if not is_free(c): return {}
    v = kept(db, c.id) if db is not None else {}
    return {"label": "Gift from LoopVib" if v.get("gift") or (c.creative or {}).get("giftId") else "Free ad", "free": {"viewsADay": v.get("viewsADay") or None, "days": v.get("days"), "gift": bool(v.get("gift")), "renewalsLeft": max(0, v.get("renewals", 0) - v.get("renewed", 0)) if v else 0}}

@router.post("/business/campaigns/{cid}/renew")
def renew(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The same ad for the same number of days, from now. Not one of the month's free ads; staff set how often."""
    from . import ad_hold as HOLD, ad_seen as SEEN, campaign_wizard as WZ
    from .ad_limits import person_open
    from .routes_advertisers import cmp_json, never_gambling, owned_campaign
    from .ad_kinds import may_run
    a, _ = owned_campaign(db, u, cid); person_open(db, u); c = HOLD.locked(db, cid); v = kept(db, cid)
    if not is_free(c) or v.get("gift"): raise HTTPException(409, "Only a free ad can be run once more here")
    if c.status not in ("completed", "active", "approved") or c.end_at > M.now_ms(): raise HTTPException(409, "It can be run once more when it has ended")
    if v.get("renewed", 0) >= rules(db)["renewals"]: raise HTTPException(409, "This ad can't be run once more. Make a new one")
    never_gambling(c); may_run(db, c); same = SEEN.same(db, c); now = M.now_ms(); c.start_at, c.end_at = now, now + (v.get("length") or DAY); sent(db, u, a, c, again=True)
    if not same: c.status = "pending"
    c.review_note = ""; WZ.record(db, c, "renew", u.handle); audit(db, u.handle, "campaign.renew", cid); db.commit(); return cmp_json(c)


# ---------------- staff ----------------
class RulesIn(SETS.Saved):
    perMonth: int = Field(ge=0, le=1000); running: int = Field(ge=1, le=100); days: int = Field(ge=1, le=90); viewsADay: int = Field(ge=0, le=10_000_000); renewals: int = Field(ge=0, le=50)
    formats: list[str] = Field(min_length=1, max_length=20); places: list[Literal[FREE_PLACES]] = Field(min_length=1); states: list[str] = Field(default_factory=list, max_length=40)      # type: ignore[valid-type]
    review: bool; checked: bool

def _page(db: Session) -> dict:
    from .geo_india import STATES
    from .routes_ad_creatives import FORMATS
    n = dict(db.execute(select(A.Campaign.status, func.count()).where(A.Campaign.pricing == "free").group_by(A.Campaign.status)).all())
    imp, clk = db.execute(select(func.coalesce(func.sum(A.Campaign.impressions), 0), func.coalesce(func.sum(A.Campaign.clicks), 0)).where(A.Campaign.pricing == "free")).one()
    return {**SETS.page(db, NAME, RULES), "on": _on(db, None), "formats": list(FORMATS), "places": list(FREE_PLACES), "states": [{"id": s[0], "name": s[1]} for s in STATES],
            "numbers": {"running": n.get("active", 0) + n.get("approved", 0), "waiting": n.get("pending", 0), "ended": n.get("completed", 0), "drafts": n.get("draft", 0), "views": int(imp), "taps": int(clk)}}

@router.get("/admin/ads/free")
def get_rules(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _page(db)

@router.put("/admin/ads/free")
def put_rules(b: RulesIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .geo_india import STATES
    from .routes_ad_creatives import FORMATS
    if bad := set(b.formats) - set(FORMATS): raise HTTPException(400, f"Not a kind of ad: {', '.join(sorted(bad))}")
    if bad := {s.upper() for s in b.states} - {s[0] for s in STATES}: raise HTTPException(400, f"Not a state: {', '.join(sorted(bad))}")
    v = b.model_dump(exclude={"reason", "version"}) | {"formats": [f for f in FORMATS if f in b.formats], "places": [p for p in FREE_PLACES if p in b.places], "states": sorted({s.upper() for s in b.states})}
    SETS.save(db, a, NAME, RULES, v, b); return _page(db)


class GiftIn(BaseModel):
    to: str = Field(min_length=2, max_length=60)      # handle of the business owner or person
    days: int = Field(ge=1, le=90); viewsADay: int = Field(ge=0, le=10_000_000); places: list[Literal[FREE_PLACES]] = Field(default_factory=lambda: ["feed"], min_length=1)      # type: ignore[valid-type]
    useWithinDays: int = Field(default=60, ge=1, le=365); note: str = Field(default="", max_length=200)      # the note is shown to who gets it
    reason: str = Field(min_length=10, max_length=300)

def _to(db: Session, who: str) -> A.Advertiser:
    from .v2common import find_by_handle
    o = find_by_handle(db, who)
    if not o or o.suspended: raise HTTPException(404, "No such account")
    adv = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == o.id))
    if not adv: raise HTTPException(409, "They have no business page yet. They make one first; it is free")
    return adv

@router.post("/admin/ads/gift")
def give(b: GiftIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """One ad without a charge. Asked by one staff person, given when another one says yes (Approvals). They build and send it themselves, and it is reviewed like any ad."""
    from . import makerchecker as MC
    if not _on(db, None, GIFT): raise HTTPException(404, "Gifts are switched off (Feature switches: adsGift)")
    adv = _to(db, b.to)
    if adv.owner_id == a.id: raise HTTPException(403, "You can't give one to yourself")
    if g := MC.gate(db, a, "publish", "ads.gift", {**b.model_dump(), "aid": adv.id, "by": a.id, "byHandle": a.handle}, 0, f"One free ad for {adv.business_name} ({b.days} days): {b.reason}", always=True): return g
    raise HTTPException(409, "A second staff person gives it")      # never reached outside an approval

def _given(db: Session, p: dict, ap: M.User) -> dict:
    from .makerchecker import asker
    asker(db, p, "config.write"); adv = db.get(A.Advertiser, p["aid"])
    if not adv: raise HTTPException(404, "The business isn't there any more")
    if adv.owner_id == ap.id: raise HTTPException(403, "You can't give one to yourself")
    gid, now = M.nid("gift"), M.now_ms()
    kv_put(db, GNS, f"{adv.id}:{gid}", {"days": p["days"], "viewsADay": p["viewsADay"], "places": p["places"], "until": now + p["useWithinDays"] * DAY, "note": p["note"], "reason": p["reason"], "by": p["byHandle"], "by2": ap.handle, "at": now, "campaignId": None})
    db.add(M.Notice(user_id=adv.owner_id, kind="business", title="A gift from LoopVib: one ad", body=(p["note"] or f"It runs {p['days']} days. Make it in Ads Manager.")[:300], route="Business"))
    audit(db, ap.handle, "ads.gift", f"{adv.id} {gid} {p['days']} days, asked by {p['byHandle']}: {p['reason']}"[:500]); db.commit(); return {"giftId": gid, "advertiserId": adv.id}

from . import makerchecker as _MC  # noqa: E402
_MC.register("ads.gift")(_given)

@router.get("/admin/ads/gift")
def given(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    rows = list(db.scalars(select(M.KV).where(M.KV.ns == GNS).limit(1000))); names = {x.id: x.business_name for x in db.scalars(select(A.Advertiser).where(A.Advertiser.id.in_({r.key.split(":", 1)[0] for r in rows} or {""})))}
    st = {c.id: (c.status, c.impressions, c.clicks) for c in db.scalars(select(A.Campaign).where(A.Campaign.id.in_({r.value.get("campaignId") for r in rows if r.value.get("campaignId")} or {""})))}; now = M.now_ms()
    items = [{"id": r.key.split(":", 1)[1], "business": names.get(r.key.split(":", 1)[0], ""), **{k: r.value.get(k) for k in ("days", "viewsADay", "places", "until", "note", "reason", "by", "by2", "at", "campaignId")},
              "state": "used" if r.value.get("campaignId") else "over" if r.value["until"] <= now else "open", **(dict(zip(("status", "views", "taps"), st[r.value["campaignId"]])) if r.value.get("campaignId") in st else {})} for r in rows]
    return {"on": _on(db, None, GIFT), "items": sorted(items, key=lambda x: -x["at"])[:300], "places": list(FREE_PLACES)}
