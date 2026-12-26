"""All kinds of business in one list (Growth Suite 03 and 05, owner yes 16 Dec 2026; features.businessList, OFF): by district, PIN or distance.

  GET  /business-list?district=&pin=&lat=&lng=&km=&kind=&q=&open=&page=      stores and checked businesses of LoopVib, and public places from the open map data
  POST /business-list/{id}/mine {note, photo?}        "this is my business": a checked business asks, staff decide. The photo is seen only by them and by staff, and is taken away with the answer
  POST /business-list/{id}/remove {why, text} somebody asks to take a listing away; staff decide, and a later map file doesn't bring it back
  GET  /business-list/asked                   what I asked, and the answers
  GET  /business-lists, PUT /business-lists/{lid}, DELETE /business-lists/{lid}     my own saved lists

Every line says where it comes from and from which day. A place of the map nobody asked for says "Not claimed". No phone number is shown here, nothing is rated or ranked, nobody is written to.
The place in the question is used for the answer and not kept. KV: bizclaim and bizremove <place>:<person>, bizhidden <place>, bizlists <person>."""
import math, secrets
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, travel as T
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .geo_india import GeoDistrict, GeoPin
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("businessList", False); META.setdefault("businessList", ("business", "vibeloop4", "normal", []))
router = APIRouter(tags=["business"]); P = T.TravelPlace; CLAIM, AWAY, HID, MINE = "bizclaim", "bizremove", "bizhidden", "bizlists"; WRITE = write_limit("react"); PAGE = 30
LIMITS = {"bizListKm": 5, "bizListAsks": 5, "bizLists": 10, "bizListItems": 100}      # user_app.SETTINGS: the admin changes them
KINDS = {k: (T.NEAR_NAMES[k], T.NEAR[k]) for k in ("food", "shops", "health", "money", "fuel")} | {"stays": ("Hotels and stays", T.KINDS["travelStays"]), **{k: (v[1], v[2]) for k, v in T.MORE.items() if k in ("rental", "charge", "fit", "pets")}, **T.BUSINESS}
KINDS["farm"] = ("Farm produce and markets", ("marketplace",))     # next phase 56 farmerMap (OFF): markets from the open map data; shown only with the switch
from .map_shapes import CREDIT as SOURCE      # noqa: E402
WHY = {"closed": "It is closed for good", "home": "It is a private home", "wrong": "It was never there", "owner": "I own it and don't want it listed"}


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "businessList") is True
def _need(db: Session, u: M.User) -> None:
    if not on(db, u): raise HTTPException(404, "Not available")
def _limit(db: Session, k: str, most: int = 500) -> int:
    from .user_app import limit
    return limit(db, f"limits.{k}", LIMITS[k], 1, most)
def hidden(db: Session) -> set[str]:
    """Places staff took away. travel's import leaves them out too."""
    return set(db.scalars(select(M.KV.key).where(M.KV.ns == HID)))
def _pid(r: M.KV) -> str: return r.key.split(":")[0]
def claimed(db: Session, ids: list[str], uid: str = "") -> dict[str, dict]:
    """place -> {id, name} of the checked business behind it. A business that was stopped, lost its check or is blocked either way with uid doesn't count."""
    if not ids: return {}
    rows = list(db.scalars(select(M.KV).where(M.KV.ns == CLAIM, M.KV.value["state"].as_string() == "yes", M.KV.value["place"].as_string().in_(ids)))); good = _checked(db, [r.value["org"] for r in rows], me=uid)
    return {r.value["place"]: {"id": r.value["org"], "name": good[r.value["org"]]} for r in rows if r.value["org"] in good}
def _checked(db: Session, orgs: list[str] | None = None, owner: str | None = None, me: str = "") -> dict[str, str]:
    from . import models_ads as A
    from .business_site import businesses
    s = businesses(owner or "").where(A.Advertiser.owner_id == owner) if owner else businesses(me).where(A.Advertiser.id.in_(orgs or [""]))
    return {a.id: a.business_name for a, _ in db.execute(s)}


# ---------------------------------------------------------------- the list
def _cells(lat: float, lng: float, km: float) -> set[str]:
    y, x = T._cell(lat, lng); r = math.ceil(km / 2); rx = math.ceil(km / 2 / max(0.5, math.cos(math.radians(lat)))); return {f"{a}:{b}" for a in range(y - r, y + r + 1) for b in range(x - rx, x + rx + 1)}
