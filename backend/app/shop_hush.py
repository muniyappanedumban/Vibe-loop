"""Ordering inside a store's own Hush chat (owner, 27 Dec 2026: "the chat shop on LoopVib's own platform, not WhatsApp"). features.shopInHush under
`shop`, OFF; the admin opens it by place and a store can turn it off for itself (shop_admin.on), like every other part of the shop.

Nothing here is a second shop. The 1:1 chat with a store is only a door to the one Shop:
  * the chat knows the store: biz_shop.in_chat adds "store" when the other person runs an open store. The buyer's Shop chip then opens that store's own
    page, cart and pay page (routes_shop). The simple catalogue of the same business is not shown beside it, so a chat never shows two shops;
  * the store shares up to 10 of its products as one card to swipe, each card exactly as the buyer's own Shop list shows it (shop_view.Look.card):
        POST /conv/{cid}/shop/cards {productIds}
  * an order placed from the chat (POST /shop/orders with fromChat) is linked to it: a line naming the order goes into the chat, and its button opens the
    order's own page (ref.order, as every order message does), so the bill is never copied into the chat;
  * each step of a linked order is said in this same chat. shop_chat then opens no second chat for it;
  * the buyer's quick chips under the chat come with in_chat: shop now, my order, help. Help is the Shop's own RAJI help (shop_help, /shop/help/ask),
    which says where things are and hands money and safety questions to a person; nothing here answers by itself.
KV ("shopInHush", <order id>) {conv, store, buyer, at}: the chat an order came from. No table and no migration."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .ratelimit import write_limit
from .session_end import after_commit

router = APIRouter(tags=["shop-in-hush"])
PART, NS, MOST_CARDS = "shopInHush", "shopInHush", 10
SA.PARTS.setdefault(PART, ("Order in the store's chat", "Buyers open the store, pay and follow the order inside the store's Hush chat. Each step is said in that chat.", "Who takes the order"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("chat", "vibeloop-shop", "normal", [SA.MASTER]))
SAY = {"accepted": "{n}: the store said yes.", "packed": "{n}: packed.", "picked_up": "{n}: on the way.", "delivered": "{n}: delivered. The bill is on the order's page.",
       "refused": "{n}: the store can't take this order.", "cancelled": "{n}: cancelled.", "came_back": "{n}: it went back to the store."}
DRIVER = {"taken": "{n}: {a} brings it and goes to the store now.", "at_door": "{n}: {a} is at the door."}


def store_of(db: Session, owner_id: str) -> S.ShopStore | None:
    """The open store this person runs; with several, the oldest open one."""
    return db.scalar(select(S.ShopStore).where(S.ShopStore.owner_id == owner_id, S.ShopStore.state == "open").order_by(S.ShopStore.at, S.ShopStore.id).limit(1))

def _pair(c: M.Conv, uid: str) -> str | None:
    """The other person of a 1:1 chat that uid is in; None for groups and strangers to it."""
    ms = list(c.members or [])
    return next((x for x in ms if x != uid), None) if not c.group and len(ms) == 2 and uid in ms else None

def _open_order(db: Session, buyer_id: str, store_id: str) -> S.ShopOrder | None:
    return db.scalar(select(S.ShopOrder).join(S.ShopOrderPart, S.ShopOrderPart.order_id == S.ShopOrder.id)
                     .where(S.ShopOrder.buyer_id == buyer_id, S.ShopOrderPart.store_id == store_id, S.ShopOrderPart.state.notin_(S.OVER)).order_by(S.ShopOrder.at.desc()).limit(1))

def chat_store(db: Session, u: M.User, other: M.User) -> dict | None:
    """What a buyer's 1:1 chat with this store's owner shows of the store (biz_shop.in_chat). None: off here, or no open store."""
    s = store_of(db, other.id)
    if not s or not B.on(db, u, PART, s) or B.seller_gone(db, u, s): return None
    from . import shop_chat_order as CO
    chips = [{"id": "shop", "label": "Shop now"}]; parts = CO.parts_for(db, u, s)
    if o := _open_order(db, u.id, s.id):
        part = db.scalar(select(S.ShopOrderPart.id).where(S.ShopOrderPart.order_id == o.id, S.ShopOrderPart.store_id == s.id))
        chips.append({"id": "order", "label": "My order", "orderId": o.id, "partId": part})
    if B.on(db, u, "shopRaji"): chips.append({"id": "help", "label": "Help"})
    return {"id": s.id, "name": s.name, "chips": chips, **parts}      # cart, card, raji: chat ordering parts on for this buyer here (shop_chat_order)

def share_store(db: Session, u: M.User) -> str | None:
    """The store whose products this person may share as cards in a chat, else None."""
    s = store_of(db, u.id)
    return s.id if s and B.on(db, u, PART, s) else None


class CardsIn(BaseModel): productIds: list[str] = Field(min_length=1, max_length=MOST_CARDS)

@router.post("/conv/{cid}/shop/cards")
def share_cards(cid: str, b: CardsIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """The store sends some of its own products into the chat as one card to swipe. The cards show what this buyer would see in the Shop."""
    from .routes_chat import MsgIn, get_conv, send_into
    from .v2common import blocked_between
    c = get_conv(db, cid, u); other = _pair(c, u.id); s = store_of(db, u.id)
    if not other or not s or not B.on(db, u, PART, s): raise HTTPException(404, "Not available")
    buyer = db.get(M.User, other)
    if not buyer or buyer.suspended or blocked_between(db, u.id, buyer.id): raise HTTPException(404, "Not available")
    from .shop_chat_order import cards_for
    items = cards_for(db, buyer, s, list(dict.fromkeys(b.productIds)))
    if not items: raise HTTPException(404, "None of these products is on sale in your store")
    text = items[0]["name"] if len(items) == 1 else f"{len(items)} products from {s.name}"
    send_into(db, c, MsgIn(text=text[:200]), u, ref={"shopCards": {"store": s.id, "items": items}})
    db.commit(); return {"sent": len(items)}


def _fresh(ids: list[str], cid: str) -> None:
    from .lift_chat import _fresh as fresh
    fresh(ids, cid)

def _line(db: Session, c: M.Conv, by: M.User, text: str, ref: dict | None = None) -> None:
    from .routes_chat import add_message
    add_message(db, c, by, "system" if ref is None else "text", text, **({"ref": ref} if ref else {})); after_commit(db, _fresh, list(c.members or []), c.id)

def placed(db: Session, u: M.User, o: S.ShopOrder, cid: str) -> bool:
    """routes_shop.order, in the same transaction: link an order to the 1:1 chat it was placed from, and say it there. False: not linked (off, not that
    store's chat, or blocked); the order itself is never refused for it."""
    from . import shop_orders as OR
    from .v2common import blocked_between
    c = db.get(M.Conv, cid) if cid else None; other = _pair(c, u.id) if c else None
    if not other or blocked_between(db, u.id, other): return False
    s = next((x for p in OR.parts_of(db, o) if (x := db.get(S.ShopStore, p.store_id)) and x.owner_id == other), None)
    if not s or not B.on(db, u, PART, s): return False
    kv_put(db, NS, o.id, {"conv": c.id, "store": s.id, "buyer": u.id, "at": M.now_ms()})
    live = B.on(db, u, "shopChatCard", s)      # shop_chat_order: the line is drawn as the live order card
    _line(db, c, u, f"Order {o.number} placed · ₹{(o.total or 0) / 100:,.2f}", {"order": o.id, **({"shopOrder": o.id} if live else {})})
    return True

def linked(db: Session, o: S.ShopOrder, p: S.ShopOrderPart) -> M.Conv | None:
    """The chat this part's order came from, while the part is on for its store; else None and shop_chat does as before."""
    v = (db.get(M.KV, (NS, o.id)) or M.KV(value={})).value or {}
    if v.get("store") != p.store_id: return None
    c = db.get(M.Conv, v.get("conv") or ""); buyer = db.get(M.User, o.buyer_id); s = db.get(S.ShopStore, p.store_id)
    return c if c and buyer and s and _pair(c, buyer.id) == s.owner_id and B.on(db, buyer, PART, s) else None

def on_move(db: Session, o: S.ShopOrder, p: S.ShopOrderPart, frm: str, to: str) -> bool:
    """shop_chat.on_move asks first. True: said in the order's own 1:1 chat, so no second chat is opened."""
    c = linked(db, o, p)
    if not c: return False
    s = db.get(S.ShopStore, p.store_id); by = db.get(M.User, s.owner_id) if s else None
    why = (p.steps or [{}])[-1].get("why") if to in ("refused", "cancelled", "came_back") else None
    if by and (text := SAY.get(to)): _line(db, c, by, text.format(n=o.number) + (f" {why}" if why else ""))
    return True

def on_step(db: Session, j, old: str) -> bool:
    """shop_chat.on_step asks first: what only the delivery person's own steps say, in the order's 1:1 chat."""
    if j.work == "parcels" or j.state == old or j.state not in DRIVER: return False
    p = db.get(S.ShopOrderPart, j.order_ref); o = db.get(S.ShopOrder, p.order_id) if p else None; c = linked(db, o, p) if o else None
    if not c: return False
    w = db.get(M.User, j.driver_id) if j.driver_id else None; s = db.get(S.ShopStore, p.store_id); by = db.get(M.User, s.owner_id) if s else None
    if w and by: _line(db, c, by, DRIVER[j.state].format(n=o.number, a=(w.name or "Your driver").split(" ")[0]))
    return True
