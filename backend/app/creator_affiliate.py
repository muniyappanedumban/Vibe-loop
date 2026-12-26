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
KV: "aff_cfg"/"v" settings · "aff_prod"/product id · "aff_link"/code · "aff_by"/user id -> [codes] · "aff_of"/product id -> the last 100 people with a link · "aff_open"/"buyer:product" -> {code, at}."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, cast, func, select, true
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
BASE["features"].setdefault("affiliateUpiDirect", False); META["affiliateUpiDirect"] = ("money", "vibeloop9", "high", ["creatorAffiliate"])
router = APIRouter()
DEFAULTS = {"percent": 5.0, "windowDays": 7, "linksPerDay": 20}
DAY = 86_400_000


def cfg(db: Session) -> dict:
    r = db.get(M.KV, ("aff_cfg", "v")); return {**DEFAULTS, **(r.value if r else {})}


def _on(db: Session, u: M.User | None):
    from .shop_base import on as shop_on
    if feature(db, u, "creatorAffiliate") is not True and not shop_on(db, u, "shopCreators"): raise HTTPException(404, "Not available")      # the shop's creators use the same links


def _product(db: Session, pid: str) -> M.Product:
    p = db.get(M.Product, pid)
    if not p or not p.active or p.demo: raise HTTPException(404, "No such product")
    return p


