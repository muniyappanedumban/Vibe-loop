"""ADS-1 auction: CPM / CPC / CPV bids, quality score, second-price clearing, pacing, per-campaign frequency caps.

Each eligible campaign enters with an effective bid per 1,000 impressions (eCPM):
  cpm: max_bid            cpc: max_bid × pCTR × 1000            cpv: max_bid × pView × 1000
pCTR / pView are smoothed from the campaign's own history (Bayesian prior from the ads policy) so new campaigns aren't
starved and one lucky click can't win everything. Rank = eCPM × quality score, where quality blends predicted
engagement, relevance to the viewer's chosen interests, and negative feedback (reports). The winner pays a second price:
just enough to keep its rank above the runner-up (or the floor), never more than its own bid — converted back into its
own billing unit (per impression / click / view). The price is sealed into a signed delivery token, so the event
endpoint charges exactly the cleared price and clients can't change it.

Placements: feed, explore, flicks (between short videos), blinks (between stories). Never Hush, calls or Vault."""
import base64, hashlib, hmac, json, math
from fastapi import HTTPException
from sqlalchemy import String, Integer, BigInteger, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base
from . import models as M

HUSH_PLACEMENTS = ("hush_inbox", "hush_moods", "hush_channels", "hush_directory")   # owner R26 (1 Dec; rows 418/793 cancelled): Hush ads,
# each open only when the admin puts it in the ads policy's placements (OFF by default). Never inside a chat, a call, Vault, payments, SOS,
# security or support screens. NO_ADS (first release) still closes every slot (promo_settings.live).
PLACEMENTS = ("feed", "explore", "flicks", "blinks", "search", "video_pre", "video_post") + HUSH_PLACEMENTS   # R191: "search" serves only once the admin adds it to the ad policy; vl9 21 Dec: "video_pre" (a short ad before a long video, skippable) the same, OFF
BID_TYPES = ("cpm", "cpc", "cpv", "cpl", "cpi", "cpd", "cpa", "cpe", "day", "dur")   # cpl/cpi/cpd: R135 §8 pay per outcome (ad_outcomes)
# vl5 audit #44 (features.adsMoreBids, OFF): cpa = per accepted conversion (any event, ad_outcomes "action"); cpe = per engagement
# (the first click or view of a person in an India day); day = a flat price per India day it serves; dur = a flat price for the
# whole run, taken a day's share at a time. Flat bids rank by price / the admin's flatDailyImpressions (expected people a day).
OUTCOME_BIDS = ("cpl", "cpi", "cpd", "cpa"); FLAT_BIDS = ("day", "dur"); NEW_BIDS = ("cpa", "cpe", "day", "dur")
AUCTION_DEFAULTS = {"floorCpm": 5000, "outcomeRate": 0.1, "ctrPrior": 0.01, "viewPrior": 0.3, "priorWeight": 200, "defaultFreqCapPerDay": 3, "tokenTtlSec": 3600, "reportMinPeople": 5, "flatDailyImpressions": 1000}


class AdBid(Base):
    __tablename__ = "ad_bids"
    campaign_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    bid_type: Mapped[str] = mapped_column(String(4), default="cpm")
    max_bid: Mapped[int] = mapped_column(Integer)                      # paise: per 1000 impressions (cpm), per click (cpc), per view (cpv)
    freq_cap_per_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pacing: Mapped[str] = mapped_column(String(6), default="even")     # even | asap
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def settings(policy: dict) -> dict: return {**AUCTION_DEFAULTS, **{k: policy[k] for k in AUCTION_DEFAULTS if k in policy}}

def bid_of(db: Session, c) -> AdBid:
    b = db.get(AdBid, c.id)
    return b or AdBid(campaign_id=c.id, bid_type="cpm", max_bid=c.cpm_rate or 15000, pacing="even")  # legacy campaigns: CPM at the approved rate

