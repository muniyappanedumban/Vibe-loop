"""One Tap requests: one flow for flights, hotels, grocery, gifts, parcel and deals (oneTap + oneTapFlights / Hotels / Grocery / Gifts / Deals / Parcel: all OFF; known adults only).

A person asks a real LoopVib business of a town for something; the business answers in its own words. A request is only a request: no ticket, room or
delivery is booked, nothing is paid, and a price is there only when the business typed it.
  GET  /onetap/kinds                          what is on for me, my town, and whether I answer for a business
  GET  /onetap/shops?kind=&town=&after=       verified businesses that chose this kind and this town (deals: with their own live offers)
  POST /onetap/requests {key, kind, shop, fields}      once per key (a double tap gets the first one back)
  GET  /onetap/requests?side=mine|shop&before=         POST /onetap/requests/{id}/cancel | answer | chat
  GET/PUT /me/onetap-shop {kinds, town}       the business chooses; owner and admins of its workspace
  GET  /admin/onetap/requests                 counts per kind, the businesses. No person, no words
  POST /admin/onetap/shops/{uid}/hide {kind, hidden, reason}

Stored in KV, as bookings and orders with a business are (biz_shop, "bizorder"), but in rows of its own because the rules differ: the words are encrypted and
the whole row goes with either person. NS key = "<person>:<business owner>:<app's own key>", so the primary key is the guard against a double tap, and
erase_extra.BY_PERSON finds both sides. SHOP key = the business owner. Purged limits.onetapKeepDays after the request is over (purge, from onetap_loop)."""
import datetime as dt, hashlib, json, re, unicodedata
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, cast, delete, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .adult import is_known_adult
from .db import get_db
from .kvutil import kv_lock, kv_ms
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["onetap"])
NS, SHOP, DAY, PAGE = "onetapreq", "onetapshop", 86_400_000, 50
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
KINDS = {"flights": "oneTapFlights", "hotels": "oneTapHotels", "grocery": "oneTapGrocery", "gifts": "oneTapGifts", "parcel": "oneTapParcel", "deals": "oneTapDeals"}
Kind = Literal["flights", "hotels", "grocery", "gifts", "parcel", "deals"]
# (field, what it is, longest). date: YYYY-MM-DD; people: 1-20. An area or a town, never an address: the rest is agreed in the chat.
FIELDS = {"flights": (("from", "area", 60), ("to", "area", 60), ("date", "date", 0), ("people", "people", 0)),
          "hotels": (("town", "area", 60), ("from", "date", 0), ("to", "date", 0), ("people", "people", 0)),
          "grocery": (("items", "text", 1000),), "gifts": (("occasion", "text", 80), ("what", "text", 400), ("by", "date", 0)),
          "parcel": (("from", "area", 60), ("to", "area", 60), ("size", "size", 0)), "deals": (("offer", "offer", 0), ("question", "text", 400))}
SIZES = ("small", "medium", "large")
OPEN = ("new", "seen", "accepted"); MAX_OPEN, MAX_DAY = 3, 20
SHOP_MOVES = {"new": ("seen", "accepted", "declined"), "seen": ("accepted", "declined"), "accepted": ("done", "declined")}
NOTICE = "onetap_request"


# ---------- who, and is it on ----------
def kind_on(db: Session, u: M.User, kind: str) -> bool:
    from .realtime import feature
    return kind in KINDS and is_known_adult(u) and feature(db, u, KINDS[kind], "glow") is True

def kinds_on(db: Session, u: M.User) -> list[str]: return [k for k in KINDS if kind_on(db, u, k)]

def _need(db: Session, u: M.User, kind: str | None = None):
    if not (kind_on(db, u, kind) if kind else kinds_on(db, u)): raise HTTPException(404, "Not available")

