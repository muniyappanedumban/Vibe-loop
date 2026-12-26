"""Win back customers (owner's yes 16 Dec; extends biz_tools.py). features.bizWinBack, OFF (needs bizBroadcast: the same yes).

An offer from a shop to customers who wrote to it before, haven't for a while, AND said yes to its messages (biz_tools.opted). Without that yes nobody
gets one; this can't be switched off. Nothing goes out before a staff member approves. One person gets at most `perMonth` offers in 30 days from ALL shops
together (admin, 1). "Stop" takes the yes back. The shop sees numbers, never who got it. The offer is the shop's own promise: no money moves here.
KV "winback": shop:{shop} = {items:[offer]}; got:{person}:{shop} = {items:[{offer, code, at, until, percent, used}]}; admin = {perMonth}.
  GET /me/win-back   POST /me/win-back {percent, days, away}   DELETE /me/win-back/{id}   POST /me/win-back/use {code}
  GET /win-back/offers   (a customer's own)      stop: PUT /businesses/{shop}/broadcasts {on: false}
  GET/PUT /admin/win-back   POST /admin/win-back/{shop}/{id} {ok}"""
import datetime as dt, secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from . import models as M
from .biz_tools import DAY, IST, _on, is_business, opted
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("bizWinBack", False); META["bizWinBack"] = ("chat", "vibeloop8", "normal", ["bizBroadcast"])
router = APIRouter(tags=["business-chat"])
NS = "winback"; MONTH = 30 * DAY; CODE = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _need(db: Session, u: M.User, shop: bool = True) -> None:
    if not _on(db, u, "bizWinBack") or not _on(db, u, "bizBroadcast"): raise HTTPException(404, "Not available")
    if shop and not is_business(db, u.id): raise HTTPException(403, "Offers are for business accounts")

def per_month(db: Session) -> int:
    r = db.get(M.KV, (NS, "admin")); return max(1, min(4, int(((r.value if r else None) or {}).get("perMonth") or 1)))

def _until(days: int) -> int:
    """The end of the last day, India time."""
    d = dt.datetime.now(IST) + dt.timedelta(days=days); return int(d.replace(hour=23, minute=59, second=59, microsecond=0).timestamp() * 1000)

def people(db: Session, shop: M.User, away: int) -> list[M.User]:
    """Said yes, wrote to the shop once, and not in the last `away` days."""
    from .leaving import gone_for
    from .biz_plan import muted
    from .v2common import blocked_between
    yes = opted(db, shop.id)
    if not yes: return []
    C, X = M.Conv, M.ChatMsg; chats = select(C.id).where(C.group.is_(False), cast(C.members, JSONB).contains([shop.id])).scalar_subquery()
    last = dict(db.execute(select(X.sender, func.max(X.at)).where(X.conv_id.in_(chats), X.sender.in_(yes)).group_by(X.sender)).all()); cut = M.now_ms() - away * DAY
    out = []
    for uid, at in last.items():
        p = db.get(M.User, uid)
        if at < cut and p and not p.suspended and not muted(db, uid, shop.id) and not gone_for(shop, p) and not blocked_between(db, shop.id, uid): out.append(p)
    return out

def _few(n: int) -> int | str: return n if n >= 5 or n == 0 else "<5"      # so a number never points at one person
def _items(db: Session, shop: str) -> list:
    r = db.get(M.KV, (NS, f"shop:{shop}")); return list(((r.value if r else None) or {}).get("items") or [])

class OfferIn(BaseModel): percent: int = Field(ge=5, le=90); days: int = Field(default=7, ge=1, le=30); away: int = Field(default=60, ge=30, le=365)
class CodeIn(BaseModel): code: str = Field(min_length=6, max_length=12)

@router.get("/me/win-back")
def mine(away: int = 60, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); return {"people": _few(len(people(db, u, max(30, min(away, 365))))), "perMonth": per_month(db), "items": [{**x, "sent": _few(x.get("sent") or 0)} for x in _items(db, u.id)[::-1]]}

