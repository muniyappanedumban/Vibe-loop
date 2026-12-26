"""Adworks — LoopVib Business advertising.

Flow: business signs up → staff verify → prepaid wallet top-up (provider payment link; webhook credits the wallet) →
campaign draft → submit → staff review (approve / reject / request changes) → delivery in Glow feed/explore only
(never Hush, calls or Vault) → spend from wallet per valid impression (CPM) or fixed price at start → reporting.

Delivery rules (admin policy, KV ads/policy): max sponsored per user per day, per session, min spacing (client places one
sponsored item every N organic posts), pacing via the campaign's daily cap, budget exhaustion, campaign window.
Targeting is privacy-safe only: country, user-chosen interests, adults-only. Never messages, moods, health or other
sensitive data. Teens never see adults-only campaigns. Every sponsored item is labelled "Sponsored"."""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import case, select, func, and_
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from .db import get_db
from . import models as M
from . import models_ads as A
from . import ad_hold as HOLD  # who paused a campaign
from . import ad_seen as SEEN  # what staff approved
from . import ad_kinds as KIND  # what an ad may be about, by the admin
from . import ads_auction as _AU  # noqa: F401  registers the ad_bids table
from . import routes_ad_creatives as CRV  # ADS-2 formats + creative review (router mounted below)
from . import routes_ad_measure as MEAS  # ADS-3 conversions, attribution, A/B tests, Ad Library (router mounted below)
from . import ads_notices as _AN  # R90 payment notices
from . import routes_ad_billing as BILL  # ADS-4 billing: credit lines, spend limits, invoices, GST (router mounted below)
from .security import current_user, audit
from .perms import perm

from . import ad_zones as ZN  # noqa: E402  #177 ZoneLock for paid campaigns
from . import ad_pools as AP  # noqa: E402  R170: house campaigns are never charged
from . import ad_zone_rules as ZR  # noqa: E402  R170 (c): named zones
from . import campaign_reports as CR  # noqa: E402  #179 report extensions
from . import ad_groups as AG, ad_parts as PARTS  # noqa: E402  15 Dec: a group's budget for a day; what worked
router = APIRouter()
router.include_router(ZN.router)
from . import shop_ads as SHOP  # noqa: E402  small-shop ads (owner 14 Dec): easy ad, hold, run again
router.include_router(SHOP.router)      # before /business/campaigns/{cid}/{action}
from . import ad_tools as TOOLS  # noqa: E402  festival plans, reach estimate, two versions (owner 16 Dec)
router.include_router(TOOLS.router)
from . import ad_people as PPL  # noqa: E402  small-shop ads: age, gender, device, language, small areas
router.include_router(PPL.router)
from . import ads_reach as RCH  # noqa: E402  owner 19 Dec: customer lists, similar people, retargeting, safe places (each OFF)
router.include_router(RCH.router)
from . import ads_dates as DATES, ads_free as FREE, ads_help as HELP, ads_links as LINKS, ads_order as ORDER, ads_outside as OUTSIDE, ads_taglines as TL, ads_who as WHO, ads_words as WORDS  # noqa: E402  owner 26 Dec: free ads, who may, words, links, order (each OFF)
for _r in (DATES, FREE, HELP, LINKS, ORDER, OUTSIDE, TL, WHO): router.include_router(_r.router)
# mounted here so main.py stays untouched; first, so /business/campaigns/{cid}/creatives wins over /business/campaigns/{cid}/{action}
router.include_router(CRV.router)
router.include_router(BILL.router)
router.include_router(MEAS.router)
from . import ad_outcomes as _AO  # noqa: E402  R135 §8 pay per lead / install / download
router.include_router(_AO.router)
from . import app_installs as _AI  # noqa: E402  R114 port (#178): app-install campaigns, store links, install funnel
router.include_router(_AI.router)
from . import campaign_wizard as WZ  # noqa: E402  R114 port (560fa98e2): templates, audiences, creative library, versions, appeals
router.include_router(WZ.router)
from . import ad_review as _RV  # noqa: E402  hold, assign, two-person approval, staff edit
router.include_router(_RV.router)
from . import ad_targeting as AT  # noqa: E402  R114 port: language / city / app version / IST dayparting
FIN = perm("finance")
MOD = perm("moderation")
REVIEW = perm("adreview")   # India-only §14: campaign reviewers review, nothing else
DAY = 86_400_000
HOUR = 3_600_000
from .config_resolver import BASE as _BASE
_BASE["features"].setdefault("adsManager", False)   # R67: the Ads Manager master; flags_enforce refuses /business/* while OFF (billing records stay open)
CATEGORIES = ("retail", "food", "education", "entertainment", "tech", "services", "travel", "beauty", "fitness", "local", "other")
RESTRICTED = ("alcohol", "dating", "finance_risky")  # always adults-only; staff decide case by case
# R125 row 19: the Promotion and Regulation of Online Gaming Act 2025 bans ads for online money games, directly or indirectly. Never accepted, never served
# (also campaigns saved before this rule). Betting, casino and fantasy-for-money are money games too. Legal sign-off owed on edge cases; staff refuse those.
PROHIBITED = ("gambling", "betting", "casino", "online_money_games", "fantasy_money", "rummy", "poker", "lottery", "satta")
def norm_cat(v) -> str:
    """Free text as typed: ' Online-Money Games ' -> 'online_money_games' (vibeloop8/vibeloop6 MED: the rule must not be dodged by spelling)."""
    import re as _re
    return _re.sub(r"[\s\-]+", "_", str(v or "").strip().lower())
def prohibited(v) -> bool:
    c = norm_cat(v); return c in PROHIBITED or any(w in c for w in ("gambl", "betting", "casino", "money_game", "lottery", "rummy", "poker", "satta", "matka", "teen_patti", "wager"))
NO_GAMBLING = "Ads for online money games, betting or gambling aren't allowed in India (Online Gaming Act 2025)"
def never_gambling(c) -> None:
    """R127 (owner): never allowed and no staff override. Asked at every step, so a campaign saved before the rule stops there too."""
    if prohibited((c.targeting or {}).get("category")): raise HTTPException(400, NO_GAMBLING)
POLICY_DEFAULTS = {"usePriceBook": False, "maxPerUserDay": 6, "maxPerSession": 3, "minSpacing": 6, "cpmRate": 15000, "minBudget": 50000, "minTopup": 50000, "maxBudgetRs": 0, "minDays": 0,      # 0 = no limit
                   "placements": ["feed", "explore"], "requireVerified": True, "personalization": False,   # R32: admin-only, OFF
                   "hushAds": False, "hushPlacements": {"hush_inbox": False, "hush_moods": False, "hush_channels": False, "hush_directory": False},
                   "shop": {"app": True, "web": True, "minSlotMinutes": 30, "holdsPerDay": 5, "minPeople": 1000, "looksFor": {}, "versionViews": 1000, "versionDays": 14},      # shop_ads.DEFAULTS
                   "slots": [{"id": i, "name": n, "from": f, "to": t, "on": True, "bps": 10000} for i, n, f, t in      # shop_ads: four times at the normal price (owner 14 Dec); nothing shows while adsSlots is OFF
                             (("morning", "Morning", "06:00", "11:00"), ("noon", "Noon", "11:00", "16:00"), ("evening", "Evening", "16:00", "22:00"), ("night", "Night", "22:00", "06:00"))],
                   "kycFreeMonthly": {"IN": 1_000_000}}      # owner 12 Dec: up to ₹10,000 a month without KYC, per region (ad_limits)


def open_places(pol: dict) -> list[str]:
    """Where an ad may run now: the policy's places and the Hush places whose own two switches are on. The forms show exactly what validate_campaign accepts."""
    from .ads_auction import HUSH_PLACEMENTS as HP
    return list(dict.fromkeys([*pol["placements"], *(x for x in HP if hush_on(pol, x))]))

def hush_on(pol: dict, place: str) -> bool:
    """Is this Hush placement open? Both admin controls stay OFF by default: the place is in the policy's placements (owner R26,
    1 Dec), or the Hush master switch AND that placement's own switch are on (owner 28 Nov, OWNER_DECISION_HUSH_ADS)."""
    return place in (pol.get("placements") or []) or (bool(pol.get("hushAds")) and bool((pol.get("hushPlacements") or {}).get(place)))


def _stored_policy(db: Session) -> dict:
    r = db.get(M.KV, ("ads", "policy")); return {**POLICY_DEFAULTS, **((r.value if r else None) or {})}

# R26 Ads Manager pricing: with the admin switch usePriceBook ON (default OFF) and a published price book line live (active), it is the one source for that amount; the
# ads policy value is then only a fallback. Lines are seeded OFF, so nothing changes until finance publishes them with a
# second person (price_book publish). Placeholders stay admin-editable in the price book; the owner sets the real figures.
PRICE_BOOK_KEYS = {"cpmRate": "ads.cpm_per_1000_valid_impressions", "minBudget": "ads.minimum_campaign_budget"}
BID_MIN_CODES = {"cpc": "ads.cpc_per_valid_click", "cpv": "ads.cpv_per_qualified_view", "cpl": "ads.bid_min.cpl", "cpi": "ads.bid_min.cpi", "cpd": "ads.bid_min.cpd"}

def _live_price(db: Session, code: str) -> int | None:
    from . import price_book as PB
    i = db.get(PB.PriceItem, code)
    return int(i.price) if i is not None and i.active and i.price > 0 else None

def bid_minimums(db: Session, pol: dict | None = None) -> dict:
    """{bid type: paise} from live price book lines, only with usePriceBook ON."""
    if not (pol or _stored_policy(db)).get("usePriceBook"): return {}
    return {t: v for t, code in BID_MIN_CODES.items() if (v := _live_price(db, code)) is not None}

def auction_cfg(db: Session, pol: dict | None = None) -> dict:
    from . import ads_auction as AU
    pol = pol or policy(db); return {**AU.settings(pol), "bidMin": bid_minimums(db, pol)}

def policy(db: Session) -> dict:
    p = _stored_policy(db); src = {}
    for k, code in (PRICE_BOOK_KEYS.items() if p.get("usePriceBook") else ()):
        v = _live_price(db, code)
        if v is not None: p[k] = v; src[k] = code
    p["fromPriceBook"] = src
    return p

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
def month_range(month: str | None) -> tuple[int, int, str]:
    """A month in India (invoices, statements, GST): start, end (not included), label."""
    if month:
        try: d = dt.datetime.strptime(month, "%Y-%m").replace(tzinfo=IST)
        except ValueError: raise HTTPException(400, "month must be YYYY-MM")  # noqa: B904
    else:
        n = dt.datetime.now(IST); d = dt.datetime(n.year, n.month, 1, tzinfo=IST)
    nxt = dt.datetime(d.year + (d.month == 12), d.month % 12 + 1, 1, tzinfo=IST)
    return int(d.timestamp() * 1000), int(nxt.timestamp() * 1000), d.strftime("%Y-%m")

def day(ms: int | None = None) -> str: from .activity import today; return today(ms)      # an India day (was UTC: F-DAY)

def wallet(db: Session, adv_id: str) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(A.AdWalletEntry.advertiser_id == adv_id)) or 0)

def wallets(db: Session, ids) -> dict[str, int]:
    """wallet() of many businesses in one question, for a list that only shows them."""
    from .db import among
    E = A.AdWalletEntry; got = {k: int(v or 0) for k, v in db.execute(select(E.advertiser_id, func.sum(E.amount)).where(among(E.advertiser_id, ids)).group_by(E.advertiser_id))}
    return {i: got.get(i, 0) for i in ids}

def wallet_add(db: Session, adv_id: str, kind: str, amount: int, idem: str, of: str | None = None, **kw) -> A.AdWalletEntry | None:
    """of: for a refund, the idem of the charge it gives back (a company's budgets get it back on the day it was charged)."""
    if db.scalar(select(A.AdWalletEntry.id).where(A.AdWalletEntry.idem == idem)): return None
    if kind == "spend" and kw.get("campaign_id") and FREE.is_free(db.get(A.Campaign, kw["campaign_id"])): return None      # a free ad never costs anything, whoever asks
    e = A.AdWalletEntry(advertiser_id=adv_id, kind=kind, amount=amount, idem=idem, **kw); db.add(e)
    try:
        with db.begin_nested(): db.flush()
    except IntegrityError: return None
    from . import enterprise_budgets as EB
    if kind == "spend" and amount < 0: EB.charge(db, adv_id, idem, -amount, kw.get("campaign_id"), M.now_ms())      # a company's budgets: counted with the charge, or the whole charge is refused
    elif kind == "refund" and amount > 0: EB.refund(db, adv_id, amount, kw.get("campaign_id"), of)
    return e

def book_revenue(db: Session, c: A.Campaign, amount: int, key: str):
    """Ad revenue is recognised when spent (not at top-up): platform ledger row kind=campaign."""
    from . import ledger as L
    L._add(db, account="platform", creator_id=None, kind="campaign", gross=amount, commission=amount, net=amount, status="booked", idem=f"adspend:{key}", note=f"campaign {c.id}")
    from . import journal; journal.on_ad_spend(db, c.advertiser_id, amount, key, c.id)  # wallet liability → recognised ad revenue

def advertiser_type(db: Session, a: A.Advertiser) -> str:
    """Owner R26 advertiser types. 'professional' = the owner's account mode is professional/organisation; 'normal' = a regular
    account that set up a business account. Admin house ads are not advertisers at all: staff create them (routes_ads, /admin/ads)
    and they are labelled 'house'. Derived, never stored, so it follows the account mode. No type changes any rule yet: per-type
    limits or prices are the owner's to decide (listed), not guessed here."""
    u = db.get(M.User, a.owner_id)
    from .routes_account_mode import account_mode
    return "professional" if u and account_mode(db, u) in ("professional", "organisation") else "normal"

def advs_json(rows: list[A.Advertiser], db: Session) -> list[dict]:
    """adv_json() for a list: what the lines ask for is asked for together (500 businesses asked 3,000 questions one by one: vibeloop2, 26 Dec)."""
    from .db import among
    from .enterprise import EntCompany
    from .kv_once import ahead
    from .routes_account_mode import NS as ACCT_NS
    ids, owners = [a.id for a in rows], [a.owner_id for a in rows]
    people = list(db.scalars(select(M.User).where(among(M.User.id, owners))))      # held in a name, so each line finds its owner without asking
    ahead(db, ACCT_NS, owners); ahead(db, "adv_kind", ids); slabs = _slabs(db, owners)
    money, firms = wallets(db, ids), set(db.scalars(select(EntCompany.id).where(among(EntCompany.id, ids))))
    out = [adv_json(a, db, {"wallet": money[a.id], "needsBrand": a.id in firms, "slab": slabs.get(a.owner_id)}) for a in rows]; del people; return out

