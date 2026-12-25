"""Right now nearby and My cart is here (ideas26 #3 nearNow, #18 cartHere; both OFF; owner yes 26 Dec).
  GET  /near/now                                  public posts of the last limits.nearNowHours hours in the person's own town, grouped by the place name their author wrote
  GET|PUT /me/cart {what, place, minutes, lat?, lng?} · PUT /me/cart/place {place, lat?, lng?} · POST /me/cart/off
  GET  /carts/near · PUT /carts/{uid}/tell {on}   sellers of my town who are out now; tell me when this one is out
Near now shows only posts for everybody, by adults, with a public place name; a place called home is left out; nothing older than a day.
A cart is where the seller says it is, only while they keep it on; it ends by itself. The street name always works. An exact point is taken, kept and given only through the one
place gate (location_gate.allowed), and only the newest one, never a trail. How near it is, the buyer's phone works out: this server never asks for or stores the buyer's place.
KV carthere {uid} {by, what, place, town, at, until, lat, lng}; cartfollow {seller}:{uid} {at, day}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import insert_once, kv_lock, kv_ms, kv_put
from .ratelimit import write_limit
from .security import audit, current_user

NOW, CART, NS, FOL = "nearNow", "cartHere", "carthere", "cartfollow"
router = APIRouter(tags=["near-now"])


@router.get("/near/now")
def near_now(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, NOW); t = N.town(u); hours = N.count(db, u, "limits.nearNowHours", 3, 1, 24)
    from .adult import is_known_adult
    from .routes_feed import blocked_ids, can_see
    from .serial import area, safe_place
    city, since = N.norm(u.city), M.now_ms() - hours * N.HOUR
    q = select(M.Post, M.User).join(M.User, M.User.id == M.Post.author_id).where(
        M.Post.at > since, M.Post.hidden == False, M.Post.audience == "public", M.Post.publish_at.is_(None), M.Post.place.isnot(None),  # noqa: E712
        or_(func.lower(func.trim(M.User.city)) == city, func.lower(M.Post.place).contains(city, autoescape=True))).order_by(M.Post.at.desc()).limit(300)
    no = blocked_ids(db, u); groups: dict = {}; open_place = _gate(db, u)
    for p, a in db.execute(q):
        name = safe_place(p.place)
        if name and "," in name and city not in N.norm(name): continue      # "Lalbagh, Bengaluru" by somebody of my town is not near me
        if not name or N.HOMES.search(name) or a.id in no or a.suspended or not is_known_adult(a) or not can_see(db, p, u): continue
        g = groups.setdefault(N.norm(name), {"place": name, "count": 0, "newest": p.at, "posts": []}); g["count"] += 1
        if open_place and "at" not in g and (x := area(p)): g["at"] = {"lat": x[0], "lng": x[1]}      # about 1 km, and only where places are open for this person
        if len(g["posts"]) < 6: g["posts"].append({"id": p.id, "text": " ".join((p.text or "").split())[:90], "picture": p.media_url if (p.media_kind or "image") == "image" else None, "video": p.media_kind == "video", "at": p.at, "by": N.person(db, a.id)})
    out = sorted(groups.values(), key=lambda g: (-g["count"], -g["newest"]))[:50]
    return {"town": u.city, "hours": hours, "places": out, "total": sum(g["count"] for g in out)}


def _gate(db: Session, u: M.User) -> bool:
    from .location_gate import allowed
    return allowed(db, u)

def _point(db: Session, u: M.User, lat: float | None, lng: float | None) -> dict:
    return {"lat": round(lat, 5), "lng": round(lng, 5)} if lat is not None and lng is not None and _gate(db, u) else {}

def _live(v: dict) -> bool: return bool(v) and v.get("until", 0) > M.now_ms()
def _show(db: Session, v: dict, viewer: M.User) -> dict:
    out = {"id": v["by"], "by": N.person(db, v["by"]), "what": v["what"], "place": v["place"], "at": v["at"], "until": v["until"]}
    if v.get("lat") is not None and _gate(db, viewer) and _gate(db, db.get(M.User, v["by"])): out |= {"lat": v["lat"], "lng": v["lng"]}
    return out


class PlaceIn(BaseModel):
    place: str = Field(min_length=2, max_length=80); lat: float | None = Field(None, ge=-90, le=90); lng: float | None = Field(None, ge=-180, le=180)
class CartIn(PlaceIn): what: str = Field(min_length=2, max_length=60); minutes: int = Field(120, ge=15, le=720)

def _seller(db: Session, u: M.User) -> str: N.need(db, u, CART); N.adult(u, "My cart is here"); return N.town(u)

@router.get("/me/cart")
def my_cart(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _seller(db, u); v = N.get(db, NS, u.id)
    return {"on": _live(v), "cart": _show(db, v, u) if _live(v) else None, "last": {"what": v["what"]} if v.get("what") else None, "waiting": N.how_many(db, FOL, f"{u.id}:"), "exact": _gate(db, u),
            "maxMinutes": N.count(db, u, "limits.cartMinutes", 480, 15, 720)}

@router.put("/me/cart")
def start(b: CartIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    t = _seller(db, u); most = N.count(db, u, "limits.cartMinutes", 480, 15, 720)
    if b.minutes > most: raise HTTPException(422, f"It can stay on {most} minutes at most")
    old = kv_lock(db, NS, u.id, {}); was = _live(old.value); now = M.now_ms()
    v = {"by": u.id, "what": N.words(b.what, 2), "place": N.place(b.place), "town": t, "at": now, "until": now + b.minutes * 60_000, **_point(db, u, b.lat, b.lng)}
    kv_put(db, NS, u.id, v)
    from . import safety_words; safety_words.look(db, u, "hush", f"{v['what']} {v['place']}", f"cart:{u.id}")
    told, d = [], N.today()
    for r in ([] if was else N.many(db, FOL, f"{u.id}:")[:1000]):
        o = db.get(M.User, r.key.split(":")[1])
        if r.value.get("day") != d and N.same_town(o, t) and N.meets(db, u, o): r.value = {**r.value, "day": d}; told.append(o.id)
    if not was: audit(db, u.handle, "cart.on", f"{b.minutes} minutes")
    db.commit()
    for i in told: N.tell(i, f"{u.name} is out now", f"{v['what']}, {v['place']}", "CartHere", {"id": u.id})
    return my_cart(u, db)

@router.put("/me/cart/place")
def move(b: PlaceIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    _seller(db, u); r = kv_lock(db, NS, u.id, {})
    if not _live(r.value): raise HTTPException(409, "Your cart is not on")
    r.value = {**{k: v for k, v in r.value.items() if k not in ("lat", "lng")}, "place": N.place(b.place), "at": M.now_ms(), **_point(db, u, b.lat, b.lng)}; db.commit(); return my_cart(u, db)

@router.post("/me/cart/off")
def stop(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Works with the switch off too. The place goes at once; only what they sell stays, for next time."""
    r = kv_lock(db, NS, u.id, {})
    if r.value: r.value = {"by": u.id, "what": r.value.get("what", ""), "until": 0}
    db.commit(); return {"on": False}