def _counts(db: Session, link: dict, c: dict, span: tuple[int, int] | None = None) -> dict:
    """Real numbers for one link: buyers whose last opened link for this product is this one, and their paid, real orders inside the window.
    span: only orders made between these two moments. Starts from the orders of this product, never from everybody who opened it."""
    from .models_shop import ShopOrder as SO, ShopOrderLine as SL, ShopOrderPart as SP, ShopProblem as PB
    K = M.KV; T0 = cast(K.value["at"].as_string(), BigInteger); own = (link["by"], link["seller"]); pid = link["product"]; win = c["windowDays"] * DAY; orders, amount = 0, 0
    here = lambda who, at: (K.ns == "aff_open") & (K.key == who + f":{pid}") & (K.value["code"].as_string() == link["code"]) & (T0 <= at) & (at <= T0 + win) & ((at >= span[0]) & (at < span[1]) if span else true())      # noqa: E731
    q = select(func.count(), func.coalesce(func.sum(M.Order.amount), 0)).join(K, here(M.Order.user_id, M.Order.at)).where(M.Order.kind == "product", M.Order.ref_id == pid, M.Order.status == "paid", M.Order.test_mode.is_(False), M.Order.user_id.not_in(own))
    n, a = db.execute(q).one(); orders += n; amount += int(a)
    back = select(PB.id).where(PB.part_id == SP.id, PB.state.in_(("open", "staff", "agreed"))).exists()      # reported and not decided for the store: not counted
    q = select(func.count(func.distinct(SP.id)), func.coalesce(func.sum(SL.price * SL.qty), 0)).select_from(SL).join(SP, SP.id == SL.part_id).join(SO, SO.id == SP.order_id).join(K, here(SO.buyer_id, SO.at)).where(SL.product_id == pid, SP.state == "delivered", SO.way != "outside", SO.buyer_id.not_in(own), ~back)
    n, a = db.execute(q).one(); orders += n; amount += int(a)
    return {"opens": int(link.get("opens") or 0), "paidOrders": orders, "paidAmount": amount, "commission": round(amount * float(c["percent"]) / 100), "percent": c["percent"],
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
    _on(db, u); enforce_write("assistant", u.id, client_ip(req), db, u); p = _product(db, b.productId)
    ok = db.get(M.KV, ("aff_prod", p.id))
    if not ok or not ok.value.get("on"): raise HTTPException(403, "The seller has not allowed links for this product")
    if p.creator_id == u.id: raise HTTPException(400, "You can't make an affiliate link for your own product")
    mine = kv_lock(db, "aff_by", u.id, {"codes": []}); codes = list(mine.value.get("codes") or [])
    links = [r.value for c in codes if (r := db.get(M.KV, ("aff_link", c)))]
    if (old := next((x for x in links if x["product"] == p.id), None)): db.commit(); return {"code": old["code"], "productId": p.id, "existing": True}
    if sum(1 for x in links if x["at"] > M.now_ms() - DAY) >= int(cfg(db)["linksPerDay"]): raise HTTPException(429, "You have made the most links allowed for today")
    code = secrets.token_urlsafe(8)
    kv_put(db, "aff_link", code, {"code": code, "by": u.id, "product": p.id, "seller": p.creator_id, "at": M.now_ms(), "paused": False})
    by = kv_lock(db, "aff_of", p.id, {"by": []}); by.value = {"by": [u.id, *(x for x in by.value.get("by") or [] if x != u.id)][:100]}      # who shows this product: read by "Seen in"
    mine.value = {"codes": [*codes, code]}; audit(db, u.handle, "affiliate.link", f"{code} {p.id}"); db.commit()
    return {"code": code, "productId": p.id, "existing": False}


@router.get("/affiliate/links")
def links(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, ("aff_by", u.id)); c = cfg(db)
    out = [{**x.value, "title": (p.title if (p := db.get(M.Product, x.value["product"])) else None), **_counts(db, x.value, c), **({"sellerNotedPaid": int(pd.value.get("paid") or 0)} if (pd := db.get(M.KV, ("aff_paid", code))) else {})} for code in ((r.value if r else {}).get("codes") or []) if (x := db.get(M.KV, ("aff_link", code)))]
    return {"items": out, "percent": c["percent"], "windowDays": c["windowDays"]}


def note_open(db: Session, u: M.User, link: dict) -> None:
    """The last link a buyer opened for a product counts. The numbers of people stand on the links themselves, so reading them never counts everybody again. The caller commits."""
    if u.id in (link["by"], link["seller"]): return
    r = kv_lock(db, "aff_open", f"{u.id}:{link['product']}", {}); was = r.value.get("code"); r.value = {"code": link["code"], "at": M.now_ms()}
    for code, n in sorted(((was, -1), (link["code"], 1))) if was and was != link["code"] else () if was else ((link["code"], 1),):      # always in the same order: two buyers never wait for each other
        x = kv_lock(db, "aff_link", code, {}); x.value = {**x.value, "opens": max(0, int(x.value.get("opens") or 0) + n)}


class OpenIn(BaseModel):
    code: str = Field(min_length=4, max_length=40)


@router.post("/affiliate/open")
def opened(b: OpenIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The buyer opened a link. Says which product to show; the last link opened for a product is the one that counts."""
    _on(db, u); enforce_write("assistant", u.id, client_ip(req), db, u); r = db.get(M.KV, ("aff_link", b.code))
    if not r or r.value.get("paused"): raise HTTPException(404, "This link is not working")
    x = r.value
    note_open(db, u, x); db.commit()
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


# Idea 11 (owner yes 21 Dec via vibeloop1, features.affiliateUpiDirect, OFF; admin + per person): the seller pays the creator's
# commission straight from their own UPI app to the creator's own UPI ID. LoopVib holds no money, takes no cut, checks no payment:
# it shows what the statement above comes to and keeps what each side typed.
#   PUT /affiliate/upi {upiId}           creator: my UPI ID (empty takes it away)
#   GET /affiliate/owed                  seller: each link on my products, the commission, what I noted as paid, and a UPI link to pay
#   POST /affiliate/owed/{code}/paid {amount, utr}   seller notes a payment made in their UPI app
# KV "aff_upi"/uid {upiId} · "aff_paid"/code {paid, log}
import re  # noqa: E402
from urllib.parse import quote, urlencode  # noqa: E402
VPA, UTR = re.compile(r"^[a-zA-Z0-9.\-_]{2,256}@[a-zA-Z]{2,64}$"), re.compile(r"^[0-9]{12}$")

def _direct(db: Session, u: M.User):
    _on(db, u)
    if feature(db, u, "affiliateUpiDirect") is not True: raise HTTPException(404, "Not available")

class UpiIn(BaseModel):
    upiId: str = Field("", max_length=320)

@router.get("/affiliate/upi")
def upi_of_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _direct(db, u); r = db.get(M.KV, ("aff_upi", u.id)); return {"upiId": str((r.value or {}).get("upiId") or "") if r else ""}

@router.put("/affiliate/upi")
def my_upi(b: UpiIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _direct(db, u); v = b.upiId.strip()
    if v and not VPA.match(v): raise HTTPException(400, "That isn't a UPI ID")
    kv_put(db, "aff_upi", u.id, {"upiId": v}); audit(db, u.handle, "affiliate.upi", "set" if v else "removed"); db.commit(); return {"upiId": v}

@router.get("/affiliate/owed")
def owed(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    _direct(db, u); c = cfg(db); out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == "aff_link", M.KV.value["seller"].as_string() == u.id).limit(500)):
        x = r.value; n = _counts(db, x, c); pd = db.get(M.KV, ("aff_paid", x["code"])); paid = int((pd.value or {}).get("paid") or 0) if pd else 0
        who = db.get(M.User, x["by"])
        if who and gone_for(None, who): continue      # a creator who is leaving is not shown
        up = db.get(M.KV, ("aff_upi", x["by"])); vpa = (up.value or {}).get("upiId") if up else ""; left = max(0, n["commission"] - paid)
        pay = "upi://pay?" + urlencode({"pa": vpa, "pn": who.name if who else "", "am": f"{left / 100:.2f}", "cu": "INR", "tn": "Promote link " + x["code"]}, quote_via=quote) if vpa and left else None
        out.append({"code": x["code"], "creator": who.handle if who else None, "product": x["product"], "commission": n["commission"], "paid": paid, "left": left, "upiId": vpa or None, "pay": pay})
    return {"items": out, "note": "You pay the creator from your own UPI app. LoopVib holds no money and does not check the payment."}

class PaidIn(BaseModel):
    amount: int = Field(gt=0, le=10_000_000_00)
    utr: str = Field("", max_length=12)

@router.post("/affiliate/owed/{code}/paid")
def note_paid(code: str, b: PaidIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _direct(db, u); r = db.get(M.KV, ("aff_link", code))
    if not r or r.value.get("seller") != u.id: raise HTTPException(404, "No such link")
    if b.utr and not UTR.match(b.utr): raise HTTPException(400, "The UTR is the 12 digits your UPI app shows")
    p = kv_lock(db, "aff_paid", code, {"paid": 0, "log": []}); v = p.value
    p.value = {"paid": int(v.get("paid") or 0) + b.amount, "log": [*(v.get("log") or [])[-49:], {"amount": b.amount, "utr": b.utr, "at": M.now_ms()}]}
    audit(db, u.handle, "affiliate.paid_noted", f"{code} {b.amount}"); db.commit(); return {"paid": p.value["paid"]}


def _register():
    from . import makerchecker as MC
    MC.register("affiliate.settings")(lambda db, p, ap: put_settings(CfgIn(**p), ap, db))
    MC.LOOK["affiliate.settings"] = "Affiliate settings: are the commission percent, the window in days and the links a day the ones asked for?"
_register()
