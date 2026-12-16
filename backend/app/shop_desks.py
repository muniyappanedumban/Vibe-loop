"""Desks of the shop's base in the admin (shop_admin.py checks rights, places, reasons and writes the history): products, kinds, orders, numbers."""
import re
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_orders as OR
from .kvutil import kv_lock

I, ST, O, P = S.ShopItem, S.ShopStore, S.ShopOrder, S.ShopOrderPart

def _place(q: SA.Ask, w: list) -> list:
    if (f := q.where.sql(ST.state_code, ST.district)) is not None: w.append(f)
    if q.state: w.append(ST.state_code == q.state)
    if q.district: w.append(ST.district == q.district)
    return w
def _page(rows: list, q: SA.Ask, off: int) -> str | None: return str(off + q.limit) if len(rows) > q.limit else None
def _off(q: SA.Ask) -> int: return int(q.after) if q.after.isdigit() else 0
def _rs(n: int | None) -> str: return "not set" if n is None else f"₹{n / 100:,.2f}"


# ---------------------------------------------------------------- products
@SA.desk("products", "Products", area="shop_stores")
def products(db: Session, a: M.User, q: SA.Ask) -> dict:
    tab = q.tab or "waiting"; off = _off(q); w = _place(q, [I.state == tab, *(I.find.contains(x, autoescape=True) for x in q.q.lower().split()[:6])])
    rows = db.execute(select(I, M.Product, ST).join(M.Product, M.Product.id == I.product_id).join(ST, ST.id == I.store_id).where(*w).order_by(I.updated_at if tab == "waiting" else I.updated_at.desc(), I.product_id).offset(off).limit(q.limit + 1)).all()
    return {"tabs": [{"key": k, "name": n} for k, n in (("waiting", "To check"), ("live", "In the shop"), ("blocked", "Blocked"), ("refused", "Refused"))], "head": ["Product", "Store", "Price", "Link to", "Sent"],
            "rows": [{"id": i.product_id, "cells": [p.title, s.name, _rs(p.price or None), i.source_host or "", {"at": i.updated_at}], "on": i.state == "live"} for i, p, s in rows[:q.limit]], "next": _page(rows, q, off)}

@SA.one("products")
def product(db: Session, a: M.User, rid: str) -> dict | None:
    i = db.get(I, rid); p = db.get(M.Product, rid) if i else None; s = db.get(ST, i.store_id) if i else None; k = db.get(S.ShopKind, i.kind_id) if i and i.kind_id else None
    if not i: return None
    acts = {"waiting": [("yes", "Yes, show it in the shop"), ("no", "No, send it back")], "live": [("block", "Block it")], "hidden": [("block", "Block it")], "refused": [("yes", "Yes, show it in the shop"), ("block", "Block it")], "blocked": [("free", "Let the store change it again")], "draft": []}[i.state]
    return {"title": p.title, "tags": [i.state, *(["18+"] if i.age18 else []), *(["No return"] if i.no_return else [])], "place": {"state": s.state_code, "district": s.district}, "pictures": i.pictures, "facts": [["Store", "", s.name], ["Kind", "", k.name if k else "not set"], ["Price", "GST inside" if i.gst_included else "GST comes on top", _rs(p.price or None)], ["Printed price (MRP)", "", _rs(i.was)],
            ["GST", "", "not set" if i.gst_bps is None else f"{i.gst_bps / 100:g}%"], ["Words", "", p.desc[:1000]], ["Opens another page", "", i.url or "no"], ["Reason last time", "", i.reason or ""]], "actions": [{"key": x, "name": n} for x, n in acts]}

