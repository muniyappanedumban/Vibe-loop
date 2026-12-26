"""Next phase, Shop lane (owner yes 21 Dec; ideas 32, 33, 48, 59 of next_phase.py). Everything OFF; each idea is its own switch, per person and per
state/district/store through the shop's own SA.on. It extends what is there and builds no second system:
  59 kiranaCatalogue  a starter list the admin keeps (names and units, never prices); a store ticks what it sells, fills in its own prices,
                      and the app sends them to the existing POST /shop/stores/{sid}/products/many (checks, staff look and stock as every product)
        GET|PUT /admin/shop/starter-list {items:[{name, unit, kind}], was, reason}   config.read / config.write, audited
        GET     /shop/stores/{sid}/starter-list                                      the list, without what the store already has
  33 homeTrust        a helper's record from real finished visits and real stars (home_services' own counts), no invented score
  48 shopHero         "Trusted nearby": only when the admin's lowest finished visits and stars are both reached (shop settings heroJobs, heroStars10)
        GET     /home/helpers/{sid}/trust
  32 groupBuy         neighbours gather for one product until the store's count is reached. No money moves here: each person then
                      buys in their own normal order, and that needs the payments switch as always
        GET|POST /shop/stores/{sid}/group-buys {productId, need, hours, key} · POST …/{gid}/join {qty} · POST …/{gid}/leave
  15 shopCounter      the customer asks for a bill in the store's existing 1:1 chat (only the customer can start it); the store sends a bill of its own live
                      products at its own prices; the customer puts it in their cart. Nothing is paid in the chat. Hush stays ad-free
        POST|GET /shop/stores/{sid}/counter · GET /shop/stores/{sid}/bill-counters · POST …/bill-counters/{cid}/bill {lines:[{productId, qty}]}
  31 multiStop        a Lift driver's own open trip that takes parcels sees open shop deliveries whose pick-up and drop lie on its way
                      (lift.along, the admin's multiStopM); taking one is the existing POST /shop-jobs/{jid}/take with all its checks
        GET  /lift/trips/{tid}/shop-jobs
RAJI may only suggest these (next_phase.py); it never switches one on."""
import copy
import hashlib
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from . import models_shop as S
from . import shop_base as B
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["next-shop"])
B.NUMBERS.update({"heroJobs": (25, 1, 1000, "Trusted nearby: finished visits needed"), "heroStars10": (45, 30, 50, "Trusted nearby: lowest stars, times ten (45 = 4.5)"),
                  "groupMost": (20, 2, 200, "Group buy: most people in one"), "groupHoursMost": (72, 1, 336, "Group buy: longest it stays open, hours"),
                  "multiStopM": (1000, 100, 5000, "One trip, many stops: metres from the trip's line"), "counterLines": (30, 1, 100, "Shop counter: most lines in one bill")})
NS = "shop"; STARTER = "starter"; GROUP = "shop_group"; MOST = 500


def _on(db: Session, u: M.User, part: str, s: S.ShopStore | None = None) -> None:
    if not (B.on(db, u, "shop", s) and B.on(db, u, part, s)): raise HTTPException(404, "Not available")


# ---- 59 kirana catalogue ----
class Line(BaseModel): name: str = Field(min_length=2, max_length=80); unit: str = Field("", max_length=20); kind: str = Field("", max_length=40)
class StarterIn(BaseModel): items: list[Line] = Field(max_length=MOST); was: int = 0; reason: str = Field(min_length=3, max_length=300)

def _starter(db: Session) -> dict:
    r = db.get(M.KV, (NS, STARTER)); v = r.value if r and isinstance(r.value, dict) else {}
    return {"items": v.get("items", []), "v": v.get("v", 0)}

@router.get("/admin/shop/starter-list")
def starter_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return _starter(db)

@router.put("/admin/shop/starter-list")
def starter_put(b: StarterIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, STARTER, {}); v = r.value if isinstance(r.value, dict) else {}
    if v.get("v", 0) != b.was: raise HTTPException(409, "Someone changed the list meanwhile. Open it again")
    seen, items = set(), []
    for x in b.items:
        k = x.name.strip().lower()
        if k in seen: continue
        seen.add(k); items.append({"name": x.name.strip(), "unit": x.unit.strip(), "kind": x.kind.strip()})
    r.value = {"items": items, "v": b.was + 1}; audit(db, a.id, "shop.starter_list", f"{len(items)} lines: {b.reason}"[:300]); db.commit(); return _starter(db)

