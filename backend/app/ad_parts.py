"""Which part of a campaign worked (owner 15 Dec 2026, LoopVib-places-ads-preview; adsDayReports, OFF): by day, by area, by way it looks, by ad group, and what to do next.
  GET /business/campaigns/{cid}/parts?days=7|30   the advertiser's own campaign
Counted by the same event that is counted and charged (routes_advertisers.ad_event). A row with fewer than K_MIN different people is never shown: it says "few" and gives no numbers.
Each idea names the figure it comes from and where to change it. Nothing here changes a campaign."""
import hashlib, random
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .db import get_db
from .routes_ad_measure import K_MIN
from .security import current_user

router = APIRouter(tags=["ads-reports"])
NS, SHARDS = "adpart", 8      # KV adpart/<campaign>:<day>:<shard> = {creative: {impression, click, view, cost, who: up to K_MIN short marks, many}}
KINDS = ("impression", "click", "view")


def counting(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "adsDayReports") is True or feature(db, None, "adGroups") is True or feature(db, None, "adsVersions") is True

def _add(v: dict, crid: str, kind: str, cost: int, mark: str) -> dict:
    v = {k: dict(x) for k, x in v.items()}; row = v.setdefault(crid, {}); row["cost"] = row.get("cost", 0) + cost
    if kind in KINDS: row[kind] = row.get(kind, 0) + 1
    if not row.get("many"):      # only until it is known that enough different people saw it; then the marks go
        who = row.get("who") or []
        if mark not in who: who = [*who, mark]
        if len(who) >= K_MIN: row.pop("who", None); row["many"] = True
        else: row["who"] = who
    return v

def count(db: Session, cid: str, crid: str | None, uid: str, kind: str, cost: int, d: str) -> None:
    """In the transaction of the event itself: never counted twice, never without it."""
    if not crid or not counting(db): return
    key = f"{cid}:{d}:{random.randrange(SHARDS)}"; mark = hashlib.sha256(f"{cid}:{d[:7]}:{uid}".encode()).hexdigest()[:8]
    r = db.get(M.KV, (NS, key), with_for_update=True)
    if r: r.value = _add(r.value or {}, crid, kind, cost, mark); return
    try:
        with db.begin_nested(): db.add(M.KV(ns=NS, key=key, value=_add({}, crid, kind, cost, mark))); db.flush()
    except IntegrityError:
        r = db.get(M.KV, (NS, key), with_for_update=True, populate_existing=True); r.value = _add(r.value or {}, crid, kind, cost, mark)

def by_creative(db: Session, cid: str, days: list[str]) -> dict[str, dict]:
    keys = [f"{cid}:{d}:{s}" for d in days for s in range(SHARDS)]; out: dict = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(keys))):
        for crid, x in (r.value or {}).items():
            t = out.setdefault(crid, {"impression": 0, "click": 0, "view": 0, "cost": 0, "who": set(), "many": False})
            for k in (*KINDS, "cost"): t[k] += int(x.get(k) or 0)
            t["who"] |= set(x.get("who") or []); t["many"] = t["many"] or x.get("many") is True
    for t in out.values(): t["many"] = t["many"] or len(t["who"]) >= K_MIN
    return out

def spent_by(db: Session, cid: str, crids, d: str) -> int:
    got = by_creative(db, cid, [d]); return sum(got[c]["cost"] for c in crids if c in got)


# ---------------- the report ----------------
def _row(name: str, t: dict, **k) -> dict:
    """few = fewer than K_MIN people: no numbers at all, only that it is so. What was paid is the payer's own figure."""
    ok = t["many"]; i, c = t["impression"], t["click"]
    return {"name": name, "few": not ok, "spent": t["cost"], "impressions": i if ok else None, "clicks": c if ok else None, "rate": round(c / i, 4) if ok and i else None, **k}