def _checked():
    """SQL: staff checked this business, as an advertiser or as an organisation (/org/verify leaves the advertiser row pending). Rejected or suspended by staff stays out either way."""
    org = select(M.KV.key).where(M.KV.ns == "org", M.KV.key == A.Advertiser.id, M.KV.value["verification"]["status"].as_string() == "verified").correlate(A.Advertiser).exists()
    return or_(A.Advertiser.status == "verified", and_(A.Advertiser.status == "pending", org))

def works_for(db: Session, u: M.User) -> tuple[A.Advertiser | None, str | None]:
    """The business this person answers for: its owner, or somebody of its workspace who may answer people who write in (biz_access: leads.write)."""
    from .biz_access import GRANTS, role_in
    from .enterprise import stopped
    a, role = role_in(db, u)
    if not a or not db.scalar(select(A.Advertiser.id).where(A.Advertiser.id == a.id, _checked())) or "leads.write" not in GRANTS.get(role, set()) or stopped(db, a.id): return None, None
    return a, role

def norm(town: str) -> str: return " ".join(re.sub(r"[.,;:/\\|()_'\"-]+", " ", unicodedata.normalize("NFC", town or "")).casefold().split())

def _shops(db: Session, u: M.User, where: list) -> dict[str, A.Advertiser]:
    """owner id -> business: verified by staff, not frozen, its owner is here, is a known adult and nobody blocked the other."""
    from .enterprise import stopped
    from .leaving import away_sql
    rows = db.execute(select(A.Advertiser, M.User).join(M.User, M.User.id == A.Advertiser.owner_id)
                      .where(_checked(), M.User.suspended == False, A.Advertiser.owner_id != u.id, away_sql(A.Advertiser.owner_id, u.id), *where)).all()  # noqa: E712
    return {a.owner_id: a for a, o in rows if is_known_adult(o) and not stopped(db, a.id)}

def _open_kinds(v: dict) -> list[str]: return [k for k in KINDS if k in (v.get("kinds") or []) and k not in (v.get("hidden") or [])]

def offers(db: Session, adv_ids) -> dict[str, list[dict]]:
    """Offers these businesses published themselves (routes_business_buzz) and that still run."""
    from .business_site import live
    out: dict = {}
    if not (ids := list(adv_ids)): return out
    for r in db.scalars(select(M.KV).where(live(M.now_ms()), M.KV.value["kind"].as_string() == "offer", M.KV.value["orgId"].as_string().in_(ids)).order_by(kv_ms("at").desc()).limit(200)):
        out.setdefault(r.value["orgId"], []).append({k: r.value.get(k) for k in ("id", "text", "validUntil")})
    return out