@router.get("/shop/stores/{sid}/starter-list")
def starter_mine(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "products"); _on(db, u, "kiranaCatalogue", s)
    from sqlalchemy import func, select
    have = {t.lower() for t in db.scalars(select(func.lower(M.Product.title)).join(S.ShopItem, S.ShopItem.product_id == M.Product.id).where(S.ShopItem.store_id == s.id))}
    return {"items": [x for x in _starter(db)["items"] if x["name"].lower() not in have]}


# ---- 33 helper record, 48 trusted nearby ----
def record(db: Session, sids: list[str]) -> dict[str, dict]:
    from .home_services import _done, _stars
    st, dn = _stars(db, sids), _done(db, sids); n = B.settings(db)
    out = {}
    for i in sids:
        stars, reviews = st.get(i, (None, 0)); done = dn.get(i, 0)
        out[i] = {"done": done, "stars": stars, "reviews": reviews, "hero": bool(stars is not None and done >= n["heroJobs"] and stars * 10 >= n["heroStars10"])}
    return out

@router.get("/home/helpers/{sid}/trust")
def helper_trust(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .home_services import is_home
    s = db.get(S.ShopStore, sid)
    if not is_home(s) or s.state != "open": raise HTTPException(404, "Not available")
    _on(db, u, "homeTrust", s); r = record(db, [sid])[sid]
    if not B.on(db, u, "shopHero", s): r["hero"] = False
    return r


# ---- 32 group buy (no money) ----
class GroupIn(BaseModel): productId: str = Field(max_length=40); need: int = Field(ge=2, le=200); hours: int = Field(24, ge=1, le=336); qty: int = Field(1, ge=1, le=20); key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,40}$")
class JoinIn(BaseModel): qty: int = Field(1, ge=1, le=20)

def _store(db: Session, u: M.User, sid: str) -> S.ShopStore:
    s = db.get(S.ShopStore, sid)
    if not s or s.state != "open": raise HTTPException(404, "Not available")
    _on(db, u, "groupBuy", s); return s

def _view(g: dict, u: M.User, now: int) -> dict:
    n = sum(m["qty"] for m in g["members"]); state = g["state"] if g["state"] != "open" or now < g["until"] else "ended"
    return {"id": g["id"], "productId": g["productId"], "need": g["need"], "have": n, "people": len(g["members"]), "until": g["until"], "state": state, "mine": next((m["qty"] for m in g["members"] if m["by"] == u.id), 0)}

@router.get("/shop/stores/{sid}/group-buys")
def groups(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, u, sid); r = db.get(M.KV, (GROUP, s.id)); now = M.now_ms()
    return {"items": [_view(g, u, now) for g in ((r.value or {}).get("items", []) if r else [])][-50:]}

@router.post("/shop/stores/{sid}/group-buys")
def group_new(sid: str, b: GroupIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, u, sid); n = B.settings(db)
    i = db.get(S.ShopItem, b.productId)
    if not i or i.store_id != s.id or i.state != "live": raise HTTPException(404, "Product not found")
    if b.hours > n["groupHoursMost"]: raise HTTPException(422, f"It can stay open {n['groupHoursMost']} hours at most")
    gid = "grp_" + hashlib.sha256(f"{s.id}:{u.id}:{b.key}".encode()).hexdigest()[:20]
    r = kv_lock(db, GROUP, s.id, {"items": []}); v = copy.deepcopy(r.value) if isinstance(r.value, dict) else {"items": []}
    if not any(g["id"] == gid for g in v["items"]):
        v["items"] = [g for g in v["items"] if g["state"] == "open" and g["until"] > M.now_ms()][-199:]
        v["items"].append({"id": gid, "productId": b.productId, "need": b.need, "until": M.now_ms() + b.hours * 3_600_000, "state": "open", "by": u.id, "members": [{"by": u.id, "qty": b.qty}]})
        r.value = v; db.commit()
    return _view(next(g for g in v["items"] if g["id"] == gid), u, M.now_ms())

