"""Where a store's buyers come from (owner 27 Dec; both switches under `shop`, OFF).
  leadDoors   "came from" on an order: one word of a closed list. The words of the lead forms (routes_leadforms.PLACES) are the same, so an order and a lead speak alike.
              POST /shop/stores/{sid}/door {door}                    a store or product was opened through a door. The FIRST one is kept 90 days, for this person and this store
              GET  /shop/orders/{oid}/door                           which stores of my order may ask me, once
              POST /shop/orders/{oid}/parts/{pid}/door {door|null}   my answer; null = rather not. Never asked again for that order
              GET  /shop/stores/{sid}/orders/{pid}/door              the store: the word on one order, nothing else
              PUT  /conv/{cid}/door {door}                           the buyer's app: this 1:1 chat with the store's owner was opened through a door (same first door, 90 days)
              GET  /conv/{cid}/door                                  the store's owner: the word of this chat's buyer with my store, or null
  growthView  GET  /shop/stores/{sid}/growth?days=                   buyers by door, the share that came by itself, signals. Part of the page "Grow my store"
Nothing outside LoopVib is read, no page visit is kept, only the word and the time. Not repeated by itself: a repeat order, the store's own people and test orders have no door.
Growth counts different buyers. Groups below the admin's number are hidden with small_groups, the one rule for small numbers; None means "not enough yet", never 0.
KV "shopdoor" <person>:<store> = {w, at} · KV "orderdoor" <person>:<order part> = {w, how: seen | said | no, at}. In the person's own copy (export_kv), and gone with them (shop_erase)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, small_groups as SG
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop-growth"]); WRITE = write_limit("shop"); O, P = S.ShopOrder, S.ShopOrderPart
DOORS, GROWTH, FIRST, ORDER = "leadDoors", "growthView", "shopdoor", "orderdoor"
Word = Literal["group", "post", "chat", "qr", "web", "company", "shop", "ad", "friend", "passed", "before", "other"]
ITSELF = ("shop", "friend", "passed", "before")      # nobody had to be brought: found in the shop, told by a friend, walked past, bought before
KEEP, ASK = 90 * B.DAY, 14 * B.DAY; OUT = ("cancelled", "refused", "came_back")
for _k, _v in {DOORS: ("Where buyers come from", "One word on an order: where the buyer found the store.", "Growth"), GROWTH: ("Growth of a store", "Where buyers come from and what changed, counted.", "Growth")}.items():
    SA.PARTS[_k] = _v; BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop15", "normal", [SA.MASTER]))
B.NUMBERS.update({"growthLeast": (20, 10, 500, "Growth of a store: how many buyers a group needs before its number is shown")})


def _key(uid: str, x: str) -> str: return f"{uid}:{x}"
def _keep(db: Session, ns: str, key: str, v: dict) -> None:
    if r := db.get(M.KV, (ns, key)): r.value = v
    else: db.add(M.KV(ns=ns, key=key, value=v))

class DoorIn(BaseModel): door: Word
@router.post("/shop/stores/{sid}/door")
def came(sid: str, b: DoorIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = db.get(S.ShopStore, sid)
    if not s or s.state not in ("open", "paused") or not (B.on(db, u, "shop", s) and B.on(db, u, DOORS, s)) or B.seller_gone(db, u, s): raise HTTPException(404, "Not found")
    if not B.role_in(db, u, s):      # the store's own people are no buyers
        r = kv_lock(db, FIRST, _key(u.id, sid))
        if (r.value or {}).get("at", 0) < M.now_ms() - KEEP: r.value = {"w": b.door, "at": M.now_ms()}; db.commit()
    return {"ok": True}

def _pair_in(db: Session, cid: str, u: M.User) -> tuple[str, list[S.ShopStore]]:
    """A 1:1 chat and the other person's open stores (none: not a store's chat)."""
    from .routes_chat import get_conv
    c = get_conv(db, cid, u); ms = list(c.members or [])
    if c.group or len(ms) != 2: raise HTTPException(404, "Not a store's chat")
    other = next(x for x in ms if x != u.id); ss = db.scalars(select(S.ShopStore).where(S.ShopStore.owner_id == other, S.ShopStore.state.in_(("open", "paused")))).all()
    return other, ss

@router.put("/conv/{cid}/door")
def chat_came(cid: str, b: DoorIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The buyer's app says how this 1:1 chat with a store's owner was opened (a post, a group, an ad, a friend...). The same first door, 90 days,
    as a store opened through a door: a later word changes nothing, and the next order takes it. The owner's own people are no buyers."""
    other, ss = _pair_in(db, cid, u); ss = [s for s in ss if B.on(db, u, "shop", s) and B.on(db, u, DOORS, s) and not B.seller_gone(db, u, s) and not B.role_in(db, u, s)]
    if not ss: raise HTTPException(404, "Not a store's chat")
    kept = 0
    for s in ss:
        r = kv_lock(db, FIRST, _key(u.id, s.id))
        if (r.value or {}).get("at", 0) < M.now_ms() - KEEP: r.value = {"w": b.door, "at": M.now_ms()}; kept += 1
    db.commit(); return {"kept": kept}

