"""Creator affiliate links (owner list L1495). features.creatorAffiliate OFF; staff with finance run it.

A seller lets a product of theirs be recommended. Another person makes a link for it; when a signed-in buyer opens the link and then
pays for that product inside the admin's window, that paid order counts for the link. Nothing here moves money: there is no payout,
no wallet credit and no change to an order. The statement shows what the admin's commission % would come to on real paid orders only
(test orders, refunds and unpaid orders never count), so the owner can decide the payout rule later.
  Fraud control: the seller cannot earn on their own product, a buyer cannot earn on their own purchase, one link per person per
  product, the last link a buyer opened wins, a per-day cap on new links, staff can pause a link, and paused links stop counting.
  Commission % and window days change only with a second finance person (maker-checker, always).
  GET /affiliate/products (mine)      POST /affiliate/products/{pid} {on}      seller opts a product in or out
  POST /affiliate/links {productId}        GET /affiliate/links (mine, with real numbers)      POST /affiliate/open {code}
  GET/PUT /admin/affiliate/settings        GET /admin/affiliate/links      POST /admin/affiliate/links/{code}/pause {paused, reason}
KV: "aff_cfg"/"v" settings · "aff_prod"/product id · "aff_link"/code · "aff_by"/user id -> [codes] · "aff_open"/"buyer:product" -> {code, at}."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from fastapi import Request
from .ratelimit import client_ip, enforce_write
from .realtime import feature
from .security import audit, current_user

BASE["features"].setdefault("creatorAffiliate", False)
META["creatorAffiliate"] = ("money", "vibeloop10", "high", [])
router = APIRouter()
DEFAULTS = {"percent": 5.0, "windowDays": 7, "linksPerDay": 20}
DAY = 86_400_000


def cfg(db: Session) -> dict:
    r = db.get(M.KV, ("aff_cfg", "v")); return {**DEFAULTS, **(r.value if r else {})}


def _on(db: Session, u: M.User | None):
    if feature(db, u, "creatorAffiliate") is not True: raise HTTPException(404, "Not available")


def _product(db: Session, pid: str) -> M.Product:
    p = db.get(M.Product, pid)
    if not p or not p.active or p.demo: raise HTTPException(404, "No such product")
    return p


def _counts(db: Session, link: dict, c: dict) -> dict:
    """Real numbers for one link: buyers whose last opened link for this product is this one, and their paid, real orders inside the window."""
    opens = [r for r in db.scalars(select(M.KV).where(M.KV.ns == "aff_open", M.KV.key.like(f"%:{link['product']}"))) if r.value.get("code") == link["code"]]
    orders, amount = 0, 0
    for r in opens:
        buyer = r.key.split(":")[0]
        if buyer in (link["by"], link["seller"]): continue
        q = select(M.Order).where(M.Order.user_id == buyer, M.Order.kind == "product", M.Order.ref_id == link["product"], M.Order.status == "paid",
                                  M.Order.test_mode.is_(False), M.Order.at >= r.value["at"], M.Order.at <= r.value["at"] + c["windowDays"] * DAY)
        for o in db.scalars(q): orders += 1; amount += o.amount
    return {"opens": len(opens), "paidOrders": orders, "paidAmount": amount, "commission": round(amount * float(c["percent"]) / 100), "percent": c["percent"],
            "payout": "none: payouts are not switched on, this is a statement only"}


class OnIn(BaseModel):
    on: bool


@router.post("/affiliate/products/{pid}")
def allow(pid: str, b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); p = _product(db, pid)
    if p.creator_id != u.id: raise HTTPException(403, "Only the seller can allow links for this product")
    kv_put(db, "aff_prod", p.id, {"on": b.on, "by": u.id, "at": M.now_ms()}); audit(db, u.handle, "affiliate.product", f"{p.id} on={b.on}"); db.commit()
    return {"productId": p.id, "on": b.on}


@router.get("/affiliate/products")
def my_products(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The seller's own products and whether each may be recommended."""
    _on(db, u); rows = db.scalars(select(M.Product).where(M.Product.creator_id == u.id, M.Product.active.is_(True), M.Product.demo.is_(False)).order_by(M.Product.at.desc()).limit(100)).all()
    return {"items": [{"id": p.id, "title": p.title, "price": p.price, "on": bool((r := db.get(M.KV, ("aff_prod", p.id))) and r.value.get("on"))} for p in rows]}


class LinkIn(BaseModel):
    productId: str = Field(min_length=1, max_length=40)