def adv_json(a: A.Advertiser, db: Session, known: dict | None = None) -> dict:
    k = known if known is not None else {"wallet": wallet(db, a.id), "needsBrand": _needs_brand(db, a.id), "slab": _slabs(db, [a.owner_id]).get(a.owner_id)}
    return {"id": a.id, "advertiserType": advertiser_type(db, a), "ownerId": a.owner_id, "businessName": a.business_name, "legalName": a.legal_name, "email": a.email, "phone": a.phone,
            "category": a.category, "website": a.website, "address": a.address, "taxId": a.tax_id, "representative": a.representative,
            "status": a.status, "reviewNote": a.review_note, "wallet": k["wallet"], "at": a.at, "needsBrand": k["needsBrand"], **_trust_fields(db, a, k["slab"])}

def _needs_brand(db: Session, aid: str) -> bool:
    """A company's campaign must name a brand (enterprise_budgets.branded): the form asks for it at its first step."""
    from .enterprise import EntCompany
    return db.get(EntCompany, aid) is not None

ADV_KINDS = ("individual", "business", "agency", "org", "political", "regulated")   # R132 (vibeloop3 web); advertiserType stays R26's derived normal/professional

def _slabs(db: Session, owners: list[str]) -> dict[str, str]:
    """{owner: the size on their newest approved Trustcheck}, while trust is on."""
    from .db import among
    from .realtime import feature
    if not feature(db, None, "trust"): return {}
    from .trust_models import TrustCheck as T
    return dict(db.execute(select(T.user_id, T.slab).where(among(T.user_id, owners), T.kind == "trusted_business", T.status == "approved").order_by(T.decided_at.asc().nulls_last())).all())      # the last one read stands

def _trust_fields(db: Session, a: A.Advertiser, slab) -> dict:
    """R132: trustedBusiness = an approved Trustcheck (trusted_business) on the owner while trust is ON; advertiserKind as the business chose."""
    k = db.get(M.KV, ("adv_kind", a.id)); kind = (k.value or {}).get("kind") if k else None
    return {"trustedBusiness": slab is not None, "trustcheckSlab": slab, "advertiserKind": kind}

class KindIn(BaseModel): kind: Literal[ADV_KINDS]  # type: ignore[valid-type]

@router.put("/business/account/kind")
def set_kind(b: KindIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = my_adv(db, u)
    if b.kind in ("political", "regulated"):
        from .trust import start_activity; start_activity(db, u, f"{b.kind}_ads")   # a no-op until the admin makes it Needed
    db.merge(M.KV(ns="adv_kind", key=a.id, value={"kind": b.kind})); audit(db, u.handle, "advertiser.kind", f"{a.id} {b.kind}"); db.commit()
    return adv_json(a, db)

def cmp_json(c: A.Campaign, staff: bool = False) -> dict:
    from . import ad_numbers as NUM
    return {"id": c.id, "advertiserId": c.advertiser_id, "name": c.name, "type": c.type, "objective": c.objective, "postId": c.post_id, "creative": c.creative,
            "pricing": c.pricing, "budget": c.budget, "dailyCap": c.daily_cap, "startAt": c.start_at, "endAt": c.end_at, "targeting": c.targeting, "zone": ZN.label(c.targeting or {}),
            "placements": c.placements, "status": c.status, "reviewNote": c.review_note, "spent": c.spent, "remaining": max(0, c.budget - c.spent),
            "impressions": c.impressions, "clicks": c.clicks, "ctr": round(c.clicks / c.impressions, 4) if c.impressions else None, "cpmRate": c.cpm_rate, "at": c.at, **({} if staff else NUM.of(c)), "say": SHOP.say(c), **FREE.of(SHOP.object_session(c), c), **SHOP.state_of(c)}


# ================= business =================
class AdvIn(BaseModel):
    businessName: str = Field(min_length=2, max_length=120); legalName: str = Field(default="", max_length=160)
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"); phone: str = Field(default="", max_length=30)
    category: Literal[CATEGORIES] = "other"  # type: ignore[valid-type]   # R61: optional (not legal identity)
    website: str = Field(default="", max_length=300); address: __import__("app.india_types", fromlist=["INAddress"]).INAddress = ""
    taxId: str = Field(default="", max_length=40); representative: str = Field(default="", max_length=120)

PAN_RE = r"^[A-Z]{5}[0-9]{4}[A-Z]$"

def _india_only(b: "AdvIn") -> dict:
    """R44 item 11: the business's phone is an Indian mobile (+91, 6–9 then 9 digits), its tax id a PAN or a GSTIN. Empty stays allowed."""
    import re
    from .auth_otp import normalize_phone
    from . import gst
    out = {}
    if (raw := b.phone.strip()):
        if not (p := normalize_phone(raw)): raise HTTPException(400, "Phone must be an Indian mobile number (+91, 10 digits starting 6–9)")
        out["phone"] = p
    else: out["phone"] = ""
    t = b.taxId.strip().upper().replace(" ", "")
    if t and not (re.match(PAN_RE, t) or gst.valid_gstin(t)): raise HTTPException(400, "The tax ID must be a PAN (10 characters) or a GSTIN (15 characters)")
    out["taxId"] = t
    return out

def my_adv(db: Session, u: M.User) -> A.Advertiser:
    """The business this person may act for: the owner, or a workspace member whose role allows this request
    (Vibe Reach §03 team roles — biz_access.RULES; step-up for money and exports)."""
    from .biz_access import resolve
    return resolve(db, u)

NOT_OPEN = "Payments are not open yet on LoopVib. Nothing was charged. You can prepare campaigns now; they are kept as drafts."

def drafts_open(db: Session, u: M.User):
    """vibeloop1 4 Dec, after the real-user check: a business, campaigns, creatives and lead forms can be made as drafts while ads is ON, also with
    payments OFF; only sending for review, resuming and spending need money (submit and the money routes ask gate(.., "money") as before)."""
    from . import config_resolver as CR
    from .first_release import no_payments
    f = CR.resolve(db, u)["features"]
    # NO_PAYMENTS forces "ads" off with the money switches (first_release.overlay). Preparing costs nothing, so the admin's own Ads Manager switches decide then;
    # with payments open, "ads" off is the admin's stop for every advertiser write (A13), as before.
    if f.get("ads") is not True and not (no_payments() and f.get("adsManager") is True and f.get("adsManagerApp") is True): raise HTTPException(403, "Ads are switched off by LoopVib at the moment. Nothing was saved.")

def spending_open(db: Session, u: M.User):
    from .routes_money import feature_on
    if not feature_on(db, u, "ads"): raise HTTPException(403, "Campaigns can be sent for review once payments are open on LoopVib. Your draft is kept.")

@router.post("/business/account")
def create_account(b: AdvIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    drafts_open(db, u)
    from .adult import need_adult; need_adult(u, "Business accounts are for adults")
    db.get(M.User, u.id, with_for_update=True)      # a second tap, or accepting an invitation, at the same moment waits
    if db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == u.id)): raise HTTPException(409, "You already have a business account")
    from .routes_org import LEAVE_FIRST, member_of
    if member_of(db, u.id): raise HTTPException(409, LEAVE_FIRST)      # their own would hide it: they could neither see nor leave it
    ind = _india_only(b)
    a = A.Advertiser(owner_id=u.id, business_name=b.businessName.strip(), legal_name=b.legalName.strip(), email=b.email.strip(), phone=ind["phone"],
                     category=b.category, website=b.website.strip(), address=b.address.strip(), tax_id=ind["taxId"], representative=b.representative.strip())
    from .ads_plan import opening; opening(db, u); a.at = M.now_ms()      # on the right side of the line
    db.add(a); audit(db, u.handle, "business.create", a.business_name); db.commit(); return adv_json(a, db)

@router.get("/business/account")
def get_account(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = my_adv(db, u)
    from .biz_access import GRANTS, role_in
    can = GRANTS.get(role_in(db, u)[1], set()); money = "billing.read" in can      # payments and the tax ID only for roles that may see billing
    hist = db.scalars(select(A.AdWalletEntry).where(A.AdWalletEntry.advertiser_id == a.id).order_by(A.AdWalletEntry.at.desc()).limit(50)) if money else []
    return {**adv_json(a, db), **({} if money else {"taxId": ""}), "can": sorted(can), "walletHistory": [{"kind": e.kind, "amount": e.amount, "campaignId": e.campaign_id, "orderId": e.order_id, "note": "" if e.kind == "topup_back" else e.note, "at": e.at} for e in hist],
            "policy": {**{k: policy(db)[k] for k in ("minBudget", "minTopup", "cpmRate")}, "placements": open_places(policy(db)), "goalsOff": _goals_off(db), "radius": {**radius_policy(db), **({"map": _mt} if (_mt := __import__("app.map_shapes", fromlist=["map_tiles"]).map_tiles(db)) else {})}}}   # the web shows radius only when enabled; "map" = the admin's map background, when set

class TopupIn(BaseModel): amount: int = Field(ge=100, le=100_000_000); provider: Literal["razorpay", "cashfree"] | None = None

@router.post("/business/wallet/topup")
def topup(b: TopupIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Creates a provider payment link (test mode on staging). The wallet is credited only by the verified webhook."""
    from .routes_money import create_order, feature_on
    if not feature_on(db, u, "ads"): raise HTTPException(403, NOT_OPEN)      # off means off: no order and no payment page, also for a business that already has an account
    a = my_adv(db, u); pol = policy(db); __import__("app.ads_money", fromlist=["x"]).must(db, a.id, "topups")
    if a.status != "verified" and pol["requireVerified"] is not False: raise HTTPException(403, "Your business needs verification before adding funds")
    if b.amount < pol["minTopup"]: raise HTTPException(400, f"Minimum top-up is ₹{pol['minTopup'] / 100:g}")
    from .enterprise import on as _ent_on; from .enterprise_models import EntCompany
    if _ent_on(db, None, "entPayments") and ((_co := db.get(EntCompany, a.id)) and (_co.features or {}).get("payments")):      # a company that pays from its Company page: the same limit for one person here
        from .enterprise_budgets import alone; alone(db, u, a.id, b.amount, M.nid("topup"))
    return create_order(db, u, kind="ad_topup", ref_id=a.id, creator_id=None, amount=b.amount, currency="INR", provider=b.provider, description=f"Ad wallet top-up · {a.business_name}")

def on_topup_paid(db: Session, o: M.Order) -> bool:
    """Called from mark_paid. Credits the advertiser's wallet once per order."""
    if o.kind != "ad_topup": return False
    if wallet_add(db, o.ref_id, "topup", o.amount, idem=f"topup:{o.id}", order_id=o.id, note="test mode" if o.test_mode else ""):
        from . import journal; journal.on_ad_topup(db, o)  # prepaid wallet is a liability, not revenue
        a = db.get(A.Advertiser, o.ref_id)   # once per order: a repeated webhook tells nobody twice
        if a: db.add(M.Notice(user_id=a.owner_id, kind="business", title="Ad wallet topped up", body=f"₹{o.amount / 100:g} added", route="Business"))
    return True

def _topup_back(db: Session, o: M.Order, rid: str, want: int, unused_only: bool = False) -> None:
    """Of this top-up, `want` paise are out of the ad wallet because of this refund or lost dispute. Calling it again changes nothing. Order first, then advertiser."""
    db.get(A.Advertiser, o.ref_id, with_for_update=True); db.flush()
    rows = list(db.scalars(select(A.AdWalletEntry.amount).where(A.AdWalletEntry.order_id == o.id, A.AdWalletEntry.kind == "topup_back", A.AdWalletEntry.note == f"refund {rid}")))
    more = want + sum(rows)
    if unused_only and more > (left := max(0, wallet(db, o.ref_id))): raise HTTPException(409, f"Only unused ad money can be refunded: ₹{left / 100:g} is left in the ad wallet")
    if more: wallet_add(db, o.ref_id, "topup_back", -more, idem=f"topupback:{rid}:{len(rows)}", order_id=o.id, note=f"refund {rid}")

def topup_refund(db: Session, o: M.Order | None, r, live: bool, ask: bool = False) -> None:
    """Asked for: the money leaves the ad wallet at once, so it can't be spent while it goes back. Failed: it returns."""
    if o and o.kind == "ad_topup" and o.status != "voided": _topup_back(db, o, r.id, r.amount if live else 0, unused_only=ask)

def topup_gone(db: Session, o: M.Order, rid: str = "") -> int:
    """Paise of this top-up that went back already, by refunds and lost disputes other than `rid`."""
    from . import models_recon as R
    return int(db.scalar(select(func.coalesce(func.sum(R.Refund.amount), 0)).where(R.Refund.order_id == o.id, R.Refund.status == "processed", R.Refund.id != rid)) or 0) \
        - int(db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(A.AdWalletEntry.order_id == o.id, A.AdWalletEntry.kind == "topup_back", A.AdWalletEntry.note.like("refund cb\\_%", escape="\\"),
                                                                                         A.AdWalletEntry.note != f"refund {rid}")) or 0)

def topup_returned(db: Session, o: M.Order, rid: str, amount: int) -> None:
    """The money did go back (refund or lost dispute): wallet and books follow, together never for more than the top-up. Spent already: the wallet goes below zero and nothing more runs."""
    from . import journal
    from .pay_orders import alert
    n = max(0, min(amount, o.amount - topup_gone(db, o, rid)))
    if amount > n: alert(db, o, f"{amount - n} paise of {rid} went back beyond the top-up ({o.amount}); they are not in the books. Decide with the accountant")
    _topup_back(db, o, rid, n)
    if n: journal.post(db, "refund", [(journal.till(o), None, -n), ("advertiser_wallet", o.ref_id, n)], idem=f"refund:{rid}", ref=rid, memo=f"ad wallet top-up {o.id}", currency=o.currency, test_mode=o.test_mode)

class CampaignIn(BaseModel):
    key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{8,60}$")   # the same try sent again (the answer was lost) gives the same draft
    name: str = Field(default="", max_length=120)   # R61: optional; an empty name is given one (validate_campaign)
    type: Literal["sponsored_post", "profile_promotion"] = "sponsored_post"
    objective: Literal["reach", "engagement", "profile_visits", "clicks", "video_views", "leads", "followers", "app_installs", "events", "discovery", "enquiries", "creator_promo", "subscriptions", "sales", "conversions", "products", "app_engagement", "store_visits", "local", "word_link"] = "reach"   # R90 goals (ads_goals); the last four R169, OFF until offered
    postId: str | None = Field(default=None, max_length=40)
    creative: dict = Field(default_factory=dict)
    pricing: Literal["cpm", "fixed", "free"] = "cpm"      # free: ads_free.py, budget 0
    giftId: str | None = Field(default=None, max_length=40)      # a gift from staff this free ad uses
    budget: int = Field(default=0, ge=0, le=1_000_000_000)
    dailyCap: int | None = Field(default=None, ge=100)
    startAt: int; endAt: int
    targeting: dict = Field(default_factory=dict)
    placements: list[Literal["feed", "explore", "search", "flicks", "blinks", "video_pre", "video_post", "hush_inbox", "hush_moods", "hush_channels", "hush_directory"]] = Field(default_factory=lambda: ["feed"], min_length=1)

    @model_validator(mode="after")
    def _budget(self):
        if self.pricing != "free" and self.budget < 100: raise ValueError("budget: at least 100 paise")
        if self.pricing != "free": self.giftId = None
        return self

RADIUS_DEFAULTS = {"enabled": False, "minKm": 1, "maxKm": 100}  # OFF by default (owner 1 Dec: yes, admin-set limits); admin: PUT /admin/ads/policy {"radius": {...}}

def radius_policy(db: Session) -> dict:
    """The ads policy's radius settings; the Switch Desk key adworks.placeRadius (ON, released) can close radius targeting as a whole (vibeloop7's audit)."""
    from .realtime import feature
    rp = {**RADIUS_DEFAULTS, **(policy(db).get("radius") or {})}
    return {**rp, "enabled": False} if feature(db, None, "adworks.placeRadius") is False else rp

def check_radius(db: Session, r) -> dict:
    """Owner 28 Nov: "set location and radius". A point + km, inside India; admin sets the allowed km range or turns it off."""
    rp = radius_policy(db)
    if not rp["enabled"]: raise HTTPException(400, "Radius targeting is turned off by LoopVib")
    try: lat, lng, km = float(r["lat"]), float(r["lng"]), float(r["km"])
    except Exception: raise HTTPException(400, "radius needs lat, lng and km")
    if not (6 <= lat <= 37.5 and 68 <= lng <= 97.5): raise HTTPException(400, "Radius targeting covers places in India only")
    if not (rp["minKm"] <= km <= rp["maxKm"]): raise HTTPException(400, f"Radius must be {rp['minKm']}–{rp['maxKm']} km")
    mn = float(r.get("minKm") or 0)
    if not 0 <= mn < km: raise HTTPException(400, "Inner radius must be less than the outer radius")
    return {"lat": round(lat, 4), "lng": round(lng, 4), "km": km, "minKm": mn, "label": str(r.get("label") or "")[:80]}

def check_polygon(db: Session, g) -> dict:
    """Enterprise Ads §07: a drawn area (3–50 points, India only). Matched against the viewer's coarse ~1 km point."""
    if not radius_policy(db)["enabled"]: raise HTTPException(400, "Map-area targeting is turned off by LoopVib")
    try: pts = [(float(a), float(b)) for a, b in (g.get("points") or [])]
    except Exception: raise HTTPException(400, "polygon.points must be [[lat, lng], …]")
    if not 3 <= len(pts) <= 50: raise HTTPException(400, "A map area needs 3–50 points")
    if any(not (6 <= la <= 37.5 and 68 <= lo <= 97.5) for la, lo in pts): raise HTTPException(400, "Map areas cover places in India only")
    # no area so small it could single out a household (vibeloop3 MED): both sides of its box at least the admin's smallest radius
    mn = radius_policy(db)["minKm"]; las, los = [a for a, _ in pts], [b for _, b in pts]; mid = (max(las) + min(las)) / 2
    if km_between((min(las), min(los)), (max(las), min(los))) < mn or km_between((mid, min(los)), (mid, max(los))) < mn:
        raise HTTPException(400, f"A map area must be at least {mn:g} km across each way")
    import math   # …and its own area at least minKm² (a thin sliver can have a wide box): shoelace on the points projected to km (vibeloop3)
    k = 111.32; xy = [(b * k * math.cos(math.radians(mid)), a * 110.57) for a, b in pts]
    if abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(xy, xy[1:] + xy[:1]))) / 2 < mn * mn:
        raise HTTPException(400, f"A map area must cover at least {mn * mn:g} km²")
    return {"points": [[round(a, 4), round(b, 4)] for a, b in pts], "label": str(g.get("label") or "")[:80]}

