"""Three narrower ready staff roles for the Shop page (owner 27 Dec, spec 20; switch shopStaffRoles OFF): restaurants, other stores, drivers.
No second role system: they are custom roles (perms.py) given at the same place as the four ready ones (PUT /admin/shop/staff/{uid}), with the same places.
A right alone can't tell a restaurant from a clothes shop, so each role also has the desks it opens, the kinds of store and the kinds of booking it sees; shop_admin.Where
carries that to every desk, and the desks' own code stays as it is. OFF: the roles are not offered. Whoever has one keeps it, with its limits: turning the switch off never widens anything."""
import dataclasses
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

FLAG = "shopStaffRoles"
BASE["features"].setdefault(FLAG, False); META.setdefault(FLAG, ("core", "vibeloop6", "normal", ["shop"]))

@dataclasses.dataclass(frozen=True)
class Role:
    name: str; areas: tuple[str, ...]; desks: frozenset[str]; bookings: frozenset[str]
    food: bool | None = None      # True: only stores that cook; False: only the others; None: no stores to choose from
    @property
    def perms(self) -> list[str]: return sorted(f"{a}.{x}" for a in self.areas for x in ("read", "write"))

STORE = frozenset(("sellers", "products", "orders", "reviews"))      # each is asked by store: Where.sql narrows the list, store_of() the single row
ROLES = {"shop_restaurants": Role("Restaurant manager", ("shop_stores", "shop_help"), STORE | {"hygiene"}, frozenset(("food", "table")), True),
         "shop_vendors": Role("Store and vendor manager", ("shop_stores", "shop_help"), STORE, frozenset(("shop", "visit")), False),
         "shop_fleet": Role("Driver manager", ("shop_drivers", "shop_help"), frozenset(("drivers", "driver-help", "help-now", "late-parcels", "parcels", "couriers", "live-map", "lift-now", "lift-vehicles")), frozenset(("ride", "parcel", "post")))}

def role_of(db: Session, u: M.User) -> Role | None:
    r = db.get(M.KV, ("custom_role", f"user:{u.id}")) if u.role == "custom" else None; return ROLES.get((r.value or {}).get("name", "")) if r else None

def offered(db: Session) -> dict[str, str]:
    from .config_resolver import resolve
    return {k: r.name for k, r in ROLES.items()} if resolve(db, None, narrow=False)["features"].get(FLAG) is True else {}

def cooks(kind: str | None) -> bool:
    from .shop_orders import COOKS
    return bool(COOKS.search(kind or ""))

def store_of(db: Session, desk: str, rid: str):
    """The store a row of one of the STORE desks (or hygiene) is about."""
    from . import models_shop as S
    if desk == "reviews": r = db.get(M.Review, rid); i = db.get(S.ShopItem, r.target_id) if r else None; sid = i and i.store_id
    elif desk == "products": i = db.get(S.ShopItem, rid); sid = i and i.store_id
    elif desk == "orders": p = db.get(S.ShopOrderPart, rid); sid = p and p.store_id
    elif desk == "hygiene":
        from .shop_hygiene import CK
        k = db.get(M.KV, (CK, rid)); sid = k and (k.value or {}).get("store")
    else: sid = rid
    return db.get(S.ShopStore, sid) if sid else None
