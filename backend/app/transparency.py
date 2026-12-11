"""Audit A/L3: the public transparency report, one for each half year. features.transparencyReport is OFF.

  GET /admin/transparency?half=2026-H1   what would be published, what is published      PUT /admin/transparency   publish it, or take it away
  GET /_site/transparency                the published reports (a link to it goes in the footer through the website look)
Nothing is published by itself: staff see the numbers and publish exactly those, which are then kept as they are.
Counts only. A number from 1 to 9 is never shown, and a share only when both sides of it are 0 or at least 10 complaints."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .perms import perm
from .public_site import E, GateRoute, not_found, page, site_gate
from .security import audit

BASE["features"].setdefault("transparencyReport", False)
router = APIRouter(tags=["transparency"]); site = APIRouter(prefix="/_site", include_in_schema=False, route_class=GateRoute, dependencies=[Depends(site_gate)])
NS, HALF, FEW = "transparency", r"^20\d{2}-H[12]$", 10
WORDS = {"deepfake": "Made-up pictures, videos or voices of real people", "violation": "Rule breaking", "collab_dispute": "Disputes between creators", "self_harm": "Self-harm", "child_safety": "Child safety", "intimate_imagery": "Intimate pictures"}


def _on(db: Session, u: M.User | None = None) -> bool:
    from .realtime import feature
    return feature(db, u, "transparencyReport") is True


def _span(half: str) -> tuple[int, int]:
    from .grievance_desk import _month
    y, h = half.split("-"); first, last = ("01", "06") if h == "H1" else ("07", "12")
    return _month(f"{y}-{first}")[0], _month(f"{y}-{last}")[1]


def _share(part: int, whole: int) -> int | None:
    """A whole percentage, or None when either side is so small that it could point at somebody."""
    return round(100 * part / whole) if whole and all(x == 0 or x >= FEW for x in (part, whole - part)) else None


def _fold(cats: dict[str, int]) -> dict[str, int]:
    """Small kinds go under "other"; while that is still small, the smallest of the rest joins it, so it can't be worked out from the total."""
    big = {k: n for k, n in cats.items() if n >= FEW and k != "other"}; rest = sum(cats.values()) - sum(big.values())
    while 0 < rest < FEW and big: k = min(big, key=lambda x: (big[x], x)); rest += big.pop(k)
    return {**dict(sorted(big.items(), key=lambda x: (-x[1], x[0]))), **({"other": rest} if rest else {})}


def build(db: Session, half: str) -> dict:
    from .routes_speakup import CATEGORIES, sla
    s, e = _span(half); cats: dict[str, int] = {}; ack = done = acted = 0
    for t in db.scalars(select(M.Ticket).where(M.Ticket.at >= s, M.Ticket.at < e, M.Ticket.category.in_(CATEGORIES)).execution_options(yield_per=1000)):
        x = sla(t); cats[t.category] = cats.get(t.category, 0) + 1
        ack += bool(x["ackAt"] and not x["ackOverdue"]); done += bool(x["resolvedAt"] and not x["resolveOverdue"]); acted += any(h.get("action") for h in t.history or [])
    n = sum(cats.values())
    ap = dict(db.execute(select(M.Appeal.status, func.count()).where(M.Appeal.at >= s, M.Appeal.at < e).group_by(M.Appeal.status)).all()); a = sum(ap.values())
    small = 0 < n < FEW
    return {"complaints": None if small else n, "kinds": {} if small else _fold(cats), "answeredInTime": _share(ack, n), "solvedInTime": _share(done, n), "acted": _share(acted, n),
            "appeals": None if 0 < a < FEW else a, "appealsWon": _share(ap.get("reversed", 0), a)}


def _open(db: Session, a: M.User):
    if not _on(db, a): raise HTTPException(404, "Not available")


@router.get("/admin/transparency")
def preview(half: str = Query(pattern=HALF), a: M.User = Depends(perm("privacy")), db: Session = Depends(get_db)):
    _open(db, a); r = db.get(M.KV, (NS, half))
    return {"half": half, "over": _span(half)[1] <= M.now_ms(), "report": build(db, half), "published": r.value if r and r.value else None}


class PublishIn(BaseModel):
    half: str = Field(pattern=HALF); publish: bool; seen: dict | None = None      # seen: the numbers on the screen; only those may be published
    reason: str = Field(min_length=5, max_length=300)


@router.put("/admin/transparency")
def publish(b: PublishIn, a: M.User = Depends(perm("privacy")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    _open(db, a)
    if b.publish and _span(b.half)[1] > M.now_ms(): raise HTTPException(409, "This half year isn't over yet")
    r = kv_lock(db, NS, b.half, {})
    if b.publish:
        now = build(db, b.half)
        if b.seen != now: db.rollback(); raise HTTPException(409, "The numbers changed since you looked. Load them again")
        r.value = {"at": M.now_ms(), "report": now}
    else: r.value = {}
    audit(db, a.handle, "transparency.publish" if b.publish else "transparency.remove", f"{b.half} ({b.reason})"); db.commit()
    return {"half": b.half, "published": r.value or None}


def _html(half: str, v: dict) -> str:
    r = v["report"]; n = lambda x: "fewer than 10" if x is None else f"{x:,}"; p = lambda x: "too few to show" if x is None else f"{x}%"  # noqa: E731
    name = ("January to June " if half.endswith("1") else "July to December ") + half[:4]
    day = dt.datetime.fromtimestamp(v["at"] / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d %B %Y").lstrip("0")
    rows = [("Complaints received", n(r["complaints"])), *[(f"· {WORDS.get(k, k.replace('_', ' ').capitalize())}", n(x)) for k, x in r["kinds"].items()],
            ("Answered in time", p(r["answeredInTime"])), ("Solved in time", p(r["solvedInTime"])), ("Action taken", p(r["acted"])),
            ("Appeals against our decisions", n(r["appeals"])), ("Decisions we changed after an appeal", p(r["appealsWon"]))]
    return (f'<section class="card"><h2>{name}</h2><table style="width:100%">' + "".join(f'<tr><th scope="row" style="text-align:left;font-weight:400">{E(k)}</th><td style="text-align:right"><b>{E(x)}</b></td></tr>' for k, x in rows)
            + f'</table><p class="muted">Published {day}. Small numbers are hidden so that nobody can be recognised.</p></section>')


@site.get("/transparency", response_class=HTMLResponse)
def public(req: Request, db: Session = Depends(get_db)):
    rows = sorted(((k.key, k.value) for k in db.scalars(select(M.KV).where(M.KV.ns == NS)) if k.value), reverse=True) if _on(db) else []
    if not rows: return not_found(req)
    return page(req, "Transparency report · VibeLoop", "How many complaints VibeLoop received and what happened to them, every six months.",
                "<h1>Transparency report</h1><p>How many complaints we received and what happened to them, every six months.</p>" + "".join(_html(k, v) for k, v in rows), "/transparency")
