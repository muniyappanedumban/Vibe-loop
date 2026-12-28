"""Ordering inside a store's Hush chat (owner 27 Dec; shopInHush, OFF). The chat is THE 1:1 chat of a buyer and a store's owner (routes_shop.chat); the buyer opens it from the store, and only then is it a store's chat.

Nothing is sold here a second time: products and prices are read by shop_view for each reader, the cart is the shop's cart, address, payment and the order itself are the shop's checkout (every rule is asked again there).
  GET  /conv/{cid}/shop           whose store, open or not, what of it is in my cart, my last order there
  GET  /conv/{cid}/shop/products  what the store sells now ("Shop now"; for the store: what it can send)
  POST /conv/{cid}/shop/row       {ids}: the store sends some of its products as a row
A card keeps ids only and is made at each reading: how the order stands, what a product costs now. Each has plain words beside it for an app that doesn't know it, and for whoever may not see it (any more).
The live card itself is shopChatCard (shop_chat_order.py); while it is off the same message is a plain line.
One card for one order: its id is made from the order's part, and its steps move. It comes when the store sees the order, so never before a payment is confirmed."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_orders as OR, shop_view as V
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user
from .session_end import after_commit

router = APIRouter(tags=["shop"]); PART, KEY, MOST = "shopInHush", "_shop", 10
SA.PARTS.setdefault(PART, ("Order in the store's chat", "In its Hush chat a store shows products; the buyer puts them in the cart, orders and follows the order there.", "Ways to buy"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("chat", "vibeloop2", "normal", [SA.MASTER]))
GONE = {"type": "shop", "gone": True, "hue": 210}

def card_id(pid: str) -> str: return f"cmo_{pid}"[:40]
def mark(db: Session, c: M.Conv, u: M.User, s: S.ShopStore) -> None:
    """The buyer opened this chat from the store: from now on it is that store's chat (the last one, when somebody has two stores)."""
    v = {"store": s.id, "buyer": u.id}
    if B.on(db, u, PART, s) and (c.state or {}).get(KEY) != v: c.state = {**(c.state or {}), KEY: v}; db.flush()

def asked(db: Session, c: M.Conv, u: M.User, s: S.ShopStore, about: str | None) -> M.ChatMsg | None:
    """The buyer came from a product ("Order in the shop's chat", "Ask the shop"): that product is put into the chat as the buyer's own card, so there is something to order.
    Nothing twice in a row, nothing for an order id or another store's product, nothing while shopInHush is off. The caller commits and publishes."""
    if not about or not room(db, c, u): return None
    got = [r for r in V.many(db, u, [about]) if r[2].id == s.id]
    if not got: return None
    last = db.scalar(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False).order_by(M.ChatMsg.at.desc()).limit(1))      # noqa: E712
    if last and last.sender == u.id and (last.ref or {}).get("k") == "row" and (last.ref or {}).get("ids") == [about]: return None
    from .routes_chat import add_message
    text = f"{s.name}: {got[0][1].title}"      # made by the server from the catalogue, not typed: the spam check of typed messages does not apply; who may chat with whom was asked when the chat was opened
    return add_message(db, c, u, "text", text[:500], ref={"type": "shop", "k": "row", "by": u.id, "store": s.id, "ids": [about]})

def _sealed(db: Session, c: M.Conv, u: M.User) -> bool:
    from .realtime import feature
    from .routes_chat import conv_e2ee
    from .secret_chat import secret
    return bool(secret(c)) or (feature(db, u, "sealed") is True and conv_e2ee(db, c))      # these cards are made by the server, so they can't be sealed

def room(db: Session, c: M.Conv, u: M.User) -> tuple[S.ShopStore, M.User] | None:
    """(the store, its buyer) when this is a store's chat and both may use it now; else None."""
    x = (c.state or {}).get(KEY)
    if c.group or not isinstance(x, dict) or u.id not in (c.members or []): return None
    s, b = db.get(S.ShopStore, x.get("store")), db.get(M.User, x.get("buyer"))
    if not s or not b or b.suspended or s.owner_id == b.id or {s.owner_id, b.id} != set(c.members) or s.state not in ("open", "paused") or B.seller_gone(db, b, s): return None
    return (s, b) if B.on(db, b) and B.on(db, b, PART, s) and not _sealed(db, c, u) else None

