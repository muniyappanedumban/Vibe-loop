"""Chat orders (vibeloop-shop, 27 Dec, all OFF): what comes after shopInHush (shop_hush.py) so a buyer can order from a store without leaving its Hush chat.
  shopChatCart  order inside the chat: a product card opens a sheet over the chat (size, how many, add to cart) and a bar shows this store's cart in
                that chat. The cart, the pay page and the order are the Shop's own (/shop/cart/lines, /shop/checkout, /shop/orders): nothing is copied.
  shopChatCard  the live order card: the order's line in the chat (shop_hush.on_move, ref_now) is drawn as one card that follows each step.
  shopChatMenu  the store's menu on hello: when a buyer writes to a store, the store's greeting and some of its products come, once a day per buyer,
                only when the store turned it on (GET/PUT /shop/stores/{sid}/chat-menu).
  shopChatRaji  RAJI help in the chat: the buyer's question goes to the Shop's own RAJI help (/shop/help/ask, shopRaji) in a sheet only they see;
                money, safety and complaints go to a person there, as on the Help page.
Each part has its admin switch (Feature Center, admin Shop switches, place rules per store) and needs shopInHush.
KV ("shopChatMenu", <store id>) {owner, on, greeting, products}; ("shopChatMenuSent", "<store id>:<buyer id>") {at}. No table, no migration."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_hush as SH
from .config_resolver import BASE
from .db import get_db
from .security import current_user
from .feature_registry import META
from .kvutil import kv_lock, kv_put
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
GREETING = "Hi! Welcome to {store}. Here are some of our products. Tap one to see it."


def ids_for(db: Session, buyer: M.User, s: S.ShopStore, ids: list[str]) -> list[str]:
    """The chosen products that this buyer may see now; none chosen: what sold best."""
    from . import shop_view as V
    if not ids:
        ids = list(db.scalars(select(S.ShopItem.product_id).where(S.ShopItem.store_id == s.id, S.ShopItem.state == "live").order_by(S.ShopItem.sold.desc(), S.ShopItem.product_id).limit(MOST * 2)))
    return [r[0].product_id for r in V.many(db, buyer, list(dict.fromkeys(ids))) if r[2].id == s.id][:MOST]


def parts_for(db: Session, u: M.User, s: S.ShopStore) -> dict:
    """What of chat ordering this buyer gets in this store's chat (shop_hush.chat_store adds it)."""
    return {"cart": B.on(db, u, CART, s), "card": B.on(db, u, CARD, s), "raji": B.on(db, u, RAJI, s) and B.on(db, u, "shopRaji")}


class MenuIn(BaseModel):
    on: bool = False; greeting: str = Field(default="", max_length=300); products: list[str] = Field(default_factory=list, max_length=SH.MOST)
    @field_validator("greeting")
    @classmethod
    def plain(cls, v): return " ".join(v.split())

def menu_of(db: Session, sid: str) -> dict:
    v = (db.get(M.KV, (MENU_NS, sid)) or M.KV(value={})).value or {}
    return {"on": v.get("on") is True, "greeting": v.get("greeting") or "", "products": list(v.get("products") or [])}

def _own_store(db: Session, sid: str, u: M.User) -> S.ShopStore:
    s = db.get(S.ShopStore, sid)
    if not s or B.role_in(db, u, s) != "owner" or not B.on(db, u, MENU, s): raise HTTPException(404, "Not available")
    return s

@router.get("/shop/stores/{sid}/chat-menu")
def get_menu(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _own_store(db, sid, u); m = menu_of(db, s.id)
    return {**m, "shown": m["greeting"] or GREETING.format(store=s.name), "count": len(ids_for(db, u, s, m["products"]))}

@router.put("/shop/stores/{sid}/chat-menu")
def put_menu(sid: str, b: MenuIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    s = _own_store(db, sid, u)
    from .routes_meetings import check_words
    if b.greeting: check_words(b.greeting)      # it goes to many people: no links, phone numbers, scams or abuse
    mine = set(db.scalars(select(S.ShopItem.product_id).where(S.ShopItem.store_id == s.id, S.ShopItem.product_id.in_(b.products or ["-"]))))
    if any(x not in mine for x in b.products): raise HTTPException(422, "Only your own store's products can be in the menu")
    kv_put(db, MENU_NS, s.id, {"owner": s.owner_id, "on": b.on, "greeting": b.greeting, "products": list(dict.fromkeys(b.products))}); db.commit(); return get_menu(sid, u, db)


def after_message(db: Session, c: M.Conv, m: M.ChatMsg, sender: M.User) -> None:
    """From the send path, after a buyer's message is saved: the store's greeting and products, once a day per buyer. Never raises."""
    try:
        if c.group or len(c.members or []) != 2 or m.sender != sender.id or (m.meta or {}).get("auto") or m.send_at: return
        r = SH.room(db, c, sender); s = r[0] if r else None      # only a chat the buyer opened from the store
        if not s or s.owner_id == sender.id or s.state != "open" or not B.on(db, sender, MENU, s): return
        cfg = menu_of(db, s.id)
        if not cfg["on"]: return
        owner = db.get(M.User, s.owner_id)
        if not owner or owner.suspended or sender.suspended: return
        row = kv_lock(db, SENT_NS, f"{s.id}:{sender.id}")      # two messages at once: the second waits and finds the time
        if M.now_ms() - (row.value or {}).get("at", 0) < DAY: db.commit(); return
        ids = ids_for(db, sender, s, cfg["products"])
        from .routes_chat import add_message, publish_msg
        with db.begin_nested():
            hello = db.scalar(select(M.ChatMsg.id).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender == owner.id, M.ChatMsg.at >= m.at, M.ChatMsg.meta["auto"].as_string() == "greeting").limit(1))      # the business greeting (biz_tools) just came: only the products follow it
            out = [] if hello else [add_message(db, c, owner, "text", (cfg["greeting"] or GREETING.format(store=s.name))[:300], meta={"auto": "shopMenu"})]
            if ids: out.append(add_message(db, c, owner, "text", (f"{s.name}: " + ", ".join(db.scalars(select(M.Product.title).where(M.Product.id.in_(ids)))))[:500], ref={"type": "shop", "k": "row", "by": owner.id, "store": s.id, "ids": ids}, meta={"auto": "shopMenu"}))
            row.value = {"at": M.now_ms()}
        db.commit()
        for r in out: publish_msg(db, c, r)
    except Exception:
        db.rollback(); __import__("logging").getLogger("vibeloop").exception("store chat menu failed")


def erase(db: Session, uid: str) -> None:
    mine = list(db.scalars(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid)))
    db.execute(delete(M.KV).where(M.KV.ns == MENU_NS, M.KV.key.in_(mine)))
    for sid in mine: db.execute(delete(M.KV).where(M.KV.ns == SENT_NS, M.KV.key.startswith(sid + ":", autoescape=True)))
    db.execute(delete(M.KV).where(M.KV.ns == SENT_NS, M.KV.key.endswith(":" + uid, autoescape=True)))
