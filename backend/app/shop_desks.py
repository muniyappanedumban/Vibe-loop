"""Desks of the shop's base in the admin (shop_admin.py checks rights, places, reasons and writes the history): products, kinds, orders, numbers."""
import re
from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_checks as CK, shop_needs as N, shop_orders as OR, shop_place as PL, shop_trial as TS
from .shop_more import own, set_own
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


# ---------------------------------------------------------------- stores
@SA.desk("sellers", "Sellers", area="shop_stores")
def sellers(db: Session, a: M.User, q: SA.Ask) -> dict:
    tab = q.tab or "waiting"; off = _off(q); w = _place(q, {"look": [ST.state.in_(("open", "paused")), ST.decided_at.is_(None)], "open": [ST.state.in_(("open", "paused"))], "test": [ST.state.in_(TS.BEFORE), ST.settings["trial"]["until"].as_string().is_not(None)]}.get(tab, [ST.state == tab]))
    if q.q: w.append(ST.name.icontains(q.q, autoescape=True) | ST.town.icontains(q.q, autoescape=True) | (ST.pin == q.q))
    rows = list(db.scalars(select(ST).where(*w).order_by(ST.sent_at if tab in ("waiting", "look") else ST.sent_at.desc(), ST.id).offset(off).limit(q.limit + 1)))
    return {"tabs": [{"key": k, "name": n} for k, n in (("waiting", "To check"), ("look", "Opened by RAJI, look at it"), ("open", "Open"), ("blocked", "Blocked"), ("refused", "Refused"), *([("draft", "Not sent yet"), ("test", "Test stores")] if SA.live(db, "storeTrial") else []))], "settings": CK.settings(db) if q.where.all else [], "head": ["Store", "Kind", "Place", "Sent"], "rows": [{"id": s.id, "cells": [s.name, s.kind, f"{s.town} {s.pin}".strip(), {"at": s.sent_at} if s.sent_at else ""], "on": s.state == "open"} for s in rows[:q.limit]], "next": _page(rows, q, off)}

SAYS = {"missing": "not added", "looking": "being checked", "again": "not right", "ended": "ended", "right": "right"}
@SA.one("sellers")
def seller(db: Session, a: M.User, rid: str) -> dict | None:
    """The papers are opened in the Trust desk, by the people who may look at papers. Here only how they stand."""
    s = db.get(ST, rid)
    if not s: return None
    r = N.look(db, s); n = db.scalar(select(func.count()).select_from(I).where(I.store_id == rid, I.state == "live")); block = ("block", "Close it for now")      # one person's quick stop; a stop for good is the Warnings desk: two warnings, proof, two people
    acts = {"waiting": [("yes", "Yes, open the store"), ("no", "No, send it back")], "open": [*([("seen", "Looked at it, all right")] if s.decided_at is None else []), block], "paused": [block], "blocked": [("free", "Open it again")], "refused": [("yes", "Yes, open the store")]}.get(s.state, []); ours = rid in own(db)
    from . import staff_fields as SF
    if s.state in ("open", "paused", "waiting"): acts = [*acts, ("notown", "It is not our own store") if ours else ("own", "This is a store of our own")]      # the bill comes from our company, no fee to ourselves
    return {"title": s.name, "tags": [s.state, *(["our own store"] if ours else []), *(["a paper has ended"] if (s.settings or {}).get("paperEnded") else [])], "place": {"state": s.state_code, "district": s.district}, "facts": [["Kind", "", s.kind or "not set"], ["Address", "", f"{s.address}, {s.town} {s.pin}"], ["Products in the shop", "", n], ["Own page", "", s.site_url or "none"], ["Own app", "", s.app_url or "none"], ["Who checks this kind", "", {"raji": "RAJI", "person": "a person", "both": "RAJI, then a person"}[r["by"]]], ["Reason last time", "", s.reason], *CK.facts(db, s), *TS.facts(db, s), *PL.facts(db, s), *SF.facts(db, a, s.owner_id, "store", s.id)], **({"pictures": pics} if (pics := PL.gallery(db, s)) else {}),
            "table": {"head": ["Paper", "", "How it stands", "Until"], "rows": [[p["name"], p["how"], SAYS[p["state"]], {"at": p["until"]} if p["until"] else ""] for p in r["papers"]]}, "actions": [*({"key": k, "name": x} for k, x in acts), *CK.paper_button(db, a, s), *TS.buttons(db, s), *PL.buttons(db, s)]}
