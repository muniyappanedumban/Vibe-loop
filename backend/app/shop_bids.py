"""Live bids (D1 of the services list, 27 Dec; switch shopBids, OFF): a store sells one piece to the person who offers the most.

  GET  /shop/bids                              what runs in the shop, and mine
  GET  /shop/products/{pid}/bid                one thing: the price now, the next step, am I first
  POST /shop/products/{pid}/bid {most}         the most I would pay. LoopVib bids for me, one step at a time, never over it
  GET/PUT /shop/stores/{sid}/products/{pid}/bid {start, step, minutes, from?}   the store's side; PUT {} takes it back while nobody has bid
  Desk "Live bids" (Products): staff see what runs and can stop it.

A bid in the last seconds (bidMoreS, 15) gives everybody that many more. Nobody who works in the store may bid. What somebody would pay at most is told to no one, also not to the store
or staff. No money moves here: who wins may order the piece at that price for some hours (bidPayHours), in the normal cart; the pieces are not sold to others until then. Who wins
and doesn't order (bidUnpaidMost times in 90 days) can't bid for that long. With the switch off nothing is asked and the usual price counts.
KV shopbid {pid} {id, sid, start, step, from, until, state: open | won | unsold | unpaid | stopped, n, now, top, most, payBy, order}; shopbidin {pid}:{uid} {id, most, at, told}; shopbidno {uid} {at: [...]}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, near_base as N, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_ms
from .ratelimit import write_limit
from .security import audit, current_user

PART, NS, IN, NO = "shopBids", "shopbid", "shopbidin", "shopbidno"; WRITE = write_limit("shop"); router = APIRouter(tags=["shop-bids"]); I, O = S.ShopItem, S.ShopOrder
SA.PARTS.setdefault(PART, ("Live bids", "A store sells one piece to the person who offers the most. Nobody is charged by a bid. The winner orders it as usual.", "Who sells"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop14", "normal", [SA.MASTER]))
B.NUMBERS.update({"bidMoreS": (15, 5, 120, "Live bids: a late bid gives everybody so many more seconds"), "bidPayHours": (24, 1, 168, "Live bids: the winner has so many hours to order"),
                  "bidUnpaidMost": (2, 0, 20, "Live bids: won so many times in 90 days and not ordered, then no more bids (0: no limit)")})
LONG, QUIET, SHOWN = 90 * B.DAY, 10 * B.MIN, 7 * B.DAY


# ---------------------------------------------------------------- the rule of the price
def after(v: dict, uid: str, most: int, now: int, more_s: int) -> dict:
    """The lot after this person says the most they would pay. The first who named a price keeps it when two are the same."""
    need = v["start"] if v.get("top") is None else v["now"] + v["step"]
    if v.get("top") == uid:
        if most < v["most"]: raise HTTPException(409, "You are first. You can only go higher")
        return {**v, "most": most}      # going higher against oneself changes no price and gives no more time
    if most < need: raise HTTPException(409, f"The next bid is ₹{need / 100:,.0f}")
    if v.get("top") is None: v = {**v, "top": uid, "now": v["start"], "most": most}
    elif most > v["most"]: v = {**v, "top": uid, "now": min(most, v["most"] + v["step"]), "most": most}
    else: v = {**v, "now": min(v["most"], most + v["step"])}
    return {**v, "until": max(v["until"], now + more_s * 1000)}

def _again(v: dict, rows: dict[str, int]) -> dict:
    """The lot without somebody who left: the next one is first, and the price never goes up by it."""
    best = sorted(rows.items(), key=lambda r: -r[1])
    if not best: return {**v, "top": None, "now": None, "most": None, "n": 0}
    price = v["start"] if len(best) == 1 else min(best[0][1], best[1][1] + v["step"]); return {**v, "top": best[0][0], "most": best[0][1], "now": min(price, v["now"] or price), "n": len(best)}


# ---------------------------------------------------------------- what the price and the stock ask (shop_view.Look)
def _order(db: Session, v: dict) -> str | None: return db.scalar(select(O.pay_state).where(O.id == v["order"])) if v.get("order") else None
def held(db: Session, uid: str, pids) -> dict[str, int | None]:
    """Products that are kept for bidding: {id: the price this person won it for, or None: not for sale to them now}."""
    out = {}; now = M.now_ms()
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(list(pids)), M.KV.value["state"].as_string().in_(("open", "won")))) if pids else ():
        v = r.value
        if v["state"] == "open":
            if v["from"] <= now: out[r.key] = None
        elif (st := _order(db, v)) in (None, "failed") and now < v["payBy"]: out[r.key] = v["now"] if v["top"] == uid else None
        elif st == "waiting": out[r.key] = None      # the winner is on the pay page
    return out

def used(db: Session, uid: str, pid: str, order_id: str) -> None:
    """At an order: the winner has it. A second order at the same moment waits at the lock and finds it taken."""
    if not (r := db.get(M.KV, (NS, pid))) or r.value.get("state") != "won" or not SA.live(db, PART): return
    r = kv_lock(db, NS, pid); v = r.value
    if v.get("state") != "won" or v["top"] != uid: return
    if _order(db, v) not in (None, "failed"): raise HTTPException(409, "You have ordered this already")
    r.value = {**v, "order": order_id}


# ---------------------------------------------------------------- the end
def _tell(db: Session, uid: str | None, title: str, body: str, pid: str) -> None: B.tell(db, uid, title, body, "ShopProduct", pid)
def settle(db: Session, pid: str) -> None:
    """The time is over, or the winner's time to order is. The row is locked, so it happens once. The caller commits."""
    r = db.get(M.KV, (NS, pid)); now = M.now_ms()
    if not r or not _due(r.value, now): return
    r = kv_lock(db, NS, pid); v = r.value
    if not _due(v, now): return
    i, s = db.get(I, pid), db.get(S.ShopStore, v["sid"]); p = db.get(M.Product, pid); name = p.title if p else ""
    if v["state"] == "open":
        if not v.get("top"): r.value = {**v, "state": "unsold"}; _tell(db, s and s.owner_id, "Nobody offered a price", f"{name}: the bidding is over", pid); return
        if not i or i.state != "live" or not s or s.state not in ("open", "paused"): r.value = {**v, "state": "stopped"}; _tell(db, v["top"], "The bidding was stopped", f"{name}: it is not for sale now. You pay nothing", pid); return
        hours = B.rule(db, "bidPayHours", store=s); r.value = {**v, "state": "won", "payBy": now + hours * B.HOUR}
        _tell(db, v["top"], "It is yours", f"{name} for ₹{v['now'] / 100:,.0f}. Order it within {hours} hours", pid); _tell(db, s.owner_id, "The bidding is over", f"{name}: ₹{v['now'] / 100:,.0f}. The winner has {hours} hours to order", pid); return
    st = _order(db, v)
    if st == "waiting": return      # on the pay page: looked at again
    if st not in (None, "failed"): r.value = {**v, "state": "sold"}; return
    r.value = {**v, "state": "unpaid"}; n = kv_lock(db, NO, v["top"], {}); n.value = {"at": [*[a for a in (n.value or {}).get("at", []) if a > now - LONG], now]}
    _tell(db, v["top"], "Your time to order is over", f"{name} is for sale to others again", pid); _tell(db, s and s.owner_id, "The winner did not order", f"{name}: it is for sale at your usual price again", pid)
