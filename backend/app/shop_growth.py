"""The Shop's sales and growth tools (owner's growth spec 21 Dec, relayed by vibeloop1; vibeloop4 leads marketing). Everything is OFF, and every part
goes through the shop's own switches (SA.on: master, part, place, person). Already there and NOT built again: abandoned-cart reminders
(shop_cart_remind.py, shopCartRemind), coupons and offers (shop_pay.py, shopOffers), money reports (shop_reports.py), products of other stores (shop_links.py).

  shopFeed   GET  /shop/stores/{sid}/feed?format=json|csv        the store's live products as a product feed (price, stock, picture, link)
             feed_items(db, sid) is the hook for vibeloop4's creative manager (product ads pick from it, so an ad never shows a product that isn't live)
  shopFunnel GET  /shop/stores/{sid}/funnel?days=                 carts holding this store's products, carts left waiting, orders, delivered, cancelled
  shopSales  GET  /shop/stores/{sid}/sales?days=                  delivered sales by day, top products, buyers and repeat buyers
Numbers only from real records; what can't be known is None, never 0. No person's name or address leaves the store's own view.
LoopVib's own Shop only (owner 21 Dec: no third party): nothing is read from or sent to another shop."""
import csv
import io
from datetime import datetime, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop-growth"]); WRITE = write_limit("shop"); I, P, O, L = S.ShopItem, S.ShopOrderPart, S.ShopOrder, S.ShopOrderLine
PARTS = {"shopFeed": ("Product feed", "A store's live products as a feed for its ads.", "Growth"),
         "shopFunnel": ("Cart to order", "A store sees carts, carts left waiting and orders.", "Growth"),
         "shopSales": ("Sales numbers", "A store sees what sold, by day and by product, and returning buyers.", "Growth")}
for _k, _v in PARTS.items(): SA.PARTS[_k] = _v; BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop8", "normal", [SA.MASTER]))
B.NUMBERS.update({"funnelWaitH": (24, 1, 720, "Cart to order: hours a cart waits before it counts as left")})
DAY = 86_400_000


def _need(db: Session, u: M.User, part: str, sid: str, role) -> S.ShopStore:
    s = B.store_of(db, u, sid, role)
    if not (B.on(db, u, "shop", s) and B.on(db, u, part, s)): raise HTTPException(404, "Not available")
    return s
def _since(days: int) -> int: return M.now_ms() - days * DAY


# ---------------------------------------------------------------- product feed
def feed_items(db: Session, sid: str, limit: int = 5000) -> list[dict]:
    """Live, active products of one store with their counted stock (None: not counted). For vibeloop4's creative manager and the feed below."""
    rows = db.execute(select(I, M.Product).join(M.Product, M.Product.id == I.product_id).where(I.store_id == sid, I.state == "live", M.Product.active.is_(True)).order_by(I.at.desc()).limit(limit)).all()
    stock = dict(db.execute(select(S.ShopStock.product_id, func.sum(S.ShopStock.on_hand - S.ShopStock.held)).where(S.ShopStock.store_id == sid).group_by(S.ShopStock.product_id)).all())
    return [{"id": p.id, "title": p.title, "price": p.price, "currency": p.currency, "stock": max(0, int(stock[p.id])) if p.id in stock else None,
             "picture": p.media_url, "link": f"/shop/products/{p.id}", "kind": p.kind} for i, p in rows]

@router.get("/shop/stores/{sid}/feed")
def feed(sid: str, format: Literal["json", "csv"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _need(db, u, "shopFeed", sid, "products"); items = feed_items(db, s.id)
    if format == "json": return {"store": s.id, "items": items, "at": M.now_ms()}
    out = io.StringIO(); w = csv.writer(out); w.writerow(["id", "title", "price_rupees", "currency", "stock", "picture", "link"])
    for x in items: w.writerow([x["id"], _cell(x["title"]), f"{x['price'] / 100:.2f}", x["currency"], "" if x["stock"] is None else x["stock"], x["picture"] or "", x["link"]])
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="feed-{s.id}.csv"'})
def _cell(t: str) -> str: return "'" + t if t[:1] in ("=", "+", "-", "@") else t      # a spreadsheet never runs a product name as a formula


# ---------------------------------------------------------------- cart to order
@router.get("/shop/stores/{sid}/funnel")
def funnel(sid: str, days: int = Query(30, ge=1, le=365), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _need(db, u, "shopFunnel", sid, "accounts"); since, wait = _since(days), B.settings(db)["funnelWaitH"] * 3_600_000
    mine = select(I.product_id).where(I.store_id == s.id)
    carts = db.scalar(select(func.count(func.distinct(S.ShopCartLine.user_id))).where(S.ShopCartLine.product_id.in_(mine))) or 0
    left = db.scalar(select(func.count(func.distinct(S.ShopCartLine.user_id))).where(S.ShopCartLine.product_id.in_(mine), S.ShopCartLine.at < M.now_ms() - wait)) or 0
    n = dict(db.execute(select(P.state, func.count()).join(O, O.id == P.order_id).where(P.store_id == s.id, O.at >= since).group_by(P.state)).all())
    placed = sum(n.values()); done = n.get("delivered", 0)
    return {"days": days, "cartsNow": carts, "cartsWaiting": left, "orders": placed, "delivered": done, "cancelled": n.get("cancelled", 0) + n.get("refused", 0),
            "deliveredShare": round(done * 100 / placed) if placed else None, "note": "Carts are counted now; orders in the chosen days."}


# ---------------------------------------------------------------- sales
@router.get("/shop/stores/{sid}/sales")
def sales(sid: str, days: int = Query(30, ge=1, le=365), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _need(db, u, "shopSales", sid, "accounts"); since = _since(days); ok = (P.store_id == s.id, P.state == "delivered", P.state_at >= since)
    by_day: dict[str, list[int]] = {}
    for at, total in db.execute(select(P.state_at, P.total).where(*ok)):
        d = datetime.fromtimestamp(at / 1000, B.IST).date().isoformat(); x = by_day.setdefault(d, [0, 0]); x[0] += 1; x[1] += total or 0
    top = db.execute(select(L.product_id, func.max(L.name), func.sum(L.qty), func.sum(L.qty * L.price)).join(P, P.id == L.part_id).where(*ok).group_by(L.product_id).order_by(func.sum(L.qty * L.price).desc()).limit(10)).all()
    per = dict(db.execute(select(O.buyer_id, func.count(func.distinct(P.id))).join(O, O.id == P.order_id).where(*ok).group_by(O.buyer_id)).all())
    first = (datetime.now(B.IST) - timedelta(days=days - 1)).date()
    return {"days": days, "byDay": [{"day": (first + timedelta(days=i)).isoformat(), "orders": by_day.get((first + timedelta(days=i)).isoformat(), [0, 0])[0], "total": by_day.get((first + timedelta(days=i)).isoformat(), [0, 0])[1]} for i in range(days)],
            "total": sum(x[1] for x in by_day.values()), "orders": sum(x[0] for x in by_day.values()),
            "top": [{"productId": a, "name": b, "qty": int(c or 0), "total": int(d or 0)} for a, b, c, d in top], "buyers": len(per), "returning": sum(1 for x in per.values() if x > 1)}
