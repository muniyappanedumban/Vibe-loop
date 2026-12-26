"""Affiliate commission payout rule (owner "all ok, go your recommend", relayed by vl1 22 Dec). features.affiliatePayout OFF; built by vl5.

Extends creator_affiliate (links, opens, the window) and the creator ledger (ledger.py, LoopVib Earn). Nothing here sends money out:
a commission becomes a line in the creator's LoopVib Earn ledger, and the existing payout path (its own switches, a live gateway,
the owner's yes) is the only way it ever leaves.
  Rate      admin % per shop category (shop_kinds id), else the affiliate % from creator_affiliate. Changes need a second finance person.
  When      a shop line that was delivered, whose buyer's last opened link for that product is the creator's link (inside the window),
            and whose return window has passed (the product's return days, 0 for no-return lines, else the admin default), with no
            open complaint on that part. Seller and buyer never earn on their own.
  Reversal  a refund processed on the payment, or the part came back: the credit is reversed by a minus line (never deleted).
  Hold      new credits start held unless the admin turns holdNew off; finance holds or releases one credit with a reason.
  Statement monthly per creator (IST months), for the creator and for finance.
Settling runs when finance presses "Settle now" (POST /admin/affiliate/payout/settle) and from jobs.py when the switch is on."""
import copy
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import ledger as L, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("affiliatePayout", False); META.setdefault("affiliatePayout", ("money", "vibeloop5", "money", ["creatorAffiliate"]))
router = APIRouter(tags=["affiliate-payout"])
NS = "aff_pay"; DAY = 86_400_000
DEFAULTS = {"categories": {}, "returnDays": 7, "holdNew": True}


def cfg(db: Session) -> dict:
    r = db.get(M.KV, (NS, "cfg")); return {**DEFAULTS, **(r.value if r and isinstance(r.value, dict) else {})}

def on(db: Session, u: M.User | None = None) -> bool:
    from .realtime import feature
    return feature(db, u, "affiliatePayout") is True

def _need(db: Session, u: M.User | None) -> None:
    if not on(db, u): raise HTTPException(404, "Not found")

def _pct(c: dict, base_pct: float, kind_id: str | None) -> float:
    v = c["categories"].get(kind_id or "") if kind_id else None
    return float(v) if v is not None else float(base_pct)

def _reason(b: dict) -> str:
    w = str(b.get("reason") or "").strip()
    if not 5 <= len(w) <= 300: raise HTTPException(422, "A reason (5–300 characters) is required")
    return w


# ---------------------------------------------------------------- settling
def _book(db: Session, creator_id: str, net: int, key: str) -> None:
    """The journal side (vl5 26 Dec: credits reached the creator ledger only): a marketing cost owed to the creator; a reversal undoes it."""
    from . import journal
    journal.post(db, "affiliate", [("creator_rewards", None, net), ("creator_payable", creator_id, -net)], idem=f"jr:{key}", ref=creator_id, memo="affiliate commission" if net > 0 else "affiliate commission reversed")

def settle(db: Session, now: int | None = None) -> dict:
    """Credit what is due and reverse what was refunded. Safe to run again: every line has its own idempotency key."""
    from .creator_affiliate import cfg as aff_cfg
    from .models_recon import Refund as RF
    from .models_shop import ShopItem as SI, ShopOrder as SO, ShopOrderLine as SL, ShopOrderPart as SP, ShopProblem as PB
    from .shop_opening import sending
    try: extra = max(0, int(sending(db).get("creatorDays") or 0))      # admin "When money is sent": creators' days after delivery, on top of the return window
    except Exception: extra = 0
    now = now or M.now_ms(); a, c = aff_cfg(db), cfg(db); win = int(a["windowDays"]) * DAY; out = {"credited": 0, "reversed": 0, "waiting": 0}
    links = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "aff_link"))}
    products = {v.get("product") for v in links.values()}
    if not products: return out
    rows = db.execute(select(SL, SP, SO).join(SP, SP.id == SL.part_id).join(SO, SO.id == SP.order_id)
                      .where(SL.product_id.in_(products), SP.state.in_(("delivered", "came_back")), SO.way != "outside").limit(5000)).all()
    for ln, part, o in rows:
        op = db.get(M.KV, ("aff_open", f"{o.buyer_id}:{ln.product_id}")); op = op.value if op else None
        link = links.get((op or {}).get("code") or "")
        if not link or link.get("paused") or not (op["at"] <= o.at <= op["at"] + win) or o.buyer_id in (link.get("by"), link.get("seller")): continue
        key = f"aff:{ln.id}"; done = db.scalar(select(L.LedgerEntry).where(L.LedgerEntry.idem == key))
        refunded = part.state == "came_back" or (o.pay_order_id and db.scalar(select(RF.id).where(RF.order_id == o.pay_order_id, RF.status == "processed").limit(1)))
        if done:
            if refunded and L._add(db, account="creator", creator_id=done.creator_id, kind="aff_reverse", order_id=done.order_id, gross=-done.gross, net=-done.net,
                                   status="available", idem=f"aff:rev:{ln.id}", note=f"Refund of affiliate line {ln.id}"[:200], available_at=now):
                out["reversed"] += 1; _book(db, done.creator_id, -done.net, f"aff:rev:{ln.id}")
            continue
        if refunded: continue
        item = db.get(SI, ln.product_id); days = 0 if ln.no_return else int((getattr(item, "return_days", None) if item else None) or c["returnDays"])
        open_case = db.scalar(select(PB.id).where(PB.part_id == part.id, PB.state.in_(("open", "staff"))).limit(1))
        if part.state_at + (days + extra) * DAY > now or open_case: out["waiting"] += 1; continue
        gross = int(ln.price) * int(ln.qty); net = round(gross * _pct(c, a["percent"], getattr(item, "kind_id", None)) / 100)
        if net <= 0: continue
        status = "held" if c["holdNew"] or L.held(db, link["by"]) else "available"
        if L._add(db, account="creator", creator_id=link["by"], kind="affiliate", order_id=o.pay_order_id, gross=gross, commission=0, net=net, status=status,
                  idem=key, note=f"Affiliate link {link.get('code', '')} · {ln.name}"[:200], available_at=now):
            out["credited"] += 1; _book(db, link["by"], net, key)
    db.commit(); return out

