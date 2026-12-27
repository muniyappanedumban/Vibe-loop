"""Ads Manager, next group (owner yes 21 Dec via vl1: the 45 preview ideas, group Ads). Every part has its own switch, all OFF, and the
Feature Center adds per person and per state. Extends next_ads.py (same campaign choices row npAdsC/<cid>, same keep()/boost() hooks).

  adHealth      GET  /business/campaigns/{cid}/health       a 0-100 score with up to three fixes, from the campaign's own numbers
  pincodeAds    campaign choice pincodes: shows only to people whose saved Shop address has one of them
  matchMode     campaign choice pause|boost while an admin-listed match is on (admin: /admin/ads/plus matches)
  salaryWeek    campaign choice: a little more (admin factor) on the 1st-7th of the month, India time
  shelfAds      campaign choice shelfStore: the ad opens the advertiser owner's own Shop store (GET .../shelf)
  stockPause    campaign choice stockProduct: sits out while that product has nothing on hand in the owner's stores
  rivalBlock    campaign choice rivals (advertiser ids, from GET /ads/rivals?q=): not shown right after a rival's ad to the same person
  adDailyHush   POST /business/ads/yesterday/hush: yesterday's spend, views, clicks and leads as a Hush notice to the owner
  adCreditGift  POST /business/ads/gifts -> finance staff approve -> two wallet adjustments (never real money moving out of LoopVib)
  webSlotPrices admin price card per website slot, for later paid use (stored only; website views stay uncharged)
"""
from fastapi import APIRouter, Depends, HTTPException, Query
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

router = APIRouter(tags=["ads-plus"])
KEYS = ("adKeywords", "adHealth", "pincodeAds", "matchMode", "salaryWeek", "shelfAds", "stockPause", "rivalBlock", "adDailyHush", "adCreditGift", "webSlotPrices")
for _k in KEYS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("ads", "vibeloop4", "normal", []))
NS, GIFT = "adsPlus", "adsGift"


