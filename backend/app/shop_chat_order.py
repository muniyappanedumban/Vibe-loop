"""Chat orders (vibeloop-shop, 27 Dec, all OFF): what comes after shopInHush (shop_hush.py) so a buyer can order from a store without leaving its Hush chat.
  shopChatCart  order inside the chat: a product card opens a sheet over the chat (size, how many, add to cart) and a bar shows this store's cart in
                that chat. The cart, the pay page and the order are the Shop's own (/shop/cart/lines, /shop/checkout, /shop/orders): nothing is copied.
  shopChatCard  the live order card: the order's line in the chat carries ref.shopOrder and is drawn as one card that follows each step.
                GET /conv/{cid}/shop/orders/{oid}: what that card shows, only to the two people of the chat the order came from.
  shopChatMenu  the store's menu on hello: when a buyer writes to a store, the store's greeting and some of its products come, once a day per buyer,
                only when the store turned it on (GET/PUT /shop/stores/{sid}/chat-menu).
  shopChatRaji  RAJI help in the chat: the buyer's question goes to the Shop's own RAJI help (/shop/help/ask, shopRaji) in a sheet only they see;
                money, safety and complaints go to a person there, as on the Help page.
Each part has its admin switch (Feature Center, admin Shop switches, place rules per store) and needs shopInHush.
KV ("shopChatMenu", <store id>) {on, greeting, products}; ("shopChatMenuSent", "<store id>:<buyer id>") the last time (ms). No table, no migration."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_hush as SH
from .config_resolver import BASE
from .db import get_db
from .security import current_user
from .feature_registry import META
from .kvutil import kv_put
from .ratelimit import write_limit

router = APIRouter(tags=["shop-chat-order"])
CART, CARD, MENU, RAJI = "shopChatCart", "shopChatCard", "shopChatMenu", "shopChatRaji"
for _k, _name, _what, _deps in (
        (CART, "Order inside the chat", "A product card in the store's chat opens a sheet over the chat: size, how many, add to cart. A bar shows the store's cart in that chat; paying is the Shop's own pay page.", [SH.PART]),
        (CARD, "Live order card in the chat", "An order placed from the store's chat is one card there that follows each step, with Track, Bill and Help.", [SH.PART]),
        (MENU, "Store's menu on hello", "When a buyer writes to a store, the store's greeting and some of its products arrive, once a day per buyer, only if the store turned it on.", [SH.PART]),
        (RAJI, "RAJI help in the chat", "The buyer asks RAJI about this order, price, stock or delivery in a sheet only they see. Money, safety and complaints go to a person.", [SH.PART, "shopRaji"])):
    SA.PARTS.setdefault(_k, (_name, _what, "Who takes the order"))
    BASE["features"].setdefault(_k, False); META.setdefault(_k, ("chat", "vibeloop-shop", "normal", _deps))
MENU_NS, SENT_NS, DAY, MOST = "shopChatMenu", "shopChatMenuSent", 86_400_000, 6
GREETING = "Hi! Welcome to {store}. Here are some of our products — tap one to order right here in this chat."
PATH = ("placed", "accepted", "packed", "picked_up", "delivered")
STEP_NAMES = {"placed": "Placed", "accepted": "Store said yes", "packed": "Packed", "picked_up": "On the way", "delivered": "Delivered",
              "refused": "Store can't take it", "cancelled": "Cancelled", "came_back": "Back at the store"}
KEEP = ("id", "name", "picture", "price", "was", "stock", "way", "reach", "storeOpen", "veg")


def cards_for(db: Session, buyer: M.User, s: S.ShopStore, ids: list[str] | None = None, most: int = SH.MOST_CARDS) -> list[dict]:
    """The store's products as this buyer would see them in the Shop, for a card to swipe. No ids: its best sellers that are on sale."""
    from . import shop_view as V
    if not ids:
        ids = list(db.scalars(select(S.ShopItem.product_id).where(S.ShopItem.store_id == s.id, S.ShopItem.state == "live")
                              .order_by(S.ShopItem.sold.desc(), S.ShopItem.product_id).limit(most * 2)))
    rows = [r for r in V.many(db, buyer, list(dict.fromkeys(ids))) if r[2].id == s.id][:most]
    if not rows: return []
    look = V.Look(db, buyer).load(rows); return [{k: x.get(k) for k in KEEP} for x in (look.card(*r) for r in rows)]


def parts_for(db: Session, u: M.User, s: S.ShopStore) -> dict:
    """What of chat ordering this buyer gets in this store's chat (shop_hush.chat_store adds it)."""
    return {"cart": B.on(db, u, CART, s), "card": B.on(db, u, CARD, s), "raji": B.on(db, u, RAJI, s) and B.on(db, u, "shopRaji")}


def _steps(p: S.ShopOrderPart) -> list[dict]:
    seen = {x.get("to"): x.get("at") for x in (p.steps or []) if isinstance(x, dict)}
    seen.setdefault("placed", p.at)
    if p.state in ("refused", "cancelled", "came_back"):
        done = [k for k in PATH if k in seen]
        return [{"key": k, "name": STEP_NAMES[k], "done": True, "at": seen[k]} for k in done] + [{"key": p.state, "name": STEP_NAMES[p.state], "done": True, "at": p.state_at, "end": True}]
    now = PATH.index(p.state) if p.state in PATH else 0
    return [{"key": k, "name": STEP_NAMES[k], "done": i <= now, "at": seen.get(k) if i <= now else None, "now": i == now} for i, k in enumerate(PATH)]


