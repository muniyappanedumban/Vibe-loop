"""Numbers about people that an advertiser sees about a campaign (R114 port of b0e7b1e04; features.adNumbersFloor, OFF: exact numbers as before). A campaign aimed at very few people must not say what they did.
Counted in different PEOPLE: a day with fewer than small_groups.FLOOR isn't shown, a total is the sum of the days shown (else it minus the days would be the hidden day), reach goes down to tens.
What is charged stays exact: it is said to the one who pays. Staff pages stay exact. Boosts aren't here: one view has one price, so what was spent is the number."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models_ads as A, small_groups as SG
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("adNumbersFloor", False)
META["adNumbersFloor"] = ("ads", "vibeloop2", "normal", [])
FIELD = {"impression": "impressions", "click": "clicks", "view": "views", "complete": "completions"}
FEW = f"fewer than {SG.FLOOR}"

def on(db: Session | None) -> bool:
    from .realtime import feature
    return db is not None and feature(db, None, "adNumbersFloor") is True

def reach(n: int) -> int | None: return None if n < SG.FLOOR else n // SG.STEP * SG.STEP

def few(db: Session, n: int) -> int | None:
    """A count of people anywhere else in the ads tools: the same rule as in the report. None where too few."""
    return reach(n) if on(db) else n

def campaigns(db: Session, ids: list[str]) -> dict[str, dict]:
    """{campaign: reach, reachNote, impressions, clicks, ctr, views, completions, completionRate, byDay}; None where too few. Three queries for any number of campaigns."""
    E = A.AdEvent; seen = (E.campaign_id.in_(ids), E.kind == "impression"); heads = func.count(func.distinct(E.user_id)); out = {}
    total = dict(db.execute(select(E.campaign_id, heads).where(*seen).group_by(E.campaign_id)).all())
    people = {(c, d): n for c, d, n in db.execute(select(E.campaign_id, E.day, heads).where(*seen).group_by(E.campaign_id, E.day))}
    days: dict[str, dict] = {i: {} for i in ids}
    for c, d, k, n, cost in db.execute(select(E.campaign_id, E.day, E.kind, func.count(), func.coalesce(func.sum(E.cost), 0)).where(E.campaign_id.in_(ids)).group_by(E.campaign_id, E.day, E.kind).order_by(E.day)):
        if people.get((c, d), 0) < SG.FLOOR: continue
        x = days[c].setdefault(d, {"day": d, "impressions": 0, "clicks": 0, "views": 0, "completions": 0, "spend": 0})
        if f := FIELD.get(k): x[f] += n
        x["spend"] += int(cost)
    for i in ids:
        ds = list(days[i].values()); n = reach(total.get(i, 0)); t = {f: sum(d[f] for d in ds) if ds else None for f in FIELD.values()}
        out[i] = {"reach": n, "reachNote": FEW if n is None else "Different signed-in people, rounded down; days with few people aren't shown.", "byDay": ds, **t,
                  "ctr": round(t["clicks"] / t["impressions"], 4) if t["impressions"] else None, "completionRate": round(t["completions"] / t["views"], 4) if t["views"] else None}
    return out

def campaign(db: Session, cid: str) -> dict: return campaigns(db, [cid])[cid]

def load(db: Session, cs: list) -> list:
    """A list of campaigns, counted together for the of() of each."""
    if cs and on(db): db.info["ad_numbers"] = campaigns(db, [c.id for c in cs])
    return cs

def of(c: A.Campaign) -> dict:
    """The few numbers of a list. {} while the switch is OFF: the exact ones stay."""
    from sqlalchemy.orm import object_session
    db = object_session(c)
    if not on(db): return {}
    v = db.info.get("ad_numbers", {}).pop(c.id, None) or campaign(db, c.id)
    return {k: v[k] for k in ("impressions", "clicks", "ctr")}

def quiet(db: Session, c: A.Campaign, r: dict) -> dict:
    """The answer about one campaign, as its advertiser may read it. Only fields that are in it."""
    if not on(db): return r
    v = campaign(db, c.id); n = v["reach"]; new = {**v, "days": [{k: d[k] for k in ("day", "impressions", "clicks", "spend")} for d in v["byDay"]], "skips": None, "skipRate": None,
                                                   "frequency": round(v["impressions"] / n, 2) if n and v["impressions"] else None}
    if "invalid" in r:      # a reason with few events can be one person; the total is the sum of those shown
        why = {k: x for k, x in r["invalid"]["byReason"].items() if x >= SG.FLOOR and n is not None}; new["invalid"] = {**r["invalid"], "total": sum(why.values()) if why else None, "byReason": why}
    if "breakdowns" in r:
        new["breakdowns"] = {k: [{"key": a, "viewers": b} for a, b in SG.folded({"unknown" if x["key"] == "other" else x["key"]: x["viewers"] for x in rows}).items()] if n is not None else [] for k, rows in r["breakdowns"].items()}
        new["breakdownNote"] = f"Different viewers, rounded; groups under {SG.FLOOR} are in \"other\", or not shown."
    if "appInstalls" in r:      # installs are reported by the advertiser, who could report one person: they stand only in conversionsByMonth
        E = A.AdEvent; shops = reach(db.scalar(select(func.count(func.distinct(E.user_id))).where(E.campaign_id == c.id, E.kind == "store")) or 0)
        new["appInstalls"] = {**r["appInstalls"], "impressions": v["impressions"], "storeVisits": shops, "storeVisitsByPlatform": {}, **dict.fromkeys(("installs", "firstOpens", "storeVisitRate", "installRate", "costPerInstall"))}
    return {**r, **{k: x for k, x in new.items() if k in r}}

def window(db: Session, r: dict) -> dict:
    """The last hour, day or week (campaign_reports.window_report)."""
    if not on(db): return r
    n = reach(r["reach"] or 0); t = {k: None if n is None else r[k] // SG.STEP * SG.STEP for k in ("impressions", "clicks", "videoViews")}
    per = lambda a, b: round(a / b) if b else None  # noqa: E731
    return {**r, **t, "reach": n, "frequency": round(t["impressions"] / n, 2) if n else None, "cpm": per(r["spend"] * 1000, t["impressions"]), "cpc": per(r["spend"], t["clicks"]),
            "reachNote": FEW if n is None else "Rounded down to tens."}

def result(db: Session, c: A.Campaign, r: dict) -> dict:
    """The result of a campaign's goal (ads_goals.results)."""
    if not on(db): return r
    v = campaign(db, c.id); o = r["objective"]; n = v["reach"] if o == "reach" else v["clicks"] if o in ("engagement", "profile_visits", "clicks") else v["views"] if o == "video_views" else reach(r["count"] or 0)
    return {**r, **{k: v[k] for k in ("impressions", "reach", "clicks", "views")}, "count": n, "costPer": r["spent"] // n if n and r["measured"] else None, **({"valuePaise": None, "returnOnSpend": None} if n is None else {})}