def _line(p: P, km: float | None, who: dict | None) -> dict:
    from .travel_search import where
    return {"type": "place", "id": p.id, "name": p.name, "kind": p.kind, "what": _what(p.kind), "where": where(p), "lat": p.lat, "lng": p.lng, "km": None if km is None else round(km, 1), "hours": p.hours, "open": T.open_now(p.hours), "claimed": who, "source": "Added by people, checked by LoopVib" if p.area == T.PEOPLE_AREA else SOURCE, "sourceAt": p.at}
def _what(kind: str) -> str:
    from .travel_search import WORDS
    return WORDS.get(kind, "Place")
def _once(rows: list) -> list:
    """The map often has one shop twice, as a point and as a building: the same name and kind within 100 metres is one line."""
    out: list = []
    for p, d in rows:
        if not any(p.kind == o.kind and p.name.lower() == o.name.lower() and T.km(p.lat, p.lng, o.lat, o.lng) <= 0.1 for o, _ in out): out.append((p, d))
    return out
def _stores(db: Session, u: M.User, q: str, kind: str, district: str, at, km: float) -> list[dict]:
    """Stores of the shop, when the shop is on for this person. Town and distance only: the address is for an order."""
    from . import shop_base as B
    from .leaving import away_sql
    from .models_shop import ShopStore as S
    if kind not in ("", "shops", "food") or not B.on(db, u): return []
    s = select(S).join(M.User, M.User.id == S.owner_id).where(S.state.in_(("open", "paused")), M.User.suspended.is_(False), M.User.settings["deletedAt"].as_string().is_(None), away_sql(S.owner_id, u.id))
    if kind == "food": s = s.where(S.kind.startswith("food"))
    if q: s = s.where(func.lower(S.name).contains(q, autoescape=True))
    if district: s = s.where(S.district == district)
    elif at: dy = km / 110.5; dx = dy / max(0.5, math.cos(math.radians(at[0]))); s = s.where(S.lat.between(at[0] - dy, at[0] + dy), S.lng.between(at[1] - dx, at[1] + dx))
    out = []
    for x in db.scalars(s.order_by(func.lower(S.name), S.id).limit(PAGE)):
        d = T.km(*at, x.lat, x.lng) if at and x.lat is not None else None
        if d is None or d <= km: out.append({"type": "store", "id": x.id, "name": x.name, "kind": x.kind, "what": "Store", "where": x.town, "km": None if d is None else round(d, 1), "claimed": {"id": x.id, "name": x.name}, "source": "Written by the store in LoopVib", "sourceAt": x.at})
    return sorted(out, key=lambda x: x["km"] or 0)
def _companies(db: Session, u: M.User, q: str, state: str) -> list[dict]:
    """Checked businesses by name. They are known by state only, so they come with a search, not with a distance."""
    from . import models_ads as A
    from .business_site import AREA, GST, STATE, businesses
    from .realtime import feature
    if len(q) < 2 or not feature(db, u, "businessPages"): return []
    s = businesses(u.id).where(func.lower(A.Advertiser.business_name).contains(q, autoescape=True))
    if state in GST: s = s.where(AREA == GST[state])
    from . import glow_business as GB
    if GB.on(db): s = s.where(*(A.Advertiser.id.not_in(select(M.KV.key).where(M.KV.ns == GB.NS, M.KV.value[k].as_string() == "false")) for k in ("businessDiscovery", "searchEligibility")))
    return [{"type": "company", "id": a.id, "name": a.business_name, "kind": a.category, "what": "Business", "where": STATE.get(g or "", ""), "km": None, "claimed": {"id": a.id, "name": a.business_name}, "source": "Checked by LoopVib", "sourceAt": None} for a, g in db.execute(s.order_by(func.lower(A.Advertiser.business_name), A.Advertiser.id).limit(10))]

