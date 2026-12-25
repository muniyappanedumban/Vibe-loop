"""Ads: what a campaign earned, spending that jumps, "I'll be there" on an event ad, limits on one advertiser, totals for staff (owner's texts of 8, 11 and 15 Dec;
release 23). Nothing here is a second campaign, wallet or report: it reads ad_events, ad_conversions and the ad wallet. Seven switches, all OFF:

  adsEarnings       GET  /business/campaigns/{cid}/earnings    sales the business reported that were matched to this ad, against what the ad cost. Never an estimate.
  adsSpendAlert     spend_jumps(), hourly with the link check: one notice a day when today's ad spend is far above the usual day; list and rule for finance
  adsEventJoin      GET/POST /ads/creatives/{crid}/event-join   the Events goal counts these; the business sees a number, never who
  adsAccountLimits  PUT  /admin/advertisers/{aid}/limits        no new campaigns / no top-ups / wallet frozen, each with a reason
  adsTotals         GET  /admin/ads/totals[.csv]                per advertiser and campaign, for 1 to 92 days
  adsSetAside       campaign_budget.set_aside: a new campaign counts the money the others may still spend; billing shows it
  adsHiddenList     GET  /me/ad-preferences/hidden (routes_advertisers): the ads a person hid, to show one again"""
import csv, io
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

for _k in ("adsEarnings", "adsSpendAlert", "adsEventJoin", "adsAccountLimits", "adsTotals", "adsSetAside", "adsHiddenList"):
    BASE["features"].setdefault(_k, False); META[_k] = ("ads", "vibeloop4", "normal", [])
router = APIRouter(tags=["ads"])
FIN = perm("finance"); READ = perm("finance.read")
JUMP, LIMIT = "ad_spend_jump", "ad_account_limit"
RULE = {"times": 3, "minPaise": 50_000}      # three times the usual day, and at least ₹500 today
PARTS = {"campaigns": "Your business can't make or send new campaigns right now.", "topups": "Your business can't add money to its ad wallet right now.", "wallet": "Your ad wallet is on hold, so ads are not shown or charged."}


def on(db: Session, name: str) -> bool:
    from .realtime import feature
    return feature(db, None, name) is True


def need(db: Session, name: str) -> None:
    if not on(db, name): raise HTTPException(404, "Not found")


# ---------------- earned against cost ----------------
def earnings(db: Session, c: A.Campaign) -> dict:
    """people below the floor: no sales number, so one buyer is never pointed at. What the ad cost is the payer's own figure and stays exact."""
    from . import small_groups as SG
    from .routes_ad_measure import AdConversion as V
    from .routes_advertisers import refunded_of
    n, people, value = db.execute(select(func.count(), func.count(func.distinct(V.user_id)), func.coalesce(func.sum(V.value), 0))
                                  .where(V.campaign_id == c.id, V.event == "purchase", V.attribution != "none")).one()
    cost = max(0, int(c.spent or 0) - refunded_of(db, c.id)); out = {"cost": cost, "sales": None, "value": None, "perRupee": None, "state": "none"}
    if not n: return {**out, "note": "No sales were reported for this ad yet. Connect your website or app under Measurement to see them."}
    if people < SG.FLOOR: return {**out, "state": "few", "note": f"Sales were reported, but by fewer than {SG.FLOOR} people, so the number is not shown."}
    return {"cost": cost, "sales": n, "value": int(value), "perRupee": round(value / cost, 2) if cost and value else None, "state": "known",
            "note": "Sales your own website or app reported, by people who tapped or saw this ad. Returns and your own costs are not taken off."}


@router.get("/business/campaigns/{cid}/earnings")
def get_earnings(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "adsEarnings")
    from .routes_advertisers import owned_campaign
    return earnings(db, owned_campaign(db, u, cid)[1])


# ---------------- spending that jumps ----------------
def rule(db: Session) -> dict:
    r = db.get(M.KV, (JUMP, "rule")); return {**RULE, **((r.value if r else None) or {})}