def in_polygon(pt: tuple[float, float], pts: list) -> bool:
    x, y, inside = pt[1], pt[0], False
    for i in range(len(pts)):
        (y1, x1), (y2, x2) = pts[i], pts[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: inside = not inside
    return inside

def km_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    import math
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))

def _goals_off(db: Session) -> list:
    from .ads_goals import goals_off
    from .realtime import feature
    off = goals_off(policy(db)); return off if "word_link" in off or feature(db, None, "commentLinkAds") is True else [*off, "word_link"]


def goal_on(db: Session, objective: str):
    """Audit I2: the admin switches each goal off by itself (policy goalsOff). New campaigns only: one that was approved runs on."""
    if objective in _goals_off(db): raise HTTPException(400, "This goal isn't offered right now. Pick another one")


def validate_campaign(db: Session, a: A.Advertiser, b: CampaignIn, cid: str | None = None):
    if not b.name.strip():   # R61: the name is optional; named after its start day in IST
        import datetime as _dt; b.name = f"Campaign {_dt.datetime.fromtimestamp(b.startAt / 1000, _dt.timezone(_dt.timedelta(hours=5, minutes=30))):%d %b %Y}"
    pol = policy(db)
    if b.pricing == "free": FREE.validate(db, a, b, cid)
    else: WHO.must_paid(db, a)
    if b.pricing != "free" and b.budget < pol["minBudget"]: raise HTTPException(400, f"Minimum budget is ₹{pol['minBudget'] / 100:g}")
    if (top := int(pol.get("maxBudgetRs") or 0)) and b.budget > top * 100: raise HTTPException(400, f"The largest budget for one campaign is ₹{top:,}")
    if b.endAt <= b.startAt: raise HTTPException(400, "End must be after start")
    if b.pricing != "free" and (short := int(pol.get("minDays") or 0)) and b.endAt - b.startAt < short * DAY: raise HTTPException(400, f"A campaign runs at least {short} day{'' if short == 1 else 's'}")
    if b.endAt - b.startAt > 90 * DAY: raise HTTPException(400, "Campaigns run at most 90 days")
    if b.dailyCap is not None and b.dailyCap > b.budget: raise HTTPException(400, "Daily cap can't exceed the budget")
    goal_on(db, b.objective)
    allowed = open_places(pol)
    if any(p not in allowed for p in b.placements): raise HTTPException(400, f"Allowed placements: {', '.join(allowed)}")
    from .ad_pricing import account_types, adjustments      # owner 12 Dec: a choice the admin closed (Hush/Glow/both, a spot, a targeting, an account type)
    if (closed := adjustments(pol, b.targeting if isinstance(getattr(b, "targeting", None), dict) else {}, b.placements, account_types(db, db.get(M.User, a.owner_id)))[1]): raise HTTPException(400, closed[0])
    if b.type == "sponsored_post":
        p = db.get(M.Post, b.postId) if b.postId else None
        if not sponsorable(p, a.owner_id): raise HTTPException(400, "Pick one of your own public, live posts to sponsor")
        if b.objective == "word_link": from .word_link import need_set; need_set(db, b.postId, a.owner_id)
    elif b.objective == "word_link": raise HTTPException(400, "This goal needs one of your posts")
    cr = b.creative or {}
    if cr.get("url") and not str(cr["url"]).startswith("https://"): raise HTTPException(400, "Landing page must be https://")
    b.creative = cr = WORDS.of_campaign(db, (_own := db.get(M.User, a.owner_id)), cr); LINKS.must(db, _own, cr.get("url"))
    if b.giftId: cr["giftId"] = b.giftId
    else: cr.pop("giftId", None)
    from .business_brands import check_campaign_brand; check_campaign_brand(db, a.id, cr)   # A01: one of this business's own brands
    _AI.validate(b.objective, cr)  # #178 store links
    from .learn_route_ads import check as _lr; _lr(db, a, cr, b.type, b.placements)      # R186: a checked Learn Route listing of this business
    validate_targeting(b.targeting if b.targeting is not None else {}, db, db.get(M.User, a.owner_id))


def validate_targeting(t: dict, db: Session | None = None, who: M.User | None = None) -> dict:
    """The one targeting check (campaigns and saved audiences, R114 port of campaign_wizard): allowed keys, language/city/version/hours,
    ZoneLock zone, India only, radius or map area (checked against the admin's limits when db is given)."""
    bad = set(t) - {"countries", "interests", "adultsOnly", "category", "zone", "zones", "radius", "polygon", "slots", "slotPrices", *PPL.KEYS, *AT.KEYS, *RCH.KEYS}
    if bad: raise HTTPException(400, f"Unsupported targeting: {', '.join(sorted(bad))} (only country, zone, radius, map area, interests, adultsOnly, langs, cities, appVersion, hours, slots, age, gender, devices, areas)")
    ZN.clean(t)  # #177 ZoneLock: validated here, stored cleaned on create/edit
    AT.clean(t)  # language / city / app version / dayparting
    if not isinstance(t.get("countries", []), list) or not isinstance(t.get("interests", []), list): raise HTTPException(400, "countries/interests must be lists")
    if any(str(c).upper() != "IN" for c in t.get("countries", [])): raise HTTPException(400, "Ads can target India only")   # R44 item 11
    if prohibited(t.get("category")): raise HTTPException(400, NO_GAMBLING)
    if t.get("category") and norm_cat(t["category"]) not in (*CATEGORIES, *SHOP.NO_AGE_GENDER, *RESTRICTED): raise HTTPException(400, "Pick one of the listed ad categories")   # a known one only: a misspelt name can't slip past the rules
    if len(t.get("interests", [])) > 10: raise HTTPException(400, "At most 10 interests")
    from .routes_onboarding import INTERESTS   # audit A3: the topics people pick from, so never health, religion, caste, politics or anything else that is sensitive
    if any(str(x).lower() not in {i.lower() for i in INTERESTS} for x in t.get("interests", [])): raise HTTPException(400, f"Pick interests from this list: {', '.join(INTERESTS)}")
    if "radius" in t and "polygon" in t: raise HTTPException(400, "Use a radius or a map area, not both")
    RCH.clean(db, who, t)      # customer list, similar people, retargeting, safe places
    PPL.clean(db, who, t)      # age, gender, devices, small areas (adsAge, adsGender, adsDevice, adsSmallZones)
    if db is not None:
        if "radius" in t: t["radius"] = check_radius(db, t["radius"])
        if "polygon" in t: t["polygon"] = check_polygon(db, t["polygon"])
        SHOP.clean_slots(db, who, t)      # time slots (adsSlots)
    elif "radius" in t or "polygon" in t or "slots" in t: raise HTTPException(400, "A saved audience can't hold a radius, a map area or times")
    return ZN.clean(t)

def owned_campaign(db: Session, u: M.User, cid: str) -> tuple[A.Advertiser, A.Campaign]:
    a = my_adv(db, u); c = db.get(A.Campaign, cid)
    if not c or c.advertiser_id != a.id: raise HTTPException(404, "Campaign not found")
    if AP.is_house(db, c): raise HTTPException(403, "House campaigns are changed by LoopVib staff only")      # R170 (vibeloop4): no business route touches a house campaign
    return a, c