def _last(db: Session, s: S.ShopStore, b: M.User, *more):
    return db.execute(select(S.ShopOrderPart.id, S.ShopOrderPart.order_id).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(S.ShopOrder.buyer_id == b.id, S.ShopOrderPart.store_id == s.id, S.ShopOrder.way == "loopvib", S.ShopOrder.pay_state.not_in(("waiting", "failed")), *more).order_by(S.ShopOrder.at.desc()).limit(1)).first()

def in_chat(db: Session, c: M.Conv, me: M.User) -> tuple[dict | None, str | None]:
    """For the bar under the chat (biz_shop.in_chat): (the store as its buyer sees it, None) or (None, the id of one's own store)."""
    r = room(db, c, me) if not c.group and KEY in (c.state or {}) else None
    if not r: return None, None
    s, b = r
    if me.id != b.id: return None, s.id
    from .shop_chat_order import parts_for
    chips = [{"id": "shop", "label": "Shop now"}]
    if p := _last(db, s, b, S.ShopOrderPart.state.not_in(S.OVER)): chips.append({"id": "order", "label": "My order", "orderId": p.order_id, "partId": p.id})
    if B.on(db, b, "shopRaji"): chips.append({"id": "help", "label": "Help"})
    return {"id": s.id, "name": s.name, "chips": chips, **parts_for(db, b, s)}, None

def told(db: Session, p: S.ShopOrderPart) -> bool:
    """This order is a card in the store's chat already: shop_chat then opens no second chat for it."""
    m = db.get(M.ChatMsg, card_id(p.id)); return bool(m and not m.deleted)

def _need(db: Session, cid: str, u: M.User) -> tuple[M.Conv, S.ShopStore, M.User]:
    from .routes_chat import get_conv
    c = get_conv(db, cid, u); r = room(db, c, u)
    if not r: raise HTTPException(404, "You can't order in this chat now")
    return c, *r

def _cards(db: Session, u: M.User, rows: list[tuple]) -> list[dict]:
    L = V.Look(db, u).load(rows); return [{**{k: x[k] for k in ("id", "name", "picture", "price", "was", "stock", "wait", "way", "storeOpen", "opensAt", "kind")}, "sizes": len(L.sizes(x["id"]))} for r in rows if (x := L.card(*r))]