def _due(v: dict, now: int) -> bool: return v.get("state") == "open" and v["until"] <= now or v.get("state") == "won" and v["payBy"] <= now

def sweep(db: Session) -> int:
    """The clock (engines26.CLOCK): ends what is over, and lets go of old rows."""
    now = M.now_ms(); n = 0; st = M.KV.value["state"].as_string()
    if SA.live(db, PART):
        for state, when in (("open", "until"), ("won", "payBy")):
            for pid in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, st == state, kv_ms(when) <= now).limit(200))): settle(db, pid); db.commit(); n += 1
    for pid in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, st.not_in(("open", "won")), kv_ms("until") < now - LONG).limit(200))): _gone(db, pid); db.commit()
    return n
def _gone(db: Session, pid: str) -> None:
    db.execute(delete(M.KV).where(M.KV.ns == IN, M.KV.key.startswith(f"{pid}:", autoescape=True)), execution_options={"synchronize_session": False}); db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == pid), execution_options={"synchronize_session": False})

def erase(db: Session, uid: str) -> None:
    """Somebody leaves: their bids go, and the next one is first. The things of their own stores go with their bids."""
    for pid in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["sid"].as_string().in_(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid))))): _gone(db, pid)
    for k in sorted(db.scalars(select(M.KV.key).where(M.KV.ns == IN, M.KV.key.endswith(f":{uid}", autoescape=True)))):
        pid = k.rsplit(":", 1)[0]; r = kv_lock(db, NS, pid, {}); v = r.value; db.execute(delete(M.KV).where(M.KV.ns == IN, M.KV.key == k), execution_options={"synchronize_session": False})
        if not v: continue
        rows = {x.key.rsplit(":", 1)[1]: x.value["most"] for x in db.scalars(select(M.KV).where(M.KV.ns == IN, M.KV.key.startswith(f"{pid}:", autoescape=True)).order_by(kv_ms("at"), M.KV.key)) if x.value.get("id") == v["id"]}
        if v["state"] == "open": r.value = _again(v, rows) if v.get("top") == uid else {**v, "n": len(rows)}
        elif v.get("top") == uid: r.value = {**v, "top": None, "most": None, "state": "unpaid" if v["state"] == "won" else v["state"]}
    db.execute(delete(M.KV).where(M.KV.ns == NO, M.KV.key == uid), execution_options={"synchronize_session": False})