@router.get("/conv/{cid}/door")
def chat_from(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The store's owner: the word of this chat's other person with my store (the first door, while it stands), else null. Only the word."""
    from .routes_chat import get_conv
    c = get_conv(db, cid, u); ms = list(c.members or [])
    if c.group or len(ms) != 2: raise HTTPException(404, "Not a store's chat")
    other = next(x for x in ms if x != u.id); mine = [s for s in db.scalars(select(S.ShopStore).where(S.ShopStore.owner_id == u.id, S.ShopStore.state.in_(("open", "paused")))) if B.on(db, u, DOORS, s)]
    if not mine: raise HTTPException(404, "Not a store's chat")
    for s in mine:
        if (r := db.get(M.KV, (FIRST, _key(other, s.id)))) and r.value.get("at", 0) >= M.now_ms() - KEEP: return {"door": r.value["w"]}
    return {"door": None}

def brought(db: Session, u: M.User, owner: str, word: str) -> None:
    """Another part of LoopVib brought this person to somebody's store (word_link: a word under a post). Only when they run exactly one open store; in the caller's transaction."""
    ss = db.scalars(select(S.ShopStore).where(S.ShopStore.owner_id == owner, S.ShopStore.state == "open").limit(2)).all()
    if len(ss) != 1 or u.id == owner or not B.on(db, u, DOORS, ss[0]) or B.role_in(db, u, ss[0]): return
    r = kv_lock(db, FIRST, _key(u.id, ss[0].id))
    if (r.value or {}).get("at", 0) < M.now_ms() - KEEP: r.value = {"w": word, "at": M.now_ms()}

def ordered(db: Session, u: M.User, o: O, parts: list[tuple[P, S.ShopStore]]) -> None:
    """The first door goes onto the order while it is made (shop_orders.make). Read as it is then: a later door changes nothing."""
    if o.repeat_id or o.way == "outside": return
    for p, s in parts:
        if B.on(db, u, DOORS, s) and (r := db.get(M.KV, (FIRST, _key(u.id, s.id)))) and r.value["at"] >= M.now_ms() - KEEP: _keep(db, ORDER, _key(u.id, p.id), {"w": r.value["w"], "how": "seen", "at": M.now_ms()})

def _mine(db: Session, u: M.User, oid: str) -> O:
    o = db.get(O, oid)
    if not o or o.buyer_id != u.id: raise HTTPException(404, "Not found")
    return o
def _asks(db: Session, u: M.User, o: O) -> list[tuple[P, S.ShopStore]]:
    if o.way == "outside" or o.repeat_id or o.pay_state in ("waiting", "failed") or o.at < M.now_ms() - ASK: return []
    return [(p, s) for p, s in db.execute(select(P, S.ShopStore).join(S.ShopStore, S.ShopStore.id == P.store_id).where(P.order_id == o.id, P.state.not_in(OUT)).order_by(P.at, P.id)).all()
            if B.on(db, u, DOORS, s) and not B.role_in(db, u, s) and not db.get(M.KV, (ORDER, _key(u.id, p.id)))]

@router.get("/shop/orders/{oid}/door")
def ask(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return {"items": [{"part": p.id, "store": s.name} for p, s in _asks(db, u, _mine(db, u, oid))]}

class SaidIn(BaseModel): door: Word | None = None
@router.post("/shop/orders/{oid}/parts/{pid}/door")
def said(oid: str, pid: str, b: SaidIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if not any(p.id == pid for p, _ in _asks(db, u, _mine(db, u, oid))): raise HTTPException(404, "Not found")
    r = kv_lock(db, ORDER, _key(u.id, pid))
    if not r.value: r.value = {**({"w": b.door} if b.door else {}), "how": "said" if b.door else "no", "at": M.now_ms()}; db.commit()      # a second tap changes nothing
    return {"ok": True}

@router.get("/shop/stores/{sid}/orders/{pid}/door")
def on_order(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "orders"); row = db.execute(select(P, O.buyer_id).join(O, O.id == P.order_id).where(P.id == pid, P.store_id == s.id)).first()
    if not row or not B.on(db, u, DOORS, s): raise HTTPException(404, "Not found")
    r = db.get(M.KV, (ORDER, _key(row[1], pid))); return {"door": r.value.get("w") if r else None}


# ---------------------------------------------------------------- the growth page
def _buyers(db: Session, sid: str, a: int, b: int): return select(func.count(func.distinct(O.buyer_id))).select_from(P).join(O, O.id == P.order_id).where(*_counted(sid, a, b))
def _counted(sid: str, a: int, b: int) -> tuple: return (P.store_id == sid, P.state.not_in(OUT), O.way != "outside", O.pay_state.not_in(("waiting", "failed")), O.at >= a, O.at < b)

def by_door(db: Session, sid: str, a: int, b: int) -> dict[str, int]:
    """Different buyers for each word, each buyer once: the word of their first order in this time that has one."""
    word = M.KV.value["w"].as_string(); first: dict[str, str] = {}
    for who, w in db.execute(select(O.buyer_id, word).select_from(P).join(O, O.id == P.order_id).join(M.KV, (M.KV.ns == ORDER) & (M.KV.key == O.buyer_id + ":" + P.id)).where(*_counted(sid, a, b), word.is_not(None)).order_by(O.at, P.id)): first.setdefault(who, w)
    out: dict[str, int] = {}
    for w in first.values(): out[w] = out.get(w, 0) + 1
    return out

def leads(db: Session, uid: str, a: int, least: int) -> list[dict]:
    """The owner's own lead forms, by the place that brought the answer: the forms' own list, not a second one."""
    from .routes_leadforms import LeadForm as F, LeadPlacement as L, LeadResponse as R
    n = dict(db.execute(select(L.kind, func.count(R.id)).join(R, R.placement_id == L.id).join(F, F.id == R.form_id).where(F.owner_id == uid, R.at >= a, R.status.not_in(("invalid", "disputed"))).group_by(L.kind)).all())
    return _rows(SG.folded(n, least))
def _rows(n: dict[str, int]) -> list[dict]: return [{"door": w, "people": c} for w, c in sorted(n.items(), key=lambda x: (x[0] == "other", -x[1], x[0]))]

@router.get("/shop/stores/{sid}/growth")
def growth(sid: str, days: int = Query(30, ge=7, le=90), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, ("products", "accounts"))
    if not (B.on(db, u, "shop", s) and B.on(db, u, GROWTH, s)): raise HTTPException(404, "Not available")
    from .realtime import feature
    now = M.now_ms(); a, z = now - days * B.DAY, now - 2 * days * B.DAY; least = B.settings(db)["growthLeast"]; doors = by_door(db, s.id, a, now + 1)
    this, before = db.scalar(_buyers(db, s.id, a, now + 1)) or 0, db.scalar(_buyers(db, s.id, z, a)) or 0; own = sum(n for w, n in doors.items() if w in ITSELF); rest = sum(doors.values()) - own; signs: list[dict] = []
    if this >= least and before >= least:
        change = round((this - before) * 100 / before); signs.append({"key": "same" if abs(change) < 10 else "more" if change > 0 else "fewer", "percent": abs(change)})
    if this >= least:
        old = select(O.buyer_id).join(P, P.order_id == O.id).where(P.store_id == s.id, P.state == "delivered", O.at < a); back = db.scalar(_buyers(db, s.id, a, now + 1).where(O.buyer_id.in_(old))) or 0
        if back >= least and this - back >= least: signs.append({"key": "back", "percent": round(back * 100 / this)})
    shown = _rows(SG.folded(doors, least))
    if shown and shown[0]["door"] != "other" and (len(shown) == 1 or shown[1]["door"] == "other" or shown[0]["people"] > shown[1]["people"]): signs.append({"key": "top", "door": shown[0]["door"]})
    return {"days": days, "least": least, "buyers": SG.rounded(this) if this >= least else None, "doors": shown, "itself": round(own * 20 / (own + rest)) * 5 if own >= least and rest >= least else None, "signs": signs,
            "leads": leads(db, s.owner_id, a, least) if s.owner_id == u.id and feature(db, u, "leadForms") is True else [], "asks": B.on(db, u, DOORS, s)}


# ---------------------------------------------------------------- what is not needed any more
_next = [0]
def sweep(db: Session) -> None:
    """Once an hour: a first door is gone after 90 days. The word on an order stays with the order."""
    if M.now_ms() < _next[0]: return
    _next[0] = M.now_ms() + B.HOUR
    for r in db.scalars(select(M.KV).where(M.KV.ns == FIRST, M.KV.value["at"].as_float() < M.now_ms() - KEEP).limit(1000)): db.delete(r)
    db.commit()
def erase(db: Session, uid: str) -> None: db.execute(delete(M.KV).where(M.KV.ns.in_((FIRST, ORDER)), M.KV.key.startswith(uid + ":", autoescape=True)))