@router.get("/business-list")
def listing(district: str = Query("", max_length=90), pin: str = Query("", pattern=r"^([1-9]\d{5})?$"), lat: float | None = Query(None, ge=6, le=38), lng: float | None = Query(None, ge=68, le=98), km: float | None = Query(None, gt=0, le=25), kind: str = Query("", max_length=10), q: str = Query("", max_length=60), open: bool = False, page: int = Query(0, ge=0, le=100),
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); q = " ".join(q.lower().split()); shut = T.hidden_kinds(db, u); kinds = {k: (n, tuple(x for x in v if x not in shut)) for k, (n, v) in KINDS.items()}; kinds = {k: v for k, v in kinds.items() if v[1]}
    from .realtime import feature
    if feature(db, u, "farmerMap") is not True: kinds.pop("farm", None)
    if kind and (kind not in KINDS or kind == "farm" and "farm" not in kinds): raise HTTPException(422, "Unknown kind")
    at = (lat, lng) if lat is not None and lng is not None else None; reach = min(km or _limit(db, "bizListKm", 25), 25); name = ""; state = ""
    if pin and not at:
        g = db.get(GeoPin, pin)
        if not g or g.lat is None: raise HTTPException(404, "We don't know where this PIN code is yet. Choose the district")
        at = (g.lat, g.lng); name, state = g.office, g.state_code
    if at: cells = _cells(*at, reach); district = ""
    elif district:
        d = db.get(GeoDistrict, district)
        if not d: raise HTTPException(404, "Choose a district from the list")
        name, state = d.name, d.state_code; cells = {"{}:{}".format(*T._cell(a, b)) for a, b in db.execute(select(GeoPin.lat, GeoPin.lng).where(GeoPin.district_id == district, GeoPin.lat.isnot(None)).order_by(GeoPin.pin).limit(2000))}
    else: raise HTTPException(422, "Choose a district, a PIN code or a place")
    want = [x for k, (_, v) in kinds.items() if not kind or k == kind for x in v]; s = select(P).where(P.cell.in_(cells or {""}), P.kind.in_(want or [""]), P.name != "", ~select(M.KV.key).where(M.KV.ns == HID, M.KV.key == P.id).exists())
    if q: s = s.where(func.lower(P.name).contains(q, autoescape=True))
    if at: dy, dx = P.lat - at[0], (P.lng - at[1]) * math.cos(math.radians(at[0])); s = s.order_by(dy * dy + dx * dx, P.id)
    else: s = s.order_by(func.lower(P.name), P.id)
    size = PAGE * 5 if open else PAGE      # few places tell their hours: look at more of them at once
    rows = [(p, T.km(*at, p.lat, p.lng) if at else None) for p in db.scalars(s.offset(page * size).limit(size + 1))]; more = len(rows) > size; rows = rows[:size]; near = [(p, d) for p, d in rows if d is None or d <= reach]; last = len(near) < len(rows); near = _once([x for x in near if not open or T.open_now(x[0].hours) is True]); who = claimed(db, [p.id for p, _ in near], u.id)
    own = [] if page or open else [*_stores(db, u, q, kind, district, at, reach), *(_companies(db, u, q, state) if not kind else [])]
    mine = {x["id"] for x in who.values()}; own = [x for x in own if x["type"] != "company" or x["id"] not in mine]      # a business with its place on the map stands here once, at that place
    return {"items": [*own, *(_line(p, d, who.get(p.id)) for p, d in near)], "next": page + 1 if more and not last else None, "kinds": [{"key": k, "name": n} for k, (n, _) in kinds.items()], "km": reach if at else None, "maxKm": 25, "where": name, "mayClaim": bool(_checked(db, owner=u.id)), "tell": T.may(db, u, "travelMap", "glow") and T.may(db, u, "travelSuggest", "glow"), "add": [{"kind": k, "name": n} for k, n in {**T.SUGGEST_KINDS, **T.LIST_KINDS}.items() if k != "viewpoint"], "why": [{"key": k, "name": n} for k, n in WHY.items()],
            "note": "Places from the open map can be old or missing. “Not claimed” means no business told us that it is theirs."}


# ---------------------------------------------------------------- "this is mine", "take it away"
def _place(db: Session, pid: str) -> P:
    p = db.get(P, pid)
    if not p or p.kind not in {x for _, v in KINDS.values() for x in v} or db.get(M.KV, (HID, pid)): raise HTTPException(404, "Not found")
    return p
def _ask(db: Session, u: M.User, ns: str, p: P, v: dict, photo: str | None = None) -> None:
    from .trip_local import nearest
    kv_lock(db, MINE, u.id); n = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns.in_((CLAIM, AWAY)), M.KV.key.endswith(f":{u.id}", autoescape=True), M.KV.value["state"].as_string() == "new"))      # two taps are one after the other
    r = db.get(M.KV, (ns, f"{p.id}:{u.id}"))
    if r and r.value["state"] in ("new", "yes"): raise HTTPException(409, "You asked this already")
    if n >= _limit(db, "bizListAsks"): raise HTTPException(429, "Your earlier questions are still being looked at. Please wait for those")
    st, di = nearest(db, p.lat, p.lng) or ("", ""); v = {"place": p.id, "name": p.name, "state": "new", "at": M.now_ms(), "st": st, "di": di, **v}
    if r: r.value = v
    else: db.add(M.KV(ns=ns, key=f"{p.id}:{u.id}", value=v))
    if ns == CLAIM: db.flush(); _photo(db, u.id, p.id, photo)
    audit(db, u.handle, f"{ns}.ask", p.id); db.commit()