# ---------------------------------------------------------------- the pages
@router.get("/conv/{cid}/shop")
def shop(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import shop_cart as C
    c, s, b = _need(db, cid, u); o = B.open_now(s); out = {"store": {"id": s.id, "name": s.name}, "side": "buyer" if u.id == b.id else "store", "open": o["open"], "opensAt": o["opensAt"], "cart": None}
    p = _last(db, s, b)
    out["order"] = {"order": p.order_id, "part": p.id} if p else None
    if u.id == b.id:
        ps = C.view(db, u)[0]["parts"]; mine = next((x for x in ps if x["store"]["id"] == s.id), None); ls = [x for x in (mine or {}).get("lines") or [] if not x["problem"]]; db.rollback()      # view() only counts; nothing of it is kept
        if ls: out["cart"] = {"count": sum(x["qty"] for x in ls), "total": sum(x["qty"] * (x["price"] or 0) for x in ls), "others": len(ps) > 1}
    return out

@router.get("/conv/{cid}/shop/products")
def products(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _, s, _b = _need(db, cid, u); rows = [tuple(r) for r in db.execute(V.base().where(S.ShopItem.store_id == s.id, *V.visible(u)).order_by(S.ShopItem.at.desc(), S.ShopItem.product_id).limit(40))]
    return {"items": _cards(db, u, rows)}

class RowIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=MOST)
@router.post("/conv/{cid}/shop/row")
def row(cid: str, b: RowIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .routes_chat import add_message, msg_json, publish_msg
    from .routes_trust import check_message
    c, s, who = _need(db, cid, u); ids = list(dict.fromkeys(b.ids))
    if u.id != s.owner_id: raise HTTPException(403, "Only the store sends its products")
    got = {r[0].product_id: r for r in V.many(db, who, ids) if r[2].id == s.id}
    if len(got) != len(ids): raise HTTPException(409, "One of these isn't sold any more")
    text = f"{s.name}: " + ", ".join(got[i][1].title for i in ids); check_message(db, u, c, text)
    m = add_message(db, c, u, "text", text[:500], ref={"type": "shop", "k": "row", "by": u.id, "store": s.id, "ids": ids}); db.commit(); publish_msg(db, c, m); return msg_json(db, m, u)

# ---------------------------------------------------------------- the cards
def ref_now(db: Session, r: dict, m: M.ChatMsg, me: M.User) -> dict:
    """A card as it stands now, for this reader. Sent on into another chat it is only its words."""
    c = db.get(M.Conv, m.conv_id); x = room(db, c, me) if c and r.get("by") == m.sender else None
    if not x or x[0].id != r.get("store"): return dict(GONE)
    s, b = x; head = {"type": "shop", "k": r.get("k"), "hue": 210, "store": {"id": s.id, "name": s.name}}
    if r.get("k") == "row":
        ids = [str(i) for i in (r.get("ids") or [])[:MOST]]; got = {t[0].product_id: t for t in V.many(db, me, ids) if t[2].id == s.id}; ps = _cards(db, me, [got[i] for i in ids if i in got])
        return {**head, "items": ps, "mine": me.id == s.owner_id} if ps else dict(GONE)
    p = db.get(S.ShopOrderPart, str(r.get("part") or "")); o = db.get(S.ShopOrder, p.order_id) if p and p.store_id == s.id else None
    if not o or o.buyer_id != b.id: return dict(GONE)
    if not B.on(db, b, "shopChatCard", s): return {"order": o.id, "hue": 210} if me.id == b.id else dict(GONE)      # the live card is off: the ordinary line, and the buyer's way to the order
    ls = db.scalars(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == p.id).order_by(S.ShopOrderLine.id)).all()      # both sides know the order already; no code, address, phone or driver on the card
    return {**head, "order": o.id, "part": p.id, "number": o.number, "total": p.total or 0, "state": p.state, "collect": p.service == "collect", "side": "buyer" if me.id == b.id else "store",
            "lines": [{"name": l.name, "variant": l.variant or None, "qty": l.qty} for l in ls[:6]], "more": max(0, len(ls) - 6), "steps": [{"state": t["to"], "at": t["at"]} for t in p.steps or []]}

def _send(cid: str, mid: str, kind: str) -> None:
    from .db import SessionLocal
    from .routes_chat import publish_msg
    with SessionLocal() as db:
        c, m = db.get(M.Conv, cid), db.get(M.ChatMsg, mid)
        if c and m and not m.deleted: publish_msg(db, c, m, kind)

def _pair(db: Session, a: M.User, b: M.User) -> M.Conv | None:
    from .routes_chat import mine, pair_key
    if c := db.scalar(select(M.Conv).where(M.Conv.pair_key == pair_key(a.id, b.id))): return c
    return next((c for c in db.scalars(select(M.Conv).where(M.Conv.group == False, mine(db, a), mine(db, a, b.id))) if sorted(c.members) == sorted([a.id, b.id])), None)      # noqa: E712  older chats have no key (routes_chat.open_dm)

def on_move(db: Session, o: S.ShopOrder, p: S.ShopOrderPart, frm: str, to: str) -> None:
    """shop_orders.ON_MOVE, in the same transaction: the card comes with the order, then only its steps move."""
    m = db.get(M.ChatMsg, card_id(p.id))
    if m: after_commit(db, _send, m.conv_id, m.id, "message.updated"); return
    if to != "placed" or o.way != "loopvib": return
    try:
        with db.begin_nested(): cid = _card(db, o, p)
    except Exception: OR.log.exception("no chat card for order part %s", p.id); return      # an order or a confirmed payment never waits for its card
    if cid: after_commit(db, _send, cid, card_id(p.id), "message.new")

def _card(db: Session, o: S.ShopOrder, p: S.ShopOrderPart) -> str | None:
    from .routes_chat import add_message
    s, b = db.get(S.ShopStore, p.store_id), db.get(M.User, o.buyer_id)
    if not s or not b or not B.on(db, b, PART, s): return None
    owner = db.get(M.User, s.owner_id); c = _pair(db, b, owner) if owner else None; x = room(db, c, b) if c else None
    if not x or x[0].id != s.id: return None
    add_message(db, c, b, "text", f"Order {o.number}: {s.name}"[:120], id=card_id(p.id), ref={"type": "shop", "k": "order", "by": b.id, "store": s.id, "part": p.id, "silent": True})      # silent: the store has its own notice of a new order
    return c.id

OR.ON_MOVE.append(on_move)