@SA.act("products")
def product_do(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    i = db.get(I, rid, with_for_update=True, populate_existing=True); p = db.get(M.Product, rid); s = db.get(ST, i.store_id); to = {"yes": "live", "no": "refused", "block": "blocked", "free": "draft"}[action]
    i.state, i.reason, p.active = to, "" if action in ("yes", "free") else reason[:300], to == "live"
    say = {"yes": "Your product is in the shop", "no": "Your product was not accepted", "block": "Your product was blocked", "free": "You can change your product again"}[action]
    for uid in B.people_of(db, s, "products"): B.tell(db, uid, say, p.title + (f": {reason}" if i.reason else ""), "ShopStoreProducts", s.id)
    return {"said": {"yes": "It is in the shop", "no": "Sent back", "block": "Blocked", "free": "The store can change it"}[action]}

@SA.tile
def waiting(db: Session, a: M.User, w: SA.Where) -> dict:
    f = w.sql(ST.state_code, ST.district); n = db.scalar(select(func.count()).select_from(I).join(ST, ST.id == I.store_id).where(I.state == "waiting", *([f] if f is not None else []))); return {"name": "Products to check", "value": n, "note": "", "desk": "products"}


# ---------------------------------------------------------------- the tree of kinds
KIND = re.compile(r"^[a-z0-9]+(?:[.-][a-z0-9]+)*$")
def _kinds(db: Session) -> list[S.ShopKind]: return list(db.scalars(select(S.ShopKind).order_by(S.ShopKind.id)))
def _start() -> list[dict]:
    try: from .shop_kinds_start import START
    except ImportError: return []
    return START
@SA.desk("kinds", "Kinds of products", area="config", group="Plans and fees", by_place=False)
def kinds(db: Session, a: M.User, q: SA.Ask) -> dict:
    n = dict(db.execute(select(I.kind_id, func.count()).group_by(I.kind_id)).all()); rows = [k for k in _kinds(db) if q.q.lower() in f"{k.name} {k.id}".lower()]; off = _off(q)
    return {"head": ["Name", "Under", "GST", "Products"], "rows": [{"id": k.id, "cells": [k.name, k.parent_id or "", "not set" if k.gst_bps is None else f"{k.gst_bps / 100:g}%", n.get(k.id, 0)], "on": k.active} for k in rows[off:off + q.limit]], "next": _page(rows[off:], q, off),
            "settings": [{"key": "add", "name": "Add a kind", "note": "Short code, then the name. A dot puts it under another kind: grocery.milk = Milk", "kind": "text", "value": ""}, *([{"key": "start", "name": "Add the starting list", "note": "Common kinds with their questions. What is there stays as it is; GST stays not set", "kind": "switch", "value": False}] if _start() else [])]}
@SA.save("kinds")
def add_kind(db: Session, a: M.User, v: dict) -> None:
    if v.get("start") is True:
        have = {k.id for k in _kinds(db)}
        for n, k in enumerate(_start()):      # a kind above comes before the ones under it
            if k["id"] not in have: db.add(S.ShopKind(id=k["id"], parent_id=k.get("parent"), name=k["name"], icon=k.get("icon", ""), pos=n, asks=k.get("asks") or [], needs=k.get("needs") or []))
    if not v.get("add"): return
    m = re.fullmatch(r"\s*([a-z0-9.-]{2,60})\s*=\s*(.{2,60}?)\s*", str(v.get("add") or ""))
    if not m or not KIND.match(m[1]): raise HTTPException(422, "Write it like grocery.milk = Milk")
    up = m[1].rsplit(".", 1)[0] if "." in m[1] else None
    if db.get(S.ShopKind, m[1]): raise HTTPException(409, "This code is there already")
    if up and not db.get(S.ShopKind, up): raise HTTPException(422, f"Add {up} first")
    db.add(S.ShopKind(id=m[1], parent_id=up, name=m[2], asks=[], needs=[]))
@SA.one("kinds")
def kind(db: Session, a: M.User, rid: str) -> dict | None:
    k = db.get(S.ShopKind, rid)
    return k and {"title": k.name, "tags": [] if k.active else ["hidden"], "place": {}, "facts": [["Code", "", k.id], ["GST", "From your accountant", "not set" if k.gst_bps is None else f"{k.gst_bps / 100:g}%"], ["Asked about a product", "", ", ".join(x.get("name", "") for x in k.asks) or "nothing extra"], ["Papers of the store", "", ", ".join(k.needs) or "none"]],
        "actions": [{"key": "change", "name": "Change", "fields": [{"key": "name", "name": "Name", "kind": "text", "value": k.name}, {"key": "gstBps", "name": "GST in hundredths of a percent (500 = 5%)", "kind": "number", "value": k.gst_bps}, {"key": "icon", "name": "Icon", "kind": "text", "value": k.icon}, {"key": "pos", "name": "Place in the list", "kind": "number", "value": k.pos},
                                                                      {"key": "asks", "name": "Questions about a product, with a comma between", "kind": "text", "value": ", ".join(x.get("name", "") for x in k.asks)}, {"key": "needs", "name": "Papers a store must show, with a comma between", "kind": "text", "value": ", ".join(k.needs)}]}, {"key": "hide" if k.active else "show", "name": "Hide it" if k.active else "Show it"}]}
@SA.act("kinds")
def kind_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    k = db.get(S.ShopKind, rid, with_for_update=True)
    if action != "change": k.active = action == "show"; return {"said": "Shown" if k.active else "Hidden. Its products stay"}
    if set(v) - {"name", "gstBps", "icon", "pos", "asks", "needs"}: raise HTTPException(422, "Unknown field")
    for key, col, hi in (("gstBps", "gst_bps", 4000), ("pos", "pos", 9999)):
        if key in v:
            x = v[key]
            if not (x is None and key == "gstBps") and (isinstance(x, bool) or not isinstance(x, int) or not 0 <= x <= hi): raise HTTPException(422, f"A whole number from 0 to {hi}")
            setattr(k, col, x)
    if "name" in v:
        if not 2 <= len(str(v["name"]).strip()) <= 60: raise HTTPException(422, "A name of 2 to 60 letters")
        k.name = str(v["name"]).strip()
    if "icon" in v: k.icon = str(v["icon"] or "")[:30]
    split = lambda t: [x.strip()[:60] for x in str(t or "").split(",") if x.strip()][:20]  # noqa: E731
    if "asks" in v: had = {x["name"]: x for x in k.asks}; k.asks = [had.get(x, {"name": x}) for x in split(v["asks"])]      # a question whose name stays keeps its choices
    if "needs" in v: k.needs = split(v["needs"])
    return {"said": "Saved"}


# ---------------------------------------------------------------- orders
def _open(db: Session) -> bool: return db.scalar(select(P.id).join(O, O.id == P.order_id).where(P.state.not_in(S.OVER), O.way != "outside").limit(1)) is not None
@SA.desk("orders", "Orders", area="shop_help", busy=_open)
def orders(db: Session, a: M.User, q: SA.Ask) -> dict:
    tab = q.tab or "open"; off = _off(q); w = _place(q, [O.way != "outside"])
    w += {"open": [P.state.not_in(S.OVER), O.pay_state.not_in(("waiting", "failed"))], "problem": [select(S.ShopProblem.id).where(S.ShopProblem.part_id == P.id, S.ShopProblem.state == "staff").exists()], "over": [P.state.in_(S.OVER)]}.get(tab, [])
    if q.q: w.append(O.number.icontains(q.q, autoescape=True) | ST.name.icontains(q.q, autoescape=True))
    rows = db.execute(select(P, O, ST).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).where(*w).order_by(P.at.desc(), P.id).offset(off).limit(q.limit + 1)).all()
    return {"tabs": [{"key": "open", "name": "Open"}, {"key": "problem", "name": "Asked us"}, {"key": "over", "name": "Finished"}], "head": ["Order", "Store", "State", "Comes by", "Sum", "When"], "rows": [{"id": p.id, "cells": [o.number, s.name, p.state, B.NAMES.get(p.service, p.service), _rs(p.total), {"at": p.at}], "on": p.state != "cancelled"} for p, o, s in rows[:q.limit]], "next": _page(rows, q, off)}