@router.post("/affiliate/links")
def make(b: LinkIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); enforce_write("assistant", u.id, client_ip(req)); p = _product(db, b.productId)
    ok = db.get(M.KV, ("aff_prod", p.id))
    if not ok or not ok.value.get("on"): raise HTTPException(403, "The seller has not allowed links for this product")
    if p.creator_id == u.id: raise HTTPException(400, "You can't make an affiliate link for your own product")
    mine = kv_lock(db, "aff_by", u.id, {"codes": []}); codes = list(mine.value.get("codes") or [])
    links = [r.value for c in codes if (r := db.get(M.KV, ("aff_link", c)))]
    if (old := next((x for x in links if x["product"] == p.id), None)): db.commit(); return {"code": old["code"], "productId": p.id, "existing": True}
    if sum(1 for x in links if x["at"] > M.now_ms() - DAY) >= int(cfg(db)["linksPerDay"]): raise HTTPException(429, "You have made the most links allowed for today")
    code = secrets.token_urlsafe(8)
    kv_put(db, "aff_link", code, {"code": code, "by": u.id, "product": p.id, "seller": p.creator_id, "at": M.now_ms(), "paused": False})
    mine.value = {"codes": [*codes, code]}; audit(db, u.handle, "affiliate.link", f"{code} {p.id}"); db.commit()
    return {"code": code, "productId": p.id, "existing": False}


@router.get("/affiliate/links")
def links(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, ("aff_by", u.id)); c = cfg(db)
    out = [{**x.value, **_counts(db, x.value, c)} for code in ((r.value if r else {}).get("codes") or []) if (x := db.get(M.KV, ("aff_link", code)))]
    return {"items": out, "percent": c["percent"], "windowDays": c["windowDays"]}


class OpenIn(BaseModel):
    code: str = Field(min_length=4, max_length=40)


@router.post("/affiliate/open")
def opened(b: OpenIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The buyer opened a link. Says which product to show; the last link opened for a product is the one that counts."""
    _on(db, u); enforce_write("assistant", u.id, client_ip(req)); r = db.get(M.KV, ("aff_link", b.code))
    if not r or r.value.get("paused"): raise HTTPException(404, "This link is not working")
    x = r.value
    if u.id not in (x["by"], x["seller"]): kv_put(db, "aff_open", f"{u.id}:{x['product']}", {"code": x["code"], "at": M.now_ms()}); db.commit()
    return {"productId": x["product"], "disclosure": "The person who shared this link may earn a commission if you buy."}


class CfgIn(BaseModel):
    percent: float = Field(ge=0, le=50)
    windowDays: int = Field(ge=1, le=90)
    linksPerDay: int = Field(ge=1, le=500)


@router.get("/admin/affiliate/settings")
def get_settings(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    return {**cfg(db), "on": bool(BASE["features"].get("creatorAffiliate")), "payouts": False}


@router.put("/admin/affiliate/settings")
def put_settings(b: CfgIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    now = cfg(db)
    if b.model_dump() == {k: now[k] for k in DEFAULTS}: return now
    if (g := MC.gate(db, a, "policy", "affiliate.settings", b.model_dump(), 0, f"Affiliate commission {b.percent:g}%, window {b.windowDays} days, {b.linksPerDay} links a day", always=True)): return g
    kv_put(db, "aff_cfg", "v", b.model_dump()); audit(db, a.handle, "affiliate.settings", str(b.model_dump())); db.commit(); return cfg(db)


@router.get("/admin/affiliate/links")
def all_links(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    c = cfg(db); rows = db.scalars(select(M.KV).where(M.KV.ns == "aff_link").limit(500)).all()
    return {"items": sorted(({**r.value, **_counts(db, r.value, c)} for r in rows), key=lambda x: -x["at"])}


class PauseIn(BaseModel):
    paused: bool
    reason: str = Field(min_length=5, max_length=300)


@router.post("/admin/affiliate/links/{code}/pause")
def pause(code: str, b: PauseIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("aff_link", code), with_for_update=True, populate_existing=True)
    if not r: raise HTTPException(404, "No such link")
    r.value = {**r.value, "paused": b.paused}; audit(db, a.handle, "affiliate.pause", f"{code} paused={b.paused} ({b.reason})"); db.commit()
    return r.value


def _register():
    from . import makerchecker as MC
    MC.register("affiliate.settings")(lambda db, p, ap: put_settings(CfgIn(**p), ap, db))
    MC.LOOK["affiliate.settings"] = "Affiliate settings: are the commission percent, the window in days and the links a day the ones asked for?"
_register()