@router.post("/business/campaigns")
def create_campaign(b: CampaignIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    drafts_open(db, u)  # A13: the "ads" switch is enforced on every advertiser write; a draft needs no payments (vibeloop1 4 Dec)
    a = my_adv(db, u); row = None
    if b.key:
        from .kvutil import kv_lock
        row = kv_lock(db, "adtry", f"{a.id}:{b.key}"); old = db.get(A.Campaign, (row.value or {}).get("id") or "")
        if old and old.advertiser_id == a.id: db.rollback(); return cmp_json(old)
    c = make_campaign(db, u, a, b)
    if row is not None: row.value = {"id": c.id, "at": M.now_ms()}
    db.commit(); return cmp_json(c)

def make_campaign(db: Session, u: M.User, a: A.Advertiser, b: CampaignIn) -> A.Campaign:
    """One draft, checked; the caller commits (the company panel makes several at once)."""
    from .ads_money import must; must(db, a.id, "campaigns")
    from .enterprise_budgets import branded; branded(db, a.id, b.creative)
    validate_campaign(db, a, b)
    t = ZR.clean_targeting(db, ZN.clean(dict(b.targeting or {})))
    if norm_cat(t.get("category")) in RESTRICTED: t["adultsOnly"] = True
    c = A.Campaign(advertiser_id=a.id, name=b.name.strip(), type=b.type, objective=b.objective, post_id=b.postId, creative=b.creative or {}, pricing=b.pricing,
                   budget=b.budget, daily_cap=b.dailyCap, start_at=b.startAt, end_at=b.endAt, targeting=t, placements=list(dict.fromkeys(b.placements)))
    db.add(c); db.flush(); WZ.record(db, c, "create", u.handle); audit(db, u.handle, "campaign.create", f"{c.name} {b.budget}"); return c

@router.put("/business/campaigns/{cid}")
def edit_campaign(cid: str, b: CampaignIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a, c = owned_campaign(db, u, cid); c = HOLD.locked(db, cid)
    if not c or c.status not in ("draft", "changes", "rejected"): raise HTTPException(409, "Only drafts or campaigns sent back for changes can be edited")
    from .enterprise_budgets import branded; branded(db, a.id, b.creative, cid)
    validate_campaign(db, a, b, cid)
    if b.pricing == "free" and (_bid := db.get(_AU.AdBid, cid)): db.delete(_bid)      # made as a paid ad first: its bid goes
    t = ZR.clean_targeting(db, ZN.clean(dict(b.targeting or {})))
    if norm_cat(t.get("category")) in RESTRICTED: t["adultsOnly"] = True
    c.name, c.type, c.objective, c.post_id, c.creative, c.pricing = b.name.strip(), b.type, b.objective, b.postId, b.creative or {}, b.pricing
    c.budget, c.daily_cap, c.start_at, c.end_at, c.targeting, c.placements = b.budget, b.dailyCap, b.startAt, b.endAt, t, list(dict.fromkeys(b.placements))
    c.status = "draft"; SHOP.edited(db, cid); _RV.forget(db, c, "first", "editedBy"); WZ.record(db, c, "edit", u.handle); db.commit(); return cmp_json(c)

@router.delete("/business/campaigns/{cid}")
def delete_draft(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """EM-16-043: a draft that was never submitted, never ran and has no money on it. Anything else is cancelled or archived, so its money and review records stay."""
    a, c = owned_campaign(db, u, cid); db.refresh(c, with_for_update=True)
    from .routes_ad_creatives import AdCreative
    from .ads_auction import AdBid
    v = db.get(M.KV, ("adCampaignVersions", c.id)); steps = list((v.value if v else None) or [])
    crs = list(db.scalars(select(AdCreative).where(AdCreative.campaign_id == c.id)))
    if c.status != "draft" or c.spent or (steps and steps[0].get("n") != 1) or any(s.get("action") not in ("create", "edit") for s in steps) or any(x.status not in ("draft", "pending") for x in crs) \
            or db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == c.id).limit(1)) or db.scalar(select(A.AdWalletEntry.id).where(A.AdWalletEntry.campaign_id == c.id).limit(1)):
        raise HTTPException(409, "Only drafts that were never submitted can be deleted. Cancel this campaign instead")
    for x in crs: db.delete(x)
    if (bid := db.get(AdBid, c.id)): db.delete(bid)
    if v: db.delete(v)
    if (k := db.get(M.KV, (SHOP.NS, c.id))): db.delete(k)
    audit(db, u.handle, "campaign.delete_draft", f"{c.id} {c.name}"); db.delete(c); db.commit(); return {"ok": True}

@router.post("/business/campaigns/{cid}/{action}")
def business_action(cid: str, action: Literal["submit", "pause", "resume", "cancel"], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .enterprise_budgets import alone, branded, lock_company
    a, c = owned_campaign(db, u, cid)
    if action == "submit" and c.status in ("draft", "changes", "rejected"): PPL.check_submit(db, c)      # it may read many people, so before the locks; staff's approval asks again
    lock_company(db, a.id); c = HOLD.locked(db, cid)
    if action in ("submit", "resume"): branded(db, a.id, c.creative, cid)
    if action == "pause" and SHOP.feature(db, None, "adsHold") is True: SHOP.count_hold(db, u, cid)
    act_campaign(db, u, a, c, action)
    if action == "submit": alone(db, u, a.id, c.budget, c.id, c.id)      # a company's second person; an ordinary business is never asked
    db.commit(); return cmp_json(c)

def act_campaign(db: Session, u: M.User, a: A.Advertiser, c: A.Campaign, action: str) -> None:
    """submit, pause, resume or cancel, on a campaign whose row is locked; the caller commits."""
    if action in ("submit", "resume"):
        from .ads_money import must; must(db, a.id, "campaigns")
        from .ad_limits import kyc_open, person_open; person_open(db, u)
        if FREE.is_free(c): drafts_open(db, u)      # nothing is paid, so none of the money checks
        else:
            must(db, a.id, "wallet"); kyc_open(db, a, c, policy(db))      # owner 12 Dec: per person, and PAN above the monthly limit
            WHO.must_paid(db, a); spending_open(db, u)      # A13 (money and ads), released: pausing and cancelling always go
        from .money_settled import may_begin; may_begin(db, a.owner_id if a.owner_id == u.id else None, a.owner_id)   # pausing and cancelling always go
    if action == "submit":
        if c.status not in ("draft", "changes", "rejected"): raise HTTPException(409, f"Can't submit a {c.status} campaign")
        goal_on(db, c.objective); never_gambling(c); KIND.may_run(db, c, sending=True); SHOP.check_days(c.targeting or {}, c.start_at, c.end_at)
        from .ad_place_rules import campaign_ok; campaign_ok(db, c)      # the areas may have changed since the ad was looked at (adsPictureArea, OFF)
        if FREE.is_free(c): FREE.sent(db, u, a, c); WZ.record(db, c, action, u.handle); audit(db, u.handle, "campaign.submit", f"{c.id} free"); return
        if a.status != "verified" and policy(db)["requireVerified"] is not False: raise HTTPException(403, "Your business needs verification first")
        need = c.budget if c.pricing == "fixed" else min(c.budget, c.daily_cap or c.budget)
        if BILL.spendable(db, a.id) < need: raise HTTPException(402, f"Add at least ₹{need / 100:g} to your ad wallet first")  # wallet + credit line
        from .campaign_budget import check_aside; check_aside(db, c, need)
        c.status = "pending"
    elif action == "pause":
        if c.status not in ("approved", "active"): raise HTTPException(409, f"Can't pause a {c.status} campaign")
        HOLD.pause(db, c, "business")
    elif action == "resume":
        if c.status != "paused": raise HTTPException(409, "Only paused campaigns resume")
        if FREE.is_free(c): FREE.resume(db, a, c)
        never_gambling(c); KIND.may_run(db, c); HOLD.resume(db, c, staff=False); _AN.resumed(db, c)
    else:
        if c.status in ("completed", "cancelled"): raise HTTPException(409, f"Already {c.status}")
        c.status = "cancelled"; HOLD.forget(db, c)
    WZ.record(db, c, action, u.handle); audit(db, u.handle, f"campaign.{action}", c.id)

@router.get("/business/campaigns")
def my_campaigns(resp: Response, limit: int = Query(200, ge=1, le=200), before: str | None = Query(None, max_length=80),
                 u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .paging import page
    a = my_adv(db, u)
    from .ad_numbers import load
    return [cmp_json(c) for c in load(db, page(db, select(A.Campaign).where(A.Campaign.advertiser_id == a.id, A.Campaign.status != "archived"), A.Campaign.at, A.Campaign.id, limit, before, resp))]   # R80 paging (vibeloop2) + archived kept out (vibeloop5 R90)

@router.get("/business/campaigns/archived")
def my_archived(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = my_adv(db, u)
    from .ad_numbers import load
    return [cmp_json(c) for c in load(db, db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == a.id, A.Campaign.status == "archived").order_by(A.Campaign.at.desc()).limit(200)).all())]

def report(db: Session, c: A.Campaign) -> dict:
    reach = db.scalar(select(func.count(func.distinct(A.AdEvent.user_id))).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "impression")) or 0
    by_day = db.execute(select(A.AdEvent.day, A.AdEvent.kind, func.count(), func.coalesce(func.sum(A.AdEvent.cost), 0)).where(A.AdEvent.campaign_id == c.id)
                        .group_by(A.AdEvent.day, A.AdEvent.kind).order_by(A.AdEvent.day)).all()
    days: dict[str, dict] = {}
    for d, k, n, cost in by_day:
        x = days.setdefault(d, {"day": d, "impressions": 0, "clicks": 0, "views": 0, "completions": 0, "spend": 0})
        f = {"impression": "impressions", "click": "clicks", "view": "views", "complete": "completions"}.get(k)  # views used to be added to clicks
        if f: x[f] += n
        x["spend"] += int(cost)
    refunded = int(db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(A.AdWalletEntry.campaign_id == c.id, A.AdWalletEntry.kind == "refund")) or 0)
    extra = {"appInstalls": _AI.funnel(db, c)} if c.objective == "app_installs" else {}
    from . import ad_outcomes as AO
    if AO.on(db): extra["outcomes"] = AO.outcomes(db, c.id)
    return {**cmp_json(c, True), **CR.extended(db, c), **extra, "reach": reach, "reachNote": "Unique signed-in viewers (deduplicated).", "refunded": refunded, "byDay": list(days.values()),
            "metricsNote": "Impressions count once per viewer per hour; clicks, views and completions once per viewer per day. Completions are never charged.",
            "metricKinds": METRIC_KINDS}

# R169 §2 InsightFlow: what kind of number each one is. verified = counted by our server from the event itself; attributed = linked to the ad
# by our rules (a lead, an install, a sale after it); estimated = worked out before it happens (quotes, audience size).
METRIC_KINDS = {"impressions": "verified", "clicks": "verified", "views": "verified", "completions": "verified", "reach": "verified", "spend": "verified",
                "refunded": "verified", "invalid": "verified", "outcomes": "attributed", "appInstalls": "attributed", "conversions": "attributed",
                "estImpressions": "estimated", "audienceSize": "estimated"}