def _kv(db: Session, ns: str, key: str) -> dict: r = db.get(M.KV, (ns, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}
def cfg(db: Session) -> dict: return {"matches": [], "salaryFactor": 1.1, "matchFactor": 1.2, "webPrices": {}, **_kv(db, NS, "cfg")}
def _on(db: Session, u: M.User | None, k: str) -> bool: return feature(db, u, k) is True


def _pins(db: Session, u: M.User) -> set[str]:
    from .models_shop import ShopAddress
    return set(db.scalars(select(ShopAddress.pin).where(ShopAddress.user_id == u.id).limit(5)).all())


def _match_now(db: Session, now: int) -> bool: return any(int(m.get("from", 0)) <= now <= int(m.get("to", 0)) for m in cfg(db)["matches"])


def rests(db: Session, u: M.User, c: A.Campaign, now: int, o: dict) -> str | None:
    """The rests that are the same for everybody who looks (the website asks these too, with the ad's own business as u)."""
    if o.get("matchMode") == "pause" and _on(db, u, "matchMode") and _match_now(db, now): return "match"
    if o.get("stockProduct") and _on(db, u, "stockPause"):
        from .models_shop import ShopStock, ShopStore
        owner = db.scalar(select(A.Advertiser.owner_id).where(A.Advertiser.id == c.advertiser_id))
        left = db.scalar(select(func.coalesce(func.sum(ShopStock.on_hand - ShopStock.held), 0)).join(ShopStore, ShopStore.id == ShopStock.store_id)
                         .where(ShopStock.product_id == o["stockProduct"], ShopStore.owner_id == owner)) or 0
        if left <= 0: return "outOfStock"
    return None


def keep_more(db: Session, u: M.User, c: A.Campaign, now: int, o: dict) -> str | None:
    if o.get("pincodes") and _on(db, u, "pincodeAds") and not (_pins(db, u) & set(o["pincodes"])): return "pincode"
    if why := rests(db, u, c, now, o): return why
    if o.get("rivals") and _on(db, u, "rivalBlock"):
        last = db.scalar(select(A.Campaign.advertiser_id).join(A.AdEvent, A.AdEvent.campaign_id == A.Campaign.id)
                         .where(A.AdEvent.user_id == u.id, A.AdEvent.kind == "impression").order_by(A.AdEvent.id.desc()).limit(1))
        if last in o["rivals"]: return "rival"
    if (o.get("keywords") or o.get("negatives")) and (qs := db.info.get("slot_query")) and _on(db, u, "adKeywords"):
        if any(n in qs for n in o.get("negatives") or []): return "negative"
        if o.get("keywords") and not any(k in qs for k in o["keywords"]): return "keyword"
    from .marketing_plus import keep_more as mk
    return mk(db, u, c, o)


def boost_more(db: Session, u: M.User, c: A.Campaign, now: int, o: dict) -> float:
    f = 1.0
    if o.get("matchMode") == "boost" and _on(db, u, "matchMode") and _match_now(db, now): f *= max(1.0, min(1.5, float(cfg(db)["matchFactor"])))
    if o.get("salaryWeek") and _on(db, u, "salaryWeek"):
        from .next_ads import _ist
        if int(_ist(now)[-2:]) <= 7: f *= max(1.0, min(1.5, float(cfg(db)["salaryFactor"])))
    from .marketing_plus import factor
    return f * factor(db, u, c, o)


def check_own(db: Session, u: M.User, b) -> None:
    """The campaign owner's choices: a store or product must be their own; rivals must be real advertisers; pincodes six digits."""
    from .models_shop import ShopStore
    if any(not (len(p) == 6 and p.isdigit()) for p in b.pincodes): raise HTTPException(400, "A pincode has 6 digits")
    if b.shelfStore and not db.scalar(select(ShopStore.id).where(ShopStore.id == b.shelfStore, ShopStore.owner_id == u.id)): raise HTTPException(400, "Pick one of your own stores")
    if b.stockProduct:
        from .models_shop import ShopStock
        if not db.scalar(select(ShopStock.id).join(ShopStore, ShopStore.id == ShopStock.store_id).where(ShopStock.product_id == b.stockProduct, ShopStore.owner_id == u.id).limit(1)):
            raise HTTPException(400, "Pick a product with stock in your own store")
    if b.rivals and len(db.scalars(select(A.Advertiser.id).where(A.Advertiser.id.in_(b.rivals))).all()) != len(set(b.rivals)): raise HTTPException(400, "Unknown advertiser")


def _mine(db: Session, u: M.User, cid: str) -> A.Campaign:
    from .next_ads import _mine as m
    return m(db, u, cid)


@router.get("/business/campaigns/{cid}/health")
def health(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "adHealth"): raise HTTPException(404, "Not available")
    c = _mine(db, u, cid); fixes: list[dict] = []; score = 100
    imp = db.scalar(select(func.count()).select_from(A.AdEvent).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "impression")) or 0
    clk = db.scalar(select(func.count()).select_from(A.AdEvent).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "click")) or 0
    from .ad_numbers import campaign, on
    if on(db): v = campaign(db, c.id); imp, clk = v["impressions"], v["clicks"]
    ctr = clk * 100 / imp if imp else None
    if c.status not in ("active", "approved"): score -= 30; fixes.append({"key": "status", "text": "The campaign is not running"})
    if ctr is not None and imp >= 200 and ctr < 0.5: score -= 25; fixes.append({"key": "creative", "text": "Few people tap it: try a clearer picture or shorter words"})
    if c.budget and c.spent >= c.budget * 0.9: score -= 20; fixes.append({"key": "budget", "text": "The budget is almost used: add more or end it"})
    if len(c.placements or []) == 1: score -= 10; fixes.append({"key": "places", "text": "Add another place, such as Explore"})
    if not (c.creative or {}).get("mediaUrl") and not c.post_id: score -= 15; fixes.append({"key": "media", "text": "Add a picture or video"})
    return {"score": max(0, score), "impressions": imp, "clicks": clk, "ctr": None if ctr is None else round(ctr, 2), "fixes": fixes[:3]}