@SA.one("orders")
def one_order(db: Session, a: M.User, rid: str) -> dict | None:
    """No name, no address and no phone here."""
    p = db.get(P, rid); o = db.get(O, p.order_id) if p else None
    if not p or o.way == "outside": return None
    s = db.get(ST, p.store_id); r = db.scalar(select(S.ShopProblem).where(S.ShopProblem.part_id == p.id).order_by(S.ShopProblem.at.desc()).limit(1)); acts = [("cancel", "Cancel it, all money back")] if "A" in OR.MOVES.get((p.state, "cancelled"), "") else []
    if r and r.state == "staff": acts += [("buyer", "The buyer is right"), ("store", "The store is right")]
    if p.code_tries: acts.append(("codes", "Let the store try the code again"))
    return {"title": f"{o.number}, {s.name}", "tags": [p.state, o.pay_state], "place": {"state": s.state_code, "district": s.district}, "facts": [["Sum", "", _rs(p.total)], ["Comes by", "", B.NAMES.get(p.service, p.service)], ["Paid by", "", o.pay_way], *([["Problem", r.want, f"{r.what}: {r.text}"], ["The store says", "", r.answer or "no answer yet"]] if r else [])],
            "table": {"head": ["Step", "When", "Why"], "rows": [[x["to"], {"at": x["at"]}, x.get("why", "")] for x in p.steps or []]}, "actions": [{"key": k, "name": n} for k, n in acts]}
