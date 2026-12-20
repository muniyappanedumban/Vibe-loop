"""Cart reminder (owner 19 Dec, item 10; shopCartRemind OFF): once for a cart that waits, only to a person who turned it on (shop_me OPT_IN).
After cartRemindH hours without a change (shop times, admin). A changed cart may be reminded once more; an order or an empty cart, never."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B
from .config_resolver import resolve
from .kvutil import kv_lock

MOST = 500

def sweep(db: Session, now: int | None = None) -> int:
    if resolve(db)["features"].get("shopCartRemind") is not True: return 0
    from .shop_me import wants
    now = now or M.now_ms(); end = now - (B.rule(db, "cartRemindH") or 6) * B.HOUR; L = S.ShopCartLine; n = 0
    rows = db.execute(select(L.user_id, func.max(L.at)).group_by(L.user_id).having(func.max(L.at) <= end, func.max(L.at) > end - 2 * B.DAY).limit(MOST)).all()
    for uid, last in rows:
        r = kv_lock(db, "shop_cart_remind", uid)
        if ((r.value or {}).get("for") or 0) >= last: continue
        u = db.get(M.User, uid); r.value = {"for": last, "at": now}
        if u and wants(db, u, "cartRemind"):
            B.tell(db, uid, "Your cart is waiting", "The things you chose are still in your cart.", "ShopCart", f"cart:{last}"); n += 1
    db.commit(); return n
