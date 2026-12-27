"""Spark Boost (v7 §8, §11, §22.4): a disclosed, bounded reach modifier for a creator's own Drop (post), Flick
(video post) or Blink (story).

What a boost can do: multiply the post's ranking score in For You / Trending by at most `maxMultiplier` (default
1.5×), and place a boosted Blink at the front of the Blink tray. At most `maxPerPage` boosted items per feed page.
What a boost can never do:
  - reach anyone the post couldn't reach organically: ranking candidates are already filtered for blocks, audience
    (public / circle / private profile), Not-interested choices and the safety report threshold;
  - override the viewer's Feed Dial: viewers who turn "Boosted posts" off never get the multiplier, and viewers who set
    the dial to "people you know" (friends ≥ 0.9) only get boosts from people they follow or are friends with;
  - run on hidden, scheduled or non-public posts, or appear in Circle, Fresh, Mood, Interests or Hush.
Every boosted item is labelled "Boosted" (with paid / awarded) in the API.

Paid boosts spend from the creator's LoopVib Business ad wallet per boosted impression (unique viewer per day) at
`cpm` — the same ledger path as ads (advertiser_wallet → revenue_ads), so the staging sandbox works for top-ups.
Only known adults can buy boosts. Staff can award free boosts (impression-capped) with a reason; everything is audited.
Reports separate paid reach (viewers reached through the boost) from organic reach (all other viewers)."""
import base64, hashlib, hmac, json
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import Index, String, Integer, BigInteger, and_, or_, select, func, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from .db import Base, get_db
from . import models as M
from .security import current_user, audit
from .hmac_keys import subkey
from .perms import perm
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter()
STAFF = perm("marketing")
BASE["features"].setdefault("boostMany", False)      # 28 Dec (vibeloop9): several posts boosted at once with one budget, OFF
META["boostMany"] = ("glow", "vibeloop9", "normal", [])
MANY = "boost_many"      # KV: one receipt per group {ids, targets, budget, each, by, at, advertiser}
DAY = 86_400_000
DEFAULTS = {"enabled": False, "maxMultiplier": 1.5, "maxPerPage": 2, "cpm": 10000, "minBudget": 10000, "maxDays": 14, "maxAwardImpressions": 5000}


class SparkBoost(Base):
    __tablename__ = "spark_boosts"
    __table_args__ = (Index("ix_spark_boosts_advertiser", "advertiser_id"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("bst"))
    target_kind: Mapped[str] = mapped_column(String(6))                # post | blink
    target_id: Mapped[str] = mapped_column(String(40), index=True)
    author_id: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(8))                       # paid | awarded
    advertiser_id: Mapped[str | None] = mapped_column(String(40), nullable=True)  # wallet that pays (paid only)
    multiplier_bps: Mapped[int] = mapped_column(Integer, default=12500) # 1.25× (capped by settings at serve time)
    budget: Mapped[int] = mapped_column(Integer, default=0)            # paise (paid)
    spent: Mapped[int] = mapped_column(Integer, default=0)
    max_impressions: Mapped[int | None] = mapped_column(Integer, nullable=True)  # awarded cap
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="active", index=True)  # active | completed | stopped
    reason: Mapped[str] = mapped_column(String(200), default="")
    by: Mapped[str] = mapped_column(String(120))
    starts_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); ends_at: Mapped[int] = mapped_column(BigInteger)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class BoostImpression(Base):
    __tablename__ = "boost_impressions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    boost_id: Mapped[str] = mapped_column(String(40), index=True)
    viewer_id: Mapped[str] = mapped_column(String(40))
    day: Mapped[str] = mapped_column(String(10))
    cost: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("boost_id", "viewer_id", "day", name="uq_boost_impressions_boost_viewer_day"),)


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("boost", "settings")); return {**DEFAULTS, **((r.value if r else None) or {})}

def delivering(db: Session, s: dict | None = None) -> bool:
    """Boosts deliver only while the feature is on and promotions aren't off or stopped (Promotion Centre kill switch)."""
    if not (s or settings(db))["enabled"]: return False
    from .promo_settings import live as promos_live
    return promos_live(db)

