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
from .security import audit, current_user

router = APIRouter(tags=["next-shop"])
B.NUMBERS.update({"heroJobs": (25, 1, 1000, "Trusted nearby: finished visits needed"), "heroStars10": (45, 30, 50, "Trusted nearby: lowest stars, times ten (45 = 4.5)"),
                  "groupMost": (20, 2, 200, "Group buy: most people in one"), "groupHoursMost": (72, 1, 336, "Group buy: longest it stays open, hours")})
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
