"""Website visits (owner 14 Dec, People and money desk): how many pages of our own websites were opened, per day. features.siteVisits, OFF.
A plain counter: one number per site, page and India day. No cookie, no id, no address, nothing about the visitor is stored, so it counts page opens, not people.
  POST /public/site/visit {site, page}   → 204 always (counted only while the switch is on)
  GET  /admin/site/visits?first&last     → per day and per page (analytics.read)
Kept in kv (ns "siteVisits", key = day), like the help counters: no migration."""
import re
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import activity as A, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .help_center import _bump, _kv
from .perms import perm
from .ratelimit import IP_LIMITS, ip_limit

router = APIRouter(tags=["site-visits"])
NS = "siteVisits"
BASE["features"].setdefault("siteVisits", False); META["siteVisits"] = ("core", "vibeloop-admin", "low", [])
IP_LIMITS.setdefault("site_visit", (120, 60))
SITES = ("landing", "ads")
MAX_PAGES = 80          # different pages kept per day; the rest are counted together as "other"
OPENS = "open:"         # counters of buttons, e.g. open:download


class VisitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    site: str = Field(max_length=10); page: str = Field(max_length=200)


def page_key(page: str) -> str:
    """Only the path, lower-case, at most three parts: no query, no fragment, nothing with a digit run (ids), so no personal value can be kept."""
    p = (page or "").split("?")[0].split("#")[0].lower()
    parts = [x for x in p.split("/") if x][:3]
    if any(not re.fullmatch(r"[a-z][a-z-]{0,29}", x) for x in parts): return "other"
    return "/" + "/".join(parts)


@router.post("/public/site/visit", status_code=204, dependencies=[Depends(ip_limit("site_visit"))])
def visit(b: VisitIn, db: Session = Depends(get_db)):
    from .realtime import feature
    if b.site in SITES and feature(db, None, "siteVisits"):
        day = A.today(); k = page_key(b.page); field = f"{b.site}:{k}"
        if field not in (row := _kv(db, NS, day, {})) and len(row) >= MAX_PAGES: field = f"{b.site}:other"
        _bump(db, NS, day, field); db.commit()
    return Response(status_code=204)


@router.get("/admin/site/visits")
def visits(first: str | None = None, last: str | None = None, a: M.User = Depends(perm("analytics.read")), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_people_desk import span
    from fastapi import HTTPException
    if not feature(db, a, "siteVisits"): raise HTTPException(404, "Not found")
    d1, d2 = span(first, last, A.today())
    rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key >= d1, M.KV.key <= d2)) if isinstance(r.value, dict)}
    days, pages, d = [], {}, d1
    while d <= d2:
        v = rows.get(d, {}); one = {s: 0 for s in SITES}
        for f, n in v.items():
            s, _, p = f.partition(":")
            if s in one and isinstance(n, int): one[s] += n; pages[f] = pages.get(f, 0) + n
        days.append({"day": d, **one}); d = A.day_add(d, 1)
    return {"first": d1, "last": d2, "days": days, "total": {s: sum(x[s] for x in days) for s in SITES},
            "pages": [{"site": f.partition(":")[0], "page": f.partition(":")[2], "opens": n} for f, n in sorted(pages.items(), key=lambda x: (-x[1], x[0]))],
            "note": "Page opens, not people: nothing is stored about the visitor, so the same person opening a page twice counts twice."}
