"""Growth for a business on LoopVib only (vibeloop4, 22 Dec 2026; owner: no third party). Each part has its own switch, all OFF, under loopvibBusiness:
  bizReferral    the owner writes an offer; a customer gets a code, a friend uses it once; the owner sees who brought whom and marks the reward
                 given by hand. Nothing pays, credits or discounts by itself.
  bizBuyers      the business's customers from its own shop orders (orders, delivered, last time, spent) with the owner's note and tags
  bizAutomation  up to 10 rules "when an order is accepted / delivered, or a friend joins by a code, send this Hush message". Sent from the
                 owner's account through open_dm + send_into (blocks, limits and every chat check); never SMS, e-mail or another app.
Creator affiliate links (creator_affiliate.py), lead forms and the lead welcome (lead_plus.py) already exist and are not built again.

  GET/PUT /org/referral   POST /org/referral/{uid}/given   POST /biz-referral/{oid}/code   POST /biz-referral/use/{code}
  GET /org/buyers?q=   PUT /org/buyers/{uid} {note, tags}   GET/PUT /org/automations
KV, no migration: bizref cfg:<org> / code:<code> / mine:<org>:<uid> / use:<org>:<uid>; bizcust <org>:<uid>; bizauto <org>; bizauto_q <id>."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .biz_extra import _org
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .security import audit, current_user

KEYS = ("bizReferral", "bizBuyers", "bizAutomation")
for _k in KEYS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("business", "vibeloop4", "normal", ["loopvibBusiness"]))
router = APIRouter(tags=["business"])
REF, CUST, AUTO, QUEUE = "bizref", "bizcust", "bizauto", "bizauto_q"
WHEN = Literal["order_accepted", "order_delivered", "referral_joined"]


def _v(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key)); return dict(r.value) if r else {}


def _person_on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "loopvibBusiness") or not feature(db, u, "bizReferral"): raise HTTPException(404, "Not available")


# ---------------------------------------------------------------- referral
class RefIn(BaseModel): on: bool = False; offer: str = Field("", max_length=200); reward: str = Field("", max_length=200)


@router.get("/org/referral")
def referral(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _org(db, u, "bizReferral"); rows = db.scalars(select(M.KV).where(M.KV.ns == REF, M.KV.key.startswith(f"use:{adv.id}:", autoescape=True)).limit(5000)).all()
    by: dict[str, dict] = {}
    for r in rows:
        b = by.setdefault(r.value["by"], {"joined": 0, "given": 0}); b["joined"] += 1; b["given"] += 1 if r.value.get("given") else 0
    from .leaving import gone_for
    names = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_(list(by)))).all() if not gone_for(u, x)} if by else {}
    by = {k: v for k, v in by.items() if k in names}      # somebody who left, is leaving or is suspended is not named
    return {**{"on": False, "offer": "", "reward": ""}, **_v(db, REF, f"cfg:{adv.id}"), "people": [{"id": k, "handle": names.get(k, ""), **v} for k, v in sorted(by.items(), key=lambda x: -x[1]["joined"])]}


@router.put("/org/referral")
def referral_put(b: RefIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _org(db, u, "bizReferral", write=True)
    if b.on and len(b.offer.strip()) < 3: raise HTTPException(422, "Write what the friend gets")
    kv_put(db, REF, f"cfg:{adv.id}", {"on": b.on, "offer": b.offer.strip(), "reward": b.reward.strip()}); audit(db, u.handle, "biz.referral", adv.id); db.commit()
    return referral(u, db)


@router.post("/org/referral/{uid}/given")
def referral_given(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The owner gave the reward for every friend this person brought so far (by hand, outside LoopVib's money)."""
    adv = _org(db, u, "bizReferral", write=True); n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == REF, M.KV.key.startswith(f"use:{adv.id}:", autoescape=True)).limit(5000)).all():
        if r.value.get("by") == uid and not r.value.get("given"): r.value = {**r.value, "given": True}; n += 1
    audit(db, u.handle, "biz.referral_given", f"{adv.id} {uid} {n}"); db.commit(); return referral(u, db)