@router.post("/me/win-back")
def send_for_review(b: OfferIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    from .routes_trust import assert_not_restricted
    _need(db, u); assert_not_restricted(u); r = kv_lock(db, NS, f"shop:{u.id}", {"items": []}); items = list((r.value or {}).get("items") or [])
    if any(x["state"] == "review" for x in items): raise HTTPException(409, "One offer is already waiting for review")
    items.append({"id": M.nid("wb"), "percent": b.percent, "days": b.days, "away": b.away, "state": "review", "at": M.now_ms(), "sent": 0, "used": 0})
    r.value = {"items": items[-20:]}; audit(db, u.handle, "winback.review", f"{b.percent}% {b.away}d"); db.commit(); return mine(b.away, u, db)

@router.delete("/me/win-back/{oid}")
def take_back(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); r = kv_lock(db, NS, f"shop:{u.id}", {"items": []}); r.value = {"items": [x for x in (r.value or {}).get("items") or [] if not (x["id"] == oid and x["state"] == "review")]}; db.commit(); return mine(60, u, db)

@router.post("/me/win-back/use")
def use(b: CodeIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """The customer shows the code at the counter. One answer for wrong, old and used codes; the customer is not named."""
    _need(db, u); code = b.code.strip().upper(); now = M.now_ms()
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"got:%:{u.id}"), M.KV.value.cast(JSONB).contains({"items": [{"code": code}]})).with_for_update()):
        items = [dict(x) for x in (r.value or {}).get("items") or []]; x = next((i for i in items if i["code"] == code), None)
        if not x or x.get("used") or x["until"] < now: continue
        x["used"] = True; r.value = {"items": items}; s = kv_lock(db, NS, f"shop:{u.id}", {"items": []})
        s.value = {"items": [{**o, "used": int(o.get("used") or 0) + 1} if o["id"] == x["offer"] else o for o in (s.value or {}).get("items") or []]}
        db.commit(); return {"ok": True, "percent": x["percent"]}
    raise HTTPException(404, "This code is wrong, used or over")

# ---------- the customer ----------
@router.get("/win-back/offers")
def offers(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    from .v2common import blocked_between
    _need(db, u, shop=False); out = []; now = M.now_ms()
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"got:{u.id}:", autoescape=True)).limit(100)):
        sid = r.key.split(":")[2]; s = db.get(M.User, sid)
        if not s or s.suspended or gone_for(u, s) or blocked_between(db, u.id, sid) or u.id not in opted(db, sid): continue
        out += [{"shop": {"id": s.id, "name": s.name or s.handle}, **{k: x[k] for k in ("code", "percent", "until")}} for x in (r.value or {}).get("items") or [] if x["until"] >= now and not x.get("used")]
    return {"items": sorted(out, key=lambda x: x["until"])}

# ---------- admin ----------
def _send(db: Session, shop: M.User, o: dict) -> int:
    n = 0; now = M.now_ms(); most = per_month(db)
    for p in people(db, shop, o["away"]):
        if not _on(db, p, "bizWinBack"): continue
        r = kv_lock(db, NS, f"got:{p.id}:{shop.id}", {"items": []}); recent = 0
        for k in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"got:{p.id}:", autoescape=True))): recent += sum(1 for x in (k.value or {}).get("items") or [] if x["at"] > now - MONTH)
        if recent >= most: continue
        until = _until(o["days"]); code = "".join(secrets.choice(CODE) for _ in range(8))
        r.value = {"items": [*((r.value or {}).get("items") or []), {"offer": o["id"], "code": code, "at": now, "until": until, "percent": o["percent"], "used": False}][-12:]}
        db.add(M.Notice(user_id=p.id, kind="business", title=f"{shop.name or shop.handle}: {o['percent']}% off", body="An offer from a shop whose messages you said yes to. You can stop them with one tap.", route="WinBackOffers", params={}, module="chat")); n += 1
    return n

class AdminIn(BaseModel): perMonth: int = Field(ge=1, le=4)
class Verdict(BaseModel): ok: bool

@router.get("/admin/win-back")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("adreview.read"))):
    from .db import among
    rows = [(k.split(":")[1], x) for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, M.KV.key.like("shop:%"))) for x in (v or {}).get("items") or [] if x["state"] == "review"]
    names = {i: n or h for i, n, h in db.execute(select(M.User.id, M.User.name, M.User.handle).where(among(M.User.id, {s for s, _ in rows})))} if rows else {}
    wait = [{"shop": {"id": s, "name": names.get(s, s)}, **x} for s, x in rows]
    return {"perMonth": per_month(db), "waiting": wait, "note": "Only people who said yes to the shop get an offer. This can't be switched off."}

@router.put("/admin/win-back")
def admin_put(b: AdminIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    r = kv_lock(db, NS, "admin"); r.value = {"perMonth": b.perMonth}; audit(db, staff.handle, "winback.config", str(b.perMonth)); db.commit(); return admin_get(db)

@router.post("/admin/win-back/{shop}/{oid}")
def decide(shop: str, oid: str, b: Verdict, db: Session = Depends(get_db), staff=Depends(perm("adreview.write"))):
    s = db.get(M.User, shop); r = kv_lock(db, NS, f"shop:{shop[:40]}", {"items": []}); items = [dict(x) for x in (r.value or {}).get("items") or []]; o = next((x for x in items if x["id"] == oid and x["state"] == "review"), None)
    if not o or not s: db.rollback(); raise HTTPException(404, "Nothing waiting here")
    if b.ok:
        if s.suspended or not is_business(db, s.id) or not (_on(db, s, "bizWinBack") and _on(db, s, "bizBroadcast")): db.rollback(); raise HTTPException(409, "This shop can't send offers now")
        o["sent"] = _send(db, s, o)
    o["state"] = "sent" if b.ok else "refused"; r.value = {"items": items}; audit(db, staff.handle, "winback.decide", f"{shop} {oid} {o['state']} {o['sent']}"); db.commit(); return admin_get(db)
