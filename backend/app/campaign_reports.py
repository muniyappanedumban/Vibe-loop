"""HGV2-28 (vlq #179) · Campaign reports (click rate = the existing ctr), video completions, invalid traffic, breakdowns, CSV export.

Built on the existing ad_events (no new tables):
  impression / click / view   as before (billing unchanged)
  complete    video watched to the end; needs a counted view; once per viewer per campaign per day; never charged
  invalid     an event the server refused (no/expired token, duplicate, session cap, no impression, …); cost 0, at most one
              row per reason per viewer per campaign per hour, so floods don't grow the table
Breakdowns (state, city, language, platform) group distinct viewers by what their account says now; platform is the
viewer's most recent sign-in device. Any bucket with fewer than K_MIN viewers is folded into "other" so a report can't
single out a person. Zone breakdowns arrive with ZoneLock for paid campaigns (#177)."""
import csv
import io
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from . import models as M
from . import models_ads as A

from .routes_ad_measure import K_MIN  # same suppression rule as aggregate ad insights (groups under 20 people)
INVALID_REASONS = ("token", "duplicate", "session_cap", "no_impression", "no_view", "inactive", "budget", "funds", "daily_cap", "slip", "glance")


def record_invalid(db: Session, cid: str, uid: str, reason: str, now: int):
    """Count a refused event without charging or counting it. Best effort: never breaks the caller."""
    from .routes_advertisers import day, HOUR
    if reason not in INVALID_REASONS or not db.get(A.Campaign, cid): return
    key = f"x:{reason}:{cid}:{uid}:{now // HOUR}"
    try:
        with db.begin_nested():
            if not db.scalar(select(A.AdEvent.id).where(A.AdEvent.dedupe == key)):
                db.add(A.AdEvent(campaign_id=cid, user_id=uid, kind="invalid", session=reason, dedupe=key, cost=0, day=day(now))); db.flush()
        db.commit()
    except Exception:
        db.rollback()

def _platform(name: str) -> str:
    n = (name or "").lower()
    if "android" in n: return "android"
    if any(x in n for x in ("iphone", "ipad", "ios")): return "ios"
    if any(x in n for x in ("chrome", "safari", "firefox", "edge", "web", "mac", "windows", "linux")): return "web"
    return "unknown"

def _fold(counts: dict) -> list[dict]:
    out, other = [], 0
    for k, n in sorted(counts.items(), key=lambda x: -x[1]):
        if n >= K_MIN and k != "unknown": out.append({"key": k, "viewers": n})
        else: other += n
    if other: out.append({"key": "other", "viewers": other})
    return out

def extended(db: Session, c: A.Campaign) -> dict:
    kinds = dict(db.execute(select(A.AdEvent.kind, func.count()).where(A.AdEvent.campaign_id == c.id).group_by(A.AdEvent.kind)).all())
    view, comp, skips = int(kinds.get("view", 0)), int(kinds.get("complete", 0)), int(kinds.get("skip", 0))
    inv = dict(db.execute(select(A.AdEvent.session, func.count()).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "invalid").group_by(A.AdEvent.session)).all())
    viewers = select(func.distinct(A.AdEvent.user_id)).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "impression").scalar_subquery()
    users = db.execute(select(M.User.id, M.User.state, M.User.city, M.User.settings).where(M.User.id.in_(viewers))).all()
    latest = {}
    for uid, name, seen in db.execute(select(M.AuthSession.user_id, M.AuthSession.device_name, M.AuthSession.last_seen).where(M.AuthSession.user_id.in_(viewers))).all():
        if uid not in latest or seen > latest[uid][1]: latest[uid] = (name, seen)
    by: dict[str, dict] = {"state": {}, "city": {}, "language": {}, "platform": {}}
    for uid, st, city, s in users:
        for dim, v in (("state", (st or "").upper() or "unknown"), ("city", (city or "").strip().title() or "unknown"),
                       ("language", str((s or {}).get("lang") or (s or {}).get("language") or "unknown").lower()[:8]),
                       ("platform", _platform(latest.get(uid, ("", 0))[0]))):
            by[dim][v] = by[dim].get(v, 0) + 1
    imp, dis = int(kinds.get("impression", 0)), int(kinds.get("dismiss", 0))
    return {"views": view, "completions": comp, "dismisses": dis, "dismissRate": round(dis / imp, 4) if imp else None,
            "skips": skips, "skipRate": round(skips / view, 4) if view else None,      # None: no views, so no rate
            "completionRate": round(comp / view, 4) if view else None,
            "invalid": {"total": int(sum(inv.values())), "byReason": {k: int(v) for k, v in inv.items()},
                        "note": "Events the server refused: not counted, not charged."},
            "breakdowns": {k: _fold(v) for k, v in by.items()},
            "breakdownNote": f"Distinct viewers by their account's current state, city, language and latest sign-in device. Groups under {K_MIN} viewers are shown as \"other\"."}

def to_csv(r: dict) -> str:
    from .csv_safe import row
    f = io.StringIO(); w = csv.writer(f); put = lambda r: w.writerow(row(r))      # names and towns are typed by people
    put(["campaign", r["id"], r["name"]]); put([])
    put(["day", "impressions", "clicks", "views", "completions", "spend_paise"])
    for d in r["byDay"]: put([d["day"], d["impressions"], d["clicks"], d["views"], d["completions"], d["spend"]])
    put([]); put(["metric", "value"])
    for k in ("reach", "impressions", "clicks", "ctr", "views", "completions", "completionRate", "refunded"): put([k, r.get(k)])
    put(["invalid_total", r["invalid"]["total"]])
    for k, v in r["invalid"]["byReason"].items(): put([f"invalid_{k}", v])
    for dim, rows in r["breakdowns"].items():
        put([]); put([dim, "viewers"])
        for x in rows: put([x["key"], x["viewers"]])
    return f.getvalue()