@router.get("/business/campaigns/{cid}/report")
def my_report(cid: str, window: Literal["1h", "24h", "7d", "all"] | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import ad_numbers as NUM
    _, c = owned_campaign(db, u, cid); r = NUM.quiet(db, c, report(db, c))
    from .realtime import feature
    if feature(db, u, "finalLabels") is True: r = {**r, "closedBefore": day()}      # UX gap 28: days before this India day are closed (final); this day is still counting
    return {**r, **NUM.window(db, CR.window_report(db, c, window))} if window else r   # R62: ?window adds the time-window figures (same shape plus window fields)

@router.get("/business/campaigns/{cid}/report.csv")
def my_report_csv(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ad_numbers import quiet
    _, c = owned_campaign(db, u, cid); return _csv(quiet(db, c, report(db, c)))

from .config_resolver import BASE as _BASE_PDF  # noqa: E402
from .feature_registry import META as _META_PDF  # noqa: E402
_BASE_PDF["features"].setdefault("adsReportPdf", False); _META_PDF.setdefault("adsReportPdf", ("glow", "vibeloop15", "normal", ["adsManager"]))      # page 99 E076: the report as a PDF

def _pdf(db: Session, u: M.User, r: dict):
    from fastapi.responses import Response
    from .realtime import feature
    if feature(db, u, "adsReportPdf") is not True: raise HTTPException(404, "Not available")
    return Response(CR.to_pdf(r), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="campaign-{r["id"]}.pdf"', "Cache-Control": "no-store"})

@router.get("/business/campaigns/{cid}/report.pdf")
def my_report_pdf(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ad_numbers import quiet
    _, c = owned_campaign(db, u, cid); return _pdf(db, u, quiet(db, c, report(db, c)))

def _csv(r: dict):
    from fastapi.responses import Response
    return Response(CR.to_csv(r), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="campaign-{r["id"]}.csv"'})


# ================= delivery =================
def spent_on(db: Session, cid: str, d) -> int:
    """Charged to this campaign on that day, in paise."""
    from .activity import day_start_ms
    from .ad_outcomes import AdBillingEvent as O
    s = day_start_ms(d); n = db.scalar(select(func.coalesce(func.sum(O.amount), 0)).where(O.campaign_id == cid, O.at >= s, O.at < s + DAY))      # leads, installs and downloads; one paid back still counts for that day
    return int(n or 0) + int(db.scalar(select(func.coalesce(func.sum(A.AdEvent.cost), 0)).where(A.AdEvent.campaign_id == cid, A.AdEvent.day == d)) or 0)

def _no_sale(db: Session, c: A.Campaign) -> bool:
    from .leaving import no_sale
    adv = db.get(A.Advertiser, c.advertiser_id); return no_sale(db, adv.owner_id if adv else None)

def blocked_advertisers(db: Session, u: M.User, cs) -> set[str]:
    """Of these campaigns' advertisers, those whose owner and the viewer are in a block either way (or the owner is leaving): two queries
    however many campaigns run (vibeloop4: an ad slot must not ask per campaign)."""
    from .v2common import blocked_with
    ids = {c.advertiser_id for c in cs}
    if not ids: return set()
    owners = dict(db.execute(select(A.Advertiser.id, A.Advertiser.owner_id).where(A.Advertiser.id.in_(ids))).all())
    out = blocked_with(db, u.id, {o for o in owners.values() if o})
    return {a for a, o in owners.items() if o in out}

def eligible(db: Session, u: M.User, c: A.Campaign, place: str, now: int, at: tuple[float, float] | None = None, blocked: set[str] | None = None) -> bool:
    """blocked: the advertiser ids whose owner is in a block with this viewer, worked out once per slot (blocked_advertisers); None = asked here."""
    from .routes_money import country_of
    db.info["viewer_at"] = at      # an ad group's own circle asks the same point (ad_groups.creative_ok)
    if place not in (c.placements or []): return False
    if _no_sale(db, c): return False  # nothing more is sold for somebody whose account is being deleted
    if AP.is_house(db, c) and not AP.house_may_run(db, c): return False  # R170: a house campaign stops with its product (paused, inactive, not authorised) or the switch
    if c.id in hidden_ads(u): return False  # HGV2-D5: "Hide this ad" is saved on the server and applies on every device
    if not CRV.servable(db, c, place, u): return False  # has creatives but none approved for this placement
    if (c.creative or {}).get("learnRouteId") and not __import__("app.learn_route_ads", fromlist=["x"]).for_viewer(db, u, c, place): return False  # R186: only to people who may open that listing now
    if not MEAS.allowed(db, c.id, u): return False  # running A/B test: this viewer belongs to another arm
    if not c.start_at <= now < c.end_at: return False
    from .adult import is_known_adult
    t = c.targeting or {}; prof = u.profile or {}
    if prohibited(t.get("category")): return False   # R125: never served, whenever it was saved
    if KIND.shut(db, c): return False      # a kind of ad the admin has closed
    if (t.get("adultsOnly") or norm_cat(t.get("category")) in RESTRICTED) and not is_known_adult(u): return False
    if prof.get("teen") and norm_cat(t.get("category")) in RESTRICTED: return False
    if t.get("countries") and country_of(u) not in [x.upper() for x in t["countries"]]: return False
    if not ZN.allowed(u, t): return False  # #177 ZoneLock (fail closed for paid campaigns)
    if any(t.get(k) for k in ("cities", "radius", "polygon", "areas", "zone", "zones")) and not is_known_adult(u): return False   # owner 4 Dec: location targeting never reaches under-18s (or anyone not known to be an adult)
    aid = getattr(c, "advertiser_id", None)
    if aid is not None and aid in (blocked if blocked is not None else blocked_advertisers(db, u, [c])): return False   # blocked either way: none of that business's ads (vibeloop4)
    if not ZR.allowed(db, u, c, place, now): return False  # R170 (c): named zones and their own rules (adZones, OFF)
    if not SHOP.in_slot(t, now): return False  # its times of day, by the server's clock
    if not AT.allowed(u, t, now, db.info.get("app_version"), PPL.reads(db, u) if t.get("langs") else []): return False  # language / city / version / hours
    if not RCH.allows(db, u, c, place, now): return False  # lists, similar people, retargeting, safe places (ads_reach)
    if not PPL.allowed(db, u, t, at): return False  # circle, map area, small areas (the viewer's coarse point; no point: not shown), device, age, gender
    if t.get("interests"):
        from .ads_auction import personalized
        if not personalized(u, db): return False  # interest-targeted campaigns reach only known adults who switched personalized ads on
        from .interests import for_ads
        mine = for_ads(u)
        if not mine & {str(x).lower() for x in t["interests"]}: return False
    if c.pricing != "cpm" and aid is not None and _ent_stopped(db, aid): return False      # cpm asks the same in can_spend
    if FREE.is_free(c) and not FREE.may_show(db, u, c, now): return False      # its owner's switch, its views a day, the states staff opened
    # a fixed price is taken whole at the start: it runs until its end date. No wallet + credit left, or monthly spend limit reached (R170: house campaigns have no wallet)
    if (c.pricing == "cpm" and c.spent >= c.budget) or (c.daily_cap and spent_on(db, c.id, day(now)) >= c.daily_cap) or (c.pricing == "cpm" and BILL.can_spend(db, c.advertiser_id, 1, now, c.id) < 1 and not AP.is_house(db, c)):
        return day_is_paid(db, c, now) and not _ent_stopped(db, c.advertiser_id)      # a flat day is bought whole: shown until midnight, also when it was the last of the money
    return True

def _ent_stopped(db: Session, adv_id: str) -> bool:
    from .enterprise import stopped as s; return s(db, adv_id)

def day_is_paid(db: Session, c: A.Campaign, now: int) -> bool:
    """A flat bid (per day, whole run; features.adsMoreBids) whose India day is charged already."""
    if c.pricing != "cpm": return False
    from . import ads_auction as AU
    from .ad_outcomes import more_on, paid_today
    return AU.bid_of(db, c).bid_type in AU.FLAT_BIDS and more_on(db) and paid_today(db, c, now)

def spent_out(db: Session, c: A.Campaign, now: int) -> bool:
    """The budget is used up, and no day that was paid for is still running."""
    return c.pricing == "cpm" and c.spent >= c.budget and not day_is_paid(db, c, now)

def prepaid_enough(db: Session, c: A.Campaign, now: int) -> bool:
    """R191 addendum (features.adsPrepayFull, OFF: as today): a per-impression campaign starts only when the wallet can pay its whole
    remaining budget. A fixed price is already taken in full at the start; a house campaign is never charged."""
    from .realtime import feature
    if feature(db, None, "adsPrepayFull") is not True or c.pricing != "cpm" or AP.is_house(db, c): return True
    left = max(0, int(c.budget or 0) - int(c.spent or 0))
    return left == 0 or BILL.can_spend(db, c.advertiser_id, left, now, c.id) >= left


def start_if_due(db: Session, c: A.Campaign, now: int) -> bool:
    """approved → active at start time (fixed price is charged in full then); active → completed at end / budget spent."""
    if c.status in ("approved", "active") and prohibited((c.targeting or {}).get("category")):      # before any charge (a fixed price is taken at the start)
        paid = c.spent if c.pricing == "fixed" else 0
        db.flush()      # two people's requests at once: only the one that changes the row tells the business and finance
        if not db.execute(A.Campaign.__table__.update().where(A.Campaign.id == c.id, A.Campaign.status == c.status).values(status="rejected", review_note=NO_GAMBLING)).rowcount: db.refresh(c); return True
        db.refresh(c); adv = db.get(A.Advertiser, c.advertiser_id)
        if adv: db.add(M.Notice(user_id=adv.owner_id, kind="business", title=f"Campaign stopped: {c.name}", body=NO_GAMBLING + (". Our team will look at what you paid for it." if paid else ""), route="Business"))
        audit(db, "system:ads", "campaign.gambling_stopped", f"{c.id} fixed price already taken: {paid} (refund by hand)" if paid else c.id)
        return True
    if c.status == "approved" and now >= c.start_at:
        from .reach_stop import stopped
        if stopped(db) or HOLD.off(db, c.advertiser_id): return False  # it stays approved, and starts later
        if _no_sale(db, c): return False  # before the charge: it stays approved, and starts if the deletion is cancelled
        if c.pricing == "fixed": _start_fixed(db, c, now); return True      # rows locked: the caller commits now
        if not prepaid_enough(db, c, now): return False      # R191: pay before the ad starts (adsPrepayFull): it stays approved until funded
        db.flush()      # a pause committed since it was read is never overwritten
        went = db.execute(A.Campaign.__table__.update().where(A.Campaign.id == c.id, A.Campaign.status == "approved").values(status="active")).rowcount; db.refresh(c)
        if went and (now >= c.end_at or spent_out(db, c, now)): c.status = "completed"
        return True
    if c.status == "active" and (now >= c.end_at or spent_out(db, c, now)): c.status = "completed"
    return False

def _hold_start(db: Session, c: A.Campaign) -> bool:
    """The campaign's row, then its advertiser's, waiting at most 2 s for each: somebody's page is loading. False: held by others, nothing is locked."""
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError
    pg = db.get_bind().dialect.name == "postgresql"
    try:
        with db.begin_nested():
            if pg: old = db.scalar(text("select current_setting('lock_timeout')")); db.execute(text("SET LOCAL lock_timeout = '2s'"))
            db.refresh(c, with_for_update=True); db.get(A.Advertiser, c.advertiser_id, with_for_update=True)
            if pg: db.execute(text("select set_config('lock_timeout', :o, true)"), {"o": old})
        return True
    except OperationalError as e:
        if getattr(e.orig, "sqlstate", None) != "55P03": raise      # lock_not_available
        return False

def _start_fixed(db: Session, c: A.Campaign, now: int) -> None:
    """A fixed-price start: the campaign and its advertiser are locked in ad_event's order (campaign, then advertiser), so two starts of one
    advertiser can't both pass the balance check (HANDOVER_vibeloop3 LOW). The CALLER commits (one start, one transaction): the serving loops
    below commit after every campaign, so they never hold one advertiser's lock while waiting for another campaign (vibeloop2: serve +
    ad_event deadlock); a caller that rolls back undoes the start, charge and all."""
    if not _hold_start(db, c): return      # it starts at a later request
    if c.status != "approved" or c.pricing != "fixed" or now < c.start_at: return      # another request started, paused or changed it meanwhile
    from .ad_pools import is_house
    paid = is_house(db, c) or db.scalar(select(A.AdWalletEntry.id).where(A.AdWalletEntry.idem == f"fixed:{c.id}"))      # started before, paused and resumed: never asked for it again; R170: a house campaign never pays
    if not paid and BILL.can_spend(db, c.advertiser_id, c.budget, now, c.id) < c.budget:
        HOLD.pause(db, c, "money"); c.review_note = "Paused: not enough wallet balance (or spend limit) for the fixed price"; _AN.paused_for_money(db, c); return
    if not paid and wallet_add(db, c.advertiser_id, "spend", -c.budget, idem=f"fixed:{c.id}", campaign_id=c.id, note="fixed price"):
        c.spent = c.budget; book_revenue(db, c, c.budget, f"fixed:{c.id}")
    c.status = "active"
    if now >= c.end_at: c.status = "completed"


def running(db: Session) -> list[A.Campaign]:
    """Approved or active, and their business may advertise (asked once for all)."""
    return list(db.scalars(select(A.Campaign).where(A.Campaign.status.in_(("approved", "active")), A.Campaign.advertiser_id.not_in(select(A.Advertiser.id).where(A.Advertiser.status.in_(HOLD.OFF))))))

def would_run(db: Session, c: A.Campaign, now: int) -> bool:
    """What start_if_due would make of it, without doing it: looking starts and charges nothing."""
    from .reach_stop import stopped
    if stopped(db) or prohibited((c.targeting or {}).get("category")) or now >= c.end_at or spent_out(db, c, now): return False
    return c.status == "active" or (now >= c.start_at and prepaid_enough(db, c, now) and (c.pricing != "fixed" or c.spent >= c.budget or BILL.can_spend(db, c.advertiser_id, c.budget, now, c.id) >= c.budget))


def sponsorable(p, owner_id) -> bool:
    """The one rule for a sponsored post, when the campaign is made AND every time it is shown: the owner's own, public, live and not removed."""
    return bool(p and owner_id and p.author_id == owner_id and not p.hidden and p.audience == "public" and p.publish_at is None)

def _winner(db: Session, u: M.User, lane: str, cands: list, cfg: dict, now: int, what: dict | None = None) -> dict | None:
    """The auction, or for a lane of free ads whoever was shown least. A lane may hold both (a gift among our own): the auction first."""
    from . import ads_auction as AU
    return AU.run(db, u, [c for c in cands if not FREE.is_free(c)], cfg, now, what) or FREE.pick(db, u, [c for c in cands if FREE.is_free(c)], cfg, now, what)

def campaign_for_slot(db: Session, u: M.User, place: str, at: tuple[float, float] | None = None, free_only: bool = False, before_small: bool | None = None) -> dict | None:
    """Runs the ADS-1 auction among eligible campaigns and returns the winner with a sealed price token."""
    from . import ads_auction as AU
    if place not in AU.PLACEMENTS: return None  # never chats, calls, Vault, payments, security, support, sign-in
    from .reach_stop import stopped
    if stopped(db): return None      # also one that started in the same moment as the stop
    now = M.now_ms(); pol = policy(db); cfg = auction_cfg(db, pol)
    if place not in open_places(pol): return None      # a place staff closed shows nothing at once, also for campaigns that run there already
    if place in AU.HUSH_PLACEMENTS:
        from .adult import is_known_adult
        if not is_known_adult(u): return None  # Hush ads: known adults only
    seen_today = db.scalar(select(func.count()).select_from(A.AdEvent).where(A.AdEvent.user_id == u.id, A.AdEvent.day == day(now), A.AdEvent.kind == "impression")) or 0
    if seen_today >= pol["maxPerUserDay"]: return None
    from . import handy_live as HL
    cands = []; live = [c for c in running(db) if FREE.is_free(c) or not free_only]; blocked = blocked_advertisers(db, u, live); have = HL.bought(db, u, now) if live else set()
    from . import next_ads as NA
    for c in live:
        if start_if_due(db, c, now): db.commit()      # a fixed start locked rows: commit at once, so no advertiser lock is held across the loop (deadlock); otherwise nothing is locked and one commit after the loop does
        if c.status == "active" and eligible(db, u, c, place, now, at, blocked) and (not AP.on(db) or AP.serves(db, place, AP.is_house(db, c))) and not NA.keep(db, u, c, now) and not HL.has_it(db, c, have): cands.append(c)   # next phase ads (next_ads.py, all OFF)   # R170 (b): pools per placement
    db.commit(); small = HL.seat(db, seen_today, cands)      # every n-th place for a small shop (OFF); without a winner among them, everybody as always
    from . import ads_delivery as AD
    what: dict = {}; changed = []; w = None
    for lane, cands in [*ORDER.lanes(db, small), *(ORDER.lanes(db, cands) if small is not cands else [])]:      # ads_order: paid first and then free, or as staff put them
        if before_small is not None and ORDER.small_first(db, lane) is before_small: continue      # asked twice: the lanes before our small own ads, then those after
        while (w := _winner(db, u, lane, cands, cfg, now, what)) and not SEEN.same(db, w["campaign"]):      # its post changed after the review: again without it
            x = w["campaign"]; SEEN.back(db, x); db.commit(); changed.append(x.id); cands = [c for c in cands if c.id != x.id]
        if w: break
    for i in changed: what.pop(i, None)
    if what and AD.on(db): AD.record(what, now)      # a real slot only; the admin's preview passes nothing
    if not w: return None
    c = w["campaign"]
    if not db.get(M.KV, (SEEN.NS, c.id)): SEEN.keep(db, c); db.commit()      # approved before this was kept
    post = None
    if c.post_id and sponsorable(p := db.get(M.Post, c.post_id), p.author_id if p else None):      # made narrower since: shown without it
        from .serial import post_json
        post = post_json(db, p, u)
    adv = db.get(A.Advertiser, c.advertiser_id)
    cr = CRV.for_slot(db, c, place, u); old = c.creative or {}
    say = lambda k: (getattr(cr, k) if cr else None) or old.get(k)      # the approved ad's own words and page; every app reads them here, not in "creative"
    words = {"title": cr.title, "body": cr.body} if cr and (cr.title or cr.body) else old      # never half of one and half of the other
    cta = say("cta") if not cr or cr.cta not in ("Call now", "Message us", "Join group") else None      # apps without those buttons open the page: it never promises a call or a chat
    from .business_brands import sponsor_name   # A01: the campaign's brand names the ad
    from .trust import ad_seals
    own = db.get(M.User, adv.owner_id) if adv else None; said = WORDS.shown(db, (cr.lead_form or {}).get("words") if cr else old, own, u)      # tagline, offer, brand, hashtags, alt, captions, in the reader's language
    words = {**words, **{k: said.pop(k) for k in ("title", "body") if k in said}}; cta = said.pop("cta", None) or cta
    return {"ad": {"format": cr.format if cr else "sponsored_post", "creative": CRV.cr_json(db, cr, full=False) if cr else None,"campaignId": c.id, "label": "Sponsored", "sponsor": sponsor_name(db, adv, c.creative), "type": c.type, "post": post,
                   "title": words.get("title"), "body": words.get("body"), "cta": cta or "Learn more",
                   "url": say("url"), "mediaUrl": (c.creative or {}).get("mediaUrl"), **LINKS.of_ad(db, own, cr, say("url"), say("cta")), **said,
                   **({"seals": sl} if (sl := ad_seals(db, adv.owner_id, "hush" if place in CRV._HUSH else "glow") if adv else []) else {}),
                   "why": PPL.why(db, u, c.targeting or {}), **WORDS.about(db, adv, c, own),
                   **({"effects": fx} if cr and (fx := __import__("app.effects_engine", fromlist=["x"]).for_ad(db, u, cr.id)) else {}),   # adEffects (OFF): the advertiser's entrance + highlight
                   **({"game": g} if (g := __import__("app.playable_ad", fromlist=["x"]).for_ad(db, u, cr)) else {}),      # playableAd (OFF): a small game staff said yes to, known adults only
                   **({"learnRoute": lr} if old.get("learnRouteId") and (lr := __import__("app.learn_route_ads", fromlist=["x"]).for_viewer(db, u, c, place)) else {}),
                   "billing": w["bid"].bid_type, "token": AU.seal(c.id, u.id, w["bid"].bid_type, w["price"], now, place, cr.id if cr else None)},
            "slab": None, "frequency": pol["minSpacing"], "maxPerSession": pol["maxPerSession"], "placement": place}

class EventIn(BaseModel):
    type: Literal["impression", "click", "view", "complete", "skip", "close"]  # complete = video watched to the end (#179); skip = the viewer skipped it (EM-16-014); neither is charged
    session: str = Field(default="", max_length=40)
    after: str = Field(default="", max_length=40)      # the video right before a full-screen ad: income.count_ad checks it
    seenMs: int | None = Field(default=None, ge=0, le=86_400_000); stayMs: int | None = Field(default=None, ge=0, le=86_400_000); edge: bool = False; tap: bool = False      # how long it was on the screen, how soon the person came back, a tap at the edge, a showing told together with the tap on it: only ever a reason NOT to charge (handy_live, OFF)
    token: str = Field(default="", max_length=400)  # sealed delivery token from /ads/slot (carries the cleared auction price)

@router.post("/ads/campaigns/{cid}/event")
def ad_event(cid: str, b: EventIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Report a sponsored item shown (impression), tapped (click) or watched ≥2 s (view). The server dedupes and charges
    the auction's cleared price for the campaign's billing unit; client counts and prices are never trusted."""
    from . import ads_auction as AU
    now = M.now_ms(); pol = policy(db); cfg = auction_cfg(db, pol)
    # Security (audit #112-1/3): only an event backed by a sealed delivery token from /ads/slot for this campaign + this user
    # (issued after eligible(): teens, adults-only, country, placement) is counted or charged. No token → nothing.
    tok = AU.unseal(b.token, cid, u.id, cfg["tokenTtlSec"], now) if b.token else None
    if not tok: CR.record_invalid(db, cid, u.id, "token", now); return {"counted": False, "reason": "invalid or expired delivery token"}
    from . import handy_live as HL
    tapped = b.tap and b.type == "impression"      # tapped before the seconds were over: a slip costs nothing, a tap that was meant is attention
    if not tapped and HL.glance(db, b.type, b.seenMs): CR.record_invalid(db, cid, u.id, "glance", now); return {"counted": False, "reason": "only scrolled past"}
    if HL.slip(db, "click" if tapped else b.type, b.seenMs, b.stayMs, b.edge): CR.record_invalid(db, cid, u.id, "slip", now); return {"counted": False, "reason": "a tap by mistake"}
    c = db.get(A.Campaign, cid, with_for_update=True)  # audit #112-2: serialise spend per campaign (no lost update on spent)
    if not c or c.status != "active":
        if c: CR.record_invalid(db, cid, u.id, "inactive", now)
        raise HTTPException(404, "Campaign not active")
    db.get(A.Advertiser, c.advertiser_id, with_for_update=True)  # …and the wallet debit per advertiser
    has_imp = lambda: db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == cid, A.AdEvent.user_id == u.id, A.AdEvent.kind == "impression"))  # noqa: E731
    if b.type == "impression":
        if b.session and (db.scalar(select(func.count()).select_from(A.AdEvent).where(A.AdEvent.user_id == u.id, A.AdEvent.session == b.session, A.AdEvent.kind == "impression")) or 0) >= pol["maxPerSession"]:
            CR.record_invalid(db, cid, u.id, "session_cap", now); return {"counted": False, "reason": "session cap"}
        key = f"i:{cid}:{u.id}:{now // HOUR}"
    else:
        if not has_imp(): CR.record_invalid(db, cid, u.id, "no_impression", now); return {"counted": False, "reason": "no impression"}
        if b.type == "complete" and not db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == cid, A.AdEvent.user_id == u.id, A.AdEvent.kind == "view")):
            CR.record_invalid(db, cid, u.id, "no_view", now); return {"counted": False, "reason": "no view"}
        key = f"{ {'complete': 'o', 'skip': 'k', 'close': 'z'}.get(b.type, b.type[0])}:{cid}:{u.id}:{day(now)}"  # skip ≠ 's' (store visits use s:)
    if db.scalar(select(A.AdEvent.id).where(A.AdEvent.dedupe == key)): db.rollback(); CR.record_invalid(db, cid, u.id, "duplicate", now); return {"counted": False, "reason": "duplicate"}
    bid = AU.bid_of(db, c)
    billing = tok["t"]
    cost = 0
    from .ad_pools import is_house
    paid_type = {"cpm": "impression", "cpc": "click", "cpv": "view", "day": "impression", "dur": "impression"}.get(billing)
    if billing == "cpe" and b.type in ("click", "view"): paid_type = b.type      # vl5 #44: the first engagement of the day, below
    once_a_day = (A.AdEvent.campaign_id == cid) if billing in AU.FLAT_BIDS else (A.AdEvent.user_id == u.id) if billing == "cpe" else None
    if once_a_day is not None and b.type == paid_type and db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == cid, once_a_day, A.AdEvent.day == day(now), A.AdEvent.cost > 0).limit(1)):
        paid_type = None                                                          # this day (flat) or this person's day (cpe) is paid already
    if c.pricing == "cpm" and b.type == paid_type and not is_house(db, c):   # cpl/cpi/cpd: billed per outcome only; R170: a house campaign is never charged
        cost = tok["p"]
        if c.daily_cap:   # ONE LIST 1479: the daily cap is checked again when the event is charged, not only when the slot was served
            spent_today = spent_on(db, cid, day(now))
            if spent_today >= c.daily_cap: CR.record_invalid(db, cid, u.id, "daily_cap", now); db.commit(); return {"counted": False, "reason": "daily cap reached"}
            cost = min(cost, c.daily_cap - spent_today)
        if (left := AG.left_today(db, c, tok.get("cr"), day(now))) is not None:      # 15 Dec: the day's budget of its ad group
            if left <= 0: CR.record_invalid(db, cid, u.id, "daily_cap", now); db.commit(); return {"counted": False, "reason": "the ad group's budget for today is used"}
            cost = min(cost, left)
        cost = BILL.can_spend(db, c.advertiser_id, min(cost, c.budget - c.spent), now, cid)  # wallet + credit line, monthly spend limit
        if cost <= 0:
            if c.spent >= c.budget: c.status = "completed"; db.commit(); return {"counted": False, "reason": "budget spent"}
            return {"counted": False, "reason": "no funds or spend limit reached"}  # resumes after a top-up / next month
    ev = A.AdEvent(campaign_id=cid, user_id=u.id, kind=b.type, session=b.session, dedupe=key, cost=cost, day=day(now))
    try:
        with db.begin_nested(): db.add(ev); db.flush()
    except IntegrityError:
        return {"counted": False, "reason": "duplicate"}
    if b.type == "impression": c.impressions += 1; ZR.count_impression(db, c, now)
    elif b.type == "click": c.clicks += 1
    _count_place(db, cid, tok.get("pl") or "feed", b.type, cost)
    PARTS.count(db, cid, tok.get("cr"), u.id, b.type, cost, day(now))
    if cost:
        c.spent += cost
        wallet_add(db, c.advertiser_id, "spend", -cost, idem=f"spend:{ev.id}", campaign_id=cid)
        book_revenue(db, c, cost, f"ev:{ev.id}")
        BILL.after_spend(db, c.advertiser_id)
        if spent_out(db, c, now): c.status = "completed"
        if tok.get("pl") == "flicks" and b.after:
            from .income import count_ad
            try:
                with db.begin_nested(): count_ad(db, u, b.after, cost, ev.id)      # last: the rows of the engine are locked for the shortest time
            except HTTPException: pass      # the same event at the same moment: it was counted there
    db.commit()
    return {"counted": True, "cost": cost, "billing": billing}

PLACE_SHARDS = 8


def _count_place(db: Session, cid: str, place: str, kind: str, cost: int):
    """Per-placement delivery + billing (Glow and each Hush placement reported separately). KV ads/place:<campaign>."""
    import random
    key = f"{cid}:{random.randrange(PLACE_SHARDS)}"  # sharded: concurrent events rarely touch the same row
    r = db.get(M.KV, ("adplace", key), with_for_update=True); v = {k: dict(x) for k, x in ((r.value if r else None) or {}).items()}
    row = v.setdefault(place, {}); row[kind] = row.get(kind, 0) + 1; row["cost"] = row.get("cost", 0) + cost
    if r: r.value = v
    else:
        try:
            with db.begin_nested(): db.add(M.KV(ns="adplace", key=key, value=v)); db.flush()
        except IntegrityError:  # another event created this shard first: add to it
            r = db.get(M.KV, ("adplace", key), with_for_update=True, populate_existing=True); w = {k: dict(x) for k, x in (r.value or {}).items()}
            row = w.setdefault(place, {}); row[kind] = row.get(kind, 0) + 1; row["cost"] = row.get("cost", 0) + cost; r.value = w


@router.get("/business/campaigns/{cid}/placements")
def placement_report(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import ad_numbers as NUM
    owned_campaign(db, u, cid); few = NUM.on(db); tot: dict = {}      # few: how many different people a placement reached isn't kept, so only what was paid is said
    for r in db.scalars(select(M.KV).where(M.KV.ns == "adplace", M.KV.key.like(f"{cid}:%"))):
        for pl, x in (r.value or {}).items():
            t = tot.setdefault(pl, {})
            for k, n in x.items(): t[k] = t.get(k, 0) + n
    out = []
    for pl, x in sorted(tot.items()):
        imp = x.get("impression", 0); clk = x.get("click", 0)
        out.append({"placement": pl, "app": "hush" if pl.startswith("hush_") else "glow", "spent": x.get("cost", 0), "impressions": None if few else imp, "clicks": None if few else clk,
                    "views": None if few else x.get("view", 0), "ctr": round(clk / imp, 4) if imp and not few else None})
    return {"placements": out, "note": "Each placement is billed and reported separately; None = no impressions yet."}


class BidIn(BaseModel):
    bidType: Literal["cpm", "cpc", "cpv", "cpl", "cpi", "cpd", "cpa", "cpe", "day", "dur"]
    maxBid: int = Field(ge=1, le=10_000_000)  # paise: per 1000 impressions (cpm), per click (cpc), per view (cpv)
    freqCapPerDay: int | None = Field(default=None, ge=1, le=50)
    pacing: Literal["even", "asap"] = "even"

@router.put("/business/campaigns/{cid}/bid")
def set_bid(cid: str, b: BidIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import ads_auction as AU
    _, c = owned_campaign(db, u, cid)
    if c.status in ("completed", "cancelled", "rejected"): raise HTTPException(409, f"Campaign is {c.status}")
    if c.pricing != "cpm": raise HTTPException(409, "Fixed-price campaigns don't bid")
    if b.bidType in AU.NEW_BIDS:
        from . import ad_outcomes as AO
        if not AO.more_on(db): raise HTTPException(400, "This way of paying isn't available")
        if b.bidType != "cpe" and AU.per_day(AU.AdBid(campaign_id=c.id, bid_type=b.bidType, max_bid=b.maxBid), c) > min(c.budget, c.daily_cap or c.budget):
            raise HTTPException(400, "One day (or one result) costs more than the campaign's daily or total budget")
    if b.bidType in ("cpl", "cpi", "cpd"):
        from . import ad_outcomes as AO
        if not AO.on(db): raise HTTPException(400, "Pay per lead / install / download isn't available")
        if b.maxBid > min(c.budget, c.daily_cap or c.budget): raise HTTPException(400, "One result costs more than the campaign's daily or total budget")
    floor = AU.settings(policy(db))["floorCpm"]
    if b.bidType == "cpm" and b.maxBid < floor: raise HTTPException(400, f"CPM bid must be at least the floor ₹{floor / 100:g} per 1,000")
    m = bid_minimums(db).get(b.bidType)
    if m is not None and b.maxBid < m: raise HTTPException(400, f"{b.bidType.upper()} bid must be at least ₹{m / 100:g} (price book)")
    db.merge(AU.AdBid(campaign_id=c.id, bid_type=b.bidType, max_bid=b.maxBid, freq_cap_per_day=b.freqCapPerDay, pacing=b.pacing))
    audit(db, u.handle, "campaign.bid", f"{c.id} {b.bidType} {b.maxBid}"); db.commit()
    return {"campaignId": c.id, **b.model_dump()}

@router.get("/business/campaigns/{cid}/bid")
def get_bid(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import ads_auction as AU
    _, c = owned_campaign(db, u, cid); bd = AU.bid_of(db, c); cfg = AU.settings(policy(db)); p_ctr, p_view = AU.rates(db, c.id, cfg)
    from . import ad_numbers as NUM
    if NUM.on(db): p_ctr, p_view = cfg["ctrPrior"], cfg["viewPrior"]      # the measured ones say what few people did
    return {"campaignId": c.id, "bidType": bd.bid_type, "maxBid": bd.max_bid, "freqCapPerDay": bd.freq_cap_per_day or cfg["defaultFreqCapPerDay"],
            "pacing": bd.pacing, "estimatedCtr": round(p_ctr, 4), "estimatedViewRate": round(p_view, 4), "floorCpm": cfg["floorCpm"],
            "effectiveCpm": round(AU.ecpm(bd, p_ctr, p_view)), "bidMin": {t: v for t, v in bid_minimums(db).items()}}


# ================= staff =================
@router.get("/admin/ads/policy")
def get_policy(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return {**(p := policy(db)), "shop": SHOP.settings(p), "about": KIND.rule(p), "goalsOff": _goals_off(db)}      # settings saved before a limit existed still carry it


@router.get("/admin/ads/fee-places-check")
def fee_places_check(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Read-only: saved platform fees whose places are not geo ids (vibeloop1). Nothing is rewritten."""
    from . import ad_pricing as _ADP
    return {"rows": _ADP.unknown_places(db, _stored_policy(db).get("fees") or [])}

POLICY_RANGES = {"maxBudgetRs": (0, 10_000_000), "minDays": (0, 90), "maxPerUserDay": (0, 50), "maxPerSession": (0, 20), "minSpacing": (3, 50), "cpmRate": (100, 10_000_000), "minBudget": (100, 100_000_000), "minTopup": (100, 100_000_000),
                 "floorCpm": (100, 10_000_000), "budgetSecondPersonAbove": (100, 100_000_000), "priorWeight": (1, 100_000), "defaultFreqCapPerDay": (1, 50), "tokenTtlSec": (60, 86_400), "reportMinPeople": (2, 100_000)}


def _pv_range(db, p, k, v, changes):
    lo, hi = POLICY_RANGES[k]
    if not isinstance(v, int) or not lo <= v <= hi: raise HTTPException(400, f"{k} must be {lo}–{hi}")
    return v


def _pv_placements(db, p, k, v, changes):
    if not isinstance(v, list) or not v or any(x not in _AU.PLACEMENTS for x in v): raise HTTPException(400, "placements: feed, explore, search, flicks, blinks, video_pre, video_post, hush_inbox, hush_moods, hush_channels, hush_directory only (never chats, calls or Vault)")
    return v


def _pv_radius(db, p, k, v, changes):      # {enabled, minKm, maxKm}: point + radius targeting (owner 28 Nov)
    if not isinstance(v, dict) or set(v) - {"enabled", "minKm", "maxKm"}: raise HTTPException(400, "radius: {enabled, minKm, maxKm}")
    v = {**RADIUS_DEFAULTS, **(p.get("radius") or {}), **v}      # the stored values, not radius_policy() (that reads the Switch Desk key)
    if not isinstance(v["enabled"], bool) or not (0.5 <= v["minKm"] <= v["maxKm"] <= 500): raise HTTPException(400, "radius km must be 0.5 ≤ min ≤ max ≤ 500")
    return v


def _pv_goals_off(db, p, k, v, changes):
    from . import ads_goals as _AG
    if not isinstance(v, list) or any(x not in _AG.OBJECTIVES for x in v): raise HTTPException(400, "goalsOff: a list of " + ", ".join(_AG.OBJECTIVES))
    return [o for o in _AG.OBJECTIVES if o in v and o not in _AG.NEW_GOALS]      # old goals only: a new goal is offered only through goalsOn (vibeloop4)


def _pv_goals_on(db, p, k, v, changes):      # R169: the new goals the admin offers, each by name
    from . import ads_goals as _AG
    if not isinstance(v, list) or any(x not in _AG.NEW_GOALS for x in v): raise HTTPException(400, "goalsOn: a list of " + ", ".join(_AG.NEW_GOALS))
    was = set(p.get("goalsOn") or []); v = [g for g in _AG.NEW_GOALS if g in v]
    changes["goals"] = ("withdrawn: " + (", ".join(sorted(was - set(v))) or "none"), "offered: " + (", ".join(g for g in v if g not in was) or "none"))
    return v


def _pv_packages(db, p, k, v, changes):      # R90: admin-set packages (ads_goals)
    from . import ads_goals as _AG
    return _AG.check_packages(v)


def _pv_pricing(db, p, k, v, changes):      # R82: place prices and platform fees (ad_pricing)
    from . import ad_pricing as _AP
    return _AP.check(k, v, db)


def _pv_bool(db, p, k, v, changes):
    if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
    return v


def _pv_hush_placements(db, p, k, v, changes):
    from .ads_auction import HUSH_PLACEMENTS as _HP
    if not isinstance(v, dict) or set(v) - set(_HP) or any(not isinstance(x, bool) for x in v.values()): raise HTTPException(400, f"hushPlacements: {', '.join(_HP)} → true/false")
    return {**p.get("hushPlacements", {}), **v}


def _pv_kyc(db, p, k, v, changes):
    from .ad_limits import check_kyc_limits
    return check_kyc_limits(v)

def _pv_slots(db, p, k, v, changes): return SHOP.check_slots(v)

def _pv_shop(db, p, k, v, changes): return SHOP.check_settings(p.get("shop") or {}, v)      # owner 14 Dec: small-shop ads (shop_ads)

def _pv_about(db, p, k, v, changes):      # 26 Dec: what an ad may be about
    v = KIND.check(p.get("about"), v); KIND.tell(db, KIND.rule(p), v); return v

def _pv_adjust(db, p, k, v, changes):
    from .ad_pricing import check_adjust
    return check_adjust(v)

POLICY_CHECKS = {**dict.fromkeys(POLICY_RANGES, _pv_range), "placements": _pv_placements,
                 **dict.fromkeys(("ctrPrior", "viewPrior", "outcomeRate"), lambda db, p, k, v, changes: v),      # checked before the loop (0 < x < 1)
                 "radius": _pv_radius, "goalsOff": _pv_goals_off, "goalsOn": _pv_goals_on,
                 "windows": lambda db, p, k, v, changes: MEAS.check_windows(v),      # how long an ad gets the credit, per goal
                 "packages": _pv_packages, "placeRates": _pv_pricing, "fees": _pv_pricing,
                 **dict.fromkeys(("requireVerified", "personalization", "usePriceBook", "allIndiaUsesHighest", "hushAds"), _pv_bool),
                 "hushPlacements": _pv_hush_placements,
                 "about": _pv_about, "adjust": _pv_adjust, "shop": _pv_shop, "slots": _pv_slots, "kycFreeMonthly": _pv_kyc}      # owner 12 Dec: price per Hush/Glow/both, spot, targeting, account type


def _policy_value(db: Session, p: dict, k: str, v, changes: dict):
    """One Ads Manager policy setting, checked (400 when wrong) and returned as it will be kept. goalsOn also notes what changed."""
    if (check := POLICY_CHECKS.get(k)) is None: raise HTTPException(400, f"Unknown setting: {k}")
    return check(db, p, k, v, changes)


@router.put("/admin/ads/policy")
def put_policy(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    p = _stored_policy(db); live = policy(db)["fromPriceBook"]
    b = dict(b); reason = str(b.pop("reason", "") or "").strip()[:300]; changes: dict = {}
    if ({"hushAds", "hushPlacements"} & set(b)) and len(reason) < 5: raise HTTPException(400, "Changing Hush ad switches needs a reason (≥ 5 characters)")
    from . import ad_pricing as _ADP
    if "fees" in b and _ADP.check("fees", b["fees"], db) != (p.get("fees") or []):   # C41: a platform fee changes what advertisers pay: a second person, as the money approval
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "policy", "ads.policy", {**b, "reason": reason}, 0, "Ad platform fees change", always=True)): return g
    if "adjust" in b and _ADP.check_adjust(b["adjust"]) != (p.get("adjust") or {}):   # it changes what advertisers pay: a second person, as fees
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "policy", "ads.policy", {**b, "reason": reason}, 0, "Ad price adjustments change", always=True)): return g
    if "slots" in b and SHOP.check_slots(b["slots"]) != (p.get("slots") or []):   # the times an ad can be bought for, and their price: a second person, as adjust
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "policy", "ads.policy", {**b, "reason": reason}, 0, "Ad time slots and their prices change", always=True)): return g
    if b.get("usePriceBook") is True and not p.get("usePriceBook"):   # it changes what advertisers pay: a second person; switching OFF never waits
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "policy", "ads.policy", {**b, "reason": reason}, 0, "Ads Manager starts using price book rates", always=True)): return g
    for k in b:
        if k in live: raise HTTPException(409, f"{k} comes from the price book ({live[k]}) while that line is live; change it there")
    for k in ("ctrPrior", "viewPrior", "outcomeRate"):
        if k in b and (not isinstance(b[k], (int, float)) or not 0 < b[k] < 1): raise HTTPException(400, f"{k} must be between 0 and 1")
    for k, v in b.items():
        v = _policy_value(db, p, k, v, changes)
        changes[k] = (p.get(k), v); p[k] = v
    db.merge(M.KV(ns="ads", key="policy", value=p))
    audit(db, a.handle, "ads.policy", (f"{reason} · " if reason else "") + "; ".join(f"{k}: {o} → {n}" for k, (o, n) in changes.items())[:900]); db.commit()
    from .ads_goals import goals_off
    return {**p, "goalsOff": goals_off(p)}