# ---------- the person ----------
@router.get("/onetap/kinds")
def kinds(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Nothing on: an empty list, so the app shows nothing of it."""
    on = kinds_on(db, u); a = works_for(db, u)[0] if on else None
    return {"kinds": on, "town": u.city or "", "shop": a.business_name if a else None, "adult": is_known_adult(u)}

@router.get("/onetap/shops")
def shops(kind: Kind, town: str = Query(min_length=2, max_length=60), after: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, kind); t = norm(town)
    if not t: raise HTTPException(400, "Write the town")
    rows = db.scalars(select(M.KV).where(M.KV.ns == SHOP, M.KV.key > after, M.KV.value["t"].as_string() == t, cast(M.KV.value, JSONB).contains({"kinds": [kind]})).order_by(M.KV.key).limit(PAGE + 1)).all()
    more = len(rows) > PAGE; rows = rows[:PAGE]; nxt = rows[-1].key if more else None; rows = [r for r in rows if kind in _open_kinds(r.value)]
    found = _shops(db, u, [A.Advertiser.owner_id.in_([r.key for r in rows])]) if rows else {}
    deals = offers(db, [a.id for a in found.values()]) if kind == "deals" else {}
    items = [{"shop": r.key, "name": a.business_name, "category": a.category, "town": r.value.get("town"), **({"offers": deals[a.id]} if kind == "deals" else {})}
             for r in rows if (a := found.get(r.key)) and (kind != "deals" or a.id in deals)]
    return {"kind": kind, "items": sorted(items, key=lambda x: x["name"].casefold()), "next": nxt}


def _date(v, name: str) -> dt.date:
    try: d = dt.date.fromisoformat(v) if isinstance(v, str) and len(v) == 10 else None
    except ValueError: d = None
    today = dt.datetime.now(IST).date()
    if not d or not today <= d <= today + dt.timedelta(days=365): raise HTTPException(400, f"{name}: choose a day from today up to a year ahead")
    return d

def read_fields(db: Session, kind: str, shop: A.Advertiser, f: dict) -> tuple[dict, dt.date | None]:
    """(exactly the fields this kind has, the last day it is about). Anything else is refused: nothing is stored that nobody asked for."""
    from .routes_meetings import check_words
    want = FIELDS[kind]; out: dict = {}; last = None
    if set(f) != {n for n, _, _ in want}: raise HTTPException(422, "Fill in: " + ", ".join(n for n, _, _ in want))
    for n, what, most in want:
        v = f[n]
        if what == "people":
            if type(v) is not int or not 1 <= v <= 20: raise HTTPException(400, "People: 1 to 20")
        elif what == "date": d = _date(v, n); last = max(last or d, d)
        elif what == "size":
            if v not in SIZES: raise HTTPException(400, "Size: small, medium or large")
        elif what == "offer":
            o = next((x for x in offers(db, [shop.id]).get(shop.id, []) if x["id"] == v), None)
            if not o: raise HTTPException(409, "This offer has ended")
            out["offerText"] = o["text"]      # as the business wrote it, so both see what was asked about also after it ends
        else:
            if not isinstance(v, str) or not (v := v.strip() if most > 100 else " ".join(v.split())): raise HTTPException(400, f"{n}: write something")
            if len(v) > most: raise HTTPException(400, f"{n}: up to {most} letters")
            check_words(v)      # no phone numbers or links: the chat is there for the detail
        out[n] = v
    if kind == "hotels" and out["to"] <= out["from"]: raise HTTPException(400, "The last day comes after the first")
    if kind in ("flights", "parcel") and norm(out["from"]) == norm(out["to"]): raise HTTPException(400, "From and to are the same place")
    return out, last

def _mine(uid: str): return M.KV.ns == NS, M.KV.key.startswith(f"{uid}:", autoescape=True)
def _of_shop(owner: str): return M.KV.ns == NS, M.KV.key.contains(f":{owner}:", autoescape=True)

class AskIn(BaseModel):
    key: str = Field(pattern=r"^[A-Za-z0-9_-]{16,32}$"); kind: Kind; shop: str = Field(max_length=40, pattern=r"^[A-Za-z0-9_-]+$"); fields: dict = Field(max_length=6)

@router.post("/onetap/requests")
def send(b: AskIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .crypto_store import encrypt
    from .routes_reviews import may_write
    _need(db, u, b.kind); may_write(db, u); a0, _ = works_for(db, u); uid = u.id
    if b.shop == uid or (a0 and a0.owner_id == b.shop): raise HTTPException(400, "That's your own shop")
    asked = hashlib.sha256(json.dumps([b.kind, b.fields], sort_keys=True, ensure_ascii=False).encode()).hexdigest(); rid = f"{uid}:{b.shop}:{b.key}"
    if old := _again(db, rid, asked, u): return old      # before the checks: the second tap of one that went through is answered, whatever changed since
    a = _shops(db, u, [A.Advertiser.owner_id == b.shop]).get(b.shop); s = db.get(M.KV, (SHOP, b.shop))
    if not a or not s or b.kind not in _open_kinds(s.value): raise HTTPException(404, "This shop doesn't take these requests here")
    fields, last = read_fields(db, b.kind, a, b.fields)
    me = db.get(M.User, uid, with_for_update=True, populate_existing=True)      # two at once are counted one after the other, and an erasure waits or is seen
    if not me or (me.settings or {}).get("deletedAt"): raise HTTPException(404, "Not available")
    if old := _again(db, rid, asked, u): return old
    now = M.now_ms(); V = M.KV.value
    n_open = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{uid}:{b.shop}:", autoescape=True), V["state"].as_string().in_(OPEN)))
    if n_open >= MAX_OPEN: raise HTTPException(409, f"Up to {MAX_OPEN} open requests with one shop")
    if db.scalar(select(func.count()).select_from(M.KV).where(*_mine(uid), kv_ms("at") > now - DAY)) >= MAX_DAY: raise HTTPException(429, f"Up to {MAX_DAY} requests a day")
    until = max(now, int(dt.datetime.combine(last, dt.time.max, IST).timestamp() * 1000)) if last else now
    db.execute(insert(M.KV).values(ns=NS, key=rid, value={"kind": b.kind, "state": "new", "at": now, "updatedAt": now, "until": until, "hash": asked, "text": encrypt(json.dumps(fields, ensure_ascii=False)), "words": None, "price": None}))
    _tell(db, _staff(db, a), uid, "New One Tap request", "Open it to see what they need.", "OneTapShop")
    audit(db, u.handle, "onetap.request", b.kind); db.commit()
    return out(db.get(M.KV, (NS, rid)), a.business_name, False)

def _again(db: Session, rid: str, asked: str, u: M.User) -> dict | None:
    r = db.get(M.KV, (NS, rid), populate_existing=True)
    if not r: return None
    if r.value.get("hash") != asked: raise HTTPException(409, "This was already sent with other contents. Nothing new was sent.")
    return out(r, _names(db, u, {rid.split(":")[1]}, True).get(rid.split(":")[1]), False)


def out(r: M.KV, name: str | None, shop: bool, chat: bool = True) -> dict:
    from .crypto_store import decrypt
    v = r.value; st = v["state"]
    return {"id": r.key, "kind": v["kind"], "state": st, "at": v["at"], "updatedAt": v["updatedAt"], "with": name, "fields": json.loads(decrypt(v["text"]) or "{}"), "words": decrypt(v["words"]) if v.get("words") else None,
            "price": v.get("price"), "moves": list(SHOP_MOVES.get(st, ())) if shop else (["cancelled"] if st in OPEN else []), "chat": bool(chat and name)}

def _names(db: Session, u: M.User, ids: set, shop: bool) -> dict[str, str]:
    """The other side by name; somebody who left, is leaving or is across a block has none."""
    from .leaving import gone_for
    from .v2common import blocked_with
    ids = {i for i in ids if i}; away = blocked_with(db, u.id, ids) if ids else set(); ps = [p for p in db.scalars(select(M.User).where(M.User.id.in_(ids or {""}))) if p.id not in away and not gone_for(u, p)]
    if not shop: return {p.id: p.name or p.handle for p in ps}
    biz = dict(db.execute(select(A.Advertiser.owner_id, A.Advertiser.business_name).where(A.Advertiser.owner_id.in_([p.id for p in ps] or [""]))).all()); return {p.id: biz[p.id] for p in ps if p.id in biz}

@router.get("/onetap/requests")
def requests(side: Literal["mine", "shop"] = "mine", before: int | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Newest first, only the kinds that are on. side=shop: for everybody who answers for the business; a customer who blocked the owner or this teammate is left out."""
    from .v2common import blocked_with
    _need(db, u); on = kinds_on(db, u); owner = None
    if side == "shop":
        a, _ = works_for(db, u)
        if not a: raise HTTPException(403, "This is for verified businesses")
        owner = a.owner_id
    q = select(M.KV).where(*(_of_shop(owner) if owner else _mine(u.id)), M.KV.value["kind"].as_string().in_(on))
    if before: q = q.where(kv_ms("at") < before)
    rows = db.scalars(q.order_by(kv_ms("at").desc(), M.KV.key).limit(PAGE + 1)).all(); more = len(rows) > PAGE; rows = rows[:PAGE]; nxt = rows[-1].value["at"] if more else None
    part = 0 if owner else 1; ids = {r.key.split(":")[part] for r in rows}
    if owner:
        hid = blocked_with(db, owner, ids) | blocked_with(db, u.id, ids); rows = [r for r in rows if r.key.split(":")[0] not in hid]
    names = _names(db, u, ids, not owner)
    return {"items": [out(r, names.get(r.key.split(":")[part]), bool(owner), not owner or owner == u.id) for r in rows], "next": nxt}


def _row(db: Session, u: M.User, rid: str, side: str | None = None) -> tuple[M.KV, bool]:
    """(the row, taken; am I the shop). Anybody else: the same 404 as for one that isn't there."""
    from .v2common import blocked_between
    no = HTTPException(404, "Request not found"); p = rid.split(":")
    if len(p) != 3: raise no
    if p[0] == u.id: shop = False
    elif (a := works_for(db, u)[0]) and a.owner_id == p[1]: shop = True
    else: raise no
    if side and (side == "shop") != shop: raise no
    if shop and any(blocked_between(db, x, p[0]) for x in {u.id, p[1]}): raise no
    r = db.get(M.KV, (NS, rid), with_for_update=True, populate_existing=True)
    if not r: raise no
    return r, shop

@router.post("/onetap/requests/{rid}/cancel")
def cancel(rid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """The person's own no. Works after a switch-off too."""
    r, _ = _row(db, u, rid, "mine"); owner = rid.split(":")[1]
    if r.value["state"] == "cancelled": return out(r, _names(db, u, {owner}, True).get(owner), False)      # a second tap
    if r.value["state"] not in OPEN: raise HTTPException(409, "This request is already over")
    r.value = {**r.value, "state": "cancelled", "updatedAt": M.now_ms()}
    if a := db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == owner)): _tell(db, _staff(db, a), u.id, "A One Tap request was cancelled", "The customer took it back.", "OneTapShop")
    db.commit(); return out(r, _names(db, u, {owner}, True).get(owner), False)