def at_time(db: Session, c, now: int, cfg: dict) -> tuple[AdBid, float, float]:
    """(bid, floor, least bid) at this time of day; the slot auction, staff's preview and "why" all ask here. The price of a time was fixed at the approval.
    The approved rate follows it. An advertiser's own bid stays what it says, but must reach the floor and the least bid of that time."""
    from .shop_ads import of_campaign
    b = bid_of(db, c); floor, least = cfg["floorCpm"], cfg.get("bidMin", {}).get(b.bid_type, 0)
    if b.bid_type not in ("cpm", "cpc", "cpv") or (bps := of_campaign(c, now)) == 10000: return b, floor, least
    if db.get(AdBid, c.id) is None: b = AdBid(campaign_id=c.id, bid_type="cpm", max_bid=max(1, b.max_bid * bps // 10000), pacing=b.pacing)
    return b, floor * bps / 10000, least * bps // 10000

def rates(db: Session, cid: str, cfg: dict) -> tuple[float, float]:
    from . import models_ads as A
    counts = dict(db.execute(select(A.AdEvent.kind, func.count()).where(A.AdEvent.campaign_id == cid).group_by(A.AdEvent.kind)).all())
    imp, w = counts.get("impression", 0), cfg["priorWeight"]
    p_ctr = (counts.get("click", 0) + w * cfg["ctrPrior"]) / (imp + w)
    p_view = (counts.get("view", 0) + w * cfg["viewPrior"]) / (imp + w)
    return p_ctr, p_view

from .adult import is_known_adult as known_adult, need_adult as adults_only  # noqa: E402  one rule for money and for ads

def admin_personalization_on(db: Session | None = None) -> bool:
    """Owner R32: personalised ads are the admin's switch (ads policy `personalization`, OFF by default). Read per call, on the
    request's own session when given (vibeloop2 L1), so a switch-off applies at once."""
    if db is not None:
        r = db.get(M.KV, ("ads", "policy")); return bool(((r.value if r else None) or {}).get("personalization") is True)
    from .db import SessionLocal
    with SessionLocal() as s: return admin_personalization_on(s)


def personalized(u: M.User, db: Session | None = None) -> bool:
    """Personalized ads: only while the ADMIN has them on (R32), only for a known adult, and — until the owner decides R32-consent —
    only for a person whose consent is on record (an older build's opt-in). Everybody else: contextual ranking only (placement, bid,
    floor, engagement, reports), never the viewer's interests."""
    prefs = (u.social or {}).get("adPrefs")
    if not (known_adult(u) and isinstance(prefs, dict) and prefs.get("personalized") is True): return False
    return admin_personalization_on(db)

def trackable(u: M.User | None, db: Session | None = None) -> bool:
    """May what this person does be tied to this person for an advertiser? The same rule as personalized ads: a known adult who switched them on. Anyone else is only counted."""
    return u is not None and personalized(u, db)

def reporters(db: Session, c) -> int:
    """How many different people reported this ad, ever: one person is one, whichever way it was sent (ad: or campaign:). Not counted: accounts that are suspended or deleted,
    and those of the advertiser itself."""
    from . import models_ads as A
    adv = db.get(A.Advertiser, c.advertiser_id) if getattr(c, "advertiser_id", None) else None; own = {adv.owner_id} if adv else set()
    if adv and (o := db.get(M.KV, ("org", adv.id))): own |= set(((o.value or {}).get("members") or {}))
    return db.scalar(select(func.count(func.distinct(M.Report.reporter_id))).join(M.User, M.User.id == M.Report.reporter_id)
                     .where(M.Report.target.in_((f"campaign:{c.id}", f"ad:{c.id}")), M.User.suspended == False, M.User.settings["deletedAt"].as_string().is_(None), M.Report.reporter_id.not_in(own or {""}))) or 0  # noqa: E712

def report_min(cfg: dict) -> int:
    """From how many people on reports count. A value nobody can read is the default, never an error in an ad slot."""
    n = cfg.get("reportMinPeople"); return n if isinstance(n, int) and not isinstance(n, bool) and 2 <= n <= 100_000 else AUCTION_DEFAULTS["reportMinPeople"]

def quality(db: Session, c, u: M.User, p_ctr: float, cfg: dict) -> float:
    from .interests import for_ads
    mine = for_ads(u) if personalized(u, db) else set()
    wanted = {str(x).lower() for x in ((c.targeting or {}).get("interests") or [])}
    relevance = (0.3 if mine & wanted else (0.15 if not wanted else 0.0)) if personalized(u, db) else 0.15  # contextual: same for everyone
    engagement = min(p_ctr / cfg["ctrPrior"], 3.0) / 3.0          # 0..1, prior-relative
    reports = reporters(db, c); reports = reports if reports >= report_min(cfg) else 0
    return max(0.2, min(2.0, 0.6 + relevance + 0.8 * engagement - 0.1 * reports))

def per_day(b: AdBid, c) -> int:
    """A flat bid's price for one India day: day as bid; dur (whole run) split over the days the campaign runs."""
    if b.bid_type == "day": return int(b.max_bid)
    from .ads_quote import _dates
    return -(-int(b.max_bid) // _dates(c.start_at, c.end_at)) if c is not None else int(b.max_bid)

def ecpm(b: AdBid, p_ctr: float, p_view: float, rate: float = AUCTION_DEFAULTS["outcomeRate"], c=None, flat_imps: int = AUCTION_DEFAULTS["flatDailyImpressions"]) -> float:
    if b.bid_type in OUTCOME_BIDS: return b.max_bid * p_ctr * rate * 1000   # rate: assumed outcomes per click (admin "outcomeRate"); paid only when it happens
    if b.bid_type in FLAT_BIDS: return per_day(b, c) * 1000 / max(1, flat_imps)
    if b.bid_type == "cpe": return b.max_bid * min(1.0, p_ctr + p_view) * 1000
    return {"cpm": float(b.max_bid), "cpc": b.max_bid * p_ctr * 1000, "cpv": b.max_bid * p_view * 1000}[b.bid_type]

def cant_pay(db: Session, c, b: AdBid, now: int) -> bool:
    """A lead, install or download costs more than this campaign can pay now: not shown, or it would run for nothing."""
    if b.bid_type in NEW_BIDS:
        from .ad_outcomes import more_on, paid_today, room_any
        if not more_on(db): return True                 # the switch went off: these campaigns stop, they don't run for nothing
        if b.bid_type == "cpe": return False
        if b.bid_type in FLAT_BIDS and paid_today(db, c, now): return False      # today is paid for: it may be shown all day
        return room_any(db, c, now) < (per_day(b, c) if b.bid_type in FLAT_BIDS else b.max_bid)
    if b.bid_type not in OUTCOME_BIDS: return False
    from .ad_outcomes import room
    return room(db, c, now) < b.max_bid

def paced_out(db: Session, c, b: AdBid, now: int) -> bool:
    """Even pacing: don't spend ahead of the day's clock by more than 10% (+ one impression of slack)."""
    if b.pacing != "even" or not c.daily_cap or b.bid_type in FLAT_BIDS or (c.targeting or {}).get("slots"): return False      # a flat day is charged once: nothing to spread; an ad with its own times spends its daily cap in them
    from .routes_advertisers import day, spent_on
    return spent_on(db, c.id, day(now)) > c.daily_cap * day_fraction(now) * 1.1 + 50

def day_fraction(now: int) -> float:
    """How much of the India day (IST) is gone at epoch ms `now`; the spend day is an India day too (F-DAY)."""
    from .activity import day_start_ms, today
    return (now - day_start_ms(today(now))) / 86_400_000

def freq_capped(db: Session, c, b: AdBid, u: M.User, cfg: dict, now: int) -> bool:
    from . import models_ads as A
    from .routes_advertisers import day
    cap = b.freq_cap_per_day or cfg["defaultFreqCapPerDay"]
    seen = db.scalar(select(func.count()).select_from(A.AdEvent).where(A.AdEvent.campaign_id == c.id, A.AdEvent.user_id == u.id,
                                                                        A.AdEvent.kind == "impression", A.AdEvent.day == day(now))) or 0
    if seen >= cap: return True
    from .ad_view_rules import capped
    return capped(db, c, u, now)        # owner 15 Dec: week, lifetime, once-only and close cool-down (features.adViewRules, OFF = no change)

def run(db: Session, u: M.User, candidates: list, cfg: dict, now: int, outcome: dict | None = None) -> dict | None:
    """candidates: eligible active campaigns. Returns {campaign, bid, price (billing unit), ecpm, qs, runnerUp} or None.
    outcome: filled with what happened to each campaign (ads_delivery.py); only a real slot passes it, never a preview."""
    entries = []; out = {} if outcome is None else outcome
    for c in candidates:
        b, floor, least = at_time(db, c, now, cfg)
        if freq_capped(db, c, b, u, cfg, now): out[c.id] = "freqCapped"; continue
        if cant_pay(db, c, b, now): out[c.id] = "cantPay"; continue
        if paced_out(db, c, b, now): out[c.id] = "pacedOut"; continue
        if b.max_bid < least: out[c.id] = "belowFloor"; continue   # R26: a bid saved under a newer price-book minimum sits out until raised
        p_ctr, p_view = rates(db, c.id, cfg)
        e = ecpm(b, p_ctr, p_view, cfg.get("outcomeRate", AUCTION_DEFAULTS["outcomeRate"]), c, int(cfg.get("flatDailyImpressions") or AUCTION_DEFAULTS["flatDailyImpressions"])); qs = quality(db, c, u, p_ctr, cfg)
        if e < floor: out[c.id] = "belowFloor"; continue
        from .next_ads import boost as _fest   # 44 festivalBooster: 1.0 unless switched on, opted in and a checked festival day
        entries.append({"campaign": c, "bid": b, "ecpm": e, "qs": qs, "rank": e * qs * _fest(db, u, c, now), "pCtr": p_ctr, "pView": p_view, "floor": floor})
    if not entries: return None
    entries.sort(key=lambda x: (-x["rank"], x["campaign"].at))
    out.update({x["campaign"].id: "outranked" if i else "won" for i, x in enumerate(entries)})
    w = entries[0]; runner = entries[1]["rank"] if len(entries) > 1 else 0.0
    clear_ecpm = min(w["ecpm"], max(w["floor"], runner / w["qs"]) + 1)   # second price, floor, never above own bid
    if w["bid"].bid_type in FLAT_BIDS:   # a flat day: charged once, on the first counted impression of the India day (routes_advertisers.ad_event)
        return {**w, "price": per_day(w["bid"], w["campaign"]), "clearEcpm": round(clear_ecpm, 2), "runnerUp": round(runner, 2), "competitors": len(entries)}
    if w["bid"].bid_type in OUTCOME_BIDS:   # nothing is charged at the slot: the outcome is billed at its bid (ad_outcomes.bill)
        return {**w, "price": int(w["bid"].max_bid), "clearEcpm": round(clear_ecpm, 2), "runnerUp": round(runner, 2), "competitors": len(entries)}
    unit = {"cpm": 1000, "cpc": w["pCtr"] * 1000, "cpv": w["pView"] * 1000, "cpe": min(1.0, w["pCtr"] + w["pView"]) * 1000}[w["bid"].bid_type]
    price = max(1, min(w["bid"].max_bid if w["bid"].bid_type != "cpm" else math.ceil(w["bid"].max_bid / 1000), round(clear_ecpm / unit)))
    return {**w, "price": int(price), "clearEcpm": round(clear_ecpm, 2), "runnerUp": round(runner, 2), "competitors": len(entries)}


# ---------------- sealed delivery token ----------------
def seal(cid: str, uid: str, bid_type: str, price: int, now: int, place: str | None = None, cr: str | None = None) -> str:
    body = json.dumps({"c": cid, "u": uid, "t": bid_type, "p": price, "at": now, **({"pl": place} if place else {}), **({"cr": cr} if cr else {})}, separators=(",", ":")).encode()      # pl: the place, cr: the ad shown, for reports per place and per ad
    from .hmac_keys import mac as _mac
    mac = _mac("ads.token", b"adtok:" + body, 16, hexed=False)
    return base64.urlsafe_b64encode(body + mac).decode().rstrip("=")

def unseal(tok: str, cid: str, uid: str, ttl_sec: int, now: int) -> dict | None:
    try:
        raw = base64.urlsafe_b64decode(tok + "=" * (-len(tok) % 4)); body, mac = raw[:-16], raw[-16:]
        from .hmac_keys import mac as _mac, legacy_ok, legacy_secret
        good = hmac.compare_digest(mac, _mac("ads.token", b"adtok:" + body, 16, hexed=False)) or (
            legacy_ok() and hmac.compare_digest(mac, hmac.new(legacy_secret(), b"adtok:" + body, hashlib.sha256).digest()[:16]))
        if not good: return None
        d = json.loads(body)
    except Exception:  # noqa: BLE001
        return None
    if d.get("c") != cid or d.get("u") != uid or now - int(d.get("at", 0)) > ttl_sec * 1000: return None
    return d
