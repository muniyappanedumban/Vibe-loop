"""Our brands show each other (module 38, 17 Dec). Extends the Promotion Centre; no second ad engine, wallet or budget. features.brandCross, OFF.

A promotion belongs to the brand that shows it (promotions.brand_id). Which brand it SHOWS is: style.forBrand when staff chose it; else the brand of style.product (the list "apps" below);
else the brand whose website the button or a frame opens (promo_links.allowed). When that is another brand, it needs a yes of the shown brand for this pair, with an end date.
  * A yes is given by somebody who looks after the shown brand (brands.admins, or the owner). A brand without its own staff: by anybody who isn't the one who asked.
  * Checked before it goes live and again at every showing, so a yes that ends or is taken back stops the promotion at once, also one that was sent on a plan.
  * While the switch is OFF nobody can choose another brand, and nothing that runs today changes.
GET /admin/brand-cross · PUT /admin/brand-cross/apps · POST /admin/brand-cross/{ask|yes|no} · GET /admin/brand-cross/report(.csv)
KV "brand_cross": "apps" {app: brand id}; "<shows>:<shown>" {state asked|yes|no, until, note, askedBy, by, at}. Staff names only; nothing about people.
Numbers: recorded views, people and taps of the promotions (promotion_events), never estimated. No discount or reward is made here: coupons are in the coupon engine, invitation rewards in the income engine."""
import csv, io
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .brands import Brand
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .security import audit

router = APIRouter(tags=["brand-cross"])
SWITCH, NS, DAY = "brandCross", "brand_cross", 86_400_000
BASE["features"].setdefault(SWITCH, False); META[SWITCH] = ("reach", "vibeloop3", "medium", [])
MKT = perm("marketing")
Id = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_]+$")


def on(db: Session) -> bool:
    from .config_resolver import resolve
    return resolve(db)["features"].get(SWITCH) is True

def _apps(db: Session) -> dict: r = db.get(M.KV, (NS, "apps")); return (r.value if r else None) or {}

def shown(db: Session, p, memo: dict | None = None) -> str:
    """The id of the OTHER brand this promotion shows, "" when it shows its own. `p` is a Promotion or a PromotionIn."""
    from .promo_links import allowed
    m = memo if memo is not None else {}
    if "apps" not in m: m["apps"] = _apps(db); m["brands"] = list(db.scalars(select(Brand).where(Brand.ownership != "external", Brand.status == "active")))
    st = p.style if isinstance(p.style, dict) else p.style.model_dump(); cta = p.cta if isinstance(p.cta, dict) else p.cta.model_dump() if p.cta else {}
    mine = getattr(p, "brand_id", None) or getattr(p, "brandId", ""); x = st.get("forBrand") or ""
    if not x and not any(b.id == mine for b in m["brands"]): return ""      # an outside advertiser's own ad: the ads side, not this
    x = x or m["apps"].get(st.get("product") or "")
    if not x:
        urls = [u for u in (cta.get("url"), *(f.get("ctaUrl") for f in st.get("frames") or [])) if u]; own = next((b for b in m["brands"] if b.id == mine), None)
        x = next((b.id for u in urls for b in m["brands"] if b.id != mine and allowed(b, u) and not (own and allowed(own, u))), "")
    return x if x and x != mine else ""

def _pair(db: Session, a: str, b: str) -> dict: r = db.get(M.KV, (NS, f"{a}:{b}")); return (r.value if r else None) or {}

def _open(v: dict, now: int) -> bool: return v.get("state") == "yes" and (v.get("until") or 0) > now

def validate(db: Session, b) -> None:
    """promotions._validate: at saving and before anything goes live."""
    forb = b.style.forBrand
    if not on(db):
        if forb and forb != b.brandId: raise HTTPException(400, "Showing another brand is switched off")
        return
    if not (x := shown(db, b)): return
    if (br := db.get(Brand, x)) is None or br.status != "active" or br.ownership == "external": raise HTTPException(400, "Pick one of our active brands to show")
    if not _open(_pair(db, b.brandId, x), M.now_ms()): raise HTTPException(400, f"{br.name} has not said yes to being shown by this brand. Ask first in Brands show each other")