class ClaimIn(BaseModel): note: str = Field(min_length=5, max_length=300); photo: str | None = Field(None, max_length=400)
def _photo(db: Session, uid: str, pid: str, url: str | None) -> None:
    """Kept for the two sides only; None takes it away."""
    from . import media_scope as MS
    ids = {MS._mid(url)} - {None} if url else set(); ref = f"{pid}:{uid}"; gone = MS._set_uses(db, CLAIM, ref, uid, ids, MS.AUDIENCE); db.flush(); MS.recompute(db, sorted(ids | (gone or set())))
def may_see(db: Session, me: M.User, ref: str) -> bool:
    from .perms import user_perms
    r = db.get(M.KV, (CLAIM, ref))
    return bool(r) and (ref.endswith(f":{me.id}") or "shop_stores.read" in user_perms(db, me) and (w := SA.where_of(db, me)).opens("listings") and w.covers(r.value["st"] or None, r.value["di"] or None))
@router.post("/business-list/{pid}/mine")
def mine(pid: str, b: ClaimIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _need(db, u); p = _place(db, pid); org = next(iter(_checked(db, owner=u.id)), None)
    if not org: raise HTTPException(409, "First get your business checked. Then you can say that a place is yours")
    if claimed(db, [pid]): raise HTTPException(409, "Another business said already that this is theirs, and it was checked. Write to support")
    from .shop_base import files
    if b.photo: files(db, u, [b.photo], 1)      # their own upload
    _ask(db, u, CLAIM, p, {"org": org, "note": " ".join(b.note.split()), "photo": b.photo}, b.photo); return asked(u, db)
class AwayIn(BaseModel): why: Literal["closed", "home", "wrong", "owner"]; text: str = Field("", max_length=300)
@router.post("/business-list/{pid}/remove")
def remove(pid: str, b: AwayIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _need(db, u); _ask(db, u, AWAY, _place(db, pid), {"why": b.why, "note": " ".join(b.text.split())}); return asked(u, db)
@router.get("/business-list/asked")
def asked(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always there, also when the list is switched off."""
    rows = db.scalars(select(M.KV).where(M.KV.ns.in_((CLAIM, AWAY)), M.KV.key.endswith(f":{u.id}", autoescape=True)).limit(200))
    return {"items": sorted(({"what": "mine" if r.ns == CLAIM else "remove", "id": r.value["place"], "name": r.value["name"], "state": r.value["state"], "at": r.value["at"], "answer": r.value.get("answer", "")} for r in rows), key=lambda x: -x["at"])}


# ---------------------------------------------------------------- my saved lists
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
class ItemIn(BaseModel): type: Literal["store", "company", "place"]; id: str = Field(min_length=1, max_length=40); name: Short
class ListIn(BaseModel): name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]; items: list[ItemIn] = Field(max_length=500)
def _lists(db: Session, uid: str) -> dict: r = db.get(M.KV, (MINE, uid), populate_existing=True); return dict((r.value or {}).get("lists") or {}) if r else {}
def _out(db: Session, uid: str) -> dict: return {"items": [{"id": i, **v} for i, v in _lists(db, uid).items()], "most": _limit(db, "bizLists"), "mostItems": _limit(db, "bizListItems")}
@router.get("/business-lists")
def lists(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _out(db, u.id)
@router.put("/business-lists/{lid}")
def keep(lid: str, b: ListIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """lid "new" makes one. Only names and numbers of listings are kept."""
    _need(db, u); r = kv_lock(db, MINE, u.id); ls = dict((r.value or {}).get("lists") or {})
    if lid != "new" and lid not in ls: raise HTTPException(404, "Not found")
    if lid == "new" and len(ls) >= (most := _limit(db, "bizLists")): raise HTTPException(409, f"At most {most} lists")
    items = list({(x.type, x.id): x.model_dump() for x in b.items}.values())
    if len(items) > (n := _limit(db, "bizListItems")): raise HTTPException(409, f"At most {n} in one list")
    lid = "bl_" + secrets.token_hex(5) if lid == "new" else lid; r.value = {"lists": {**ls, lid: {"name": b.name, "items": items, "at": M.now_ms()}}}; db.commit(); return _out(db, u.id)
@router.delete("/business-lists/{lid}")
def drop(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = kv_lock(db, MINE, u.id); ls = dict((r.value or {}).get("lists") or {}); ls.pop(lid, None); r.value = {"lists": ls}; db.commit(); return _out(db, u.id)


# ---------------------------------------------------------------- the staff's desk
TABS = [["", "To decide"], ["yes", "Said yes"], ["no", "Said no"]]
def _kv(db: Session, rid: str, lock: bool = False) -> M.KV | None:
    ns, _, key = rid.partition("|"); return db.get(M.KV, (ns, key), with_for_update=lock, populate_existing=True) if ns in (CLAIM, AWAY) else None
def _org(db: Session, v: dict) -> str: return _checked(db, [v["org"]]).get(v["org"], "Not checked any more") if v.get("org") else ""
@SA.desk("listings", "Business list", area="shop_stores", group="Sellers", busy=lambda db: db.scalar(select(M.KV.key).where(M.KV.ns.in_((CLAIM, AWAY)), M.KV.value["state"].as_string() == "new").limit(1)) is not None)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    s = select(M.KV).where(M.KV.ns.in_((CLAIM, AWAY)), M.KV.value["state"].as_string() == (q.tab if q.tab in ("yes", "no") else "new"))
    if q.q: s = s.where(M.KV.value["name"].as_string().icontains(q.q, autoescape=True))
    rows = [r for r in db.scalars(s.limit(2000)) if q.where.covers(r.value["st"] or None, r.value["di"] or None) and (not q.state or r.value["st"] == q.state) and (not q.district or r.value["di"] == q.district)]; rows.sort(key=lambda r: r.value["at"], reverse=bool(q.tab)); off = int(q.after) if q.after.isdigit() else 0
    return {"tabs": TABS, "head": ["Place", "They say", "Business", "Since"], "rows": [{"id": f"{r.ns}|{r.key}", "cells": [r.value["name"], "This is my business" if r.ns == CLAIM else WHY[r.value["why"]], _org(db, r.value), {"at": r.value["at"]}]} for r in rows[off:off + q.limit]], "next": str(off + q.limit) if len(rows) > off + q.limit else None}
@SA.one("listings")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    r = _kv(db, rid)
    if not r: return None
    from .shop_base import shown
    v = r.value; p = db.get(P, v["place"]); mine_ = r.ns == CLAIM
    return {"title": v["name"], "tags": ["Says it is theirs" if mine_ else "Asks to take it away", v["state"]], "place": {"state": v["st"] or None, "district": v["di"] or None}, "pictures": [shown(db, a, v["photo"])] if v.get("photo") else [], "facts": [["What they say", "", v["note"] or "Nothing more"], *([["Business", "", _org(db, v)]] if mine_ else [["Why", "", WHY[v["why"]]]]), ["Kind", "", _what(p.kind) if p else "Not in the map data any more"], *([["On the map", "", f"{p.lat}, {p.lng}"], ["Source", "", SOURCE]] if p else []), *([["Answer", "", v["answer"]]] if v.get("answer") else [])],
            "actions": [{"key": "yes", "name": "Yes, it is theirs" if mine_ else "Take it out of the list", "danger": not mine_}, {"key": "no", "name": "No"}] if v["state"] == "new" and not r.key.endswith(f":{a.id}") else [{"key": "no", "name": "Take the yes back", "danger": True}] if mine_ and v["state"] == "yes" else []}
@SA.act("listings")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    pid = _pid(M.KV(key=rid.partition("|")[2])); p = db.scalar(select(P).where(P.id == pid).with_for_update()); r = _kv(db, rid, True); v = r.value; uid = r.key.split(":")[1]
    if v["state"] != "new" and not (action == "no" and v["state"] == "yes" and r.ns == CLAIM): raise HTTPException(409, "Somebody answered this already")
    if action == "yes" and r.ns == CLAIM:
        if not p: raise HTTPException(409, "This place isn't in the map data any more")
        if claimed(db, [pid]): raise HTTPException(409, "Another business has this place already")
        if v["org"] not in _checked(db, [v["org"]]): raise HTTPException(409, "This business isn't checked any more")
    if action == "yes" and r.ns == AWAY:
        db.merge(M.KV(ns=HID, key=pid, value={"name": v["name"], "at": M.now_ms()}))
        if p: db.delete(p)      # also off the map; the import leaves it out from now on
    if v.get("photo"): _photo(db, uid, pid, None)      # it was only for this decision
    r.value = {**{k: x for k, x in v.items() if k != "photo"}, "state": action, "answer": reason[:300], "by": a.id, "decidedAt": M.now_ms()}
    db.add(M.Notice(user_id=uid, kind="business", title=("It is yours now" if r.ns == CLAIM else "Taken out of the list") if action == "yes" else "Your question about the business list", body=f"{v['name']}: {reason}"[:300], route="AllBusiness", params={})); return {"said": "Saved. The person was told"}