@router.get("/admin/advertisers")
def list_advertisers(status: str | None = None, type: str | None = Query(default=None, pattern="^(normal|professional)$"), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(A.Advertiser).order_by(A.Advertiser.at.desc()).limit(500)
    if status: q = q.where(A.Advertiser.status == status)
    if type:   # in SQL before the limit, so a long list never hides matches (vibeloop2)
        from .routes_account_mode import NS as ACCT_NS
        pro = select(M.KV.key).where(M.KV.ns == ACCT_NS, M.KV.value["mode"].as_string().in_(("professional", "organisation")))
        q = q.where(A.Advertiser.owner_id.in_(pro) if type == "professional" else A.Advertiser.owner_id.not_in(pro))
    from .staff_security import may_see
    cut = {} if may_see(db, a, "finance.write", "adreview.write", "users.write") else dict.fromkeys(("email", "phone", "address", "taxId", "representative"))
    from .routes_ad_billing import AdBilling as B      # the credit line finance gave a business (Ads desk, Businesses)
    rows = db.scalars(q).all(); line = {b.advertiser_id: {"creditLimit": b.credit_limit, "creditTermsDays": b.credit_terms_days} for b in db.scalars(select(B).where(B.advertiser_id.in_([x.id for x in rows] or [""])))}
    return [{**j, "creditLimit": 0, "creditTermsDays": 0, **line.get(j["id"], {}), **cut} for j in advs_json(rows, db)]

class VerifyIn(BaseModel):
    status: Literal["verified", "rejected", "suspended", "pending"]
    note: str = Field(default="", max_length=300)

@router.post("/admin/advertisers/{aid}/verify")
def verify(aid: str, b: VerifyIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    x = db.get(A.Advertiser, aid)
    if not x: raise HTTPException(404, "Advertiser not found")
    x.status, x.review_note, x.reviewed_by = b.status, b.note, a.handle
    if b.status in HOLD.OFF:
        for c in db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == aid, A.Campaign.status.in_(("pending", "approved", "active"))).order_by(A.Campaign.id).with_for_update().execution_options(populate_existing=True)).all(): HOLD.pause(db, c, "suspension")
    db.add(M.Notice(user_id=x.owner_id, kind="business", title=f"Business account {b.status}", body=b.note, route="Business"))
    audit(db, a.handle, f"advertiser.{b.status}", f"{aid} {b.note}"); db.commit(); return adv_json(x, db)