def may_run(db: Session, p, memo: dict) -> bool:
    """At every showing. memo: kept for one request, so many promotions cost one look."""
    if "on" not in memo: memo["on"] = on(db); memo["now"] = M.now_ms(); memo["pair"] = {}
    if not memo["on"]: return not (f := (p.style or {}).get("forBrand")) or f == p.brand_id      # switched off: what was made for another brand doesn't show
    if not (x := shown(db, p, memo)): return True
    k = (p.brand_id, x)
    if k not in memo["pair"]: memo["pair"][k] = _open(_pair(db, *k), memo["now"]) and x in {b.id for b in memo["brands"]}
    return memo["pair"][k]


# ---------------------------------------------------------------- the admin
def _need(db: Session):
    if not on(db): raise HTTPException(409, "Switch \"Our brands show each other\" on first")

def _two(db: Session, a: str, b: str) -> tuple[Brand, Brand]:
    x, y = db.get(Brand, a), db.get(Brand, b)
    if a == b or not x or not y or "external" in (x.ownership, y.ownership): raise HTTPException(404, "Pick two of our own brands")
    return x, y

@router.get("/admin/brand-cross")
def page(a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from .routes_app_family import live
    from .promotions import can_manage
    now = M.now_ms(); bs = {b.id: b for b in db.scalars(select(Brand).where(Brand.ownership != "external").order_by(Brand.name))}; rows = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key != "apps")):
        x, y = r.key.split(":"); v = r.value
        if x in bs and y in bs: rows.append({"from": x, "to": y, "fromName": bs[x].name, "toName": bs[y].name, **{k: v.get(k) for k in ("until", "note", "askedBy", "by", "at")}, "state": "ended" if v["state"] == "yes" and not _open(v, now) else v["state"],
                                             "mayAnswer": can_manage(a, bs[y]) and (a.role == "owner" or bool(bs[y].admins) or v.get("askedById") != a.id)})
    return {"on": on(db), "brands": [{"id": b.id, "name": b.name, "active": b.status == "active"} for b in bs.values()], "apps": [{"id": k, "name": x.get("name", k), "brand": _apps(db).get(k, "")} for k, x in live(db)["apps"].items()], "pairs": sorted(rows, key=lambda x: -(x["at"] or 0))}

class AppsIn(BaseModel): apps: dict[str, str] = Field(max_length=60)

