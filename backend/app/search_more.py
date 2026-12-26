"""Owner 19 Dec redesign (vibeloop10): one search also finds home helpers and the person's own shop orders; since 26 Dec what the Shop sells, its stores and (on the phone) the app's own parts.
features.searchMore OFF (admin + each person). Extends search_all's finders; nothing new is searched while it is off.
  helpers  open home-help, cook and guide stores the viewer may see (home_services' own rule), by name or town
  items    things on sale in the Shop, through the Shop's own conditions and with its own card (the price of now); only while the Shop is open to the viewer
  stores   open stores by name or town, the same conditions; helpers are the kind above
  orders   the viewer's OWN shop orders, by order number; nobody else's order is ever read"""
from sqlalchemy import func, or_, select
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("searchMore", False); META["searchMore"] = ("search", "vibeloop10", "low", ["unifiedSearch"])


def _on(db, u) -> bool:
    from .realtime import feature
    return feature(db, u, "searchMore") is True


def helpers(db, u, q: str, n: int) -> list:
    if not _on(db, u): return []
    from . import home_services as H, models_shop as S
    from .routes_search2 import esc
    from .leaving import away_sql
    sides = [k for k, p in H.PART.items() if H._may(db, u, p)]
    if not sides: return []
    like = f"%{esc(q)}%"; T = S.ShopStore
    rows = db.scalars(select(T).where(T.kind.in_(sides), T.state == "open", T.owner_id != u.id, away_sql(T.owner_id, u.id),
                                      or_(func.lower(T.name).like(like, escape="\\"), func.lower(func.coalesce(T.town, "")).like(like, escape="\\"))).limit(n * 3)).all()
    from .search_all import _authors_ok
    ok = _authors_ok(db, u, {s.owner_id for s in rows})
    return [{"id": s.id, "name": s.name, "side": s.kind, "town": s.town, "picture": s.logo} for s in rows if s.owner_id in ok and H.mine(s)["on"]][:n]


def _shop(db, u) -> bool:
    from .feature_center import may
    return _on(db, u) and bool(may(db, u, "shop"))


def items(db, u, q: str, n: int) -> list:
    if not _shop(db, u): return []
    from . import models as M, routes_shop as R, shop_view as V
    from .search_all import _first
    I = V.I; ws = R.words(q)
    if not ws: return []
    rows = [tuple(r) for r in db.execute(V.base().where(*V.visible(u), *(I.find.like(f"%{w}%", escape="\\") for w in ws)).order_by(*_first(db, u, M.Product.title, q, I.sold.desc(), I.at.desc()), I.product_id).limit(n))]
    if not rows: return []
    return [{"id": c["id"], "name": c["name"], "price": c["price"], "store": c["store"]["name"], "picture": c["picture"]} for c in R._cards(db, R._look(db, u)[0], rows)]


def stores(db, u, q: str, n: int) -> list:
    if not _shop(db, u): return []
    from . import home_services as H, models as M, shop_view as V
    from .routes_search2 import esc
    from .search_all import FLT, _first
    near = (func.upper(V.ST.state_code) == u.state.upper(),) if FLT.get().get("mystate") else ()
    T = V.ST; like = f"%{esc(q)}%"
    rows = db.scalars(select(T).join(M.User, M.User.id == T.owner_id).where(*V.visible(u)[2:], *near, func.coalesce(T.kind, "").not_in(tuple(H.PART)), or_(func.lower(T.name).like(like, escape="\\"), func.lower(func.coalesce(T.town, "")).like(like, escape="\\")))
                      .order_by(*_first(db, u, T.name, q, T.name), T.id).limit(n)).all()
    return [{"id": s.id, "name": s.name, "town": s.town, "picture": s.logo} for s in rows]


def orders(db, u, q: str, n: int) -> list:
    if not _on(db, u): return []
    from .models_shop import ShopOrder as O
    from .routes_search2 import esc
    rows = db.scalars(select(O).where(O.buyer_id == u.id, func.lower(O.number).like(f"%{esc(q)}%", escape="\\")).order_by(O.at.desc()).limit(n)).all()
    return [{"id": o.id, "number": o.number, "total": o.total, "at": o.at} for o in rows]
