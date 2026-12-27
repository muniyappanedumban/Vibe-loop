"""From a payment to the SAME thing it was for (REST_23 Z6): GET /me/orders/{id} says which page of the app shows it, and, where another
person still has to say yes, who. Paid and accepted stay two things. Only reads; the app keeps no list of its own.

Another part adds or replaces its kind:  order_open.SEE["lift_fee"] = fn(db, order) -> (route, params, waits) or None
waits: None | "store" | "driver" | "helper" | "creator"."""
from sqlalchemy.orm import Session
from . import models as M

def _to(route: str, key: str | None = None, at: str = "ref_id"):
    return lambda db, o: (route, {key: getattr(o, at)} if key and getattr(o, at) else {}, None)

SEE = {"subscription": _to("Subscription"), "membership": _to("Memberships"), "product": _to("ProductView", "id"), "tip": _to("CreatorProfile", "id"), "gift": _to("CreatorProfile", "id"),
       "coaching": _to("Coaching"), "booking": lambda db, o: ("ShopBookings" if (o.ref_id or "").startswith("sbk_") else "MeetingView", {"id": o.ref_id} if o.ref_id else {}, None), "ticket": _to("LiveRoom", "id"), "early": _to("PostDetail", "id"), "ad_topup": _to("BusinessBilling"),
       "brief": _to("Marketplace"), "rji": _to("RjiPlans"), "myday": _to("MyDay"), "edition_fee": _to("SpecialAccounts"), "join_fee": _to("JoinFee"), "join_second": _to("JoinFee"), "cater_fee": _to("StoreHome", "id"),
       "shop_order": _to("ShopOrder", "id"), "shop_fee": _to("ShopStoreMoney"), "shop_wallet": _to("ShopStoreMoney"), "shop_banner": _to("ShopMyBanners"), "lift_fee": _to("LiftMine")}


def see(db: Session, o: M.Order) -> dict | None:
    f = SEE.get(o.kind); r = f(db, o) if f else None
    return {"route": r[0], "params": r[1], "waits": r[2] if o.status == "paid" else None} if r else None
