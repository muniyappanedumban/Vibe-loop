"""Around our own apps (owner 16 Dec, OWN_APPS_PLAN.md): what people do with each other before they order there. Nothing here calls those apps, orders or pays.

  GET/PUT /own-people/me                    which of these parts the person wants to see; their own notes: food choices, what a ride must be like, the way to the door
  GET     /own-family                       people who said yes, whom I asked, who asked me. The notes of somebody who said yes
  PUT     /own-family/asks {handle}         ask a friend; POST /own-family/{uid}/answer {yes}; DELETE /own-family/{uid}   either side, at any time
  POST    /own-family/{uid}/told {kind}     "I sent you food / a ride": one notification, pressed by the person
  GET     /own-together/{cid}               the list of one chat: who wants what. POST starts it, PATCH changes or closes it, DELETE ends it
  PUT/DELETE /own-together/{cid}/mine       my own line. An amount is what that person typed, never a price of the app

Switches: ownTogether, ownFamily, ownLost, ownNotes; all OFF, all need ownApps. KV "ownpeople": {uid} = choices and notes (notes sealed), {asker}:{other} = {state, at}.
KV "owntogether": o:{chat}:{starter} = the order, r:{chat}:{person} = one line (sealed). Each goes when its person leaves (erase_extra.BY_PERSON); an order nobody closed goes by itself (sweep)."""
import json, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, own_apps as OA
from .config_resolver import BASE
from .crypto_store import decrypt, encrypt
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["own apps"]); ME, TO = "ownpeople", "owntogether"; DAY = 86_400_000
PARTS = {"together": "ownTogether", "family": "ownFamily", "lost": "ownLost", "notes": "ownNotes"}
for _k in PARTS.values(): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop8", "normal", ["ownApps"]))
LIMITS = {"ownFamilyPeople": 6, "ownFamilyTellsADay": 5, "ownTogetherHours": 24, "ownTogetherPeople": 60}      # user_app.SETTINGS: the admin changes them


def may(db: Session, u: M.User, part: str) -> bool:
    from .realtime import feature
    return OA.on(db, u) and feature(db, u, PARTS[part]) is True
def need(db: Session, u: M.User, part: str) -> None:
    if not may(db, u, part): raise HTTPException(404, "Not available")
def limit(db: Session, key: str) -> int:
    from .user_app import limit as read
    return read(db, f"limits.{key}", LIMITS[key], 1, 500)
def _seal(v: dict) -> str: return encrypt(json.dumps(v, ensure_ascii=False))
def _open(s: str | None) -> dict: return json.loads(decrypt(s)) if s else {}
def _who(p: M.User) -> dict: return {"id": p.id, "name": p.name or p.handle, "handle": p.handle}


# ---------------------------------------------------------------- mine
class Food(BaseModel):
    model_config = ConfigDict(extra="forbid")
    eats: Literal["", "veg", "egg", "all", "jain"] = ""; no: list[Literal["onion", "garlic", "nuts", "milk", "gluten", "egg", "beef", "pork"]] = Field(default_factory=list, max_length=8); spice: Literal["", "mild", "normal", "hot"] = ""; text: str = Field("", max_length=200)
class Gate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field("", max_length=300); photo: str | None = Field(None, max_length=300)
class Notes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    food: Food = Food(); ride: str = Field("", max_length=200); gate: Gate = Gate()
class MeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parts: dict[Literal["together", "family", "lost", "notes"], StrictBool] = {}; notes: Notes | None = None

def _row(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (ME, uid)); return dict(r.value or {}) if r else {}
def _photo(db: Session, url: str | None, viewer: str) -> str | None:
    from .media_scope import viewer_links
    return viewer_links(db, url, viewer) if url else None
def notes_of(db: Session, uid: str, viewer: str) -> dict:
    n = Notes(**_open(_row(db, uid).get("notes"))).model_dump(); n["gate"]["photo"] = _photo(db, n["gate"]["photo"], viewer); return n
def wants(db: Session, u: M.User, part: str) -> bool: return may(db, u, part) and part not in (_row(db, u.id).get("off") or [])