MONEY_KEYS = {"budget", "dailyCap", "spent", "remaining", "cpmRate"}
# Own path: GET /admin/campaigns belongs to notification campaigns (campaigns.py, mounted first), which used to shadow this list.
@router.get("/admin/ad-campaigns")
def list_campaigns(status: str | None = None, pricing: Literal["free", "paid"] | None = None, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    from .perms import user_perms
    money = a.role == "owner" or bool({"finance.read", "moderation.read"} & user_perms(db, a))      # somebody who only reviews ads sees what is advertised, not what is paid
    q = select(A.Campaign).order_by(A.Campaign.at.desc()).limit(500)
    if status: q = q.where(A.Campaign.status == status)
    if pricing: q = q.where(A.Campaign.pricing == "free" if pricing == "free" else A.Campaign.pricing != "free")
    rows = db.scalars(q).all(); advs = {x.id: x for x in db.scalars(select(A.Advertiser).where(A.Advertiser.id.in_([c.advertiser_id for c in rows] or [""])))}
    return [{**{k: v for k, v in cmp_json(c, True).items() if money or k not in MONEY_KEYS}, "advertiser": advs[c.advertiser_id].business_name if c.advertiser_id in advs else ""} for c in rows]

@router.get("/admin/campaigns/{cid}/report")
def admin_report(cid: str, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    c = db.get(A.Campaign, cid)
    if not c: raise HTTPException(404, "Campaign not found")
    return report(db, c)

@router.get("/admin/campaigns/{cid}/report.csv")
def admin_report_csv(cid: str, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    c = db.get(A.Campaign, cid)
    if not c: raise HTTPException(404, "Campaign not found")
    audit(db, a.handle, "campaign.report_export", cid); db.commit(); return _csv(report(db, c))

@router.get("/admin/campaigns/{cid}/report.pdf")
def admin_report_pdf(cid: str, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    c = db.get(A.Campaign, cid)
    if not c: raise HTTPException(404, "Campaign not found")
    out = _pdf(db, a, report(db, c)); audit(db, a.handle, "campaign.report_export", f"{cid} pdf"); db.commit(); return out

class ReviewIn(BaseModel):
    action: Literal["approve", "reject", "request_changes", "pause", "resume", "cancel"]
    note: str = Field(default="", max_length=300); seen: str | None = Field(default=None, max_length=64)      # what GET /admin/ad-review/queue showed

@router.post("/admin/campaigns/{cid}/review")
def review(cid: str, b: ReviewIn, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    c = HOLD.locked(db, cid)
    if not c: raise HTTPException(404, "Campaign not found")
    _RV.not_mine(db, a, c.advertiser_id)
    allowed = {"approve": ("pending",), "reject": ("pending",), "request_changes": ("pending",), "pause": ("approved", "active", "paused"),
               "resume": ("paused",), "cancel": ("draft", "pending", "changes", "approved", "active", "paused")}[b.action]
    if c.status not in allowed: raise HTTPException(409, f"Can't {b.action} a {c.status} campaign")
    if b.action == "pause" and c.status == "paused" and HOLD.by(db, c) == "staff": raise HTTPException(409, "Our team has paused it already")
    if b.action in ("reject", "request_changes") and not b.note.strip(): raise HTTPException(400, "Tell the business why")
    if b.action in ("pause", "cancel") and not b.note.strip() and SHOP.feature(db, None, "adsHold") is True: raise HTTPException(400, "Write the reason. The business reads it")
    if b.action in ("approve", "resume"): never_gambling(c); KIND.may_run(db, c)
    if b.action == "approve":
        from .ad_place_rules import campaign_ok
        PPL.check_submit(db, c); campaign_ok(db, c)
    if b.action == "approve" and _RV.approve(db, c, a, b.seen, b.note):
        audit(db, a.handle, "campaign.approve_first", f"{cid} {b.note}"); db.commit(); return {**cmp_json(c, True), "awaitingSecondApproval": True}
    if b.action != "approve": _RV.forget(db, c, "first", "hold")      # an approval from before this decision is over
    if b.action == "pause": HOLD.pause(db, c, "staff")      # also one the business paused: from now on only staff resume it
    elif b.action == "resume": HOLD.resume(db, c, staff=True)
    else: c.status = {"approve": "approved", "reject": "rejected", "request_changes": "changes", "cancel": "cancelled"}[b.action]; HOLD.forget(db, c)
    if b.action == "resume": _AN.resumed(db, c)
    if b.action == "approve": SEEN.keep(db, c); SHOP.start_now(db, c)
    if b.action == "approve" and FREE.is_free(c): FREE.opened(db, c)
    elif b.action == "approve":   # price locked at approval: the place rate for its states + platform fees (R82; same as the quote)
        from . import ad_pricing as _AP; _owner = db.get(M.User, adv_owner) if (adv_owner := getattr(db.get(A.Advertiser, c.advertiser_id), "owner_id", None)) else None; c.cpm_rate = _AP.price(policy(db), c.targeting, db, c.placements, _AP.account_types(db, _owner))["cpm"]
        from .enterprise_money import cpm as _agreed; _own = _agreed(db, c); c.cpm_rate = _own or c.cpm_rate; SHOP.keep_prices(db, c, bool(_own))      # a company's own agreed price (features.entSlabs OFF)
    c.review_note, c.reviewed_by = b.note, a.handle
    adv = db.get(A.Advertiser, c.advertiser_id)
    if adv: db.add(M.Notice(user_id=adv.owner_id, kind="business", title=f"Campaign {c.status}: {c.name}", body=b.note, route="Business"))
    WZ.record(db, c, b.action, a.handle, b.note, staff=True); audit(db, a.handle, f"campaign.{b.action}", f"{cid} {b.note}"); db.commit(); return cmp_json(c, True)

def refunded_of(db: Session, cid: str) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(A.AdWalletEntry.campaign_id == cid, A.AdWalletEntry.kind == "refund")) or 0)

class RefundIn(BaseModel):
    amount: int = Field(ge=1); reason: str = Field(min_length=3, max_length=200); idempotencyKey: str = Field(min_length=8, max_length=80)

@router.post("/admin/campaigns/{cid}/refund")
def refund_campaign(cid: str, b: RefundIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Return spend to the advertiser's wallet (e.g. invalid traffic). Reverses the recognised ad revenue."""
    c = db.get(A.Campaign, cid, with_for_update=True, populate_existing=True)   # two refunds at once: the second counts the first
    if not c: raise HTTPException(404, "Campaign not found")
    already = refunded_of(db, cid)
    if b.amount > c.spent - already: raise HTTPException(400, f"Refund exceeds what was spent (refundable ₹{(c.spent - already) / 100:g})")
    from . import makerchecker as MC      # as refund.create: the limit is on all refunds of this campaign with this one, so splitting it doesn't help
    if (g := MC.gate(db, a, "refund", "ads.refund", {**b.model_dump(), "cid": cid}, already + b.amount, f"₹{b.amount / 100:g} back for campaign {cid}: {b.reason}")): return g
    e = wallet_add(db, c.advertiser_id, "refund", b.amount, idem=f"adrefund:{b.idempotencyKey}", campaign_id=cid, note=b.reason)
    if not e: return {"duplicate": True}
    from . import ledger as L
    L._add(db, account="platform", creator_id=None, kind="refund", gross=-b.amount, commission=-b.amount, net=-b.amount, status="booked", idem=f"adrefund:{b.idempotencyKey}", note=f"campaign {cid}: {b.reason}")
    from . import journal; journal.on_ad_refund(db, c.advertiser_id, b.amount, b.idempotencyKey, cid, b.reason)
    _AN.refunded(db, c, b.amount)
    audit(db, a.handle, "campaign.refund", f"{cid} {b.amount} {b.reason}"); db.commit()
    return {"refunded": b.amount, "wallet": wallet(db, c.advertiser_id)}

def _register_refund():
    from . import makerchecker as MC
    MC.register("ads.refund")(lambda db, p, ap: refund_campaign(p["cid"], RefundIn(**{k: v for k, v in p.items() if k != "cid"}), ap, db))
_register_refund()

@router.get("/admin/advertisers/{aid}/invoice")
def invoice(aid: str, month: str | None = Query(None, max_length=7), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Monthly billing statement: top-ups, spend per campaign, refunds, closing wallet balance."""
    x = db.get(A.Advertiser, aid)
    if not x: raise HTTPException(404, "Advertiser not found")
    start, end, label = month_range(month)
    rows = db.scalars(select(A.AdWalletEntry).where(A.AdWalletEntry.advertiser_id == aid, A.AdWalletEntry.at >= start, A.AdWalletEntry.at < end)).all()
    spend: dict[str, int] = {}
    for e in rows:
        if e.kind == "spend": spend[e.campaign_id or "-"] = spend.get(e.campaign_id or "-", 0) - e.amount
    opening = int(db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(A.AdWalletEntry.advertiser_id == aid, A.AdWalletEntry.at < start)) or 0)
    return {"advertiser": adv_json(x, db), "month": label, "currency": "INR", "opening": opening,
            "topups": sum(e.amount for e in rows if e.kind == "topup"), "spendByCampaign": spend, "spend": sum(spend.values()),
            "topupsReturned": -sum(e.amount for e in rows if e.kind == "topup_back"),
            "refunds": sum(e.amount for e in rows if e.kind == "refund"), "closing": opening + sum(e.amount for e in rows),
            "note": "Prepaid wallet statement. Tax invoices (GST) are issued by finance from these figures."}

MOVED = {"topup": "Money added", "auto_topup": "Money added automatically", "topup_back": "Money added that went back", "spend": "Ads", "refund": "Given back for ads", "promo": "Promo credit", "bizapi": "Business messages",
         "adjust": "Corrected by our team", "gift_in": "Ad credit from another business", "gift_out": "Ad credit given to another business"}

@router.get("/business/billing/statement")
def my_statement(month: str | None = Query(None, max_length=7), fmt: Literal["json", "csv", "xlsx", "pdf"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The business's own month of its ad wallet: what it began with, each day's movements by campaign, what is left (features.invoicePdf, OFF: 404). Adds up to the wallet, whatever kinds of movement there are."""
    from . import money_pauses
    from .realtime import feature
    if feature(db, None, "invoicePdf") is not True: raise HTTPException(404, "Not available")
    money_pauses.check(db, "receipts"); x = my_adv(db, u); start, end, label = month_range(month); E = A.AdWalletEntry
    d = ((E.at + 19_800_000) // 86_400_000).label("d")      # a day in India
    kind = case((E.idem.like("gift-in:%"), "gift_in"), (E.idem.like("gift-out:%"), "gift_out"), else_=E.kind).label("kind")      # a gift of ad credit is written as a correction (ads_plus.py)
    found = db.execute(select(d, kind, E.campaign_id, func.sum(E.amount), func.bool_or(E.note == "test mode")).where(E.advertiser_id == x.id, E.at >= start, E.at < end).group_by(d, kind, E.campaign_id).order_by(d, kind, E.campaign_id)).all()
    names = dict(db.execute(select(A.Campaign.id, A.Campaign.name).where(A.Campaign.id.in_({r[2] for r in found if r[2]} or {""}))).all())
    opening = left = int(db.scalar(select(func.coalesce(func.sum(E.amount), 0)).where(E.advertiser_id == x.id, E.at < start)) or 0); rows = []
    for n, kind, cid, amount, test in found:
        left += int(amount); rows.append({"day": (dt.date(1970, 1, 1) + dt.timedelta(days=int(n))).isoformat(), "what": MOVED.get(kind, kind.replace("_", " ").capitalize()), "campaign": names.get(cid, "") if cid else "", "amount": int(amount), "left": left, "test": bool(test)})
    came, went = sum(r["amount"] for r in rows if r["amount"] > 0), -sum(r["amount"] for r in rows if r["amount"] < 0)
    if fmt == "json": return {"month": label, "currency": "INR", "opening": opening, "in": came, "out": went, "closing": left, "rows": rows}
    from .money_book import as_file
    rs = lambda p: f"{p / 100:.2f}"      # noqa: E731
    return as_file({"title": f"Ad wallet of {x.business_name}, {label}", "header": ["Day", "What", "Campaign", "In (₹)", "Out (₹)", "Left (₹)"],
                    "rows": [["", "At the start of the month", "", "", "", rs(opening)], *([r["day"], r["what"] + (" (test)" if r["test"] else ""), r["campaign"], rs(r["amount"]) if r["amount"] > 0 else "", rs(-r["amount"]) if r["amount"] < 0 else "", rs(r["left"])] for r in rows)],
                    "total": ["Total", "", "", rs(came), rs(went), rs(left)], "below": ["This is a statement of your prepaid ad wallet, not a tax invoice. Your monthly invoices are under Invoices."]}, f"ad-wallet-{label}", fmt)

@router.get("/business/billing/receipts/{oid}/pdf")
def topup_receipt(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The receipt of money added to this business's own ad wallet, for whoever in the team may see its bills, not only the one who paid (features.invoicePdf, OFF: 404)."""
    from .routes_my_orders import my_invoice_pdf
    x = my_adv(db, u); o = db.get(M.Order, oid)
    if not o or not db.scalar(select(A.AdWalletEntry.id).where(A.AdWalletEntry.advertiser_id == x.id, A.AdWalletEntry.order_id == oid, A.AdWalletEntry.kind.in_(("topup", "auto_topup"))).limit(1)): raise HTTPException(404, "Receipt not found")
    return my_invoice_pdf(oid, db.get(M.User, o.user_id), db)


@router.get("/admin/ads/auction/preview")
def auction_preview(userId: str, place: str = "feed", a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    """Transparency: which campaigns would compete for this viewer/placement and why the winner wins (nothing is charged)."""
    from . import ads_auction as AU
    u = db.get(M.User, userId)
    if not u: raise HTTPException(404, "User not found")
    now = M.now_ms(); pol = policy(db); cfg = auction_cfg(db, pol); db.info["gender_untold"] = True      # an ad for women or men is listed for everybody: staff never learn what a person answered
    cands = []; is_open = place in open_places(pol)      # a place staff closed shows nothing (campaign_for_slot)
    for c in running(db) if is_open else ():
        if not FREE.is_free(c) and would_run(db, c, now) and eligible(db, u, c, place, now) and SEEN.same(db, c) and (not AP.on(db) or AP.serves(db, place, AP.is_house(db, c))): cands.append(c)
    w = AU.run(db, u, cands, cfg, now)
    rows = []
    for c in cands:
        bd, floor, least = AU.at_time(db, c, now, cfg); p_ctr, p_view = AU.rates(db, c.id, cfg); e = AU.ecpm(bd, p_ctr, p_view); q = AU.quality(db, c, u, p_ctr, cfg)
        rows.append({"campaignId": c.id, "name": c.name, "bidType": bd.bid_type, "maxBid": bd.max_bid, "ecpm": round(e), "quality": round(q, 2), "rank": round(e * q),
                     "freqCapped": AU.freq_capped(db, c, bd, u, cfg, now), "pacedOut": AU.paced_out(db, c, bd, now), "cantPay": AU.cant_pay(db, c, bd, now), "belowFloor": e < floor, "belowMinimum": bd.max_bid < least})
    rows.sort(key=lambda r: -r["rank"])
    return {"placement": place, "open": is_open, "floorCpm": cfg["floorCpm"], "candidates": rows,
            "winner": {"campaignId": w["campaign"].id, "price": w["price"], "billing": w["bid"].bid_type, "clearEcpm": w["clearEcpm"], "runnerUpRank": w["runnerUp"]} if w else None}


def hidden_ads(u: M.User) -> list[str]: return list(((u.social or {}).get("adPrefs") or {}).get("hidden") or [])

@router.post("/ads/{cid}/hide")
def hide_ad(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    if not db.get(A.Campaign, cid): raise HTTPException(404, "Ad not found")
    soc = dict(u.social or {}); ap = dict(soc.get("adPrefs") or {})
    ap["hidden"] = [x for x in (ap.get("hidden") or []) if x != cid][-499:] + [cid]; soc["adPrefs"] = ap; u.social = soc
    # §16 dismiss metric: counted once per person per campaign, only after a real impression; never charged
    seen = db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == cid, A.AdEvent.user_id == u.id, A.AdEvent.kind == "impression"))
    if seen and not db.scalar(select(A.AdEvent.id).where(A.AdEvent.dedupe == f"x:{cid}:{u.id}")):
        try:
            with db.begin_nested(): db.add(A.AdEvent(campaign_id=cid, user_id=u.id, kind="dismiss", dedupe=f"x:{cid}:{u.id}", cost=0, day=day(M.now_ms()))); db.flush()
        except IntegrityError: pass
    db.commit(); return {"ok": True, "hidden": len(ap["hidden"])}

@router.delete("/ads/{cid}/hide")
def unhide_ad(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    soc = dict(u.social or {}); ap = dict(soc.get("adPrefs") or {})
    ap["hidden"] = [x for x in (ap.get("hidden") or []) if x != cid]; soc["adPrefs"] = ap; u.social = soc
    db.commit(); return {"ok": True, "hidden": len(ap["hidden"])}

class AdPrefsIn(BaseModel):
    personalized: bool

@router.get("/me/ad-preferences")
def get_ad_prefs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ads_auction import admin_personalization_on, known_adult, personalized
    adult, teen = known_adult(u), bool((u.profile or {}).get("teen"))
    offered = admin_personalization_on(db)      # owner 29 Nov: the admin decides; while it is off nobody is shown a switch that does nothing
    other = "chosen by the place in your profile, your languages, your device and the time of day"
    return {"personalized": personalized(u, db), "canPersonalize": adult, "offered": offered, "hiddenAds": len(hidden_ads(u)),
            "explain": f"Personalized ads are off for everybody. Sponsored posts can be {other}. They never use your messages, Moods, location history or anything private." if not offered else
                       "Personalized ads can use the interests you chose, your age, and, only if you gave them for ads, whether you are a woman or a man and your approximate area. "
                       "Sponsored posts never use your messages, Moods, location history or anything private. They are off until you turn them on. Off, you still see sponsored posts; "
                       f"these can be {other}." +
                       (" Personalized ads are always off for accounts under 18." if teen else "" if adult else " They need a date of birth that says you are 18 or more.")}

@router.get("/me/ad-preferences/hidden")
def my_hidden_ads(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """features.adsHiddenList (OFF): the ads this person hid, newest first, so one can be shown again (DELETE /ads/{cid}/hide). Only what the
    ad itself showed: its headline and the business's name, never the campaign's own name."""
    from .realtime import feature
    if feature(db, u, "adsHiddenList") is not True: raise HTTPException(404, "Not found")
    ids = hidden_ads(u)[::-1][:50]
    rows = {c.id: (c, a) for c, a in db.execute(select(A.Campaign, A.Advertiser).join(A.Advertiser, A.Advertiser.id == A.Campaign.advertiser_id).where(A.Campaign.id.in_(ids)))} if ids else {}
    return {"items": [{"id": i, "title": str((rows[i][0].creative or {}).get("title") or "")[:80], "business": rows[i][1].business_name} for i in ids if i in rows]}

@router.put("/me/ad-preferences")
def put_ad_prefs(b: AdPrefsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    from .ads_auction import known_adult
    if b.personalized and (u.profile or {}).get("teen"): raise HTTPException(403, "Personalized ads are always off for accounts under 18")
    if b.personalized and not known_adult(u): raise HTTPException(403, "Personalized ads need a date of birth that says you are 18 or more")
    soc = dict(u.social or {}); soc["adPrefs"] = {**(soc.get("adPrefs") or {}), "personalized": b.personalized}; u.social = soc
    audit(db, u.handle, "ads.prefs", f"personalized={b.personalized}"); db.commit()
    return get_ad_prefs(u, db)

def _exec_policy(db, payload, approver): return put_policy(payload, approver, db)
from . import makerchecker as _MC  # noqa: E402
_MC.register("ads.policy")(_exec_policy)