def to_pdf(r: dict) -> bytes:
    """The same numbers as the CSV on paper (features.adsReportPdf, OFF): the reportlab way of lead_billing._pdf, with a heading over each table. A number that is not there is "not known", never 0."""
    import re
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from .pdf_fonts import BASE as FONT, markup, ready
    bad = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]"); st = getSampleStyleSheet(); body, head, top = st["BodyText"], st["Heading3"], st["Heading2"]; body.fontSize = 9
    if ready():
        for x in (body, head, top): x.fontName = FONT
    say = lambda v, s=body: Paragraph(markup(bad.sub("", "not known" if v is None else str(v))[:300]), s)  # noqa: E731
    rs = lambda p: None if p is None else f"₹{int(p) / 100:,.2f}"; pct = lambda x: None if x is None else f"{x * 100:.2f}%"; n = lambda x: None if x is None else f"{x:,}"  # noqa: E731
    title = str(r["name"]); buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4, title=bad.sub("", title)[:120], leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    def table(name, header, rows, widths):
        t = Table([[say(h) for h in header]] + [[say(v) for v in row] for row in rows], repeatRows=1, colWidths=widths)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6")), ("VALIGN", (0, 0), (-1, -1), "TOP")])); return [Spacer(1, 10), say(name, head), t]
    free = r.get("pricing") == "free"
    flow = [say(title, top), say("Ad report by LoopVib. Days are India days.")]
    flow += table("In short", ["What", "Number"], [["People who saw it", n(r["reach"]) if isinstance(r.get("reach"), int) else r.get("reach")], ["Times shown", n(r["impressions"])], ["Taps", n(r["clicks"])], ["Taps for every 100 times shown", pct(r.get("ctr"))], ["Video views", n(r["views"])],
             ["Watched to the end", n(r["completions"])], ["Spent", "Free ad" if free else rs(sum(d["spend"] for d in r["byDay"]))], ["Paid back", rs(r.get("refunded"))], ["Refused, not counted and not charged", n(r["invalid"]["total"])]], [300, 215])
    flow += table("Day by day", ["Day", "Shown", "Taps", "Views", "To the end", "Spent"], [[d["day"], n(d["impressions"]), n(d["clicks"]), n(d["views"]), n(d["completions"]), "Free" if free else rs(d["spend"])] for d in r["byDay"]], [100, 85, 80, 80, 80, 90]) if r["byDay"] else [Spacer(1, 10), say("Day by day", head), say("Nothing was shown yet.")]
    for dim, name in (("state", "States"), ("city", "Towns"), ("language", "Languages"), ("platform", "Phones")):
        if rows := r["breakdowns"].get(dim): flow += table(name, [name, "People"], [[x["key"], n(x["viewers"])] for x in rows], [300, 215])
    doc.build(flow + [Spacer(1, 10), say(r["breakdownNote"]), say(r["metricsNote"])]); return buf.getvalue()


# ---------------------------------------------------------------- R62 time-window report (vibeloop5; web: vibeloop3)
WINDOWS = {"1h": 3600_000, "24h": 86_400_000, "7d": 7 * 86_400_000, "all": None}

def window_report(db: Session, c: A.Campaign, window: str, now: int | None = None) -> dict:
    """One campaign over the last hour / day / week / its whole life, from the delivery events (no new store).
    reach = distinct people who saw it; it is hidden (null) under K_MIN and otherwise rounded DOWN to a multiple of 5, so neither a
    small group nor the difference between two windows can single out a person. Money in paise: cpm per 1,000 impressions, cpc per click."""
    now = now or M.now_ms(); span = WINDOWS[window]; since = None if span is None else now - span
    w = [A.AdEvent.campaign_id == c.id] + ([A.AdEvent.at >= since] if since is not None else [])
    kinds = dict(db.execute(select(A.AdEvent.kind, func.count()).where(*w).group_by(A.AdEvent.kind)).all())
    spend = int(db.scalar(select(func.coalesce(func.sum(A.AdEvent.cost), 0)).where(*w, A.AdEvent.kind != "invalid")) or 0)
    people = int(db.scalar(select(func.count(func.distinct(A.AdEvent.user_id))).where(*w, A.AdEvent.kind == "impression", A.AdEvent.user_id.isnot(None), A.AdEvent.user_id != "")) or 0)
    imp, clicks, views = int(kinds.get("impression", 0)), int(kinds.get("click", 0)), int(kinds.get("view", 0))
    reach = None if people < K_MIN else people - people % 5
    return {"window": window, "from": since, "to": now, "reach": reach, "impressions": imp, "clicks": clicks, "videoViews": views,
            "frequency": round(imp / reach, 2) if reach else None, "spend": spend,
            "cpm": round(spend * 1000 / imp) if imp else None, "cpc": round(spend / clicks) if clicks else None,
            "reachNote": f"Reach under {K_MIN} people is hidden, and reach is rounded down to a multiple of 5."}