@router.get("/own-people/me")
def me(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    OA.need(db, u); off = _row(db, u.id).get("off") or []
    return {"parts": {p: {"allowed": may(db, u, p), "on": p not in off} for p in PARTS}, "notes": notes_of(db, u.id, u.id) if may(db, u, "notes") else None}

@router.put("/own-people/me")
def put_me(b: MeIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    OA.need(db, u); r = kv_lock(db, ME, u.id); v = dict(r.value or {}); off = set(v.get("off") or [])
    for p, on in b.parts.items():
        if not may(db, u, p): raise HTTPException(404, "Not available")
        (off.discard if on else off.add)(p)
    if b.notes is not None:
        need(db, u, "notes"); n = b.notes.model_dump(); was = _open(v.get("notes")).get("gate", {}).get("photo"); new = n["gate"]["photo"]
        if new and _mid(new) == _mid(was): new = was      # the page sends back the short-lived link it got
        elif new: _keep_private(db, u, new)
        if was and was != new: _forget_photo(db, u.id)
        n["gate"]["photo"] = new; v["notes"] = _seal(n)
    r.value = {**v, "off": sorted(off)}; db.commit(); return me(u, db)

def _mid(url: str | None) -> str | None:
    from .media_scope import _mid as mid
    return mid(url) if url else None
def _forget_photo(db: Session, uid: str) -> None:
    for x in db.scalars(select(M.MediaUse).where(M.MediaUse.place == "own_gate", M.MediaUse.ref_id == uid)): db.delete(x)
    db.flush()
def _keep_private(db: Session, u: M.User, url: str) -> None:
    """A photo of somebody's door: opened only by them and by those they said yes to (media_scope.may_view)."""
    from . import media_scope as MS, shop_base as B
    B.files(db, u, [url], 1); db.flush(); _forget_photo(db, u.id)
    db.merge(M.MediaUse(media_id=MS._mid(url), place="own_gate", ref_id=u.id, audience=MS.AUDIENCE, owner_id=u.id)); db.flush(); MS.recompute(db, [MS._mid(url)])


# ---------------------------------------------------------------- for my family: the one who receives says yes first
def _near(db: Session, a: M.User, b: M.User | None) -> bool:
    from .family_shield import _near as near
    return near(db, a, b)
def linked(db: Session, asker: str, other: str) -> bool:
    r = db.get(M.KV, (ME, f"{asker}:{other}")); return bool(r and (r.value or {}).get("state") == "yes")
def sees_gate(db: Session, owner: str, viewer: str) -> bool:
    a, b = db.get(M.User, viewer), db.get(M.User, owner); return bool(a and b and may(db, a, "family") and linked(db, viewer, owner) and _near(db, a, b))
def _links(db: Session, uid: str, mine: bool) -> list[M.KV]:
    k = M.KV.key.startswith(f"{uid}:", autoescape=True) if mine else M.KV.key.endswith(f":{uid}", autoescape=True)
    return list(db.scalars(select(M.KV).where(M.KV.ns == ME, k).order_by(M.KV.key).limit(100)))

@router.get("/own-family")
def family(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "family"); people, asks = [], []
    for r in _links(db, u.id, True):
        p = db.get(M.User, r.key.split(":")[1])
        if not _near(db, u, p): continue
        yes = (r.value or {}).get("state") == "yes"; people.append({**_who(p), "state": "yes" if yes else "asked", "notes": notes_of(db, p.id, u.id) if yes and may(db, p, "notes") else None})
    for r in _links(db, u.id, False):
        p = db.get(M.User, r.key.split(":")[0])
        if _near(db, u, p): asks.append({**_who(p), "state": (r.value or {}).get("state")})
    return {"people": people, "asks": asks, "most": limit(db, "ownFamilyPeople")}

class AskIn(BaseModel): handle: str = Field(min_length=2, max_length=40)
@router.put("/own-family/asks")
def ask(b: AskIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """The same answer for "no such person" and "not your friend": nothing is learnt by guessing names."""
    need(db, u, "family"); t = db.scalar(select(M.User).where(M.User.handle == ("@" + b.handle.strip().lstrip("@")).lower()))
    if not t or t.id == u.id or not _near(db, u, t) or not may(db, t, "family"): raise HTTPException(404, "Choose one of your friends")
    kv_lock(db, ME, u.id)      # two taps can't ask twice or pass the limit
    if db.get(M.KV, (ME, f"{u.id}:{t.id}")): db.commit(); return family(u, db)
    if len(_links(db, u.id, True)) >= limit(db, "ownFamilyPeople"): raise HTTPException(409, "Your family list is full. Take somebody off first")
    db.add(M.KV(ns=ME, key=f"{u.id}:{t.id}", value={"state": "asked", "at": M.now_ms()}))
    db.add(M.Notice(user_id=t.id, kind="account", title=f"{u.name or u.handle} wants to order for you"[:120], body="Say yes, and they see your food choices and the way to your door. You can stop it any time.", route="OwnFamily", params={}))
    audit(db, u.handle, "ownfamily.ask", t.id); db.commit(); return family(u, db)

class YesIn(BaseModel): yes: StrictBool
@router.post("/own-family/{uid}/answer")
def answer(uid: str, b: YesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.scalars(select(M.KV).where(M.KV.ns == ME, M.KV.key == f"{uid[:40]}:{u.id}").with_for_update()).first()
    if not b.yes:      # a no is always possible, also with the switch off
        if r: db.delete(r); db.commit()
        return {"state": None}
    need(db, u, "family")
    if not r or not _near(db, u, db.get(M.User, uid[:40])): raise HTTPException(404, "Nothing to answer")
    r.value = {**(r.value or {}), "state": "yes", "at": M.now_ms()}; db.commit(); return {"state": "yes"}

@router.delete("/own-family/{uid}")
def leave(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Either side, at any time, also with the switch off."""
    for k in (f"{u.id}:{uid[:40]}", f"{uid[:40]}:{u.id}"):
        if r := db.get(M.KV, (ME, k)): db.delete(r)
    db.commit(); return {"state": None}

class ToldIn(BaseModel): kind: Literal["food", "ride"]
@router.post("/own-family/{uid}/told")
def told(uid: str, b: ToldIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    need(db, u, "family"); r = db.scalars(select(M.KV).where(M.KV.ns == ME, M.KV.key == f"{u.id}:{uid[:40]}").with_for_update()).first(); t = db.get(M.User, uid[:40])
    if not r or (r.value or {}).get("state") != "yes" or not _near(db, u, t): raise HTTPException(409, "They haven't said yes yet")
    now = M.now_ms(); v = dict(r.value); past = [x for x in v.get("told") or [] if x > now - DAY]; most = limit(db, "ownFamilyTellsADay")
    if len(past) >= most: raise HTTPException(429, f"At most {most} times a day. Write to them instead")
    r.value = {**v, "told": [*past, now]}; name = u.name or u.handle
    db.add(M.Notice(user_id=t.id, kind="account", title=(f"{name} ordered food for you" if b.kind == "food" else f"{name} booked a ride for you")[:120], body="Ask them when it comes, or for the link to follow it.", route="OwnFamily", params={}))
    db.commit(); return {"ok": True}


# ---------------------------------------------------------------- order together: one list in a chat, at most one at a time
def _chat(db: Session, cid: str, u: M.User) -> M.Conv:
    from .routes_chat import get_conv
    from . import shop_group as SG
    if not (may(db, u, "together") or SG.on(db, u)): raise HTTPException(404, "Not available")
    return get_conv(db, cid, u)
def _rows(db: Session, kind: str, cid: str) -> list[M.KV]: return list(db.scalars(select(M.KV).where(M.KV.ns == TO, M.KV.key.startswith(f"{kind}:{cid}:", autoescape=True)).order_by(M.KV.key)))
def _order(db: Session, cid: str) -> M.KV | None:
    o = next(iter(_rows(db, "o", cid)), None)
    return o if o and (o.value or {}).get("at", 0) > M.now_ms() - limit(db, "ownTogetherHours") * 3_600_000 else None
def _clear(db: Session, cid: str) -> None:
    for r in (*_rows(db, "o", cid), *_rows(db, "r", cid)): db.delete(r)
    db.flush()

def shown(db: Session, c: M.Conv, u: M.User) -> dict:
    from .leaving import gone_for
    o = _order(db, c.id)
    if not o: return {"order": None}
    v = o.value; by = o.key.split(":")[-1]; rows = []; inside = set(c.members or [])
    def name(uid: str) -> str:
        p = db.get(M.User, uid); return "Somebody" if not p or p.suspended or gone_for(u, p) else p.name or p.handle
    for r in _rows(db, "r", c.id):
        uid = r.key.split(":")[-1]
        if uid in inside and (r.value or {}).get("order") == v["id"]: x = _open(r.value.get("enc")); rows.append({"id": uid, "name": name(uid), "mine": uid == u.id, "text": x.get("text", ""), "amount": x.get("amount"), **({"items": x["items"]} if x.get("items") else {})})
    s = _open(v.get("enc")); fee = s.get("fee"); n = len(rows); known = [x["amount"] for x in rows if x["amount"] is not None]
    # The delivery is shared in whole paise; what is left over by rounding is the starter's.
    share = fee // n if fee and n else None
    return {"order": {"id": v["id"], "app": v["app"], "place": s.get("place", ""), "ends": v.get("ends"), "open": v.get("open") is not False and not (v.get("ends") and v["ends"] < M.now_ms()), "by": {"id": by, "name": name(by)}, "mine": by == u.id, "fee": fee,
                      "share": share, "typed": sum(known) if known else None, "missing": n - len(known), "rows": rows, **({"store": {"id": s["store"], "name": s.get("place", "")}, "done": v.get("done")} if s.get("store") else {})}}

@router.get("/own-together/{cid}")
def together(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return shown(db, _chat(db, cid, u), u)

class StartIn(BaseModel): app: str = Field(pattern=r"^[a-z][a-z0-9]{1,30}$"); storeId: str | None = Field(None, max_length=40); place: str = Field("", max_length=80); ends: int | None = Field(None, ge=0); fee: int | None = Field(None, ge=0, le=10_000_000)
class ChangeIn(BaseModel): place: str | None = Field(None, max_length=80); ends: int | None = Field(None, ge=0); fee: int | None = Field(None, ge=0, le=10_000_000); open: StrictBool | None = None
class ItemIn(BaseModel): productId: str = Field(max_length=40); variantId: str | None = Field(None, max_length=40); qty: int = Field(ge=1, le=99); picks: list[str] = Field(default_factory=list, max_length=20)
class LineIn(BaseModel): text: str = Field("", max_length=200); items: list[ItemIn] | None = Field(None, max_length=20); amount: int | None = Field(None, ge=0, le=100_000_000)

def _lock(db: Session, c: M.Conv) -> None: db.execute(select(M.Conv.id).where(M.Conv.id == c.id).with_for_update())
def _ends(db: Session, ends: int | None) -> int | None:
    if ends is not None and not M.now_ms() < ends <= M.now_ms() + limit(db, "ownTogetherHours") * 3_600_000: raise HTTPException(422, "Choose a time later today")
    return ends

@router.post("/own-together/{cid}")
def start(cid: str, b: StartIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from . import shop_group as SG
    c = _chat(db, cid, u)
    if b.app == SG.APP:      # a store of our own shop: real products, one cart
        s = SG.store(db, u, b.storeId or ""); _lock(db, c)
        if (o := _order(db, c.id)) and not o.value.get("done"): raise HTTPException(409, "This chat has an order already. Add your food to it")
        _clear(db, c.id); db.add(M.KV(ns=TO, key=f"o:{c.id}:{u.id}", value={"id": "owt_" + secrets.token_hex(8), "app": b.app, "at": M.now_ms(), "ends": _ends(db, b.ends), "open": True, "enc": _seal({"place": s.name, "fee": None, "store": s.id})})); db.commit(); return shown(db, c, u)
    need(db, u, "together"); a = OA.row_of(db, b.app)
    if OA.CODE.get(b.app) == "ride": raise HTTPException(422, "Choose an app with food")
    if not any(x["id"] == b.app and x["here"] for x in OA.listed(db, u, "android")["items"]): raise HTTPException(409, f"{a['name']} isn't open in your area")
    _lock(db, c)
    if _order(db, c.id): raise HTTPException(409, "This chat has an order already. Add your food to it")
    _clear(db, c.id); db.add(M.KV(ns=TO, key=f"o:{c.id}:{u.id}", value={"id": "owt_" + secrets.token_hex(8), "app": b.app, "at": M.now_ms(), "ends": _ends(db, b.ends), "open": True, "enc": _seal({"place": b.place.strip(), "fee": b.fee})})); db.commit(); return shown(db, c, u)

def _own_order(db: Session, c: M.Conv, u: M.User) -> M.KV:
    _lock(db, c); o = _order(db, c.id)
    if not o: raise HTTPException(404, "This order is over")
    if o.key != f"o:{c.id}:{u.id}": raise HTTPException(403, "Only the person who started it can change this")
    return o

@router.patch("/own-together/{cid}")
def change(cid: str, b: ChangeIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from . import shop_group as SG
    c = _chat(db, cid, u); o = _own_order(db, c, u); v = dict(o.value); s = _open(v.get("enc")); said = b.model_fields_set
    if v.get("done"): raise HTTPException(409, "It is ordered already")
    if s.get("store"):
        said = said - {"place", "fee"}      # the store's own name and price
        if b.open: SG.empty(db, u, v["id"])      # open again: it comes out of the cart, so nothing is ordered twice
    if "place" in said: s["place"] = (b.place or "").strip()
    if "fee" in said: s["fee"] = b.fee
    if "ends" in said: v["ends"] = _ends(db, b.ends)
    if b.open is not None:
        v["open"] = b.open
        if b.open and v.get("ends") and v["ends"] < M.now_ms(): v["ends"] = None      # opened again after its time: open until it is closed
    o.value = {**v, "enc": _seal(s)}; db.commit(); return shown(db, c, u)

@router.delete("/own-together/{cid}")
def end(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import shop_group as SG
    c = _chat(db, cid, u); o = _own_order(db, c, u); SG.empty(db, u, o.value["id"]); _clear(db, c.id); db.commit(); return {"order": None}

@router.post("/own-together/{cid}/cart")
def into_cart(cid: str, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    """A list of a LoopVib store: closed, and all of it in the starter's cart. The price, the stock and the age are asked again there and at the order."""
    from . import shop_group as SG
    c = _chat(db, cid, u); o = _own_order(db, c, u); s = _open(o.value.get("enc")); now = shown(db, c, u)["order"]
    if not s.get("store"): raise HTTPException(404, "Not available")
    if o.value.get("done"): raise HTTPException(409, "It is ordered already")
    SG.store(db, u, s["store"]); rows = [r["items"] for r in now["rows"] if r.get("items")]
    if not rows: raise HTTPException(409, "Nobody added anything yet")
    o.value = {**o.value, "open": False}; SG.fill(db, u, c.id, o.value["id"], s["store"], rows); db.commit(); return shown(db, c, u)

@router.put("/own-together/{cid}/mine")
def put_line(cid: str, b: LineIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    c = _chat(db, cid, u); _lock(db, c); now = shown(db, c, u)["order"]
    if not now: raise HTTPException(404, "This order is over")
    if not now["open"]: raise HTTPException(409, "It is closed. Ask the person who orders")
    from . import shop_group as SG
    items = None; amount = b.amount; text = " ".join(b.text.split())
    if now.get("store"):
        SG.store(db, u, now["store"]["id"])
        if not b.items: raise HTTPException(422, "Choose what you want from the store")
        items, amount = SG.priced(db, u, now["store"]["id"], [x.model_dump() for x in b.items]); text = ", ".join(f"{x['qty']} × {x['name']}" for x in items)[:600]
    if not text: raise HTTPException(422, "Write what you want")
    if not any(x["mine"] for x in now["rows"]) and len(now["rows"]) >= limit(db, "ownTogetherPeople"): raise HTTPException(409, "This order is full")
    r = kv_lock(db, TO, f"r:{c.id}:{u.id}"); r.value = {"order": now["id"], "at": M.now_ms(), "enc": _seal({"text": text, "amount": amount, **({"items": items} if items else {})})}; db.commit(); return shown(db, c, u)

@router.delete("/own-together/{cid}/mine")
def drop_line(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _chat(db, cid, u); now = shown(db, c, u)["order"]
    if now and not now["open"]: raise HTTPException(409, "It is closed. Ask the person who orders")
    if r := db.get(M.KV, (TO, f"r:{c.id}:{u.id}")): db.delete(r); db.commit()
    return shown(db, c, u)

def sweep(db: Session) -> int:
    """Orders past their time, and lines whose order is gone because its starter left."""
    old = M.now_ms() - limit(db, "ownTogetherHours") * 3_600_000; rows = list(db.scalars(select(M.KV).where(M.KV.ns == TO).order_by(M.KV.key).limit(5000))); live = {r.value.get("id") for r in rows if r.key.startswith("o:") and (r.value or {}).get("at", 0) > old}; n = 0
    for r in rows:
        if (r.value or {}).get("id" if r.key.startswith("o:") else "order") not in live and (len(rows) < 5000 or (r.value or {}).get("at", 0) <= old): db.delete(r); n += 1
    db.commit(); return n