def spend_jumps(db: Session) -> int:
    """Today against the average of the seven days before (days without ads count as nothing). A first day has no usual day, so it is never a jump."""
    if not on(db, "adsSpendAlert"): return 0
    from .activity import day_start_ms
    from .ads_notices import _once, _send
    from .routes_advertisers import DAY, day
    now = M.now_ms(); start = day_start_ms(day(now)); r = rule(db); W = A.AdWalletEntry; n = 0
    spent = lambda a, b: dict(db.execute(select(W.advertiser_id, -func.sum(W.amount)).where(W.kind == "spend", W.at >= a, W.at < b).group_by(W.advertiser_id)).all())      # noqa: E731
    today, before = spent(start, now + 1), spent(start - 7 * DAY, start)
    for aid, t in today.items():
        usual = int(before.get(aid, 0)) // 7
        if not usual or t < r["minPaise"] or t < usual * r["times"] or not _once(db, f"jump:{aid}:{day(now)}"): continue
        db.merge(M.KV(ns=JUMP, key=f"{day(now)}:{aid}", value={"advertiserId": aid, "today": int(t), "usual": usual, "at": now}))
        _send(db, aid, "Your ad spending is much higher today", f"₹{int(t) / 100:g} so far today. A usual day is about ₹{usual / 100:g}. Open Business to check or pause your ads.")
        n += 1
    from sqlalchemy import delete
    db.execute(delete(M.KV).where(M.KV.ns == JUMP, M.KV.key != "rule", M.KV.key < day(now - 60 * DAY)))
    db.commit(); return n


ODD = 40      # clicks and refused events of one account in a day; a person tapping ads normally stays far below


def odd_accounts(db: Session) -> list[dict]:
    """Accounts with far more ad taps today than a person makes. Refused events were never charged; staff look and decide, nothing is done by itself."""
    from .routes_advertisers import day
    E = A.AdEvent; n, bad = func.count(), func.sum(case((E.kind == "invalid", 1), else_=0))
    rows = db.execute(select(E.user_id, M.User.handle, n, bad).join(M.User, M.User.id == E.user_id).where(E.day == day(), E.kind.in_(("click", "invalid"))).group_by(E.user_id, M.User.handle).having(n >= ODD).order_by(n.desc()).limit(50)).all()
    return [{"userId": u, "handle": h, "events": int(k), "refused": int(b or 0)} for u, h, k, b in rows]


class RuleIn(BaseModel):
    times: int = Field(ge=2, le=50); minPaise: int = Field(ge=0, le=100_000_000)


@router.get("/admin/ads/spend-jumps")
def jumps(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    need(db, "adsSpendAlert")
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == JUMP, M.KV.key != "rule").order_by(M.KV.key.desc()).limit(200))]
    names = dict(db.execute(select(A.Advertiser.id, A.Advertiser.business_name).where(A.Advertiser.id.in_([r["advertiserId"] for r in rows] or [""]))).all())
    return {"rule": rule(db), "items": [{**r, "business": names.get(r["advertiserId"], "")} for r in rows], "odd": odd_accounts(db)}