@router.put("/admin/brand-cross/apps")
def put_apps(b: AppsIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """Which brand each app belongs to. Only brands of ours; an app without one is nobody's and needs no yes."""
    from .routes_app_family import live
    fam = live(db)["apps"]; v = {k: x for k, x in b.apps.items() if x}
    if set(v) - set(fam) or any(not (y := db.get(Brand, x)) or y.ownership == "external" for x in v.values()): raise HTTPException(400, "Pick an app of App Family and one of our own brands")
    kv_put(db, NS, "apps", v); audit(db, a.handle, "brand_cross.apps", ", ".join(f"{k}={x}" for k, x in v.items())[:400]); db.commit(); return page(a, db)

class PairIn(BaseModel):
    from_: str = Field(alias="from", min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_]+$"); to: str = Id; days: int = Field(default=30, ge=1, le=366); note: str = Field(default="", max_length=300)

@router.post("/admin/brand-cross/{what}")
def act(what: Literal["ask", "yes", "no"], b: PairIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """ask: brand `from` would like to show `to`. yes: for so many days. no: also takes an earlier yes back, and works while the switch is off."""
    from .promotions import can_manage
    x, y = _two(db, b.from_, b.to)
    if what != "no": _need(db)
    r = kv_lock(db, NS, f"{x.id}:{y.id}", {}); v = r.value or {}; now = M.now_ms()
    if what == "ask":
        if not can_manage(a, x): raise HTTPException(403, "Only this brand's assigned admins can ask for it")
        if _open(v, now): raise HTTPException(409, f"{y.name} already said yes")
        v = {"state": "asked", "until": 0, "note": b.note.strip(), "askedBy": a.handle, "askedById": a.id, "by": "", "at": now}
    else:
        if not can_manage(a, y) and not (what == "no" and can_manage(a, x)): raise HTTPException(403, f"Only the people who look after {y.name} can answer")
        if what == "yes":
            if v.get("state") not in ("asked", "yes"): raise HTTPException(409, "Nobody asked for this")
            if a.role != "owner" and not y.admins and v.get("askedById") == a.id: raise HTTPException(403, "Somebody else must say yes")
        elif not v: raise HTTPException(404, "Nobody asked for this")
        v = {**v, "state": what, "until": now + b.days * DAY if what == "yes" else 0, "by": a.handle, "at": now, "note": b.note.strip() or v.get("note", "")}
    r.value = v; audit(db, a.handle, f"brand_cross.{what}", f"{x.name} shows {y.name} {b.days if what == 'yes' else ''} {b.note}"[:400]); db.commit(); return page(a, db)

def numbers(db: Session, days: int) -> list[dict]:
    """For each brand that shows and each brand that is shown (itself too). A view is what the daily limit counts; people are counted once per row."""
    from .promotions import Promotion as P, PromotionEvent as E
    memo: dict = {}; names = dict(db.execute(select(Brand.id, Brand.name)).all()); out: dict = {}; of = {}
    for p in db.scalars(select(P).join(Brand, Brand.id == P.brand_id).where(Brand.ownership != "external")): of[p.id] = (p.brand_id, shown(db, p, memo) or p.brand_id); kinds = out.setdefault(of[p.id], {"ids": [], "views": 0, "people": 0, "taps": 0, "completed": 0, "stayed": 0}); kinds["ids"].append(p.id)
    since = M.now_ms() - days * DAY
    for k, x in out.items():
        w = (E.promotion_id.in_(x["ids"]), E.at >= since); seen = E.type.in_(("serve", "render"))
        # a card is seen when it is served, a message when the app really drew it
        view = select(E.event_id, E.user_id).join(P, P.id == E.promotion_id).where(*w, seen, ((P.channel == "card") & (E.type == "serve")) | ((P.channel != "card") & (E.type == "render"))).subquery()
        x["views"], x["people"] = db.execute(select(func.count(), func.count(func.distinct(view.c.user_id))).select_from(view)).one()
        for t, n in db.execute(select(E.type, func.count()).where(*w, E.type.in_(("click", "complete", "visit"))).group_by(E.type)): x[{"click": "taps", "complete": "completed", "visit": "stayed"}[t]] = n
    return sorted(({"from": a, "to": b, "fromName": names.get(a, a), "toName": names.get(b, b), "own": a == b, "promotions": len(x.pop("ids")), **x} for (a, b), x in out.items()), key=lambda r: -r["views"])

@router.get("/admin/brand-cross/report")
def report(days: int = Query(30, ge=1, le=90), a: M.User = Depends(MKT), db: Session = Depends(get_db)): return {"days": days, "rows": numbers(db, days)}

@router.get("/admin/brand-cross/report.csv")
def report_csv(days: int = Query(30, ge=1, le=90), a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from .csv_safe import row
    f = io.StringIO(); w = csv.writer(f); w.writerow(["shown by", "brand shown", "promotions", "views", "people", "taps", "completed", "stayed"])
    for x in numbers(db, days): w.writerow(row([x["fromName"], x["toName"], x["promotions"], x["views"], x["people"], x["taps"], x["completed"], x["stayed"]]))
    audit(db, a.handle, "brand_cross.report", f"{days} days"); db.commit()
    return Response(f.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=brands.csv"})
