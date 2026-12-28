"""Special days of stores and of LoopVib's staff (owner 27 Dec, sections 8, 24, 47; shopDays, OFF): closed, other hours, a cut-off, fewer places, which offers run, a notice.

    day_rule(db, store, "collect", date) -> None | {closed, hours, cutoffMin, most, notice, offers, names}
None: the normal plan counts. hours: [] = as usual. cutoffMin, most: None = as usual. offers: None = as usual, [] = none that day, else only these codes.
The most exact day of the staff counts (city before state before India, one service before all, fewer days before more), and so does the most exact day of the store.
Together: closed by one is closed; the staff's hours only make the store's hours shorter, never longer; the smaller number of places counts; both lists of offers count.
A normal day never changes: these rows are only read for their own dates."""
from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_food import SpecialDay as D
from .ratelimit import write_limit
from .security import audit, current_user

PART = "shopDays"; router = APIRouter(tags=["shop"]); WRITE = write_limit("shop")
SA.PARTS.setdefault(PART, ("Special days", "Stores and staff set closed days, other hours, fewer places, a last time to order and a notice for one date.", "Extras"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop15", "normal", [SA.MASTER]))
SERVICES = {**B.NAMES, "tables": "Tables", "visits": "Visits and bookings", "rides": "Rides and parcels"}
ALSO = {"pickup": "collect", "table": "tables", "booking": "visits", "bookings": "visits", "ride": "rides", "lift": "rides", "lifts": "rides"}
AHEAD, LONG, MOST = 400, 62, 60      # days ahead, days in one row, rows of one store
def today() -> date: return datetime.now(B.IST).date()

# ---------------------------------------------------------------- reading
def _row(r: D) -> dict: d = r.data or {}; return {"id": r.id, "store": r.store_id, "area": r.area or "IN", "services": r.services or [], "name": r.name, "from": r.from_day, "to": r.to_day, "closed": r.closed, "hours": r.hours or [], "cutoffMin": d.get("cutoffMin"), "most": d.get("most"), "offers": d.get("offers"), "notice": d.get("notice") or "", "at": r.at}
def _kept(db: Session) -> dict:
    """What this request has read already; a few seconds old at most, so a loop never keeps an old day."""
    k = db.info.get("shop_days"); tick = M.now_ms() // 5000
    if not k or k["tick"] != tick: k = db.info["shop_days"] = {"tick": tick, "live": SA.live(db, PART), "on": {}, "staff": None, "store": {}}
    return k
def here(db: Session, part: str, s: S.ShopStore) -> bool:
    """Is this part of the shop on, and open at this store? Asked once for a request."""
    k = _kept(db); parts = k.setdefault("parts", {})
    if part not in parts: parts[part] = SA.live(db, part)
    if not parts[part]: return False
    if (part, s.id) not in parts: parts[part, s.id] = SA.open_at(db, part, s.state_code or None, s.district or None, s.id)
    return parts[part, s.id]
WAY_HOURS: dict = {}      # service -> f(db, store, date) -> hours that make it shorter, or None (shop_pickup)
def forget(db: Session) -> None: db.info.pop("shop_days", None)
def load(db: Session, stores, k: dict | None = None) -> None:
    """The days of many stores in one go, for a list. k: the caller's own _kept(), so a 5-second tick that turns between its call and this one never fills a newer dict than the one it reads."""
    k = k or _kept(db); new = [s for s in {s.id: s for s in stores}.values() if s.id not in k["on"]] if k["live"] else []
    if not new: return
    have = SA._rules(db, [x for x in {"IN", *(y for s in new for y in (s.state_code, s.district, f"store:{s.id}"))} if x])
    for s in new: k["on"][s.id] = SA.open_at(db, PART, s.state_code or None, s.district or None, s.id, have); k["store"][s.id] = []
    ids = [s.id for s in new if k["on"][s.id]]
    for r in db.scalars(select(D).where(D.store_id.in_(ids), D.state == "on", D.to_day >= today() - timedelta(days=2))) if ids else (): k["store"][r.store_id].append(_row(r))
def _staff(db: Session, k: dict | None = None) -> list[dict]:
    k = k or _kept(db)
    if k["staff"] is None: k["staff"] = [_row(r) for r in db.scalars(select(D).where(D.store_id.is_(None), D.state == "on", D.to_day >= today() - timedelta(days=2)).limit(3000))]
    return k["staff"]
def _best(rows: list[dict], service: str, d: date, places: tuple = ("IN",)) -> dict | None:
    fit = [r for r in rows if r["from"] <= d <= r["to"] and (r["store"] or r["area"] in places) and (not r["services"] or service in r["services"])]
    return max(fit, key=lambda r: (0 if r["store"] else 2 if ":" in r["area"] else 1 if r["area"] != "IN" else 0, bool(r["services"]), -(r["to"] - r["from"]).days, r["at"], r["id"])) if fit else None

def _spans(h) -> list[tuple[int, int]]: return [(x, y if y > x else y + 1440) for a, b in h or [] for x, y in [(B._minute(a), B._minute(b))]]
def _say(n: int) -> str: n = n if n <= 1440 else n - 1440; return f"{n // 60:02}:{n % 60:02}"
def cut(own, other) -> list[list[str]]:
    """The times that lie in both."""
    out = [(max(a, c), min(b, e)) for a, b in _spans(own) for c, e in _spans(other)]; return [[_say(a), _say(b)] for a, b in sorted(out) if a < b and a < 1440]
def normal(s: S.ShopStore, d: date) -> list:
    """The store's usual hours on that date: none on its weekly free day and on its holidays."""
    return [] if any(x["from"] <= d.isoformat() <= x["to"] for x in (s.settings or {}).get("holidays") or []) else (s.hours or {}).get(B.DAYS[d.weekday()], [])

def day_rule(db: Session, store: S.ShopStore | None, service: str, day: date, place: dict | None = None) -> dict | None:
    """place: {"state", "district"} for something without a store (a ride). service "": the store itself, so only days for all services."""
    k = _kept(db); service = ALSO.get(service, service)
    if not k["live"]: return None
    if store is not None:
        load(db, [store], k)
        if not k["on"].get(store.id): return None
        state, city, own = store.state_code, store.district, _best(k["store"].get(store.id, []), service, day)
    else:
        state, city, own = (place or {}).get("state"), (place or {}).get("district"), None
        if not SA.open_at(db, PART, state, city): return None
    all_ = _best(_staff(db, k), service, day, ("IN", state or "IN", city or "IN"))
    if not own and not all_: return None
    two = [r for r in (own, all_) if r]; closed = any(r["closed"] for r in two); hours = own["hours"] if own else []
    if all_ and all_["hours"] and not closed:
        if store is None: hours = all_["hours"]
        else: hours = cut(hours or normal(store, day), all_["hours"]); closed = not hours
    lists = [set(r["offers"]) for r in two if r["offers"] is not None]; most = [r["most"] for r in two if r["most"] is not None]
    return {"closed": closed, "hours": [] if closed else hours, "cutoffMin": next((r["cutoffMin"] for r in two if r["cutoffMin"] is not None), None), "most": min(most) if most else None,
            "notice": " ".join(r["notice"] for r in two if r["notice"]), "offers": sorted(set.intersection(*lists)) if lists else None, "names": list(dict.fromkeys(r["name"] for r in two))}

def hours_on(db: Session | None, s: S.ShopStore, d: date, service: str = "") -> list:
    """The opening times that count on this date. [] = closed."""
    r = day_rule(db, s, service, d) if db is not None else None; h = normal(s, d) if not r else [] if r["closed"] else r["hours"] or normal(s, d)
    if db is not None and h and service in WAY_HOURS and (w := WAY_HOURS[service](db, s, d)) is not None: h = cut(h, w)
    return h
def by_way(db: Session, s: S.ShopStore) -> bool: return here(db, PART, s) or any(f(db, s, None) for f in WAY_HOURS.values())
def offer_ok(rule: dict | None, o: dict) -> bool: return not rule or rule["offers"] is None or (o.get("code") or "").upper() in rule["offers"] or o["id"] in rule["offers"]
def offers(db: Session, rows: list[dict], parts: dict, at: int) -> list[dict]:
    """The offers that count for these stores on that date (shop_cart)."""
    if not rows or not _kept(db)["live"]: return rows
    d = datetime.fromtimestamp(at / 1000, B.IST).date(); rules = {sid: day_rule(db, p["store"], p.get("way") or "", d) for sid, p in parts.items() if p.get("store")}
    def of(o: dict) -> set: x = (o.get("scope") or {}).get("store"); return set(rules) if x is None else {x} if isinstance(x, str) else set(x)
    return [o for o in rows if all(offer_ok(rules.get(sid), o) for sid in of(o))]
def shown(db: Session, s: S.ShopStore, days: int = 14) -> list[dict]:
    """The special days a buyer should know about, the next two weeks: the store's own first page."""
    out = []; t = today()
    if not _kept(db)["live"]: return out
    for n in range(days + 1):
        if r := day_rule(db, s, "", d := t + timedelta(days=n)): out.append({"date": d.isoformat(), "name": ", ".join(r["names"]), "closed": r["closed"], "hours": r["hours"], "notice": r["notice"]})
    return out

# ---------------------------------------------------------------- writing, one check for stores and staff
class DayIn(BaseModel):
    id: str | None = Field(None, max_length=40); name: str = Field(min_length=2, max_length=80); from_day: date = Field(alias="from"); to_day: date = Field(alias="to"); closed: bool = False; hours: list[list[str]] = Field(default_factory=list, max_length=4); services: list[str] = Field(default_factory=list, max_length=8)
    cutoffMin: int | None = Field(None, ge=0, le=10_080); most: int | None = Field(None, ge=0, le=10_000); offers: list[str] | None = Field(None, max_length=20); notice: str = Field("", max_length=200)

def put(db: Session, b: DayIn, by: M.User, store: S.ShopStore | None, area: str = "IN") -> D:
    """The same name and dates again change that row. The caller holds the store's row and commits."""
    from .routes_meetings import check_words
    t = today()
    if b.to_day < b.from_day: raise HTTPException(422, "The last day is before the first")
    if b.to_day < t or b.to_day > t + timedelta(days=AHEAD): raise HTTPException(422, "Choose days from today, at most 13 months ahead")
    if (b.to_day - b.from_day).days > LONG: raise HTTPException(422, f"At most {LONG} days in one go")
    if bad := [x for x in b.services if x not in SERVICES]: raise HTTPException(422, f"Unknown service: {bad[0][:20]}")
    B.check_hours({"mon": b.hours})
    if b.closed and b.hours: raise HTTPException(422, "Closed all day, or other hours: choose one")
    name, notice = b.name.strip(), b.notice.strip(); check_words(loose=(name, notice))
    if not (b.closed or b.hours or b.cutoffMin is not None or b.most is not None or b.offers is not None or notice): raise HTTPException(422, "Say what is different on this day")
    w = [D.state == "on", D.store_id == store.id if store else D.store_id.is_(None)]; r = db.get(D, b.id) if b.id else db.scalar(select(D).where(*w, D.area == area, D.name == name, D.from_day == b.from_day, D.to_day == b.to_day).limit(1))
    if b.id and (not r or r.state != "on" or r.store_id != (store.id if store else None)): raise HTTPException(404, "Not found")
    if not r:
        if store and (db.scalar(select(func.count()).select_from(D).where(*w, D.to_day >= t)) or 0) >= MOST: raise HTTPException(409, f"At most {MOST} special days")
        r = D(store_id=store.id if store else None); db.add(r)
    r.area, r.services, r.name, r.from_day, r.to_day, r.closed, r.hours, r.by_id = area, list(dict.fromkeys(b.services)), name, b.from_day, b.to_day, b.closed, b.hours, by.id
    r.data = {k: v for k, v in {"cutoffMin": b.cutoffMin, "most": b.most, "offers": None if b.offers is None else sorted({x.strip().upper() for x in b.offers if x.strip()}), "notice": notice or None}.items() if v is not None}
    db.flush(); forget(db); return r

def names(db: Session) -> list[dict]:
    """The holidays staff keep under Support hours: the one list, no dates in the code."""
    from .help_center import hours
    from .holidays import upcoming
    return upcoming(hours(db).get("holidays"), today())
def _json(r: dict) -> dict: return {**{k: r[k] for k in ("id", "area", "services", "name", "closed", "hours", "cutoffMin", "most", "offers", "notice")}, "from": r["from"].isoformat(), "to": r["to"].isoformat()}

@router.get("/shop/stores/{sid}/days")
def days(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid[:40]); B.need(db, u, PART, s); t = today(); near = {"IN", s.state_code, s.district}
    rows = [_row(r) for r in db.scalars(select(D).where(D.state == "on", D.to_day >= t, or_(D.store_id == s.id, D.store_id.is_(None))).order_by(D.from_day, D.id).limit(500))]
    return {"items": [_json(r) for r in rows if r["store"]], "staff": [_json(r) for r in rows if not r["store"] and r["area"] in near], "names": names(db), "services": [{"id": k, "name": n} for k, n in SERVICES.items() if k in (s.services or []) or k in ("tables", "visits")]}

@router.put("/shop/stores/{sid}/days")
def put_day(sid: str, b: DayIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid[:40], "manager", lock=True); B.need(db, u, PART, s); r = put(db, b, u, s); audit(db, u.handle, "shop.days", f"{s.id} {r.name} {r.from_day}"); db.commit(); return days(sid, u, db)

@router.delete("/shop/stores/{sid}/days/{rid}")
def drop_day(sid: str, rid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Also while the part is OFF: what a store wrote it may take away."""
    s = B.store_of(db, u, sid[:40], "manager", lock=True); r = db.get(D, rid[:40])
    if not r or r.store_id != s.id: raise HTTPException(404, "Not found")
    if r.state == "on": r.state = "gone"; forget(db); audit(db, u.handle, "shop.days_off", f"{s.id} {r.name}")
    db.commit(); return {"ok": True}

# ---------------------------------------------------------------- the staff's days
def _what(r: dict) -> str:
    return ", ".join(x for x in ("closed" if r["closed"] else "", " and ".join("-".join(h) for h in r["hours"]), f"last order {r['cutoffMin']} minutes before" if r["cutoffMin"] is not None else "", f"at most {r['most']} at one time" if r["most"] is not None else "", "" if r["offers"] is None else "no offers" if not r["offers"] else "only " + ", ".join(r["offers"]), r["notice"]) if x)
@SA.desk("special-days", "Special days", area="shop_stores", group="Places", part=PART, by_place=False)
def _desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    w = [D.state == "on", D.to_day >= today()] + ([D.store_id.isnot(None)] if q.tab == "stores" else [D.store_id.is_(None)]); off = int(q.after) if q.after.isdigit() else 0
    if q.q: w.append(D.name.icontains(q.q, autoescape=True))
    rs = list(db.scalars(select(D).where(*w).order_by(D.from_day, D.id).offset(off).limit(q.limit + 1))); st = {s.id: s.name for s in db.scalars(select(S.ShopStore).where(S.ShopStore.id.in_({r.store_id for r in rs if r.store_id})))} if rs else {}
    rows = [{"id": r.id, "cells": [r.name, f"{r.from_day} to {r.to_day}" if r.to_day != r.from_day else str(r.from_day), st.get(r.store_id) or (SA._names(db, r.area) or {}).get("name", r.area), ", ".join(SERVICES.get(x, x) for x in r.services or []) or "Everything", _what(_row(r))]} for r in rs[:q.limit]]
    return {"tabs": [["", "Set by staff"], ["stores", "Set by stores"]], "head": ["Day", "When", "Where", "For what", "What is different"], "rows": ([] if q.tab == "stores" or off else [{"id": "new", "cells": ["Add a special day", "", "", "", ""], "on": True}]) + rows, "next": str(off + q.limit) if len(rs) > q.limit else None,
            "note": "Closed by staff is closed for every store there. The holiday names come from Support hours; they change nothing by themselves."}
def _fields(db: Session, r: dict | None) -> list[dict]:
    v = r or {}; f = lambda k, n, kind, x, note="", **m: {"key": k, "name": n, "kind": kind, "value": x, "note": note, **m}  # noqa: E731
    return [*([f("holiday", "A day from the list", "choice", None, "Fills in the name and the date", choices=[[f"{x['date']} {x['name']}", f"{x['date']} {x['name']}"] for x in names(db)[:80]])] if not r else []), f("name", "Name", "text", v.get("name")), f("from", "First day", "text", str(v["from"]) if r else None, "Like 2027-01-14"), f("to", "Last day", "text", str(v["to"]) if r else None, "Empty: the same day"),
            f("where", "Where", "text", v.get("area", "IN"), "IN for all of India, TN for a state, TN:salem for a district"), f("services", "For what", "text", ", ".join(v.get("services", [])), "Empty: everything. " + ", ".join(SERVICES)), f("closed", "Closed all day", "switch", v.get("closed", False)), f("hours", "Open only at these times", "text", "; ".join("-".join(h) for h in v.get("hours", [])), "Like 09:00-13:00; 17:00-21:00. Empty: as usual"),
            f("cutoffMin", "Last order, minutes before", "number", v.get("cutoffMin"), "Empty: as usual"), f("most", "Most orders or bookings at one time", "number", v.get("most"), "Empty: as usual"), f("offers", "Offers that day", "text", None if v.get("offers") is None else ", ".join(v["offers"]) or "none", "Empty: as usual. none: no offers. Or the codes that count"), f("notice", "What people read", "text", v.get("notice"))]
@SA.one("special-days")
def _one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new": return {"title": "A new special day", "tags": [], "place": {}, "facts": [], "actions": [{"key": "add", "name": "Add this day", "fields": _fields(db, None)}]}
    r = db.get(D, rid)
    if not r or r.state != "on": return None
    v = _row(r); s = db.get(S.ShopStore, r.store_id) if r.store_id else None
    return {"title": r.name, "tags": ["Set by a store" if s else "Set by staff"], "place": {}, "facts": [["When", "", f"{r.from_day} to {r.to_day}"], ["Where", "", s.name if s else (SA._names(db, r.area) or {}).get("name", r.area)], ["For what", "", ", ".join(SERVICES.get(x, x) for x in r.services or []) or "Everything"], ["What is different", "", _what(v)]],
            "actions": [*([] if s else [{"key": "change", "name": "Change", "fields": _fields(db, v)}]), {"key": "drop", "name": "Take it away"}]}
def _int(x, name: str) -> int | None:
    if x in (None, ""): return None
    try: return int(str(x))
    except ValueError: raise HTTPException(422, f"{name}: a whole number") from None
@SA.act("special-days")
def _act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    from pydantic import ValidationError
    r = db.get(D, rid, with_for_update=True, populate_existing=True) if rid != "new" else None
    if action == "drop":
        if r.state == "on": r.state = "gone"; forget(db)
        if r.store_id: s = db.get(S.ShopStore, r.store_id); B.tell(db, s.owner_id, "A special day was taken away", f"{r.name}: {reason}", "ShopStoreHome", s.id)
        return {"said": "The normal plan counts again"}
    t = lambda k: str(v.get(k) or "").strip()  # noqa: E731
    pick = t("holiday"); day, name = (pick[:10], pick[11:]) if pick else ("", ""); area = t("where") or "IN"
    if not SA.KEY.match(area) or area.startswith("store:") or not SA._names(db, area): raise HTTPException(422, "Where: IN, a state like TN, or a district like TN:salem")
    off = t("offers"); first = t("from") or day
    try: b = DayIn.model_validate({"id": rid if r else None, "name": t("name") or name, "from": first, "to": t("to") or first, "closed": v.get("closed") is True, "hours": [[y.strip() for y in x.split("-", 1)] for x in t("hours").replace(",", ";").split(";") if x.strip()], "services": [ALSO.get(x.strip().lower(), x.strip().lower()) for x in t("services").split(",") if x.strip()],
                                   "cutoffMin": _int(v.get("cutoffMin"), "Last order"), "most": _int(v.get("most"), "Most at one time"), "offers": None if not off else [] if off.lower() == "none" else off.split(","), "notice": t("notice")})
    except ValidationError as e: x = e.errors()[0]; raise HTTPException(422, f"{'.'.join(map(str, x['loc']))}: {x['msg']}"[:200]) from None
    x = put(db, b, a, None, area); return {"said": "Kept", "id": x.id}

# ---------------------------------------------------------------- how a store's own times read them
B.HOURS_ON = hours_on      # shop_base.open_now asks here; without this file the normal plan counts