@SA.save("sellers")
def sellers_save(db: Session, a: M.User, v: dict) -> None: CK.save(db, v)
@SA.act("sellers")
def seller_do(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    s = db.get(ST, rid, with_for_update=True, populate_existing=True); now = M.now_ms()
    if a.id in B.people_of(db, s): raise HTTPException(403, "Somebody else must decide about this store")
    if action in ("own", "notown"): set_own(db, rid, action == "own"); return {"said": "It is a store of our own now" if action == "own" else "It is not a store of our own any more"}
    if action in ("trial", "trial_end"): return TS.act(db, s, action, values)
    if action in PL.ACTS: return PL.act(db, s, action, reason, values)
    if action == "papers": return CK.ask_paper(db, a, s, reason, values)
    if action == "seen": s.decided_at = now; return {"said": "Kept"}
    if action in ("yes", "free"):
        from .paper_log import may_finish
        may_finish(db, a)
        from .shop_cases import stopped
        if stopped(db, "store", rid): raise HTTPException(409, "Two people stopped this store. See Warnings and blocking")
        r = N.look(db, s, [s.kind])
        if not r["ok"]: raise HTTPException(409, "This kind isn't open yet" if r["closed"] else "Not yet: " + ", ".join(f"{p['name']} is {SAYS[p['state']]}" for p in r["papers"] if not N.fine(p)))
        from .routes_shop_store import BEFORE_OPEN
        if action == "yes" and (why := next((w for f in BEFORE_OPEN if (w := f(db, s))), None)): raise HTTPException(409, f"Not yet. The store still has to do this: {why}")
    s.state = {"yes": "open", "no": "refused", "block": "blocked", "free": "open"}[action]; s.reason = "" if action in ("yes", "free") else reason[:300]; s.decided_at = now
    money = "".join(f". {x}" for f in ON_STORE if (x := f(db, s, action)))
    from .paper_log import add
    add(db, a, "store", "final", s.owner_id, {"yes": "yes", "no": "no", "block": "blocked", "free": "open again"}[action], ref=rid, kind=s.kind or "", reason=s.reason, remark=reason)
    B.tell(db, s.owner_id, {"yes": "Your store is open", "no": "Your store was not accepted", "block": "Your store is closed for now", "free": "Your store is open again"}[action], s.name + (f": {reason}" if s.reason else ""), "ShopStoreHome", s.id); return {"said": {"yes": "The store is open", "no": "Sent back", "block": "Closed for now: no new orders, the open ones finish", "free": "Open again"}[action] + money}
ON_STORE: list = [TS.on_store]      # f(db, store, action): yes, no, block, free. Returns what staff should know, or nothing (shop_pay.on_store: money back after a no)

@SA.tile
def stores_waiting(db: Session, a: M.User, w: SA.Where) -> dict:
    f = w.sql(ST.state_code, ST.district); n = db.scalar(select(func.count()).select_from(ST).where(ST.state == "waiting", *([f] if f is not None else []))); return {"name": "Stores to check", "value": n, "note": "", "desk": "sellers"}


# ---------------------------------------------------------------- products
_J = aliased(I); _Q = aliased(M.Product)
def _same(i, p) -> tuple:
    """Another product of the same store in the shop with the same barcode, or the same name, brand, size and price. The same thing in another store is no copy: every store sells its own."""
    low = lambda c: func.lower(func.trim(c))  # noqa: E731
    return (_J.store_id == i.store_id, _J.product_id != i.product_id, _J.state == "live", or_(and_(_J.barcode != "", _J.barcode == i.barcode), and_(low(_Q.title) == low(p.title), low(_J.brand) == low(i.brand), low(_J.unit) == low(i.unit), _Q.price == p.price)))
def _twin(): return select(_J.product_id).join(_Q, _Q.id == _J.product_id).where(*_same(I, M.Product)).exists()
def _told(): return select(M.Report.id).where(M.Report.target == func.concat("product:", I.product_id), M.Report.status.in_(("open", "escalated"))).exists()
def _twins(db: Session, i: S.ShopItem) -> list[str]:
    """The names of its copies, for the page of one product."""
    return list(db.scalars(select(_Q.title).select_from(_J).join(_Q, _Q.id == _J.product_id).join(I, I.product_id == i.product_id).join(M.Product, M.Product.id == I.product_id).where(*_same(I, M.Product)).order_by(_J.at).limit(20))) if i.state == "live" else []
@SA.desk("products", "Products", area="shop_stores")
def products(db: Session, a: M.User, q: SA.Ask) -> dict:
    tab = q.tab or "waiting"; off = _off(q); w = _place(q, [I.state == tab, *(I.find.contains(x, autoescape=True) for x in q.q.lower().split()[:6])])
    if tab == "jump": w[0] = I.product_id.in_(CK.flagged())
    if tab in ("twice", "told"): w[0] = I.state == "live" if tab == "twice" else I.state.in_(("live", "hidden", "waiting")); w.append(_twin() if tab == "twice" else _told())
    rows = db.execute(select(I, M.Product, ST).join(M.Product, M.Product.id == I.product_id).join(ST, ST.id == I.store_id).where(*w).order_by(*((I.store_id, func.lower(M.Product.title)) if tab == "twice" else ()), I.updated_at if tab == "waiting" else I.updated_at.desc(), I.product_id).offset(off).limit(q.limit + 1)).all()
    return {"tabs": [{"key": k, "name": n} for k, n in (("waiting", "To check"), ("live", "In the shop"), ("told", "Reported"), ("twice", "Same product twice"), *CK.tab(db), ("blocked", "Blocked"), ("refused", "Refused"))], "head": ["Product", "Store", "Price", "Link to", "Sent"],
            "rows": [{"id": i.product_id, "cells": [p.title, s.name, _rs(p.price or None), i.source_host or "", {"at": i.updated_at}], "on": i.state == "live"} for i, p, s in rows[:q.limit]], "next": _page(rows, q, off)}

@SA.one("products")
def product(db: Session, a: M.User, rid: str) -> dict | None:
    i = db.get(I, rid); p = db.get(M.Product, rid) if i else None; s = db.get(ST, i.store_id) if i else None; k = db.get(S.ShopKind, i.kind_id) if i and i.kind_id else None
    if not i: return None
    acts = {"waiting": [("yes", "Yes, show it in the shop"), ("no", "No, send it back")], "live": [("block", "Block it")], "hidden": [("block", "Block it")], "refused": [("yes", "Yes, show it in the shop"), ("block", "Block it")], "blocked": [("free", "Let the store change it again")], "draft": []}[i.state]; acts = [{"key": x, "name": n} for x, n in acts]
    if j := CK.flag(db, rid): acts.append({"key": "jumpok", "name": "The price is right"})
    same = _twins(db, i); told = [f"{r.reason}" for r in db.scalars(select(M.Report).where(M.Report.target == f"product:{rid}", M.Report.status.in_(("open", "escalated"))).order_by(M.Report.at.desc()).limit(20))]
    if same: acts.append({"key": "copy", "name": "It is a copy: hide it"})
    if i.state in ("live", "hidden", "waiting"): acts.append({"key": "words", "name": "Correct the words or take out a picture", "fields": [{"key": "name", "name": "Name", "kind": "text", "value": p.title, "must": True}, {"key": "about", "name": "Words", "note": "Empty: as they are", "kind": "text", "value": p.desc if len(p.desc) <= 500 else ""},
        *([{"key": "kind", "name": "Kind", "kind": "choice", "value": i.kind_id or "", "choices": [[x.id, x.name] for x in _kinds(db) if x.active]}]), *([{"key": "out", "name": "Take out a picture", "kind": "choice", "value": "", "choices": [[str(n + 1), f"Picture {n + 1}"] for n in range(len(i.pictures))]}] if len(i.pictures or []) > 1 else [])]})
    if i.state == "live" and SA.where_of(db, a).all: acts.append({"key": "first", "name": "Show it under Chosen by our team"} if rid not in shown(db)["ids"] else {"key": "unfirst", "name": "Take it out of Chosen by our team"})
    return {"title": p.title, "tags": [i.state, *(["18+"] if i.age18 else []), *(["No return"] if i.no_return else [])], "place": {"state": s.state_code, "district": s.district}, "pictures": i.pictures, "facts": [["Store", "", s.name], ["Kind", "", k.name if k else "not set"], ["Price", "GST inside" if i.gst_included else "GST comes on top", _rs(p.price or None)], ["Printed price (MRP)", "", _rs(i.was)],
            ["GST", "", "not set" if i.gst_bps is None else f"{i.gst_bps / 100:g}%"], ["Words", "", p.desc[:1000]], ["Opens another page", "", i.url or "no"], ["Reason last time", "", i.reason or ""], *([["The price moved a lot", "Within one day", f"{_rs(j['was'])} to {_rs(j['now'])}, {j['percent']}%"]] if j else []), *([["Open reports", "Decide them under Reports", f"{len(told)}: " + "; ".join(told)[:600]]] if told else []), *([["The same product in this store", "", ", ".join(same)[:400]]] if same else [])], "actions": acts}

def _words(db: Session, s: S.ShopStore, i: S.ShopItem, p: M.Product, v: dict) -> list[str]:
    """What our staff put right in a store's product. Never the price, the stock or a paper; no new picture, only one less."""
    if set(v) - {"name", "about", "kind", "out"}: raise HTTPException(422, "Unknown field")
    did = []; name, about = str(v.get("name") or "").strip(), str(v.get("about") or "").strip(); kid = v.get("kind")
    if name and name != p.title:
        if not 2 <= len(name) <= 120: raise HTTPException(422, "A name of 2 to 120 letters")
        p.title = name; did.append("the name")
    if about and about != p.desc.strip():
        if len(about) > 4000: raise HTTPException(422, "At most 4000 letters")
        p.desc = about; did.append("the words")
    if kid and kid != i.kind_id:
        k = db.get(S.ShopKind, str(kid)[:60])
        if not k or not k.active: raise HTTPException(422, "Choose a kind from the list")
        i.kind_id = k.id; did.append("the kind")
    if v.get("out"):
        n = str(v["out"])
        if not n.isdigit() or not 1 <= int(n) <= len(i.pictures or []) or len(i.pictures) < 2: raise HTTPException(422, "Choose a picture. One has to stay")
        i.pictures = [x for m, x in enumerate(i.pictures, 1) if m != int(n)]; p.preview_url = i.pictures[0]; did.append("a picture")
    if not did: raise HTTPException(422, "Nothing was changed")
    db.flush()
    if i.state == "live" and (why := N.stop(db, s, i.kind_id)): raise HTTPException(409, f"Not saved. The store has to do this first: {why}")
    if i.state == "live" and not N.brand_ok(db, s, i, p.title): raise HTTPException(409, "Not saved. The brand check comes first")
    from .routes_shop_store import find_words
    i.find = find_words(db, s, i, p); i.updated_at = M.now_ms(); return did

@SA.act("products")
def product_do(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    i = db.get(I, rid, with_for_update=True, populate_existing=True); p = db.get(M.Product, rid); s = db.get(ST, i.store_id)
    if a.id in B.people_of(db, s, "products"): raise HTTPException(403, "Somebody else must decide about this store")      # nobody checks their own products
    if action in ("first", "unfirst"): return choose(db, a, rid, action == "first")
    if action in ("jumpok", "block", "copy"): CK.seen(db, rid)
    if action == "jumpok": return {"said": "Kept: the price is right"}
    if action in ("copy", "words"):
        if action == "copy":
            if not _twins(db, i): raise HTTPException(409, "There is no second one in the shop any more")
            i.state, p.active, i.updated_at = "hidden", False, M.now_ms(); say, more, back = "One of two same products was hidden", "The other one stays in the shop", "Hidden. The other one stays, and the store may show this one again"
        else: did = _words(db, s, i, p, values); say, more, back = "Our team corrected your product", ", ".join(did), "Saved: " + ", ".join(did)
        for uid in B.people_of(db, s, "products"): B.tell(db, uid, say, f"{p.title}: {more}. {reason}", "ShopStoreProducts", s.id)
        return {"said": back}
    if action == "yes" and (why := N.stop(db, s, i.kind_id)): raise HTTPException(409, f"Not yet. The store has to do this first: {why}")
    if action == "yes" and not N.brand_ok(db, s, i, p.title): raise HTTPException(409, "Not yet. The brand check comes first")
    to = {"yes": "live", "no": "refused", "block": "blocked", "free": "draft"}[action]
    i.state, i.reason, p.active = to, "" if action in ("yes", "free") else reason[:300], to == "live"
    say = {"yes": "Your product is in the shop", "no": "Your product was not accepted", "block": "Your product was blocked", "free": "You can change your product again"}[action]
    for uid in B.people_of(db, s, "products"): B.tell(db, uid, say, p.title + (f": {reason}" if i.reason else ""), "ShopStoreProducts", s.id)
    return {"said": {"yes": "It is in the shop", "no": "Sent back", "block": "Blocked", "free": "The store can change it"}[action]}

@SA.tile
def waiting(db: Session, a: M.User, w: SA.Where) -> dict:
    f = w.sql(ST.state_code, ST.district); n = db.scalar(select(func.count()).select_from(I).join(ST, ST.id == I.store_id).where(I.state == "waiting", *([f] if f is not None else []))); return {"name": "Products to check", "value": n, "note": "", "desk": "products"}


def find(db: Session, a: M.User, q: str) -> list[dict]:
    """Stores and products for the search of the whole panel: what this person may open on the Shop page, in their places only."""
    if len(q.strip()) < 2 or not SA._may(db, a, "shop_stores"): return []
    w = SA.where_of(db, a); f = w.sql(ST.state_code, ST.district); near = [f] if f is not None else []; opened = SA.live(db); out = []
    if w.opens("sellers") and SA._shown(db, SA.DESKS["sellers"], opened):
        out += [{"desk": "sellers", "id": s.id, "title": s.name, "sub": f"Store, {s.town or 'no place yet'}", "state": s.state} for s in db.scalars(select(ST).where(ST.state != "draft", or_(ST.name.icontains(q.strip(), autoescape=True), ST.id == q.strip()), *near).order_by(ST.name, ST.id).limit(10))]
    if w.opens("products") and SA._shown(db, SA.DESKS["products"], opened):
        out += [{"desk": "products", "id": i.product_id, "title": p.title, "sub": f"Product of {s.name}", "state": i.state} for i, p, s in db.execute(select(I, M.Product, ST).join(M.Product, M.Product.id == I.product_id).join(ST, ST.id == I.store_id)
                .where(I.state != "draft", or_(and_(*(I.find.contains(x, autoescape=True) for x in q.lower().split()[:6])), I.product_id == q.strip()), *near).order_by(I.sold.desc(), I.product_id).limit(10))]
    return out


# ---------------------------------------------------------------- what buyers see first
SORTS = [["sold", "Most sold"], ["stars", "Best stars"], ["new", "Newest"]]
def shown(db: Session) -> dict:
    r = db.get(M.KV, ("shop", "shown")); v = r.value if r and isinstance(r.value, dict) else {}
    return {"ids": [x for x in v.get("ids") or [] if isinstance(x, str)][:24], "sort": v.get("sort") if v.get("sort") in ("stars", "new") else "sold"}
def choose(db: Session, a: M.User, pid: str, yes: bool, to: int | None = None) -> dict:
    """Into the list, out of it, or to another place in it. Nobody pays for this: paid places are the banners, marked Sponsored."""
    if not SA.where_of(db, a).all: raise HTTPException(403, "This list is about all of India, and your access covers some places only")
    r = kv_lock(db, "shop", "shown"); ids = [x for x in (r.value or {}).get("ids") or [] if x != pid]
    if yes:
        if to is None and len(ids) >= 24: raise HTTPException(409, "24 products are the most. Take one out first")
        ids.insert(len(ids) if to is None else max(0, to), pid)
    r.value = {**(r.value or {}), "ids": ids}; return {"said": "It is in the list" if yes else "Taken out of the list"}
@SA.desk("chosen", "What buyers see first", area="shop_stores", group="Products", by_place=False)
def chosen(db: Session, a: M.User, q: SA.Ask) -> dict:
    v = shown(db); got = {i.product_id: (i, p, s) for i, p, s in db.execute(select(I, M.Product, ST).join(M.Product, M.Product.id == I.product_id).join(ST, ST.id == I.store_id).where(I.product_id.in_(v["ids"])))} if v["ids"] else {}
    rows = [(n, *got[x]) for n, x in enumerate(v["ids"], 1) if x in got and q.q.lower() in f"{got[x][1].title} {got[x][2].name}".lower()]
    return {"note": "Chosen by our team, in this order, on the first page of the shop. To add one: open it under Products. Nobody pays for it. " + ("" if SA.live(db, "shopPicks") else "Buyers don't see it yet: the switch Chosen by our team is off."),
            "head": ["Place", "Product", "Store", "Buyers see it"], "rows": [{"id": i.product_id, "cells": [n, p.title, s.name, i.state == "live" and p.active and s.state in ("open", "paused")], "on": i.state == "live"} for n, i, p, s in rows], "next": None,
            "settings": [{"key": "sort", "name": "How lists are sorted when the buyer chose nothing", "note": "Also the first page", "kind": "choice", "value": v["sort"], "choices": SORTS}]}
@SA.save("chosen")
def chosen_save(db: Session, a: M.User, v: dict) -> None:
    if v.get("sort") not in [k for k, _ in SORTS]: raise HTTPException(422, "Choose one from the list")
    r = kv_lock(db, "shop", "shown"); r.value = {**(r.value or {}), "sort": v["sort"]}
@SA.one("chosen")
def chosen_one(db: Session, a: M.User, rid: str) -> dict | None:
    ids = shown(db)["ids"]; p = db.get(M.Product, rid) if rid in ids else None
    if not p: return None
    n = ids.index(rid); return {"title": p.title, "place": {}, "facts": [["Place in the list", "", n + 1]], "actions": [*([{"key": "up", "name": "One up"}] if n else []), *([{"key": "down", "name": "One down"}] if n < len(ids) - 1 else []), {"key": "out", "name": "Take it out"}]}
@SA.act("chosen")
def chosen_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    n = shown(db)["ids"].index(rid); return choose(db, a, rid, False) if action == "out" else {**choose(db, a, rid, True, n + (1 if action == "down" else -1)), "said": "Moved"}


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
            if k["id"] not in have: db.add(S.ShopKind(id=k["id"], parent_id=k.get("parent"), name=k["name"], icon=k.get("icon", ""), pos=n, asks=k.get("asks") or [], needs=k.get("needs") or [], checked_by=k.get("by"), closed=bool(k.get("closed"))))
    if not v.get("add"): return
    m = re.fullmatch(r"\s*([a-z0-9.-]{2,60})\s*=\s*(.{2,60}?)\s*", str(v.get("add") or ""))
    if not m or not KIND.match(m[1]): raise HTTPException(422, "Write it like grocery.milk = Milk")
    up = m[1].rsplit(".", 1)[0] if "." in m[1] else None
    if db.get(S.ShopKind, m[1]): raise HTTPException(409, "This code is there already")
    if up and not db.get(S.ShopKind, up): raise HTTPException(422, f"Add {up} first")
    db.add(S.ShopKind(id=m[1], parent_id=up, name=m[2], asks=[], needs=[]))
@SA.one("kinds")
def kind(db: Session, a: M.User, rid: str) -> dict | None:
    k = db.get(S.ShopKind, rid); r = N.rule(db, rid) if k else None
    return k and {"title": k.name, "tags": [] if k.active else ["hidden"], "place": {}, "facts": [["Code", "", k.id], ["GST", "From your accountant", "not set" if k.gst_bps is None else f"{k.gst_bps / 100:g}%"], ["Asked about a product", "", ", ".join(x.get("name", "") for x in k.asks) or "nothing extra"], ["Papers of the store", "With what the kinds above ask", ", ".join(f"{N.NAMES.get(p, p)}: {h}" for p, h in r["papers"].items()) or "none"], ["Who checks", "", r["by"]], ["Closed until we open it", "", "yes" if r["closed"] else "no"], ["A paper of the brand first", "", "yes" if N.brand_first(db, k.id) else "no, only after a report"]],
        "actions": [{"key": "change", "name": "Change", "fields": [{"key": "name", "name": "Name", "kind": "text", "value": k.name}, {"key": "gstBps", "name": "GST in hundredths of a percent (500 = 5%)", "kind": "number", "value": k.gst_bps}, {"key": "icon", "name": "Icon", "kind": "text", "value": k.icon}, {"key": "pos", "name": "Place in the list", "kind": "number", "value": k.pos},
                                                                      {"key": "asks", "name": "Questions about a product, with a comma between", "kind": "text", "value": ", ".join(x.get("name", "") for x in k.asks)}, {"key": "needs", "name": f"Papers a store needs, with a comma between ({', '.join(N.NAMES)}). A ? behind it: optional. A - behind it: not asked", "kind": "text", "value": ", ".join(n if isinstance(n, str) else n["paper"] + {"optional": "?", "needed": ""}.get(n.get("how"), "-") for n in k.needs)},
        {"key": "by", "name": "Who checks: raji, person, both, or empty for as above", "kind": "text", "value": k.checked_by or ""}, {"key": "closed", "name": "Closed until we open it (1 yes, 0 no)", "kind": "number", "value": int(k.closed)}, {"key": "brand", "name": "A paper of the brand first (1 yes, 0 no, empty: as the kind above)", "kind": "number", "value": None if k.brand_first is None else int(k.brand_first)}]}, {"key": "hide" if k.active else "show", "name": "Hide it" if k.active else "Show it"}]}
@SA.act("kinds")
def kind_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    k = db.get(S.ShopKind, rid, with_for_update=True)
    if action != "change": k.active = action == "show"; return {"said": "Shown" if k.active else "Hidden. Its products stay"}
    if set(v) - {"name", "gstBps", "icon", "pos", "asks", "needs", "by", "closed", "brand"}: raise HTTPException(422, "Unknown field")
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
    if "needs" in v:
        out = [{"paper": x.rstrip("?-").strip(), "how": "optional" if x.endswith("?") else "none" if x.endswith("-") else "needed"} for x in split(v["needs"])]
        if bad := next((x["paper"] for x in out if x["paper"] not in N.NAMES), None): raise HTTPException(422, f"Unknown paper: {bad[:40]}")
        k.needs = out
    if "by" in v:
        if v["by"] not in ("", None, *N.CHECKS): raise HTTPException(422, "Who checks: raji, person or both")
        k.checked_by = v["by"] or None
    if "closed" in v:
        if v["closed"] not in (0, 1, True, False): raise HTTPException(422, "1 or 0")
        k.closed = bool(v["closed"])
        if not k.closed and not k.checked_by: k.checked_by = "person"      # a kind that staff open is looked at by a person, unless they say otherwise
    if "brand" in v:
        if v["brand"] not in (0, 1, True, False, None): raise HTTPException(422, "1, 0 or empty")
        k.brand_first = None if v["brand"] is None else bool(v["brand"])
    return {"said": "Saved"}


# ---------------------------------------------------------------- orders
def _open(db: Session) -> bool: return db.scalar(select(P.id).join(O, O.id == P.order_id).where(P.state.not_in(S.OVER), O.way != "outside").limit(1)) is not None
@SA.desk("orders", "Orders", area="shop_help", busy=_open)
def orders(db: Session, a: M.User, q: SA.Ask) -> dict:
    tab = q.tab or "open"; off = _off(q); w = _place(q, [O.way != "outside"])
    w += {"open": [P.state.not_in(S.OVER), O.pay_state.not_in(("waiting", "failed"))], "problem": [select(S.ShopProblem.id).where(S.ShopProblem.part_id == P.id, S.ShopProblem.state == "staff").exists()], "over": [P.state.in_(S.OVER)]}.get(tab, [])
    if q.q: w.append(O.number.icontains(q.q, autoescape=True) | ST.name.icontains(q.q, autoescape=True))
    rows = db.execute(select(P, O, ST).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).where(*w).order_by(P.at.desc(), P.id).offset(off).limit(q.limit + 1)).all()
    return {"tabs": [{"key": "open", "name": "Open"}, {"key": "problem", "name": "Asked us"}, {"key": "over", "name": "Finished"}], "head": ["Order", "Store", "State", "Comes by", "Sum", "When", "Buyer"], "rows": [{"id": p.id, "cells": [o.number, s.name, p.state, B.NAMES.get(p.service, p.service), _rs(p.total), {"at": p.at}, SA.person(db.get(M.User, o.buyer_id), "Left LoopVib")], "on": p.state != "cancelled"} for p, o, s in rows[:q.limit]], "next": _page(rows, q, off)}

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
    p = db.get(P, rid, with_for_update=True, populate_existing=True); o = db.get(O, p.order_id)
    if a.id == o.buyer_id or a.id in B.people_of(db, db.get(ST, p.store_id), "orders", "help"): raise HTTPException(403, "Somebody else must decide about this order")      # never a judge of their own
    if action == "cancel": OR.move(db, rid, "cancelled", a.id, "A", reason); return {"said": "Cancelled"}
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
    v = B.settings(db); return {"head": [], "rows": [], "next": None, "settings": [{"key": k, "name": n, "note": f"{lo} to {hi}, " + ("starts not set" if d is None else f"starts at {d}"), "kind": "number", "value": v[k]} for k, (d, lo, hi, n) in B.NUMBERS.items()]}
@SA.save("rules")
def save_rules(db: Session, a: M.User, v: dict) -> None:
    for k, x in v.items():
        _, lo, hi, n = B.NUMBERS[k]
        if isinstance(x, bool) or not isinstance(x, int) or not lo <= x <= hi: raise HTTPException(422, f"{n}: a whole number from {lo} to {hi}")
    r = kv_lock(db, "shop", "settings"); r.value = {**(r.value or {}), **v}