def _change(db: Session, u: M.User, sid: str, gid: str, qty: int) -> dict:
    s = _store(db, u, sid); r = kv_lock(db, GROUP, s.id, {"items": []}); v = copy.deepcopy(r.value) if isinstance(r.value, dict) else {"items": []}; now = M.now_ms()
    g = next((x for x in v.get("items", []) if x["id"] == gid), None)
    if not g: raise HTTPException(404, "Group buy not found")
    if g["state"] != "open" or now >= g["until"]: raise HTTPException(409, "This group buy is closed")
    rest = [m for m in g["members"] if m["by"] != u.id]
    if qty and len(rest) + 1 > B.settings(db)["groupMost"]: raise HTTPException(409, "This group is full")
    g["members"] = rest + ([{"by": u.id, "qty": qty}] if qty else [])
    if sum(m["qty"] for m in g["members"]) >= g["need"]: g["state"] = "full"
    r.value = v; db.commit(); return _view(g, u, now)

@router.post("/shop/stores/{sid}/group-buys/{gid}/join")
def group_join(sid: str, gid: str, b: JoinIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _change(db, u, sid, gid, b.qty)

@router.post("/shop/stores/{sid}/group-buys/{gid}/leave")
def group_leave(sid: str, gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _change(db, u, sid, gid, 0)


# ---- 15 shop counter in Hush: the store's existing 1:1 chat (routes_shop.chat, open_dm), plus a bill ----
IDX, BILL = "shop_counter", "shop_bill"

def _bill(db: Session, cid: str) -> dict | None:
    r = db.get(M.KV, (BILL, cid)); return r.value if r and isinstance(r.value, dict) else None

@router.post("/shop/stores/{sid}/counter")
def counter_open(sid: str, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """The customer asks the store for a bill, in THE 1:1 chat with the store (only the customer starts it)."""
    from .routes_chat import add_message, open_dm
    s = db.get(S.ShopStore, sid)
    if not s or s.state != "open" or s.owner_id == u.id: raise HTTPException(404, "Not available")
    _on(db, u, "shopCounter", s); c = open_dm(db, u, db.get(M.User, s.owner_id))
    r = kv_lock(db, IDX, s.id, {"chats": []}); v = copy.deepcopy(r.value) if isinstance(r.value, dict) else {"chats": []}
    if cid_new := c.id not in v.get("chats", []):
        v["chats"] = (v.get("chats", []) + [c.id])[-500:]; r.value = v
        rb = kv_lock(db, BILL, c.id, {}); rb.value = {"store": s.id, "buyer": u.id, "bill": None}
        ro = kv_lock(db, IDX, f"{s.id}:{u.id}", {}); ro.value = {"chat": c.id}
        add_message(db, c, u, "system", "Asked the store for a bill.")
    db.commit(); return {"chat": c.id, "new": cid_new}

@router.get("/shop/stores/{sid}/counter")
def counter_mine(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The customer's bill from this store, if they asked for one."""
    s = db.get(S.ShopStore, sid)
    if not s: raise HTTPException(404, "Not available")
    _on(db, u, "shopCounter", s); r = db.get(M.KV, (IDX, f"{s.id}:{u.id}")); cid = (r.value or {}).get("chat") if r else None
    x = _bill(db, cid) if cid else None
    return {"chat": cid if x else None, "bill": x.get("bill") if x and x.get("store") == s.id and x.get("buyer") == u.id else None}

@router.get("/shop/stores/{sid}/bill-counters")
def counters(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Customers who asked this store for a bill, newest first: no names here, the chat itself shows them. The owner's chats only."""
    s = B.store_of(db, u, sid, "orders"); _on(db, u, "shopCounter", s); r = db.get(M.KV, (IDX, s.id)); out = []
    for cid in reversed(((r.value or {}).get("chats", []) if r else [])[-50:]):
        x = _bill(db, cid)
        if x and x.get("store") == s.id: out.append({"chat": cid, "billed": bool(x.get("bill")), "at": (x.get("bill") or {}).get("at")})
    return {"items": out, "mayOpen": u.id == s.owner_id}

class BillLine(BaseModel): productId: str = Field(max_length=40); qty: int = Field(ge=1, le=99)
class BillIn(BaseModel): lines: list[BillLine] = Field(min_length=1, max_length=100)

@router.post("/shop/stores/{sid}/bill-counters/{cid}/bill")
def counter_bill(sid: str, cid: str, b: BillIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A bill of the store's own live products at its own prices. Sent in the chat by the store's owner; nothing is paid here."""
    from .routes_chat import add_message
    s = B.store_of(db, u, sid, "orders"); _on(db, u, "shopCounter", s); rb = db.get(M.KV, (BILL, cid), with_for_update=True); x = rb.value if rb and isinstance(rb.value, dict) else None
    c = db.get(M.Conv, cid); owner = db.get(M.User, s.owner_id)
    if not x or x.get("store") != s.id or not c or owner.id not in (c.members or []): raise HTTPException(404, "Not found")
    if len(b.lines) > B.settings(db)["counterLines"]: raise HTTPException(422, "Too many lines")
    lines, total = [], 0
    for ln in b.lines:
        i = db.get(S.ShopItem, ln.productId); p = db.get(M.Product, ln.productId)
        if not i or i.store_id != s.id or i.state != "live" or not p or not p.price: raise HTTPException(404, "Product not found")
        lines.append({"productId": p.id, "name": p.title, "qty": ln.qty, "price": p.price}); total += p.price * ln.qty
    bill = {"lines": lines, "total": total, "at": M.now_ms()}; rb.value = {**x, "bill": bill}
    add_message(db, c, owner, "system", f"Bill: {len(lines)} items, total \u20b9{total / 100:,.2f}. Open the store to put it in your cart."); db.commit(); return {"bill": bill}


# ---- 31 one trip, many stops ----
@router.get("/lift/trips/{tid}/shop-jobs")
def trip_jobs(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy import select
    from .lift import HOLE, _hide_about, along, metres
    from .models_lift import LiftTrip
    from .models_shop_drivers import ShopJob as J
    from .shop_drivers import apart
    t = db.get(LiftTrip, tid)
    if not t or t.driver_id != u.id or t.state != "open" or not t.parcels: raise HTTPException(404, "Not found")
    if not (B.on(db, u, "shop") and B.on(db, u, "multiStop", None) and SA_open(db, t)): raise HTTPException(404, "Not available")
    near = B.settings(db)["multiStopM"]; e = near / 85_000; out = []
    js = list(db.scalars(select(J).where(J.state == "open", J.driver_id.is_(None), J.own_only.is_(False), J.work.in_(("stores", "food")), J.from_lat.between(t.lat0 - e, t.lat1 + e), J.from_lng.between(t.lng0 - e, t.lng1 + e)).order_by(J.at, J.id).limit(200))); shut = {y for _, y in apart(db, [u.id], [x for j in js for x in (j.buyer_id, j.sender_id)])}
    for j in js:
        if u.id in (j.buyer_id, j.sender_id) or shut & {j.buyer_id, j.sender_id}: continue      # as in the usual list: one blocked the other, or it is their own order
        if j.to_lat is None or j.from_lat is None or (a := along(t.line, j.from_lat, j.from_lng, near)) is None: continue      # a store is a public place: exact
        # The customer's door is not. A driver can lay one trip after another beside it, so only the middle of its moved circle is ever compared (as in lift._open), and 2 km more still fit: nobody on the way is lost
        c = _hide_about(f"door:{j.buyer_id or ''}", [j.to_lat, j.to_lng]); z = along(t.line, *c, near + 2000)
        if z is not None and (a <= z or metres(j.from_lat, j.from_lng, *c) <= HOLE): out.append((min((k for k in range(near, near + 2000, 500) if along(t.line, *c, k) is not None), default=near + 2000), {"id": j.id, "from": j.from_name, "to": j.to_area, "packets": j.packets, "pay": j.pay_paise}))
    return {"items": [x for _, x in sorted(out, key=lambda x: x[0])[:20]]}      # the ones least out of the way first, in steps of half a kilometre

def SA_open(db: Session, t) -> bool:
    from .shop_admin import open_at
    return open_at(db, "multiStop", t.state_code, t.district)