def settle_job(db: Session) -> dict | None:
    """For jobs.py: nothing at all while the switch is off for everybody."""
    return settle(db) if on(db, None) else None


# ---------------------------------------------------------------- finance
@router.get("/admin/affiliate/payout/settings")
def get_cfg(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    return {**cfg(db), "on": on(db, None)}

@router.put("/admin/affiliate/payout/settings")
def put_cfg(b: dict = Body(...), a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    new = copy.deepcopy(cfg(db))
    if "categories" in b:
        cats = b["categories"]
        if not isinstance(cats, dict) or len(cats) > 500: raise HTTPException(422, "categories: {category id: percent}")
        try: new["categories"] = {str(k)[:40]: float(v) for k, v in cats.items() if v is not None}
        except (TypeError, ValueError): raise HTTPException(422, "A percent is a number")
        if any(not 0 <= v <= 50 for v in new["categories"].values()): raise HTTPException(422, "A percent is between 0 and 50")
    if "returnDays" in b:
        if not isinstance(b["returnDays"], int) or not 0 <= b["returnDays"] <= 60: raise HTTPException(422, "Return days: 0 to 60")
        new["returnDays"] = b["returnDays"]
    if "holdNew" in b: new["holdNew"] = bool(b["holdNew"])
    if new == cfg(db): return new
    if (g := MC.gate(db, a, "policy", "affiliate.payout", new, 0, f"Affiliate payout rule: {len(new['categories'])} category rates, {new['returnDays']} return days", always=True)): return g
    r = kv_lock(db, NS, "cfg", {}); r.value = new; audit(db, a.handle, "affiliate.payout.settings", str(new)[:500]); db.commit(); return new

@router.post("/admin/affiliate/payout/settle")
def settle_now(a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    _need(db, None); r = settle(db); audit(db, a.handle, "affiliate.payout.settle", str(r)); db.commit(); return r

@router.post("/admin/affiliate/payout/credits/{eid}/{act}")
def hold_release(eid: str, act: str, b: dict = Body(...), a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    if act not in ("hold", "release"): raise HTTPException(404, "Not found")
    why = _reason(b); e = db.get(L.LedgerEntry, eid)
    if not e or e.kind != "affiliate": raise HTTPException(404, "No such credit")
    want, was = ("held", "available") if act == "hold" else ("available", "held")
    if e.status != was: raise HTTPException(409, f"This credit is {e.status}")
    if act == "release" and L.held(db, e.creator_id): raise HTTPException(409, "The creator's whole account is on hold")
    e.status = want; audit(db, a.handle, f"affiliate.payout.{act}", f"{eid}: {why}"); db.commit(); return {"id": eid, "status": want}

def _statement(db: Session, uid: str | None, month: str) -> dict:
    from .money_next import _month
    s, e = _month(month); E = L.LedgerEntry
    q = select(E).where(E.kind.in_(("affiliate", "aff_reverse")), E.at >= s, E.at < e)
    if uid: q = q.where(E.creator_id == uid)
    rows = db.scalars(q.order_by(E.at).limit(5000)).all()
    items = [{"id": x.id, "creatorId": x.creator_id, "kind": x.kind, "sale": x.gross, "commission": x.net, "status": x.status, "note": x.note, "at": x.at} for x in rows]
    return {"month": month, "items": items, "earned": sum(x.net for x in rows if x.kind == "affiliate"), "reversed": -sum(x.net for x in rows if x.kind == "aff_reverse"),
            "net": sum(x.net for x in rows), "held": sum(x.net for x in rows if x.status == "held"), "payout": "Paid out only through LoopVib Earn when payouts are on"}

@router.get("/admin/affiliate/payout/statement")
def admin_statement(month: str, creatorId: str | None = None, a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    return _statement(db, creatorId, month)


# ---------------------------------------------------------------- the creator
@router.get("/affiliate/statement")
def my_statement(month: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); return _statement(db, u.id, month)
