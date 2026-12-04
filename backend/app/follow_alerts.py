"""R72 slice 4: two opt-ins that tell people when something they asked about changes. Both OFF until the admin turns them on.
  features.dropAlerts   POST/DELETE/GET /brands/{bid}/drop-alerts   told once when a new drop of that brand goes live (scheduled ones when their time comes)
  features.pageFollow   POST/DELETE/GET /pages/{slug}/follow        told when a published info page gets a new version
Kept as edges (kind "dropalert" / "pagefollow", target = brand id / page slug): no new table. The loop "followalerts" (leader only, every 60 s)
sends each alert once: a drop is marked alerted; a page remembers the version it last told about (kv "pagefollow_told"). Whoever is suspended,
erased or leaving isn't told. Pushes go through the normal queue, so people's own notification settings and quiet hours apply."""
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import SessionLocal, get_db
from .feature_registry import META
from .kvutil import kv_put
from .security import current_user

BASE["features"].setdefault("dropAlerts", False); BASE["features"].setdefault("pageFollow", False)
META["dropAlerts"] = ("glow", "vibeloop4", "normal", ["brandDrops"]); META["pageFollow"] = ("core", "vibeloop4", "normal", [])
router = APIRouter(); log = logging.getLogger("vibeloop.follow_alerts")
BATCH = 1000


def _on(db: Session, u: M.User | None, flag: str) -> bool:
    from .realtime import feature
    return bool(feature(db, u, flag))


def _flip(db: Session, u: M.User, kind: str, target: str, want: bool) -> dict:
    e = db.get(M.Edge, (u.id, kind, target))
    if want and not e: db.add(M.Edge(user_id=u.id, kind=kind, target=target))
    if not want and e: db.delete(e)
    db.commit(); return {"on": want}


def _brand_ok(db: Session, bid: str):
    from .brands import Brand
    b = db.get(Brand, bid)
    if not b or b.status != "active": raise HTTPException(404, "Brand not found")


@router.get("/brands/{bid}/drop-alerts")
def drop_alert_state(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "dropAlerts"): raise HTTPException(404, "Not available")
    return {"on": db.get(M.Edge, (u.id, "dropalert", bid[:40])) is not None}


@router.post("/brands/{bid}/drop-alerts")
def drop_alert_on(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "dropAlerts"): raise HTTPException(404, "Not available")
    _brand_ok(db, bid); return _flip(db, u, "dropalert", bid[:40], True)


@router.delete("/brands/{bid}/drop-alerts")
def drop_alert_off(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return _flip(db, u, "dropalert", bid[:40], False)      # turning it off always works, also once the switch is off


def _page_ok(db: Session, slug: str) -> M.Page:
    p = db.get(M.Page, slug[:60])
    if not p or not p.published: raise HTTPException(404, "Page not found")
    return p


@router.get("/pages/{slug}/follow")
def page_follow_state(slug: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "pageFollow"): raise HTTPException(404, "Not available")
    return {"on": db.get(M.Edge, (u.id, "pagefollow", slug[:60])) is not None}


@router.post("/pages/{slug}/follow")
def page_follow_on(slug: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "pageFollow"): raise HTTPException(404, "Not available")
    p = _page_ok(db, slug)
    if not db.get(M.KV, ("pagefollow_told", p.slug)): kv_put(db, "pagefollow_told", p.slug, {"version": p.version})   # told from the next version on
    return _flip(db, u, "pagefollow", p.slug, True)


@router.delete("/pages/{slug}/follow")
def page_follow_off(slug: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return _flip(db, u, "pagefollow", slug[:60], False)


def _tell(db: Session, kind: str, target: str, title: str, body: str, route: str, params: dict) -> int:
    from .leaving import gone_for
    from .routes_addons import push
    n, last = 0, ""
    while True:
        ids = list(db.scalars(select(M.Edge.user_id).where(M.Edge.kind == kind, M.Edge.target == target, M.Edge.user_id > last).order_by(M.Edge.user_id).limit(BATCH)))
        if not ids: return n
        users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))}
        for i in ids:
            if not gone_for(None, users.get(i)): push(i, title, body, route, params); n += 1
        last = ids[-1]


def tick(db: Session) -> dict:
    """One pass: new live drops and new page versions, each told once."""
    from .brand_drops import NS, _state
    from .brands import Brand
    now, told = M.now_ms(), {"drops": 0, "pages": 0}
    if _on(db, None, "dropAlerts"):
        for r in db.scalars(select(M.KV).where(M.KV.ns == NS)):
            b = db.get(Brand, r.key)
            if not b or b.status != "active": continue
            rows = list(r.value or []); changed = False
            for d in rows:
                if not d.get("alerted") and _state(d, now) == "live":
                    d["alerted"] = True; changed = True
                    told["drops"] += _tell(db, "dropalert", r.key, f"New from {b.name}"[:60], (d.get("title") or "")[:120], "BrandPage", {"id": r.key})
            if changed: kv_put(db, NS, r.key, rows); db.commit()
    if _on(db, None, "pageFollow"):
        for slug in set(db.scalars(select(M.Edge.target).where(M.Edge.kind == "pagefollow").distinct())):
            p = db.get(M.Page, slug); seen = db.get(M.KV, ("pagefollow_told", slug))
            if not p or not p.published or (seen and (seen.value or {}).get("version", 0) >= p.version): continue
            kv_put(db, "pagefollow_told", slug, {"version": p.version}); db.commit()
            if seen: told["pages"] += _tell(db, "pagefollow", slug, "A page you follow changed", p.title[:120], "PageView", {"slug": slug})
    return told


def loop(stop, every_sec: int = 60):
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: tick(db)
        except Exception: log.exception("drop and page alerts weren't sent")