def _day(ms: int) -> str: from .activity import today; return today(ms)      # an India day (was UTC: F-DAY)

def price(s: dict) -> int: return max(1, int(s["cpm"]) // 1000)

def private(db: Session, uid: str) -> bool:
    from .private_account import is_private   # the one answer, for both switches
    return is_private(db.get(M.User, uid))

def may_spend(db: Session, b: SparkBoost) -> bool:
    """A paid boost spends only from the wallet of its author's own business, and for nobody who is suspended, leaving or erased. Read from the database, at showing and again at charging."""
    from . import models_ads as A
    x = db.execute(select(M.User.suspended, M.User.settings).join(A.Advertiser, A.Advertiser.owner_id == M.User.id).where(A.Advertiser.id == b.advertiser_id, A.Advertiser.status == "verified", M.User.id == b.author_id)).first()
    return bool(x) and not x[0] and not (x[1] or {}).get("deletedAt") and not (x[1] or {}).get("deleteAt")

def live(db: Session, kind: str, ids: list[str], now: int | None = None) -> dict[str, SparkBoost]:
    """Active boosts for these targets that can still deliver (budget/impressions left, window open)."""
    if not ids: return {}
    from .leaving import no_sale, wallet_owner
    now = now or M.now_ms(); s = settings(db); out = {}
    for b in db.scalars(select(SparkBoost).where(SparkBoost.target_kind == kind, SparkBoost.target_id.in_(ids), SparkBoost.status == "active").order_by(SparkBoost.id)):      # two on one target: always the same one
        if not b.starts_at <= now < b.ends_at: continue
        if no_sale(db, b.author_id): continue
        if b.kind == "paid" and no_sale(db, wallet_owner(db, b.advertiser_id)): continue      # a member boosts from the business's wallet: its owner is asked too
        if private(db, b.author_id): continue   # went private, or was boosted before that was refused: shown as any other, nothing charged
        if b.kind == "paid":
            from .routes_advertisers import wallet
            if not may_spend(db, b): continue   # also: bought by a member before that was refused: nothing more is spent
            if b.budget - b.spent < price(s) or wallet(db, b.advertiser_id) < price(s): continue
        elif b.max_impressions is not None and b.impressions >= b.max_impressions: continue
        out.setdefault(b.target_id, b)
    return out

def viewer_ok(db: Session, u: M.User, author_id: str, ctx: dict | None = None) -> bool:
    """Feed Dial: 'Boosted posts' off → never; dial at 'people you know' → only boosts from connections."""
    dial = (u.social or {}).get("feedDial") or {}
    if dial.get("boosts") is False: return False
    if float(dial.get("friends", 0.5)) >= 0.9:
        if ctx is not None: return author_id in (ctx["follows"] | set(ctx["friends"]))
        return db.scalar(select(M.Edge.target).where(M.Edge.kind == "follow", M.Edge.user_id == u.id, M.Edge.target == author_id).limit(1)) is not None
    return True

def apply(db: Session, u: M.User, scored: list[tuple[float, M.Post]], ctx: dict) -> tuple[list[tuple[float, M.Post]], dict[str, SparkBoost]]:
    """Ranking hook: candidates are already filtered for blocks/audience/safety. Returns (rescored, boosts used)."""
    s = settings(db)
    if not scored or not delivering(db, s): return scored, {}
    bs = live(db, "post", [p.id for _, p in scored if p.author_id != u.id and p.audience == "public"])
    bs = {k: b for k, b in bs.items() if viewer_ok(db, u, b.author_id, ctx)}
    if not bs: return scored, {}
    cap = float(s["maxMultiplier"]); out = []
    for sc, p in scored:
        b = bs.get(p.id)
        if b:
            m = min(b.multiplier_bps / 10000, cap)
            sc = sc * m if sc >= 0 else sc + abs(sc) * (m - 1)
        out.append((sc, p))
    return out, bs

def limit_page(page: list[M.Post], bs: dict[str, SparkBoost], s: dict) -> set[str]:
    """Which boosted posts on this page actually count as boosted (max per page); the rest are organic placements."""
    used = []
    for p in page:
        if p.id in bs and len(used) < int(s["maxPerPage"]): used.append(p.id)
    return set(used)

def charge(db: Session, b: SparkBoost, viewer: M.User) -> bool:
    """One boosted impression per viewer per day. Paid: spend from the ad wallet and book ad revenue."""
    now = M.now_ms(); s = settings(db)
    if db.scalar(select(BoostImpression.id).where(BoostImpression.boost_id == b.id, BoostImpression.viewer_id == viewer.id, BoostImpression.day == _day(now))): return False
    # One charge of a boost, and of a wallet, at a time. Taken without waiting (a page has several boosts, and other requests hold them in another order): whoever is late shows it uncharged.
    db.flush(); b = db.scalar(select(SparkBoost).where(SparkBoost.id == b.id).with_for_update(skip_locked=True).execution_options(populate_existing=True))
    if not b or b.status != "active" or not b.starts_at <= now < b.ends_at: return False
    cost = price(s) if b.kind == "paid" else 0
    if b.kind == "paid":
        from . import models_ads as A
        from .routes_advertisers import wallet
        if not db.scalar(select(A.Advertiser.id).where(A.Advertiser.id == b.advertiser_id).with_for_update(skip_locked=True)) or not may_spend(db, b): return False
        from .enterprise_budgets import room
        if b.budget - b.spent < cost or wallet(db, b.advertiser_id) < cost or room(db, b.advertiser_id, cost, now) < cost: return False
    elif b.max_impressions is not None and b.impressions >= b.max_impressions: return False
    imp = BoostImpression(boost_id=b.id, viewer_id=viewer.id, day=_day(now), cost=cost)
    try:
        with db.begin_nested(): db.add(imp); db.flush()
    except IntegrityError:
        return False
    b.impressions += 1
    if cost:
        from .routes_advertisers import wallet_add
        from . import ledger as L, journal
        b.spent += cost
        wallet_add(db, b.advertiser_id, "spend", -cost, idem=f"boost:{imp.id}", note=f"Spark Boost {b.id}")
        L._add(db, account="platform", creator_id=None, kind="campaign", gross=cost, commission=cost, net=cost, status="booked", idem=f"boostspend:{imp.id}", note=f"boost {b.id}")
        journal.on_ad_spend(db, b.advertiser_id, cost, f"boost:{imp.id}", b.id)
        if b.budget - b.spent < price(s): b.status = "completed"
    elif b.max_impressions is not None and b.impressions >= b.max_impressions: b.status = "completed"
    return True

def by_seen(db: Session, viewer: M.User) -> bool:
    """Owner decision 51: an impression costs when the app says it was SEEN (POST /boosts/seen). features.boostSeen is OFF until the app tells:
    an app that doesn't would make every boost free. OFF: charged when handed out, as before."""
    from .realtime import feature
    return feature(db, viewer, "boostSeen")

def label(b: SparkBoost, viewer: M.User, kind: str, seen: bool) -> dict:
    return {"boosted": True, "boostLabel": "Boosted", "boostKind": b.kind, **({"boostToken": seal(b.id, viewer.id, kind, M.now_ms()), "boostSeen": kind} if seen else {})}

TOKEN_MS = 6 * 3_600_000   # a page handed out earlier than this is told too late
KINDS = ("drop", "video", "blink")
def kind_of(p: M.Post) -> str: return "video" if p.kind == "motion" or p.media_kind == "video" else "drop"   # as the feed's kind=video
def _mac(body: bytes) -> bytes: return hmac.new(subkey("boost.seen"), body, hashlib.sha256).digest()[:16]
def seal(bid: str, uid: str, kind: str, now: int) -> str:
    """Proof that this boost was handed to this person: without it nothing is counted."""
    body = json.dumps([bid, uid, kind, now], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(body + _mac(body)).decode().rstrip("=")
def unseal(tok: str, uid: str, kind: str, now: int) -> str | None:
    try:
        raw = base64.urlsafe_b64decode(tok + "=" * (-len(tok) % 4)); body, mac = raw[:-16], raw[-16:]
        if not hmac.compare_digest(mac, _mac(body)): return None
        b, u, k, at = json.loads(body)
    except Exception: return None  # noqa: BLE001
    return b if u == uid and k == kind and 0 <= now - at <= TOKEN_MS else None

class SeenEvent(BaseModel):
    eventId: str = Field(max_length=60); boostId: str = Field(max_length=400)   # boostId: the boostToken of the item, as it came
    kind: Literal["drop", "video", "blink"]; at: int
class SeenIn(BaseModel): events: list[SeenEvent] = Field(min_length=1, max_length=20)

@router.post("/boosts/seen")
def seen(b: SeenIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the app really showed. The server decides what counts: handed to this person, still running, still allowed, once a day. One transaction each.
    503: another request held the boost or the wallet, please tell it again (what was counted isn't counted twice)."""
    if not delivering(db) or not by_seen(db, u): raise HTTPException(404, "Boosts are off")
    from .ratelimit import client_ip, enforce_write; enforce_write("promo_event", "boost:" + u.id, client_ip(req))
    from .v2common import blocked_between
    n, busy, now = 0, False, M.now_ms()
    for bid in dict.fromkeys(i for e in b.events if (i := unseal(e.boostId, u.id, e.kind, now))):
        x = db.get(SparkBoost, bid, populate_existing=True)
        if not x or x.author_id == u.id or blocked_between(db, u.id, x.author_id): continue
        t = db.get(M.Post if x.target_kind == "post" else M.Spark, x.target_id)
        if not t or t.author_id != x.author_id: continue
        if x.target_kind == "post" and (t.hidden or t.audience != "public" or t.publish_at is not None): continue
        if x.target_kind == "blink" and (t.close or (t.expires_at or t.at + DAY) <= now): continue
        r = live(db, x.target_kind, [x.target_id], now).get(x.target_id)
        if r is None or r.id != x.id or not viewer_ok(db, u, x.author_id): continue
        if charge(db, x, u): db.commit(); n += 1; continue
        db.rollback()
        r = live(db, x.target_kind, [x.target_id], now).get(x.target_id)
        if r is not None and r.id == bid and not db.scalar(select(BoostImpression.id).where(BoostImpression.boost_id == bid, BoostImpression.viewer_id == u.id, BoostImpression.day == _day(M.now_ms()))): busy = True
        db.rollback()
    if busy: raise HTTPException(503, "Busy. Please tell it again")
    return {"counted": n}

def blink_tray(db: Session, u: M.User, sparks: list, hide: set) -> tuple[list, dict]:
    """Bootstrap hook: move live boosted Blinks to the front of the tray, labelled. Only ones that are ALREADY in `sparks`: that list has been through
    every rule (blocks, close friends, private accounts, muted, hidden), so a boost changes the place of a Blink and never who may see it."""
    s = settings(db)
    if not delivering(db, s): return sparks, {}
    now = M.now_ms()
    cand = db.scalars(select(SparkBoost).where(SparkBoost.target_kind == "blink", SparkBoost.status == "active", SparkBoost.author_id != u.id,
                                               (__import__("app.leaving", fromlist=["blocked_sql"]).blocked_sql(SparkBoost.author_id, u.id) if hasattr(hide, "load") else SparkBoost.author_id.not_in(hide or {""})))).all()
    from .blink_rule import for_some
    may = {x.id: x for x in sparks if not for_some(x)}   # a Blink for some is never boosted, also one boosted before that was refused
    bs = live(db, "blink", [b.target_id for b in cand if b.target_id in may], now)
    picked = []
    for sid, b in bs.items():
        sp = may.get(sid)
        from .blink_audience import public_to_boost
        if not sp or (sp.expires_at or sp.at + DAY) <= now or not viewer_ok(db, u, b.author_id) or not public_to_boost(sp): continue  # never leak close/custom
        picked.append((sp, b))
        if len(picked) >= int(s["maxPerPage"]): break
    if not picked: return sparks, {}
    ids = {sp.id for sp, _ in picked}
    if not by_seen(db, u):
        for _, b in picked: charge(db, b, u)
        db.commit()
    return [sp for sp, _ in picked] + [x for x in sparks if x.id not in ids], {sp.id: b for sp, b in picked}


# ---------------- creator API ----------------
class BoostIn(BaseModel):
    targetKind: Literal["post", "blink"]; targetId: str = Field(max_length=40)
    budget: int = Field(ge=100, le=100_000_000); days: int = Field(default=3, ge=1, le=30)
    multiplier: float = Field(default=1.25, ge=1.05, le=3.0)

def _target(db: Session, kind: str, tid: str, owner: str | None = None):
    t = db.get(M.Post if kind == "post" else M.Spark, tid)
    if not t or (owner and t.author_id != owner): raise HTTPException(404, "Post not found")
    if kind == "post" and (t.hidden or t.publish_at is not None or t.audience != "public"): raise HTTPException(400, "Only public, live posts can be boosted")
    if kind == "post":
        from .monetize_eligibility import post_monetizable
        if not post_monetizable(db, tid): raise HTTPException(400, "This post is marked as a try-out. Turn that off on Edit post to boost it")
    if kind == "blink":
        from .blink_rule import for_some
        root = db.get(M.Spark, t.chain_id) if t.chain_id else None
        if for_some(t) or (t.chain_id and (not root or for_some(root))): raise HTTPException(400, "Only Blinks everyone can see can be boosted")
        if (t.expires_at or t.at + DAY) <= M.now_ms(): raise HTTPException(400, "This Blink has expired")
        if root and private(db, root.author_id): raise HTTPException(400, "Posts and Blinks of a private account can't be boosted")
    if private(db, t.author_id): raise HTTPException(400, "Posts and Blinks of a private account can't be boosted")
    from .blink_audience import public_to_boost   # EM-13-072: close friends, custom audience or hidden from anyone: never boosted
    if kind == "blink" and not public_to_boost(t): raise HTTPException(400, "Only Blinks shared with everyone can be boosted")
    return t

def _reach(db: Session, b: SparkBoost) -> list[int]:
    """Different people: those who saw it boosted, and those who only saw it without. Counted in the database: a viral post has millions of viewers."""
    if b.target_kind == "post":
        from .models_signals import PostView
        who, seen = PostView.viewer_id, PostView.post_id == b.target_id
    else:
        who, seen = M.SparkView.viewer_id, M.SparkView.spark_id == b.target_id
    reach = db.scalar(select(func.count(func.distinct(BoostImpression.viewer_id))).where(BoostImpression.boost_id == b.id)) or 0
    organic = db.scalar(select(func.count(func.distinct(who))).where(seen, ~select(BoostImpression.id).where(BoostImpression.boost_id == b.id, BoostImpression.viewer_id == who).exists())) or 0
    return [reach, organic]

def boost_json(db: Session, b: SparkBoost) -> dict:
    from .cache import cache
    t = db.get(M.Post, b.target_id) if b.target_kind == "post" else None      # small ones exactly; big ones every 10 minutes: a list has up to 500 of them
    reach, organic = cache.get_or_set(f"boost:reach:{b.id}", 600 if b.impressions + (t.views or 0 if t else 0) >= 1000 else 0, lambda: _reach(db, b))
    return {"id": b.id, "targetKind": b.target_kind, "targetId": b.target_id, "kind": b.kind, "label": "Boosted", "status": b.status,
            "multiplier": b.multiplier_bps / 10000, "budget": b.budget, "spent": b.spent, "maxImpressions": b.max_impressions,
            "paid": {"impressions": b.impressions, "reach": reach}, "organic": {"reach": organic},
            "startsAt": b.starts_at, "endsAt": b.ends_at, "reason": b.reason if b.kind == "awarded" else "", "at": b.at}

@router.get("/boosts/quote")
def quote(budget: int = Query(ge=100, le=100_000_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = settings(db)
    from .first_release import no_ads
    from .ads_auction import known_adult
    return {"enabled": s["enabled"] and not no_ads(), "canBuy": known_adult(u), "pricePerImpression": price(s), "estimatedImpressions": budget // price(s),
            "maxMultiplier": s["maxMultiplier"], "minBudget": s["minBudget"], "maxDays": s["maxDays"], "label": "Boosted",
            "note": "Nothing is set aside: each impression is paid from the wallet when it is shown, and the boost pauses while the wallet is empty."}

@router.post("/boosts")
def buy(b: BoostIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = settings(db); a = _may_pay(db, u, s, b.budget, b.days, each=b.budget)
    _target(db, b.targetKind, b.targetId, u.id)
    if db.scalar(select(SparkBoost.id).where(SparkBoost.target_id == b.targetId, SparkBoost.status == "active")): raise HTTPException(409, "This is already boosted")
    from .money_settled import may_begin; may_begin(db, u.id)
    from .enterprise_budgets import alone; alone(db, u, a.id, b.budget, f"boost:{b.targetId}:{M.now_ms()}"[:40])
    x = _row(db, s, u, a, b.targetKind, b.targetId, b.budget, b.days, b.multiplier)
    db.add(x); audit(db, u.handle, "boost.buy", f"{x.id} {b.targetKind}:{b.targetId} ₹{b.budget / 100:g}"); db.commit()
    return boost_json(db, x)

def _may_pay(db: Session, u: M.User, s: dict, budget: int, days: int, each: int):
    """The money guards of every paid boost, one or many: the switch, an adult, the amounts, the owner's verified business and its wallet. Returns the advertiser."""
    from .first_release import no_ads
    if no_ads() or not s["enabled"]: raise HTTPException(403, "Spark Boost is turned off")
    from .adult import need_adult; need_adult(u, "Boosts are for adults")
    if each < s["minBudget"]: raise HTTPException(400, f"Minimum boost is ₹{s['minBudget'] / 100:g}" + (" for each post" if each != budget else ""))
    if days > s["maxDays"]: raise HTTPException(400, f"Boosts run at most {s['maxDays']} days")
    from .routes_advertisers import my_adv, wallet
    a = my_adv(db, u)  # boosts are paid from your LoopVib Business ad wallet
    # /boosts isn't under /business, so nobody asks a role here. A boost is for one's own post: from the wallet of a business only its owner's, no member's, whatever the role.
    if a.owner_id != u.id: raise HTTPException(403, "Only the owner of the business can start a boost from its wallet")
    if a.status != "verified": raise HTTPException(403, "Your business account needs verification first")
    if wallet(db, a.id) < budget: raise HTTPException(402, f"Add at least ₹{budget / 100:g} to your ad wallet first")
    return a

def _row(db: Session, s: dict, u: M.User, a, kind: str, tid: str, budget: int, days: int, multiplier: float) -> SparkBoost:
    """One paid boost row. Asks money_settled.may_begin itself: whoever makes a row that costs money asks first (test_money_settled)."""
    from .money_settled import may_begin; may_begin(db, u.id); now = M.now_ms()
    return SparkBoost(target_kind=kind, target_id=tid, author_id=u.id, kind="paid", advertiser_id=a.id, budget=budget,
                      multiplier_bps=round(min(multiplier, float(s["maxMultiplier"])) * 10000), by=u.handle, starts_at=now, ends_at=now + days * DAY)

class BoostManyIn(BaseModel):
    targetKind: Literal["post", "blink"]; targetIds: list[str] = Field(min_length=2, max_length=20)
    budget: int = Field(ge=100, le=100_000_000); days: int = Field(default=3, ge=1, le=30)
    multiplier: float = Field(default=1.25, ge=1.05, le=3.0)

def _many_on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if feature(db, u, "boostMany") is not True: raise HTTPException(404, "Not found")

def many_json(db: Session, r: M.KV) -> dict:
    v = r.value or {}; rows = [x for x in db.scalars(select(SparkBoost).where(SparkBoost.id.in_(v.get("ids") or []))).all()]
    return {"group": r.key, "budget": v.get("budget"), "each": v.get("each"), "at": v.get("at"), "by": v.get("by"), "spent": sum(x.spent for x in rows),
            "active": sum(1 for x in rows if x.status == "active"), "boosts": [boost_json(db, x) for x in sorted(rows, key=lambda x: x.target_id)]}

@router.post("/boosts/many")
def buy_many(b: BoostManyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One budget over several of one's own posts (features.boostMany, OFF): the same guards as one boost, split evenly, one receipt. All or nothing: one post that can't be boosted stops the whole purchase."""
    _many_on(db, u); s = settings(db)
    ids = list(dict.fromkeys(x[:40] for x in b.targetIds))
    if len(ids) < 2: raise HTTPException(400, "Choose at least two different posts")
    each = b.budget // len(ids); a = _may_pay(db, u, s, each * len(ids), b.days, each=each)
    for tid in ids: _target(db, b.targetKind, tid, u.id)
    if (done := db.scalars(select(SparkBoost.target_id).where(SparkBoost.target_id.in_(ids), SparkBoost.status == "active")).all()): raise HTTPException(409, f"Already boosted: {', '.join(sorted(done))}")
    from .money_settled import may_begin; may_begin(db, u.id)
    gid = M.nid("bmn")
    from .enterprise_budgets import alone; alone(db, u, a.id, each * len(ids), f"boostmany:{gid}"[:40])
    rows = [_row(db, s, u, a, b.targetKind, tid, each, b.days, b.multiplier) for tid in ids]
    db.add_all(rows); db.flush()
    db.add(M.KV(ns=MANY, key=gid, value={"ids": [x.id for x in rows], "targets": ids, "kind": b.targetKind, "budget": each * len(ids), "each": each, "by": u.id, "advertiser": a.id, "at": M.now_ms()}))
    audit(db, u.handle, "boost.many", f"{gid} {len(ids)} {b.targetKind}s ₹{each * len(ids) / 100:g} (₹{each / 100:g} each)"); db.commit()
    return many_json(db, db.get(M.KV, (MANY, gid)))

@router.get("/boosts/many/{gid}")
def one_many(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The receipt of a group: the buyer's own."""
    _many_on(db, u); r = db.get(M.KV, (MANY, gid[:40]))
    if not r or (r.value or {}).get("by") != u.id: raise HTTPException(404, "Not found")
    return many_json(db, r)

@router.get("/admin/boosts/many")
def admin_many(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Staff: the groups bought together, newest first, each with its boosts."""
    rows = db.scalars(select(M.KV).where(M.KV.ns == MANY).order_by(M.KV.key.desc()).limit(200)).all()
    return {"items": sorted((many_json(db, r) for r in rows), key=lambda g: -(g["at"] or 0))}

def _theirs(db: Session, x: SparkBoost | None, u: M.User, perm: str) -> SparkBoost:
    """One's own boost, or one paid by the business this person may act for (perm): whoever pays can see it and end it, also after the member who bought it has left."""
    from .biz_access import biz_can
    if not x or not (x.author_id == u.id or x.kind == "paid" and x.advertiser_id and biz_can(db, u, x.advertiser_id, perm)): raise HTTPException(404, "Boost not found")
    return x

def _business(db: Session, u: M.User) -> str:
    from .biz_access import GRANTS, role_in
    a, role = role_in(db, u); return a.id if a and "campaigns.read" in GRANTS.get(role, set()) else ""

@router.get("/boosts")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"boosts": [boost_json(db, x) for x in db.scalars(select(SparkBoost).where(or_(SparkBoost.author_id == u.id, and_(SparkBoost.kind == "paid", SparkBoost.advertiser_id == _business(db, u)))).order_by(SparkBoost.at.desc()).limit(100))]}

@router.get("/boosts/{bid}")
def one(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return boost_json(db, _theirs(db, db.get(SparkBoost, bid), u, "campaigns.read"))

@router.post("/boosts/{bid}/stop")
def stop_mine(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    x = _theirs(db, db.get(SparkBoost, bid, with_for_update=True, populate_existing=True), u, "campaigns.write")
    if x.status == "active": x.status = "stopped"; audit(db, u.handle, "boost.stop", bid)   # a completed one stays completed
    db.commit(); return boost_json(db, x)


# ---------------- staff ----------------
@router.get("/admin/boosts/settings")
def get_settings(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return settings(db)

class SettingsIn(BaseModel):
    enabled: bool; maxMultiplier: float = Field(default=1.5, ge=1.0, le=3.0); maxPerPage: int = Field(default=2, ge=0, le=5)
    cpm: int = Field(default=10000, ge=1000, le=1_000_000); minBudget: int = Field(default=10000, ge=100); maxDays: int = Field(default=14, ge=1, le=30)
    maxAwardImpressions: int = Field(default=5000, ge=1, le=1_000_000)

@router.put("/admin/boosts/settings")
def put_settings(b: SettingsIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    db.merge(M.KV(ns="boost", key="settings", value=b.model_dump())); audit(db, a.handle, "boost.settings", str(b.model_dump())); db.commit()
    return settings(db)

class AwardIn(BaseModel):
    targetKind: Literal["post", "blink"]; targetId: str = Field(max_length=40)
    impressions: int = Field(ge=1, le=1_000_000); days: int = Field(default=3, ge=1, le=30)
    multiplier: float = Field(default=1.25, ge=1.05, le=3.0); reason: str = Field(min_length=3, max_length=200)

@router.post("/admin/boosts/award")
def award(b: AwardIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Free boost from staff (e.g. featured creator, community award). Same caps and labels as paid."""
    from .first_release import no_ads
    if no_ads(): raise HTTPException(403, "Boosts are off in this version")
    s = settings(db)
    if b.impressions > s["maxAwardImpressions"]: raise HTTPException(400, f"Awards are capped at {s['maxAwardImpressions']} impressions")
    t = _target(db, b.targetKind, b.targetId)
    if db.scalar(select(SparkBoost.id).where(SparkBoost.target_id == b.targetId, SparkBoost.status == "active")): raise HTTPException(409, "This is already boosted")
    from .money_settled import may_begin; may_begin(db, None, t.author_id)
    now = M.now_ms()
    x = SparkBoost(target_kind=b.targetKind, target_id=b.targetId, author_id=t.author_id, kind="awarded", max_impressions=b.impressions,
                   multiplier_bps=round(min(b.multiplier, float(s["maxMultiplier"])) * 10000), reason=b.reason.strip(), by=a.handle,
                   starts_at=now, ends_at=now + b.days * DAY)
    db.add(x)
    db.add(M.Notice(user_id=t.author_id, kind="earning", title="Your post got a Spark Boost", body=b.reason.strip(), route="Boosts"))
    audit(db, a.handle, "boost.award", f"{x.id} {b.targetKind}:{b.targetId} {b.impressions} — {b.reason}"); db.commit()
    return boost_json(db, x)

@router.get("/admin/boosts")
def list_all(status: str | None = Query(None, pattern="^(active|completed|stopped)$"), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    q = select(SparkBoost).order_by(SparkBoost.at.desc()).limit(500)
    if status: q = q.where(SparkBoost.status == status)
    return {"boosts": [boost_json(db, x) for x in db.scalars(q)]}

class StopIn(BaseModel): reason: str = Field(min_length=3, max_length=200)

@router.post("/admin/boosts/{bid}/stop")
def admin_stop(bid: str, b: StopIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    x = db.get(SparkBoost, bid)
    if not x: raise HTTPException(404, "Boost not found")
    x.status = "stopped"; x.reason = (x.reason + " | stopped: " + b.reason)[:200]
    audit(db, a.handle, "boost.stop", f"{bid} {b.reason}"); db.commit(); return boost_json(db, x)