@SA.act("orders")
def order_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    if action == "cancel": OR.move(db, rid, "cancelled", a.id, "A", reason); return {"said": "Cancelled"}
    p = db.get(P, rid, with_for_update=True, populate_existing=True); o = db.get(O, p.order_id)
    if action == "codes": p.code_tries = 0; return {"said": "The store can try again"}
    from .routes_shop_store import ON_PROBLEM
    r = db.scalar(select(S.ShopProblem).where(S.ShopProblem.part_id == rid, S.ShopProblem.state == "staff").limit(1).with_for_update()); s = db.get(ST, p.store_id)
    if not r: raise HTTPException(409, "This was decided already")
    r.state = "agreed" if action == "buyer" else "refused"; steps = f"LoopVib: {reason}"; r.answer = f"{r.answer}\n{steps}".strip()[:1000]
    for uid in (o.buyer_id, *B.people_of(db, s, "orders", "help")): B.tell(db, uid, "Our staff decided about the report", f"{o.number}: {reason}", "ShopOrder" if uid == o.buyer_id else "ShopStoreOrders", o.id if uid == o.buyer_id else s.id)
    for f in ON_PROBLEM: f(db, o, p, r)
    return {"said": "Decided"}


# ---------------------------------------------------------------- numbers
@SA.desk("rules", "Orders and stock", area="config", group="Plans and fees", by_place=False)
def rules(db: Session, a: M.User, q: SA.Ask) -> dict:
    v = B.settings(db); return {"head": [], "rows": [], "next": None, "settings": [{"key": k, "name": n, "note": f"{lo} to {hi}, starts at {d}", "kind": "number", "value": v[k]} for k, (d, lo, hi, n) in B.NUMBERS.items()]}
@SA.save("rules")
def save_rules(db: Session, a: M.User, v: dict) -> None:
    for k, x in v.items():
        _, lo, hi, n = B.NUMBERS[k]
        if isinstance(x, bool) or not isinstance(x, int) or not lo <= x <= hi: raise HTTPException(422, f"{n}: a whole number from {lo} to {hi}")
    r = kv_lock(db, "shop", "settings"); r.value = {**(r.value or {}), **v}
