"""Owner 19 Dec redesign (vibeloop10): one search also finds home helpers and the person's own shop orders.
features.searchMore OFF (admin + each person). Extends search_all's finders; nothing new is searched while it is off.
  helpers  open home-help, cook and guide stores the viewer may see (home_services' own rule), by name or town
  orders   the viewer's OWN shop orders, by order number; nobody else's order is ever read"""
from sqlalchemy import func, or_, select
from .config_resolver import BASE
from .feature_registry import META
from . import models as M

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


def orders(db, u, q: str, n: int) -> list:
    if not _on(db, u): return []
    from .models_shop import ShopOrder as O
    from .routes_search2 import esc
    rows = db.scalars(select(O).where(O.buyer_id == u.id, func.lower(O.number).like(f"%{esc(q)}%", escape="\\")).order_by(O.at.desc()).limit(n)).all()
    return [{"id": o.id, "number": o.number, "total": o.total, "at": o.at} for o in rows]