def report(db: Session, c: A.Campaign, n: int) -> dict:
    from . import ad_groups as AG
    from .routes_ad_creatives import AdCreative, AdLead
    from .activity import day_start_ms
    from .routes_advertisers import DAY, day
    now = M.now_ms(); days = [day(now - (n - 1 - i) * DAY) for i in range(n)]; E = A.AdEvent; mine = (E.campaign_id == c.id, E.day.in_(days))
    people = dict(db.execute(select(E.day, func.count(func.distinct(E.user_id))).where(*mine, E.kind == "impression").group_by(E.day)).all()); by: dict = {}
    for d, k, m, cost in db.execute(select(E.day, E.kind, func.count(), func.coalesce(func.sum(E.cost), 0)).where(*mine, E.kind != "invalid").group_by(E.day, E.kind)):
        x = by.setdefault(d, {"impression": 0, "click": 0, "view": 0, "cost": 0}); x["cost"] += int(cost)
        if k in KINDS: x[k] += m
    rows = [{**_row(d, {**by.get(d, {"impression": 0, "click": 0, "cost": 0}), "many": people.get(d, 0) >= K_MIN}), "day": d, "none": not people.get(d)} for d in days]
    # areas: the town in the viewer's own profile, as in the campaign report; people under 18 or with no town are in "other"
    area: dict = {}; clicked = {u for (u,) in db.execute(select(func.distinct(E.user_id)).where(*mine, E.kind == "click"))}
    for uid, city in db.execute(select(M.User.id, M.User.city).where(M.User.id.in_(select(func.distinct(E.user_id)).where(*mine, E.kind == "impression")))):
        x = area.setdefault((city or "").strip().title() or "", [0, 0]); x[0] += 1; x[1] += uid in clicked
    big = {k: v for k, v in area.items() if k and v[0] >= K_MIN}; rest = [sum(v[i] for k, v in area.items() if k not in big) for i in (0, 1)]
    areas = [{"name": k, "people": v[0] // 5 * 5, "clicked": v[1] if v[1] >= 5 else None} for k, v in sorted(big.items(), key=lambda t: (-t[1][1], -t[1][0], t[0]))]
    if rest[0] >= K_MIN: areas.append({"name": "", "people": rest[0] // 5 * 5, "clicked": rest[1] if rest[1] >= 5 else None})
    ads = {x.id: x for x in db.scalars(select(AdCreative).where(AdCreative.campaign_id == c.id))}; got = {k: v for k, v in by_creative(db, c.id, days).items() if k in ads}
    def total(ids) -> dict:
        t = {"impression": 0, "click": 0, "cost": 0, "who": set(), "many": False}
        for i in ids:
            if i in got:
                for k in ("impression", "click", "cost"): t[k] += got[i][k]
                t["who"] |= got[i]["who"]; t["many"] = t["many"] or got[i]["many"]
        t["many"] = t["many"] or len(t["who"]) >= K_MIN; return t
    sort = lambda l: sorted(l, key=lambda r: (-(r["clicks"] or 0), -(r["impressions"] or 0), r["name"]))
    formats = sort([_row(f, total([i for i in got if ads[i].format == f])) for f in {ads[i].format for i in got}])
    ad_rows = sort([_row(ads[i].title or ads[i].format, got[i], id=i, format=ads[i].format) for i in got])
    groups = [_row(g["name"], total(g.get("creatives") or []), id=g["id"], on=g.get("on") is True) for g in (AG.groups(db, c.id) if AG.on(db) else [])]
    leads = int(db.scalar(select(func.count()).select_from(AdLead).where(AdLead.campaign_id == c.id, AdLead.at >= day_start_ms(days[0]))) or 0)
    return {"days": rows, "areas": areas, "formats": formats, "ads": ad_rows, "groups": groups, "leads": leads, "spent": sum(r["spent"] for r in rows), "fewUnder": K_MIN, "ideas": ideas(c, rows, areas, formats, ad_rows)}

WEEK = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
LOOKS = {"image": "picture", "video": "video", "carousel": "carousel", "blink": "full-screen story", "flick": "short video", "click_to_chat": "message", "lead_form": "form", "audio": "sound", "text": "text", "event": "event", "group_invite": "group invite",
         "banner_ad": "banner", "job_ad": "job", "product_ad": "product", "service_ad": "service", "collection_ad": "collection"}

def ideas(c: A.Campaign, rows: list, areas: list, formats: list, ads: list) -> list[dict]:
    """Plain rules over the figures above, only where there is enough to say it. do = where the business can change it itself."""
    import datetime as dt
    out = []; seen = [r for r in rows if r["clicks"] is not None]; clicks = sum(r["clicks"] for r in seen)
    if len(seen) >= 3 and clicks >= 20:
        best = max(seen, key=lambda r: r["clicks"]); name = WEEK[dt.date.fromisoformat(best["day"]).weekday()]
        if best["clicks"] >= 1.4 * clicks / len(seen): out.append({"do": "budget", "title": f"{name} works best", "why": f"{best['clicks']} of {clicks} taps came on {name}.", "button": "Look at the budget"})
    a = [x for x in areas if x["clicked"] is not None and x["name"]]
    if len(a) >= 2 and (low := min(a, key=lambda x: x["clicked"] / x["people"])) and (top := max(a, key=lambda x: x["clicked"] / x["people"])) and top["clicked"] / top["people"] >= 2 * low["clicked"] / low["people"]:
        out.append({"do": "place", "title": f"{top['name']} does better than {low['name']}", "why": f"About {round(100 * top['clicked'] / top['people'])} in 100 people tapped in {top['name']}, {round(100 * low['clicked'] / low['people'])} in {low['name']}.", "button": "Look at the place"})
    f = [x for x in formats if x["clicks"] is not None and x["impressions"] >= 100]
    if len(f) >= 2 and (top := max(f, key=lambda x: x["rate"] or 0)) and top["clicks"] >= 10 and (low := min(f, key=lambda x: x["rate"] or 0)) and (top["rate"] or 0) >= 1.5 * (low["rate"] or 0):
        out.append({"do": "ads", "title": f"The {LOOKS.get(top['name'], top['name'])} ad works best", "why": f"{top['clicks']} taps from {top['impressions']:,} showings; the {LOOKS.get(low['name'], low['name'])} ad had {low['clicks']} from {low['impressions']:,}.", "button": "See the ads"})
    shown = sum(r["impressions"] or 0 for r in rows)
    if shown >= 1000 and clicks / shown < 0.002: out.append({"do": "ads", "title": "Few people tap it", "why": f"{clicks} taps from {shown:,} showings. A clearer first line or picture often helps.", "button": "Change the ad"})
    return out

@router.get("/business/campaigns/{cid}/parts")
def parts(cid: str, days: int = Query(7, ge=7, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_advertisers import owned_campaign
    if feature(db, u, "adsDayReports") is not True: raise HTTPException(404, "Not found")
    return report(db, owned_campaign(db, u, cid)[1], 30 if days > 7 else 7)