@router.get("/business/campaigns/{cid}/shelf")
def shelf(cid: str, db: Session = Depends(get_db), u: M.User = Depends(current_user)):
    """Where the ad opens: the advertiser's own store, when the campaign chose one and shelfAds is on."""
    from .next_ads import own
    c = db.get(A.Campaign, cid)
    if not c or not _on(db, u, "shelfAds"): return {"store": None}
    return {"store": own(db, cid).get("shelfStore")}


@router.get("/ads/rivals")
def rivals(q: str = Query(min_length=2, max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not (_on(db, u, "rivalBlock") or _on(db, u, "adCreditGift")): raise HTTPException(404, "Not available")
    rows = db.execute(select(A.Advertiser.id, A.Advertiser.business_name).where(A.Advertiser.business_name.ilike(f"%{q.replace('%', '')}%"), A.Advertiser.owner_id != u.id).limit(20)).all()
    return {"items": [{"id": i, "name": n} for i, n in rows]}


def _yesterday(db: Session, u: M.User) -> str:
    from .activity import today
    day = today(M.now_ms() - 86_400_000)
    ids = select(A.Campaign.id).join(A.Advertiser, A.Advertiser.id == A.Campaign.advertiser_id).where(A.Advertiser.owner_id == u.id)
    row = db.execute(select(func.coalesce(func.sum(A.AdEvent.cost), 0), func.count().filter(A.AdEvent.kind == "impression"), func.count().filter(A.AdEvent.kind == "click"))
                     .where(A.AdEvent.campaign_id.in_(ids), A.AdEvent.day == day)).one()
    text = f"Ads on {day}: spent ₹{int(row[0]) / 100:,.2f}, {row[1]} views, {row[2]} clicks."
    db.add(M.Notice(user_id=u.id, module="chat", kind="business", title="Yesterday's ads", body=text[:200], route="Business", params={}))
    return text


@router.post("/business/ads/yesterday/hush")
def yesterday_hush(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Yesterday's numbers of all the person's campaigns, as a Hush notice to them, now."""
    if not _on(db, u, "adDailyHush"): raise HTTPException(404, "Not available")
    text = _yesterday(db, u); db.commit(); return {"sent": True, "text": text}


class DailyIn(BaseModel): on: bool


@router.get("/business/ads/yesterday/daily")
def daily_get(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "adDailyHush"): raise HTTPException(404, "Not available")
    return {"on": bool(_kv(db, NS, "daily:" + u.id).get("on"))}


@router.put("/business/ads/yesterday/daily")
def daily_put(b: DailyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Every morning at 9 (India time), by itself, while the person keeps it on and the switch is on."""
    if not _on(db, u, "adDailyHush"): raise HTTPException(404, "Not available")
    kv_put(db, NS, "daily:" + u.id, {"on": b.on}); db.commit(); return {"on": b.on}


def daily_loop(stop):
    """Checks every 10 minutes; after 09:00 India time sends once a day to everybody who turned it on."""
    from .db import SessionLocal
    from .activity import today
    import datetime as dt
    while not stop.wait(600):
        try:
            now = M.now_ms(); ist = dt.datetime.utcfromtimestamp(now / 1000) + dt.timedelta(hours=5, minutes=30)
            if ist.hour < 9: continue
            with SessionLocal() as db:
                d = today(now)
                for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("daily:%")).limit(5000)).all():
                    v = dict(r.value or {})
                    if not v.get("on") or v.get("sent") == d: continue
                    u = db.get(M.User, r.key[6:])
                    if u and _on(db, u, "adDailyHush"): _yesterday(db, u)
                    v["sent"] = d; r.value = v; db.commit()
        except Exception: pass      # the next round tries again


def _prepaid(db: Session, adv_id: str) -> int:
    """What can be given: money that was paid in. A credit line is LoopVib's trust in one business and never goes to another."""
    from .routes_ad_billing import spendable
    from .routes_advertisers import wallet
    return min(spendable(db, adv_id), wallet(db, adv_id))

class GiftIn(BaseModel): to: str = Field(max_length=40); amount: int = Field(ge=100, le=10_000_000); note: str = Field("", max_length=120)


@router.post("/business/ads/gifts")
def gift(b: GiftIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A business asks to give part of its prepaid ad balance to a partner business; finance staff approve it."""
    if not _on(db, u, "adCreditGift"): raise HTTPException(404, "Not available")
    mine = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == u.id).limit(1))
    if not mine or not db.get(A.Advertiser, b.to) or b.to == mine.id: raise HTTPException(400, "Pick another business")
    if _prepaid(db, mine.id) < b.amount: raise HTTPException(400, "Not enough ad balance")
    gid = "gft_" + __import__("secrets").token_hex(6)
    kv_put(db, GIFT, gid, {"from": mine.id, "to": b.to, "amount": b.amount, "note": b.note.strip(), "status": "waiting", "by": u.id, "at": M.now_ms()})
    audit(db, u.handle, "ads.gift.ask", f"{gid} {b.amount}"); db.commit()
    return {"id": gid, "status": "waiting"}


@router.get("/admin/ads/gifts")
def gifts(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    return {"items": sorted(({"id": r.key, **r.value} for r in db.scalars(select(M.KV).where(M.KV.ns == GIFT).limit(500))), key=lambda x: -x["at"])}


class DecideIn(BaseModel): yes: bool; reason: str = Field(min_length=3, max_length=200)


@router.post("/admin/ads/gifts/{gid}")
def decide(gid: str, b: DecideIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (GIFT, gid), with_for_update=True)
    if not r or r.value.get("status") != "waiting": raise HTTPException(404, "No waiting gift")
    v = dict(r.value)
    if a.id in (v.get("by"), *(x.owner_id for i in (v["from"], v["to"]) if (x := db.get(A.Advertiser, i)))): raise HTTPException(403, "Somebody else decides a gift of your own business")
    if b.yes:
        db.get(A.Advertiser, v["from"], with_for_update=True)
        if _prepaid(db, v["from"]) < v["amount"]: raise HTTPException(400, "The giver's balance is too low now")
        name = lambda i: (x.business_name if (x := db.get(A.Advertiser, i)) else i)[:150]      # noqa: E731  both read it in their ad wallet
        db.add(A.AdWalletEntry(advertiser_id=v["from"], kind="adjust", amount=-v["amount"], idem=f"gift-out:{gid}", note=f"Gift to {name(v['to'])}"))
        db.add(A.AdWalletEntry(advertiser_id=v["to"], kind="adjust", amount=v["amount"], idem=f"gift-in:{gid}", note=f"Gift from {name(v['from'])}"))
    v.update(status="given" if b.yes else "refused", decidedBy=a.handle, decidedAt=M.now_ms()); r.value = v
    audit(db, a.handle, "ads.gift.decide", f"{gid} {v['status']} {b.reason[:120]}"); db.commit()
    return {"id": gid, "status": v["status"]}


class Match(BaseModel): name: str = Field(min_length=2, max_length=80); from_: int = Field(alias="from"); to: int


class CfgIn(BaseModel):
    matches: list[Match] = Field(default_factory=list, max_length=60); matchFactor: float = Field(1.2, ge=1.0, le=1.5); salaryFactor: float = Field(1.1, ge=1.0, le=1.5)
    webPrices: dict[str, int] = Field(default_factory=dict); reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/ads/plus")
def admin_get(a: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)): return cfg(db)


@router.put("/admin/ads/plus")
def admin_put(b: CfgIn, a: M.User = Depends(perm("marketing.write")), db: Session = Depends(get_db)):
    from .next_ads import WEB_SLOTS
    if any(k not in WEB_SLOTS or v < 0 for k, v in b.webPrices.items()): raise HTTPException(400, "Prices are for website slots, 0 or more paise")
    if any(m.to <= m.from_ for m in b.matches): raise HTTPException(400, "A match ends before it starts")
    kv_put(db, NS, "cfg", {"matches": [{"name": m.name, "from": m.from_, "to": m.to} for m in b.matches], "matchFactor": b.matchFactor, "salaryFactor": b.salaryFactor,
                           "webPrices": b.webPrices, "by": a.handle, "at": M.now_ms()})
    audit(db, a.handle, "ads.plus.cfg", b.reason[:200]); db.commit()
    return cfg(db)