# ---------------------------------------------------------------- people
def _mine(db: Session, pid: str, uid: str, v: dict) -> dict: x = N.get(db, IN, f"{pid}:{uid}"); return x if x.get("id") == v.get("id") else {}
def _barred(db: Session, uid: str) -> bool:
    most = B.setting(db, "bidUnpaidMost"); return bool(most) and len([a for a in N.get(db, NO, uid).get("at", []) if a > M.now_ms() - LONG]) >= most

def show(db: Session, u: M.User, pid: str, s: S.ShopStore, v: dict | None = None) -> dict:
    v = N.get(db, NS, pid) if v is None else v; now = M.now_ms()
    if not v or v["state"] not in ("open", "won", "sold") and v["until"] < now - B.DAY or v["state"] == "sold" and v["payBy"] < now - B.DAY: return {"open": False, "now": now}
    m = _mine(db, pid, u.id, v); first = bool(v.get("top")) and v["top"] == u.id; ordered = _order(db, v) not in (None, "failed")
    return {"open": True, "state": "sold" if v["state"] == "won" and ordered else v["state"], "from": v["from"], "until": v["until"], "start": v["start"], "step": v["step"], "price": v.get("now"), "next": v["start"] if v.get("top") is None else v["now"] + v["step"], "people": v["n"],
            "mine": "first" if first else "out" if m else "none", "most": m.get("most"), "payBy": v.get("payBy") if first else None, "seller": B.role_in(db, u, s) is not None, "moreS": B.rule(db, "bidMoreS", store=s), "now": now, "again": 2 if v["state"] == "open" and v["until"] - now < 60_000 else 10}

def _open(db: Session, u: M.User, pid: str):
    from .shop_view import one
    x = one(db, u, pid[:40])
    if not x or not B.on(db, u, PART, x[2]): raise HTTPException(404, "Not available")
    return x