@router.post("/biz-referral/{oid}/code")
def my_code(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _person_on(db, u); c = _v(db, REF, f"cfg:{oid}")
    if not c.get("on"): raise HTTPException(404, "This business has no friend offer now")
    if (m := _v(db, REF, f"mine:{oid}:{u.id}")): return {"code": m["code"], "offer": c["offer"]}
    code = secrets.token_hex(4).upper()
    kv_put(db, REF, f"code:{code}", {"oid": oid, "by": u.id}); kv_put(db, REF, f"mine:{oid}:{u.id}", {"code": code}); db.commit()
    return {"code": code, "offer": c["offer"]}


@router.post("/biz-referral/use/{code}")
def use_code(code: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _person_on(db, u); k = _v(db, REF, f"code:{code.strip().upper()[:12]}")
    if not k or not _v(db, REF, f"cfg:{k['oid']}").get("on"): raise HTTPException(404, "This code doesn't work")
    if k["by"] == u.id: raise HTTPException(409, "You can't use your own code")
    from .models_ads import Advertiser
    if (a := db.get(Advertiser, k["oid"])) and a.owner_id == u.id: raise HTTPException(409, "You can't use a code of your own business")
    if _v(db, REF, f"use:{k['oid']}:{u.id}"): raise HTTPException(409, "You already used a code for this business")
    kv_put(db, REF, f"use:{k['oid']}:{u.id}", {"by": k["by"], "at": M.now_ms()}); _queue(db, k["oid"], "referral_joined", u.id, f"ref:{u.id}"); db.commit()
    return {"offer": _v(db, REF, f"cfg:{k['oid']}")["offer"]}


# ---------------------------------------------------------------- customers
class CustIn(BaseModel): note: str = Field("", max_length=500); tags: list[str] = Field(default_factory=list, max_length=10)


@router.get("/org/buyers")
def customers(q: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _org(db, u, "bizBuyers")
    from . import models_shop as S
    P, O = S.ShopOrderPart, S.ShopOrder
    rows = db.execute(select(O.buyer_id, func.count(P.id), func.count(P.id).filter(P.state == "delivered"), func.max(P.state_at), func.coalesce(func.sum(P.total).filter(P.state == "delivered"), 0))
                      .join(O, O.id == P.order_id).where(P.seller_id == adv.owner_id).group_by(O.buyer_id).order_by(func.max(P.state_at).desc()).limit(1000)).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([r[0] for r in rows]))).all()} if rows else {}
    out = []
    for uid, n, done, last, spent in rows:
        x = users.get(uid); h = x.handle if x else ""; e = _v(db, CUST, f"{adv.id}:{uid}")
        if q and q.lower() not in h.lower() and not any(q.lower() in t.lower() for t in e.get("tags", [])): continue
        out.append({"id": uid, "handle": h, "orders": n, "delivered": done, "last": last, "spentPaise": int(spent), "note": e.get("note", ""), "tags": e.get("tags", [])})
    return {"items": out[:300]}


@router.put("/org/buyers/{uid}")
def customer_put(uid: str, b: CustIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _org(db, u, "bizBuyers", write=True)
    from . import models_shop as S
    if not db.scalar(select(S.ShopOrderPart.id).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(S.ShopOrderPart.seller_id == adv.owner_id, S.ShopOrder.buyer_id == uid).limit(1)):
        raise HTTPException(404, "Not a customer of yours")
    tags = sorted({" ".join(t.split())[:24] for t in b.tags if t.strip()})
    kv_put(db, CUST, f"{adv.id}:{uid}", {"note": b.note.strip(), "tags": tags, "owner": adv.owner_id}); db.commit(); return {"note": b.note.strip(), "tags": tags}


# ---------------------------------------------------------------- automation
class Rule(BaseModel): id: str = Field(pattern=r"^[a-z0-9]{2,12}$"); when: WHEN; text: str = Field(min_length=3, max_length=300); on: bool = True
class AutoIn(BaseModel): rules: list[Rule] = Field(default_factory=list, max_length=10)


@router.get("/org/automations")
def automations(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _org(db, u, "bizAutomation"); v = _v(db, AUTO, adv.id); return {"rules": v.get("rules", []), "sent": v.get("sent", 0)}


@router.put("/org/automations")
def automations_put(b: AutoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _org(db, u, "bizAutomation", write=True)
    if len({r.id for r in b.rules}) < len(b.rules): raise HTTPException(422, "Two rules have the same id")
    v = _v(db, AUTO, adv.id); kv_put(db, AUTO, adv.id, {**v, "rules": [r.model_dump() for r in b.rules], "owner": adv.owner_id}); audit(db, u.handle, "biz.automations", f"{adv.id} {len(b.rules)}"); db.commit()
    return automations(u, db)


def _queue(db: Session, oid: str, when: str, to: str, ref: str) -> None:
    for r in _v(db, AUTO, oid).get("rules", []):
        if r.get("on") and r["when"] == when: kv_put(db, QUEUE, f"{oid}:{r['id']}:{ref}", {"oid": oid, "to": to, "text": r["text"], "at": M.now_ms()})


def on_move(db: Session, o, p, frm: str, to: str) -> None:
    """shop_orders.ON_MOVE: only queues (in the same transaction); the loop sends after the order is saved."""
    if to not in ("accepted", "delivered"): return
    from .models_ads import Advertiser
    if (a := db.scalar(select(Advertiser).where(Advertiser.owner_id == p.seller_id))): _queue(db, a.id, f"order_{to}", o.buyer_id, f"{p.id}:{to}")


def send_due(db: Session) -> int:
    from .models_ads import Advertiser
    from .realtime import feature
    from .routes_chat import MsgIn, open_dm, send_into
    n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == QUEUE).limit(200)).all():
        v = dict(r.value); db.delete(r); db.commit()
        a = db.get(Advertiser, v["oid"]); owner = a and db.get(M.User, a.owner_id); who = db.get(M.User, v["to"])
        if not (owner and who and feature(db, owner, "loopvibBusiness") and feature(db, owner, "bizAutomation")): continue
        try: send_into(db, open_dm(db, owner, who), MsgIn(text=v["text"]), owner); n += 1
        except HTTPException: db.rollback(); continue
        s = _v(db, AUTO, a.id); kv_put(db, AUTO, a.id, {**s, "sent": s.get("sent", 0) + 1}); db.commit()
    return n


def loop(stop):
    from .db import SessionLocal
    while not stop.wait(60):
        try:
            with SessionLocal() as db: send_due(db)
        except Exception: pass


def _hook() -> None:
    from . import shop_orders
    if on_move not in shop_orders.ON_MOVE: shop_orders.ON_MOVE.append(on_move)


_hook()