@router.get("/carts/near")
def near_carts(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, CART); t = N.town(u); out = []; mine = {r.key.split(":")[0] for r in db.scalars(select(M.KV).where(M.KV.ns == FOL, M.KV.key.endswith(f":{u.id}", autoescape=True)))}
    from .feature_center import may
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["town"].as_string() == t, kv_ms("until") > M.now_ms()).order_by(kv_ms("at").desc()).limit(200)):
        o = db.get(M.User, r.key)
        if N.meets(db, u, o) and may(db, o, CART): out.append({**_show(db, r.value, u), "tell": r.key in mine})
    return {"town": u.city, "items": out, "following": len(mine)}

class OnIn(BaseModel): on: bool

@router.put("/carts/{uid}/tell")
def tell_me(uid: str, b: OnIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    k = f"{uid}:{u.id}"
    if not b.on:
        if r := db.get(M.KV, (FOL, k[:80])): db.delete(r)
        db.commit(); return {"on": False}
    N.need(db, u, CART)
    if not N.meets(db, u, db.get(M.User, uid)) or not N.get(db, NS, uid): raise HTTPException(404, "Not found")
    insert_once(db, M.KV, ns=FOL, key=k, value={"at": M.now_ms()}); db.commit(); return {"on": True}


def sweep(db: Session) -> int:
    """A cart whose time is over: its place goes."""
    n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["place"].isnot(None), M.KV.value["place"].as_string().isnot(None), kv_ms("until") <= M.now_ms()).limit(200).with_for_update(skip_locked=True)):
        r.value = {"by": r.value["by"], "what": r.value.get("what", ""), "until": 0}; n += 1
    db.commit(); return n