@router.put("/admin/ads/spend-jumps")
def set_rule(b: RuleIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    need(db, "adsSpendAlert"); db.merge(M.KV(ns=JUMP, key="rule", value=b.model_dump())); audit(db, a.handle, "ads.spend_jump_rule", f"{b.times}x, from ₹{b.minPaise / 100:g}"); db.commit(); return rule(db)


# ---------------- "I'll be there" ----------------
def _join(db: Session, crid: str, u: M.User):
    from .ads_auction import known_adult
    from .routes_ad_creatives import AdCreative, _shown
    from .routes_ad_measure import AdConversion as V
    need(db, "adsEventJoin"); cr = db.get(AdCreative, crid)
    if not cr or cr.format != "event" or cr.status != "approved" or not known_adult(u) or not _shown(db, cr, u): raise HTTPException(404, "Ad not found")
    return cr, db.scalar(select(V).where(V.advertiser_id == cr.advertiser_id, V.event_id == f"app:{u.id}:evj:{crid}"))


@router.get("/ads/creatives/{crid}/event-join")
def joined(crid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _join(db, crid, u)[1]; return {"joined": bool(v and v.event == "signup")}


class JoinIn(BaseModel): join: bool


@router.post("/ads/creatives/{crid}/event-join")
def join(crid: str, b: JoinIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Taking it back keeps the row under another name: joining again is then the same sign-up, not a second one to count or charge."""
    from .routes_ad_measure import record
    cr, v = _join(db, crid, u); start = int(((cr.lead_form or {}).get("event") or {}).get("startAt") or 0)
    if b.join and start and start < M.now_ms(): raise HTTPException(409, "This event has started already")
    if v: v.event = "signup" if b.join else "signup_off"
    elif b.join:
        record(db, cr.advertiser_id, {"event": "signup", "eventId": f"app:{u.id}:evj:{crid}", "value": 0}, "app", user=u); v = _join(db, crid, u)[1]
        # the button is on this very ad and says that the number is told, so it counts here also for somebody whose ads aren't tracked; their id isn't kept
        if v and not v.campaign_id: v.campaign_id, v.attribution = cr.campaign_id, "click"
    db.commit(); return {"joined": b.join}


# ---------------- limits on one advertiser ----------------
def limits(db: Session, adv_id: str) -> dict:
    r = db.get(M.KV, (LIMIT, adv_id)); return dict((r.value if r else None) or {})


def stopped(db: Session, adv_id: str, part: str) -> bool: return on(db, "adsAccountLimits") and limits(db, adv_id).get(part) is True


def must(db: Session, adv_id: str, part: str) -> None:
    if stopped(db, adv_id, part): raise HTTPException(403, f"{PARTS[part]} Ask Support if you think this is wrong.")


class LimitIn(BaseModel):
    campaigns: bool = False; topups: bool = False; wallet: bool = False
    reason: str = Field(min_length=5, max_length=200)


@router.get("/admin/advertisers/{aid}/limits")
def get_limits(aid: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    need(db, "adsAccountLimits"); v = limits(db, aid); return {**{k: v.get(k) is True for k in PARTS}, "reason": v.get("reason"), "by": v.get("by"), "at": v.get("at")}


@router.put("/admin/advertisers/{aid}/limits")
def set_limits(aid: str, b: LimitIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """The reason is for staff; the business is told what is stopped, not why (they can ask)."""
    from .ads_notices import _send
    need(db, "adsAccountLimits")
    if not db.get(A.Advertiser, aid): raise HTTPException(404, "Advertiser not found")
    was = limits(db, aid); now = b.model_dump(); db.merge(M.KV(ns=LIMIT, key=aid, value={**now, "by": a.handle, "at": M.now_ms()}))
    new = [PARTS[k] for k in PARTS if now[k] and not was.get(k)]
    if new: _send(db, aid, "A limit was set on your business account", " ".join(new) + " Ask Support if you think this is wrong.")
    elif any(was.get(k) and not now[k] for k in PARTS): _send(db, aid, "A limit on your business account was lifted", "Open Business to carry on.")
    audit(db, a.handle, "advertiser.limits", f"{aid} {','.join(k for k in PARTS if now[k]) or 'none'}: {b.reason}"); db.commit(); return get_limits(aid, a, db)


# ---------------- totals for staff ----------------
def totals(db: Session, n: int) -> dict:
    """Counted events and charged amounts only. Refunds are those made in these days, whatever day the ad ran."""
    from .activity import day_start_ms
    from .routes_advertisers import DAY, day
    now = M.now_ms(); first = day(now - (n - 1) * DAY); start = day_start_ms(first); E, W = A.AdEvent, A.AdWalletEntry; rows: dict[str, dict] = {}
    row = lambda cid: rows.setdefault(cid, {"impressions": 0, "clicks": 0, "views": 0, "invalid": 0, "spent": 0, "refunds": 0})      # noqa: E731
    for cid, k, m, cost in db.execute(select(E.campaign_id, E.kind, func.count(), func.coalesce(func.sum(E.cost), 0)).where(E.day >= first).group_by(E.campaign_id, E.kind)):
        r = row(cid); f = {"impression": "impressions", "click": "clicks", "view": "views", "invalid": "invalid"}.get(k)
        if f: r[f] += m
    for cid, k, s in db.execute(select(W.campaign_id, W.kind, func.sum(W.amount)).where(W.at >= start, W.kind.in_(("spend", "refund")), W.campaign_id.is_not(None)).group_by(W.campaign_id, W.kind)):
        row(cid)["spent" if k == "spend" else "refunds"] += abs(int(s))
    cs = {c.id: c for c in db.scalars(select(A.Campaign).where(A.Campaign.id.in_(list(rows) or [""])))}
    names = dict(db.execute(select(A.Advertiser.id, A.Advertiser.business_name).where(A.Advertiser.id.in_({c.advertiser_id for c in cs.values()} or {""}))).all())
    def rates(r): i, k, s = r["impressions"], r["clicks"], r["spent"]; return {**r, "ctr": round(k / i, 4) if i else None, "cpc": round(s / k) if k else None, "cpm": round(s * 1000 / i) if i else None}
    camps = [{"id": cid, "name": c.name, "status": c.status, "advertiserId": c.advertiser_id, "business": names.get(c.advertiser_id, ""), "left": max(0, c.budget - (c.spent or 0)), "free": c.pricing == "free", **rates(r)} for cid, r in rows.items() if (c := cs.get(cid))]
    advs: dict[str, dict] = {}
    for c in camps:
        a = advs.setdefault(c["advertiserId"], {"id": c["advertiserId"], "business": c["business"], "campaigns": 0, **{k: 0 for k in ("impressions", "clicks", "views", "invalid", "spent", "refunds")}}); a["campaigns"] += 1
        for k in ("impressions", "clicks", "views", "invalid", "spent", "refunds"): a[k] += c[k]
    key = lambda r: (-r["spent"], r["id"])      # noqa: E731
    return {"from": first, "to": day(now), "days": n, "advertisers": sorted(map(rates, advs.values()), key=key), "campaigns": sorted(camps, key=key),
            "how": "Shows, clicks and views are the ones our server accepted. Refused ones are in their own column and are never charged. Money is what was taken from ad wallets in these India days, tax included; refunds are those made in these days."}


@router.get("/admin/ads/totals")
def get_totals(days: int = Query(7, ge=1, le=92), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    need(db, "adsTotals"); t = totals(db, days); return {**t, "advertisers": t["advertisers"][:200], "campaigns": t["campaigns"][:200]}


@router.get("/admin/ads/totals.csv")
def totals_csv(days: int = Query(7, ge=1, le=92), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .csv_safe import cell as safe
    need(db, "adsTotals"); t = totals(db, days); f = io.StringIO(); w = csv.writer(f)
    w.writerow(["Business", "Campaign", "Status", "Shows", "Clicks", "Video views", "Refused", "Click rate", "Spent ₹", "Refunds ₹", "Cost per click ₹", "Cost per 1000 shows ₹"])
    rs = lambda p: "" if p is None else f"{p / 100:.2f}"      # noqa: E731
    for c in t["campaigns"]: w.writerow([safe(c["business"]), safe(c["name"]), c["status"], c["impressions"], c["clicks"], c["views"], c["invalid"], "" if c["ctr"] is None else c["ctr"], rs(c["spent"]), rs(c["refunds"]), rs(c["cpc"]), rs(c["cpm"])])
    audit(db, a.handle, "ads.totals_export", f"{t['from']} to {t['to']}"); db.commit()
    return Response(f.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="ads-{t["from"]}-{t["to"]}.csv"'})