@router.get("/shop/bids")
def bids(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What runs now, the first to end first; and what I bid on, a week long."""
    from .shop_view import many
    B.need(db, u, PART); now = M.now_ms(); state = M.KV.value["state"].as_string()
    got = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, state == "open", kv_ms("until") > now).order_by(kv_ms("until"), M.KV.key).limit(100))}
    own = [k.rsplit(":", 1)[0] for k in db.scalars(select(M.KV.key).where(M.KV.ns == IN, M.KV.key.endswith(f":{u.id}", autoescape=True), kv_ms("at") > now - SHOWN).order_by(kv_ms("at").desc()).limit(50))]
    got |= {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_([p for p in own if p not in got])))}; items, mine = [], []
    for i, p, s in many(db, u, list(got)):
        if not B.on(db, u, PART, s): continue
        x = {"id": p.id, "name": p.title, "picture": (i.pictures or [p.preview_url or p.media_url])[0], "store": s.name, **show(db, u, p.id, s, got[p.id])}
        if x["open"]: (mine if x["mine"] != "none" else items if x["state"] == "open" else []).append(x)
    return {"items": items, "mine": mine, "now": now}

@router.get("/shop/products/{pid}/bid")
def look(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _, p, s = _open(db, u, pid); settle(db, p.id); db.commit(); return show(db, u, p.id, s)

class BidIn(BaseModel): most: int = Field(ge=100, le=10**9)
@router.post("/shop/products/{pid}/bid")
def bid(pid: str, b: BidIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    from .shop_cases import must_buy
    _, p, s = _open(db, u, pid); N.adult(u, "Bidding"); must_buy(db, u)
    if B.role_in(db, u, s) is not None: raise HTTPException(403, "Nobody who works in the store may bid on its things")
    if b.most % 100: raise HTTPException(422, "Whole rupees only")
    if _barred(db, u.id): raise HTTPException(403, "You won before and did not order. You can bid again later")
    if not N.get(db, NS, p.id): raise HTTPException(409, "There is no bidding on this now")
    r = kv_lock(db, NS, p.id); v = r.value; now = M.now_ms()
    if v.get("state") != "open" or v["until"] <= now: raise HTTPException(409, "The bidding is over")
    if v["from"] > now: raise HTTPException(409, "The bidding hasn't started yet")
    was = v.get("top"); new = after(v, u.id, b.most, now, B.rule(db, "bidMoreS", store=s)); m = _mine(db, p.id, u.id, v)
    r.value = {**new, "n": v["n"] + (0 if m else 1)}; mine = kv_lock(db, IN, f"{p.id}:{u.id}", {}); mine.value = {"id": v["id"], "most": max(b.most, m.get("most", 0)), "at": now}
    if was and was != new["top"]:
        o = kv_lock(db, IN, f"{p.id}:{was}", {})
        if o.value and o.value.get("told", 0) < now - QUIET: o.value = {**o.value, "told": now}; _tell(db, was, "Somebody offers more", f"{p.title}: ₹{new['now'] / 100:,.0f} now", p.id)
    db.commit(); return show(db, u, p.id, s)


# ---------------------------------------------------------------- the store
class LotIn(BaseModel):
    start: int | None = Field(None, ge=100, le=10**9); step: int = Field(1000, ge=100, le=10**8); minutes: int = Field(60, ge=5, le=7 * 1440); from_: int | None = Field(None, alias="from")

def _store_json(db: Session, u: M.User, s: S.ShopStore, pid: str) -> dict:
    v = N.get(db, NS, pid); return {"on": B.on(db, u, PART, s), "lot": {**{k: v.get(k) for k in ("start", "step", "from", "until", "state", "n", "payBy")}, "price": v.get("now"), "ordered": _order(db, v) not in (None, "failed")} if v else None, "moreS": B.rule(db, "bidMoreS", store=s), "hours": B.rule(db, "bidPayHours", store=s)}

@router.get("/shop/stores/{sid}/products/{pid}/bid")
def get_lot(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_shop_store import _own
    s = B.store_of(db, u, sid, "products"); _own(db, s, pid, False); settle(db, pid); db.commit(); return _store_json(db, u, s, pid)

@router.put("/shop/stores/{sid}/products/{pid}/bid")
def set_lot(sid: str, pid: str, b: LotIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from . import routes_shop_store as R, shop_stock as K
    s = R._may_sell(db, u, sid); i, p = R._own(db, s, pid); settle(db, pid); r = kv_lock(db, NS, pid, {}); v = r.value; now = M.now_ms(); runs = v.get("state") in ("open", "won") and _order(db, v) in (None, "failed", "waiting")
    if b.start is None:      # also with the switch off: what was begun can be taken back
        if v.get("state") == "open" and v.get("top"): raise HTTPException(409, "Somebody has bid already. It runs to its end")
        if v.get("state") == "open": r.value = {**v, "state": "stopped", "until": min(v["until"], now)}
        audit(db, u.handle, "shop.bid.stop", pid); db.commit(); return _store_json(db, u, s, pid)
    B.need(db, u, PART, s)
    if runs: raise HTTPException(409, "A bidding on this product is not finished yet")
    if i.state != "live" or s.state not in ("open", "paused"): raise HTTPException(409, "Only a product that people can see now")
    if i.combo or db.scalar(select(S.ShopVariant.id).where(S.ShopVariant.product_id == pid, S.ShopVariant.active.is_(True)).limit(1)): raise HTTPException(409, "Only one single thing: no sizes and no combo. Make a product of its own for it")
    if (k := K.rows(db, [(pid, "")]).get((pid, ""))) and k.on_hand - k.held < 1: raise HTTPException(409, "There is no piece left")
    if b.start % 100 or b.step % 100: raise HTTPException(422, "Whole rupees only")
    start = max(b.from_ or now, now)
    if start > now + 30 * B.DAY: raise HTTPException(422, "Start within 30 days")
    _gone_people(db, pid); r.value = {"id": M.nid("bid"), "sid": s.id, "start": b.start, "step": b.step, "from": start, "until": start + b.minutes * B.MIN, "state": "open", "n": 0, "now": None, "top": None, "most": None, "payBy": None, "order": None}
    audit(db, u.handle, "shop.bid.start", pid); db.commit(); return _store_json(db, u, s, pid)
def _gone_people(db: Session, pid: str) -> None: db.execute(delete(M.KV).where(M.KV.ns == IN, M.KV.key.startswith(f"{pid}:", autoescape=True)), execution_options={"synchronize_session": False})


# ---------------------------------------------------------------- staff
WORD = {"open": "running", "won": "won, not ordered yet", "sold": "ordered", "unsold": "nobody bid", "unpaid": "the winner did not order", "stopped": "stopped"}
@SA.desk("live-bids", "Live bids", area="shop_stores", group="Products", part=PART, by_place=False)
def desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    off = int(q.after) if q.after.isdigit() else 0; st = M.KV.value["state"].as_string(); w = [M.KV.ns == NS, st == "open" if q.tab != "over" else st != "open"]
    if q.q: w.append(M.Product.title.icontains(q.q, autoescape=True))
    rs = db.execute(select(M.KV, M.Product.title, S.ShopStore.name).join(M.Product, M.Product.id == M.KV.key).join(I, I.product_id == M.KV.key).join(S.ShopStore, S.ShopStore.id == I.store_id).where(*w).order_by(kv_ms("until").desc() if q.tab == "over" else kv_ms("until"), M.KV.key).offset(off).limit(q.limit + 1)).all()
    return {"tabs": [["", "Running"], ["over", "Over"]], "head": ["Product", "Store", "Price now", "People", "Ends", ""], "rows": [{"id": r.key, "cells": [t, n, f"₹{(r.value.get('now') or r.value['start']) / 100:,.0f}", r.value["n"], {"at": r.value["until"]}, WORD[r.value["state"]]]} for r, t, n in rs[:q.limit]], "next": str(off + q.limit) if len(rs) > q.limit else None,
            "note": "Nobody sees what a person would pay at most. The three numbers (more seconds, hours to order, wins not ordered) are in All times in one place."}
@SA.one("live-bids")
def desk_one(db: Session, a: M.User, rid: str) -> dict | None:
    v = N.get(db, NS, rid); p = db.get(M.Product, rid) if v else None
    if not p: return None
    s = db.get(S.ShopStore, v["sid"]); top = db.get(M.User, v["top"]) if v.get("top") else None
    return {"title": p.title, "tags": [WORD[v["state"]]], "place": {}, "facts": [["Store", "", s.name if s else ""], ["Starts at", "", f"₹{v['start'] / 100:,.0f}"], ["One step", "", f"₹{v['step'] / 100:,.0f}"], ["Price now", "", f"₹{(v.get('now') or v['start']) / 100:,.0f}"], ["People", "", v["n"]], ["First now", "", f"@{top.handle}" if top else "nobody"], ["Ends", "", {"at": v["until"]}]],
            "actions": [{"key": "stop", "name": "Stop the bidding"}] if v["state"] in ("open", "won") and not v.get("order") else []}
@SA.act("live-bids")
def desk_act(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    r = kv_lock(db, NS, rid, {}); v = r.value
    if v.get("state") not in ("open", "won") or v.get("order"): raise HTTPException(409, "This bidding is over")
    s = db.get(S.ShopStore, v["sid"]); name = db.get(M.Product, rid).title
    if a.id == v.get("top") or a.id in B.people_of(db, s): raise HTTPException(403, "Somebody else must decide about this")
    r.value = {**v, "state": "stopped", "until": min(v["until"], M.now_ms())}; _tell(db, s.owner_id, "The bidding was stopped", f"{name}: {reason}", rid); _tell(db, v.get("top"), "The bidding was stopped", f"{name}: you pay nothing", rid); return {"said": "Stopped. Nobody pays anything"}