class AnswerIn(BaseModel):
    state: Literal["seen", "accepted", "declined", "done"]; words: str = Field(default="", max_length=500); price: int | None = Field(default=None, ge=100, le=1_000_000_000)      # paise, as the shop typed it

SAYS = {"accepted": "{shop} answered your request", "declined": "{shop} can't take your request", "done": "{shop} marked your request as done"}

@router.post("/onetap/requests/{rid}/answer")
def answer(rid: str, b: AnswerIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .crypto_store import encrypt
    from .routes_meetings import check_words
    from .routes_reviews import may_write
    _need(db, u); may_write(db, u); r, _ = _row(db, u, rid, "shop"); v = dict(r.value); buyer, owner, _k = rid.split(":"); words = b.words.strip()
    if not kind_on(db, u, v["kind"]): raise HTTPException(404, "Not available")
    who = _names(db, u, {buyer}, False).get(buyer)
    if b.state == v["state"] and not words and b.price is None: return out(r, who, True, owner == u.id)      # a second tap
    if b.state not in SHOP_MOVES.get(v["state"], ()): raise HTTPException(409, f"This request is {v['state']}: it can't be {b.state} now")
    if b.state == "accepted" and not words: raise HTTPException(400, "Write what you can do for them")
    if b.price is not None and b.state != "accepted": raise HTTPException(400, "A price goes with your answer when you accept")
    if words: check_words(words)
    v.update(state=b.state, updatedAt=M.now_ms())
    if words: v["words"] = encrypt(words)
    v["price"] = b.price if b.state == "accepted" else None if b.state == "declined" else v.get("price")      # a no leaves no price standing
    r.value = v; a = works_for(db, u)[0]
    if b.state in SAYS: _tell(db, [buyer], owner, SAYS[b.state].format(shop=a.business_name), "Open it to read their answer.", "OneTap")
    audit(db, u.handle, "onetap.answer", f"{v['kind']} {b.state}"); db.commit(); return out(r, who, True, owner == u.id)

@router.post("/onetap/requests/{rid}/chat")
def chat(rid: str, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    """The ordinary 1:1 chat of the customer and the business owner, opened when one of them wants it. As biz_shop._chat: a customer who wrote to a shop is no stranger to it."""
    from .leaving import gone_for
    from .routes_chat import open_dm, set_state
    from .routes_trust import assert_not_restricted
    from .v2common import blocked_between
    r, _ = _row(db, u, rid); _need(db, u, r.value["kind"]); buyer, owner, _k = rid.split(":")
    if u.id not in (buyer, owner): raise HTTPException(403, "The chat is between the customer and the business owner")
    assert_not_restricted(u); other = db.get(M.User, owner if u.id == buyer else buyer)
    if gone_for(u, other) or blocked_between(db, buyer, owner): raise HTTPException(404, "You can't write to them now")
    c = open_dm(db, u, other) if u.id == buyer else open_dm(db, other, u)      # the customer asked first, so the shop's answer isn't a stranger's message either
    for i in (buyer, owner): set_state(c, i, request=False)
    db.commit(); return {"convId": c.id}


# ---------- notices: in the app, and as push under the person's own switches ----------
def _staff(db: Session, a: A.Advertiser) -> list[str]:
    from .biz_access import GRANTS
    from .enterprise import limited
    from .routes_org import _org
    return [a.owner_id, *(i for i, m in (_org(db, a.id).get("members") or {}).items() if i != a.owner_id and "leads.write" in GRANTS.get((m or {}).get("role"), set()) and not limited(db, a.id, i, m["role"]))]

def _tell(db: Session, to: list[str], about: str, title: str, body: str, route: str):
    """Never what was asked or answered, nor the request's id (it holds the person's): a notice is shown on a locked phone, and the shop's stays after the person leaves."""
    from .business_notify import consented
    from .v2common import blocked_with
    off = blocked_with(db, about, to)
    for t in db.scalars(select(M.User).where(M.User.id.in_([i for i in dict.fromkeys(to) if i != about and i not in off] or [""]), M.User.suspended == False)):  # noqa: E712
        if consented(t, NOTICE): db.add(M.Notice(user_id=t.id, module="social", kind=NOTICE, title=title[:200], body=body, route=route, params={}))


# ---------- the business chooses ----------
def _my_shop(db: Session, u: M.User, write: bool = False) -> A.Advertiser:
    _need(db, u); a, role = works_for(db, u)
    if not a: raise HTTPException(403, "One Tap requests are for businesses that LoopVib has verified")
    if write and role not in ("owner", "admin"): raise HTTPException(403, "The owner or an admin of the business chooses this")
    return a

def _shop_view(db: Session, u: M.User, a: A.Advertiser, v: dict) -> dict:
    from .biz_access import role_in
    on = kinds_on(db, u); owner = db.get(M.User, a.owner_id)
    return {"name": a.business_name, "available": on, "kinds": [k for k in v.get("kinds") or [] if k in on], "hidden": [k for k in v.get("hidden") or [] if k in on], "town": v.get("town") or (owner.city if owner else "") or "", "saved": bool(v.get("t")), "mayChange": role_in(db, u)[1] in ("owner", "admin")}

@router.get("/me/onetap-shop")
def my_shop(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _my_shop(db, u); r = db.get(M.KV, (SHOP, a.owner_id)); return _shop_view(db, u, a, r.value if r else {})

class ShopIn(BaseModel): kinds: list[Kind] = Field(max_length=6); town: str = Field(default="", max_length=60)

@router.put("/me/onetap-shop")
def put_shop(b: ShopIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    a = _my_shop(db, u, True); on = kinds_on(db, u); town = " ".join(b.town.split())
    if set(b.kinds) - set(on): raise HTTPException(404, "Not available")
    if b.kinds and not norm(town): raise HTTPException(400, "Write the town you serve")
    if town: check_words(town)
    r = kv_lock(db, SHOP, a.owner_id); v = dict(r.value or {}); off = [k for k in v.get("kinds") or [] if k not in on]      # a kind staff switched off meanwhile keeps the shop's earlier yes
    v.update(kinds=[k for k in KINDS if k in b.kinds or k in off], town=town, t=norm(town), at=M.now_ms()); r.value = v
    audit(db, u.handle, "onetap.shop", f"{a.id} {','.join(v['kinds'])}"); db.commit(); return _shop_view(db, u, a, v)


def purge(db: Session) -> int:
    """Requests whose last day, or last step, is longer ago than the retention days. Open ones too: nothing stays for good."""
    from .routes_onetap_orders import _keep_days
    edge = M.now_ms() - _keep_days(db) * DAY
    n = db.execute(delete(M.KV).where(M.KV.ns == NS, kv_ms("until") < edge, kv_ms("updatedAt") < edge).execution_options(synchronize_session=False)).rowcount; db.commit(); return n


# ---------- admin ----------
@router.get("/admin/onetap/requests")
def admin_view(a: M.User = Depends(perm("support.read")), db: Session = Depends(get_db)):
    """Counts and businesses only: who asked, and for what, stays between the two."""
    from .config_resolver import resolve
    from .feature_registry import asked
    f = resolve(db, None)["features"]; base = db.get(M.KV, ("config", "base")); own = ((base.value if base else None) or {}).get("features") or {}; by: dict = {k: {} for k in KINDS}; V = M.KV.value; kind, st = V["kind"].as_string(), V["state"].as_string()
    for k, s, n in db.execute(select(kind, st, func.count()).where(M.KV.ns == NS).group_by(kind, st)): by.setdefault(k, {})[s] = n
    rows = db.execute(select(M.KV, A.Advertiser, _checked()).join(A.Advertiser, A.Advertiser.owner_id == M.KV.key).where(M.KV.ns == SHOP).order_by(A.Advertiser.business_name, M.KV.key).limit(501)).all()
    takes = {k: sum(1 for r, _, ok in rows if ok and k in _open_kinds(r.value)) for k in KINDS}
    return {"kinds": [{"kind": k, "switch": sw, "on": asked(f, sw, "glow") is True, "own": own.get(sw) is True, "counts": by[k], "shops": takes[k]} for k, sw in KINDS.items()], "more": len(rows) > 500,
            "shops": [{"shop": r.key, "name": b.business_name, "status": "verified" if ok else b.status, "town": r.value.get("town"), "kinds": r.value.get("kinds") or [], "hidden": r.value.get("hidden") or []} for r, b, ok in rows[:500]]}

class HideIn(BaseModel): kind: Kind; hidden: bool; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/onetap/shops/{uid}/hide")
def admin_hide(uid: str, b: HideIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Out of one kind, and back. The shop sees it on its own page; what was asked earlier stays with the two."""
    r = db.get(M.KV, (SHOP, uid), with_for_update=True, populate_existing=True)
    if not r: raise HTTPException(404, "This business hasn't opened One Tap requests")
    if uid == a.id: raise HTTPException(403, "Somebody else has to decide about your own shop")
    h = set(r.value.get("hidden") or []); (h.add if b.hidden else h.discard)(b.kind); r.value = {**r.value, "hidden": [k for k in KINDS if k in h]}
    audit(db, a.handle, "onetap.hide" if b.hidden else "onetap.show", f"{uid} {b.kind}: {b.reason.strip()}"); db.commit(); return {"shop": uid, "hidden": r.value["hidden"]}