@router.get("/conv/{cid}/shop/orders/{oid}")
def order_card(cid: str, oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The live order card: only to the buyer and the store's owner, only for an order placed from this very chat."""
    from .routes_chat import get_conv
    c = get_conv(db, cid, u); v = (db.get(M.KV, (SH.NS, oid)) or M.KV(value={})).value or {}
    o = db.get(S.ShopOrder, oid); s = db.get(S.ShopStore, v.get("store") or "") if v else None
    if not o or not s or v.get("conv") != c.id or u.id not in (o.buyer_id, s.owner_id): raise HTTPException(404, "This order isn't in this chat")
    buyer = db.get(M.User, o.buyer_id)
    if not buyer or not B.on(db, buyer, CARD, s): raise HTTPException(404, "Not available")
    p = db.scalar(select(S.ShopOrderPart).where(S.ShopOrderPart.order_id == o.id, S.ShopOrderPart.store_id == s.id))
    if not p: raise HTTPException(404, "This order isn't in this chat")
    lines = list(db.scalars(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == p.id).order_by(S.ShopOrderLine.id)))
    return {"id": o.id, "number": o.number, "part": p.id, "store": {"id": s.id, "name": s.name}, "state": p.state, "total": p.total if p.total is not None else o.total,
            "items": [{"name": x.name, "variant": x.variant or None, "qty": x.qty, "price": x.price, "picture": x.picture} for x in lines[:12]], "more": max(0, len(lines) - 12),
            "steps": _steps(p), "buyer": u.id == o.buyer_id, "at": o.at}


class MenuIn(BaseModel):
    on: bool = False; greeting: str = Field(default="", max_length=300); products: list[str] = Field(default_factory=list, max_length=SH.MOST_CARDS)
    @field_validator("greeting")
    @classmethod
    def plain(cls, v): return " ".join(v.split())

def menu_of(db: Session, sid: str) -> dict:
    v = (db.get(M.KV, (MENU_NS, sid)) or M.KV(value={})).value or {}
    return {"on": v.get("on") is True, "greeting": v.get("greeting") or "", "products": list(v.get("products") or [])}

def _own_store(db: Session, sid: str, u: M.User) -> S.ShopStore:
    s = db.get(S.ShopStore, sid)
    if not s or s.owner_id != u.id or not B.on(db, u, MENU, s): raise HTTPException(404, "Not available")
    return s

@router.get("/shop/stores/{sid}/chat-menu")
def get_menu(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _own_store(db, sid, u); m = menu_of(db, s.id)
    return {**m, "shown": m["greeting"] or GREETING.format(store=s.name), "cards": cards_for(db, u, s, m["products"], MOST)}

@router.put("/shop/stores/{sid}/chat-menu")
def put_menu(sid: str, b: MenuIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    s = _own_store(db, sid, u)
    mine = set(db.scalars(select(S.ShopItem.product_id).where(S.ShopItem.store_id == s.id, S.ShopItem.product_id.in_(b.products or ["-"]))))
    if (bad := [x for x in b.products if x not in mine]): raise HTTPException(422, "Only your own store's products can be in the menu")
    kv_put(db, MENU_NS, s.id, {"on": b.on, "greeting": b.greeting, "products": list(dict.fromkeys(b.products))}); db.commit(); return get_menu(sid, u, db)


def after_message(db: Session, c: M.Conv, m: M.ChatMsg, sender: M.User) -> None:
    """From the send path, after a buyer's message is saved: the store's greeting and products, once a day per buyer. Never raises."""
    try:
        if c.group or len(c.members or []) != 2 or m.sender != sender.id or (m.meta or {}).get("auto") or m.send_at: return
        owner_id = next(i for i in c.members if i != sender.id); s = SH.store_of(db, owner_id)
        if not s or s.owner_id == sender.id or not B.on(db, sender, MENU, s) or B.seller_gone(db, sender, s): return
        cfg = menu_of(db, s.id)
        if not cfg["on"]: return
        from .v2common import blocked_between
        owner = db.get(M.User, owner_id)
        if not owner or owner.suspended or sender.suspended or blocked_between(db, owner.id, sender.id): return
        key = f"{s.id}:{sender.id}"; last = (db.get(M.KV, (SENT_NS, key)) or M.KV(value=0)).value or 0
        if M.now_ms() - int(last) < DAY: return
        items = cards_for(db, sender, s, cfg["products"], MOST)
        from .routes_chat import add_message, publish_msg
        with db.begin_nested():
            out = [add_message(db, c, owner, "text", (cfg["greeting"] or GREETING.format(store=s.name))[:300], meta={"auto": "shopMenu"})]
            if items: out.append(add_message(db, c, owner, "text", f"{len(items)} products from {s.name}"[:200], ref={"shopCards": {"store": s.id, "items": items}}, meta={"auto": "shopMenu"}))
            kv_put(db, SENT_NS, key, M.now_ms())
        db.commit()
        for r in out: publish_msg(db, c, r)
    except Exception:
        db.rollback(); __import__("logging").getLogger("vibeloop").exception("store chat menu failed")
