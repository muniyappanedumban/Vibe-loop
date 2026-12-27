"""What every part of the shop asks (names and shapes: .coord/SHOP_API.md). Switches and places: shop_admin.on/open_at; prices: shop_money; here: stores, hours, numbers the admin sets, pictures."""
import json
from datetime import date, datetime, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, object_session
from . import models as M, models_shop as S, shop_admin as SA
from .crypto_store import decrypt, encrypt
from .leaving import gone_for

IST = timezone(timedelta(hours=5, minutes=30)); DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun"); DAY, HOUR, MIN = 86_400_000, 3_600_000, 60_000
PART_OF = {"quick": "shopQuick", "standard": "shopNormal", "courier": "shopNormal", "collect": "shopSelfPickup"}
NAMES = {"quick": "Quick delivery", "standard": "Normal delivery", "courier": "By courier", "collect": "Collect from the store"}
# name -> (starting value, smallest, biggest, what it is). The admin changes them in the Orders desk.
NUMBERS = {"holdMin": (10, 1, 60, "Minutes a product is kept while the buyer pays"), "answerQuickMin": (5, 1, 120, "Minutes a store has to answer a Quick order"),
           "ringSec": (120, 20, 900, "Seconds a new order rings in the store"), "answerStandardH": (24, 1, 168, "Hours a store has to answer any other order"), "reportDays": (7, 1, 90, "Days to report a problem after delivery"), "codeTries": (5, 3, 10, "Wrong codes before staff must help"),
           "cartMost": (50, 5, 200, "Different products in one cart"), "ownDriverCash": (0, 0, 1, "A store's own delivery person gives the cash to the store (no: to LoopVib)"), "checkProducts": (1, 0, 1, "Staff check every new product first (1 yes, 0 no)"),
           "paperTries": (3, 1, 20, "How often a paper may be sent again without paying"), "paperAgainFee": (None, 0, 100_000, "Checking a paper again after that, in paise with GST")}

def need(db: Session, u: M.User | None, part: str = "shop", store: S.ShopStore | None = None) -> None:
    SA.need(db, u, part, **place(store))
def on(db: Session, u: M.User | None, part: str = "shop", store: S.ShopStore | None = None) -> bool: return SA.on(db, u, part, **place(store))
def choices(s: S.ShopStore) -> dict: return dict(s.settings or {})      # the store's own, not a person's
def place(s: S.ShopStore | None) -> dict: return {"state": s.state_code or None, "district": s.district or None, "store": s.id} if s else {}

def settings(db: Session) -> dict:
    r = db.get(M.KV, ("shop", "settings")); v = r.value if r and isinstance(r.value, dict) else {}
    return {k: v[k] if isinstance(v.get(k), int) and not isinstance(v[k], bool) and lo <= v[k] <= hi else d for k, (d, lo, hi, _) in NUMBERS.items()}
def setting(db: Session, name: str) -> int: return settings(db)[name]
def rule(db: Session, name: str, store: S.ShopStore | None = None, place: dict | None = None) -> int | None:
    """Every time and limit of the shop. The closest wins: one store, plan, kind, town, state, everyone (shop_times, the admin's desk "All times in one place"). None: not set yet.
    An order keeps the times it was placed with: read here when it is made, and kept on the order."""
    from .shop_times import rule as closest
    return closest(db, name, store, place)


# ---------------------------------------------------------------- stores
def role_in(db: Session, u: M.User, s: S.ShopStore) -> str | None:
    if s.owner_id == u.id: return "owner"
    r = db.get(S.ShopStaff, (s.id, u.id)); return r.role if r else None

def store_of(db: Session, u: M.User, store_id: str, role: str | tuple = (), lock: bool = False) -> S.ShopStore:
    """The store, when this person works there with that right. Owner: everything; manager: all but the owner's own; () = anybody who works there. The same 404 for "not there" and "not yours"."""
    s = db.get(S.ShopStore, store_id, with_for_update=True, populate_existing=True) if lock else db.get(S.ShopStore, store_id); r = role_in(db, u, s) if s else None; want = (role,) if isinstance(role, str) else role
    if not r or not (r == "owner" or (r == "manager" and "owner" not in want) or not want or r in want): raise HTTPException(404, "Not found")
    return s

def mine(db: Session, u: M.User) -> list[tuple[S.ShopStore, str]]:
    staff = dict(db.execute(select(S.ShopStaff.store_id, S.ShopStaff.role).where(S.ShopStaff.user_id == u.id)).all())
    return [(s, "owner" if s.owner_id == u.id else staff[s.id]) for s in db.scalars(select(S.ShopStore).where(or_(S.ShopStore.owner_id == u.id, S.ShopStore.id.in_(staff)), S.ShopStore.state != "closed").order_by(S.ShopStore.at))]

def people_of(db: Session, s: S.ShopStore, *roles: str) -> list[str]:
    """Who in the store hears about this: the owner, the managers and the people with that work."""
    return [s.owner_id, *(i for i in db.scalars(select(S.ShopStaff.user_id).where(S.ShopStaff.store_id == s.id, S.ShopStaff.role.in_(("manager", *roles)))) if i != s.owner_id)]

def _minute(t) -> int | None:
    try: h, m = str(t).split(":"); n = int(h) * 60 + int(m)
    except ValueError: return None
    return n if len(str(t)) == 5 and 0 <= int(m) < 60 and 0 <= n <= 1440 else None

def check_hours(h: dict) -> dict:
    """{mon: [["09:00", "21:00"]]}. An end before the start means after midnight."""
    if not isinstance(h, dict) or set(h) - set(DAYS): raise HTTPException(422, "Opening hours: use the seven days")
    for slots in h.values():
        if not isinstance(slots, list) or len(slots) > 4 or any(not isinstance(x, list) or len(x) != 2 or None in (a := [_minute(t) for t in x]) or a[0] == a[1] for x in slots): raise HTTPException(422, "Opening hours: a start and an end, like 09:00 and 21:00")
    return h

def check_holidays(v) -> list[dict]:
    try: ok = isinstance(v, list) and len(v) <= 30 and all(set(x) <= {"from", "to", "name"} and date.fromisoformat(x["from"]) <= date.fromisoformat(x["to"]) and len(str(x.get("name", ""))) <= 60 for x in v)
    except (KeyError, TypeError, ValueError): ok = False
    if not ok: raise HTTPException(422, "Holidays: a first and a last day, at most 30")
    return v

HOURS_ON = None      # shop_days: f(db, store, date, service) -> the times that count on this date (special days, OFF)
def open_now(s: S.ShopStore, at: int | None = None, service: str = "") -> dict:
    """{"open", "until", "opensAt"}: the store's own hours, holidays and special days in India's time. No hours filled in: closed, because nobody said when. service: only what counts for this way."""
    at = at or M.now_ms(); t = datetime.fromtimestamp(at / 1000, IST); now = t.hour * 60 + t.minute; h = s.hours or {}; off = (s.settings or {}).get("holidays") or []; day0 = t.replace(hour=0, minute=0, second=0, microsecond=0)
    free = lambda d: not any(x["from"] <= d.date().isoformat() <= x["to"] for x in off)  # noqa: E731
    if s.state != "open" or (s.settings or {}).get("paperEnded"): return {"open": False, "until": None, "opensAt": None}      # paperEnded: shop_needs.sweep
    db = object_session(s) if HOURS_ON and isinstance(s, S.ShopStore) else None
    spans = (lambda d: HOURS_ON(db, s, d.date(), service)) if db is not None else (lambda d: h.get(DAYS[d.weekday()], []) if free(d) else [])  # noqa: E731
    wait = max(at, s.paused_until or 0)
    if wait == at:
        for back in (0, 1):      # today's times, then yesterday's that go past midnight
            d = day0 - timedelta(days=back)
            for a, b in spans(d):
                x, y = _minute(a), _minute(b); y = y + 1440 if y <= x else y
                if x <= now + back * 1440 < y: return {"open": True, "until": b, "opensAt": None}
    starts = [int(d.timestamp() * 1000) + _minute(a) * MIN for k in range(32) if (d := day0 + timedelta(days=k)) for a, b in spans(d) if int(d.timestamp() * 1000) + (_minute(b) + (1440 if _minute(b) <= _minute(a) else 0)) * MIN > wait]
    return {"open": False, "until": None, "opensAt": max(min(starts), wait) if starts else None}

def seller_gone(db: Session, u: M.User | None, s: S.ShopStore) -> bool:
    from .v2common import blocked_between
    o = db.get(M.User, s.owner_id); return gone_for(u, o) or bool(u and u.id != o.id and blocked_between(db, u.id, o.id))

def gst_no(db: Session, s: S.ShopStore) -> str | None:
    from .models_ads import Advertiser
    from .shop_more import own
    if s.id in own(db):
        from .shop_pay import _ours
        return _ours(db)["gstin"]
    a = db.get(Advertiser, s.advertiser_id) if s.advertiser_id else None; return (a.tax_id or None) if a else None

def where_pin(db: Session, pin: str) -> dict:
    """{state_code, district, town} of a PIN code; {} when the code list doesn't know it."""
    from .geo_india import GeoDistrict, GeoPin
    p = db.get(GeoPin, pin) if pin else None; d = db.get(GeoDistrict, p.district_id) if p else None
    return {"state_code": p.state_code, "district": p.district_id, "town": d.name if d else ""} if p else {}

def km(a, b, c, d) -> float | None:
    from .routes_places import _km
    return None if None in (a, b, c, d) else round(_km(a, b, c, d), 1)


# ---------------------------------------------------------------- pictures
def files(db: Session, u: M.User, urls: list[str] | None, most: int, had: list[str] = ()) -> list[str]:
    """Pictures and short videos that everybody may see: the person's own uploads, or what was there already."""
    from .routes_schedule import check_media_list
    new = [x for x in urls or [] if x not in had]
    if len(urls or []) > most: raise HTTPException(400, f"At most {most} pictures and videos")
    check_media_list(db, u, new, most, 90); return list(urls or [])

def private_files(db: Session, u: M.User, urls: list[str], most: int, part_id: str) -> list[str]:
    """Photos for the people of one order only: opened by a viewer link (media_scope), asked again at every opening."""
    from . import media_scope as MS
    files(db, u, urls, most); db.flush()
    for x in urls: db.merge(M.MediaUse(media_id=MS._mid(x), place="shop_proof", ref_id=part_id, audience=MS.AUDIENCE, owner_id=u.id))
    db.flush(); MS.recompute(db, [MS._mid(x) for x in urls]); return urls

def may_see_proof(db: Session, me: M.User, ref: str) -> bool:
    """The buyer, the people of that store, and the driver while the job runs."""
    p = db.get(S.ShopOrderPart, ref); o = db.get(S.ShopOrder, p.order_id) if p else None
    if not p:      # a receipt or a photo of a visit at home, or of a parcel at a counter
        from .models_shop_drivers import ShopJob as J
        if (j := db.scalar(select(J).where(J.order_ref == ref))): return me.id in (j.buyer_id, j.driver_id if j.over_at is None else None)
        r = db.get(S.ShopBooking, ref); return bool(r) and r.state != "search" and (me.id == r.user_id or role_in(db, me, db.get(S.ShopStore, r.store_id)) is not None)
    from .models_shop_drivers import LIVE, ShopJob
    return me.id == o.buyer_id or role_in(db, me, db.get(S.ShopStore, p.store_id)) is not None or db.scalar(select(ShopJob.id).where(ShopJob.order_ref == p.id, ShopJob.driver_id == me.id, ShopJob.state.in_(LIVE))) is not None

def shown(db: Session, me: M.User, url: str) -> str:
    from .media_scope import viewer_links
    return viewer_links(db, url, me.id)


# ---------------------------------------------------------------- small things
def seal(v: dict) -> str: return encrypt(json.dumps(v))
def unseal(t: str | None) -> dict: return json.loads(decrypt(t)) if t else {}

def tell(db: Session, uid: str | None, title: str, body: str, route: str, ref: str) -> None:
    if uid: db.add(M.Notice(user_id=uid, kind="orders", title=title[:120], body=body[:300], route=route, params={"id": ref}))

def live_rows(db: Session, model, kind_at=("from_at", "until_at")) -> list:
    now = M.now_ms(); return list(db.scalars(select(model).where(model.from_at <= now, or_(model.until_at.is_(None), model.until_at > now))))

def fee_rules(db: Session) -> list[dict]:
    """The admin's rules as shop_money reads them. While our GST is off (no number, or the switch), no fee has GST in it: the bill says "No GST was taken", so the price, the books and the bill must agree."""
    from . import gst
    has = gst.on(db); no = () if has else ("gstBps", "gstOnTop"); rows = live_rows(db, S.ShopFeeRule)
    from .tax_rules import fee_kind, rate_for
    rate = {k: {"gstBps": rate_for(db, fee_kind(k)) or 0} for k in {r.kind for r in rows} - {"packing", "pickup", "delivery", "courier", "driver_pay", "table_fee"}} if has else {}      # a rule of ours that says no rate has our own one, as the books have
    from .fee_more import plain
    return [{**rate.get(r.kind, {}), **{k: v for k, v in r.rule.items() if k not in no}, "id": r.id, "kind": r.kind, "from": r.from_at, "until": r.until_at} for r in plain(db, rows)]

def per_person(rule: dict, code: str | None) -> int | None:
    """How often one person may use an offer. A code that says nothing: once. An offer without a code: no limit."""
    return (rule or {}).get("perPerson") or (1 if code else None)

def used_up(db: Session, uid: str, rows: list[dict], but: str | None = None) -> set[str]:
    """The offers this person has no use left of. One order is one use, however many stores it has; a refused, cancelled or unpaid order is none. but: the order being made now."""
    most = {o["id"]: n for o in rows if (n := per_person(o, o.get("code")))}
    if not most: return set()
    had: dict[str, set] = {}
    for key in ("offer", "offer2"):      # offer2: joined with a store's offer (shopTwoOffers)
        which = S.ShopOrderPart.quote[key]["id"].as_string(); s = select(which, S.ShopOrder.id).distinct().join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(S.ShopOrder.buyer_id == uid, S.ShopOrderPart.state.not_in(("refused", "cancelled")), which.in_(list(most)))
        if but: s = s.where(S.ShopOrder.id != but)
        for i, oid in db.execute(s): had.setdefault(i, set()).add(oid)
    return {i for i, x in had.items() if len(x) >= most[i]}

def offers(db: Session, what: str = "shop") -> list[dict]:
    """What runs now, for the shop or for the fee of a lift. left: uses; room: rupees of the budget that are still there, None: no limit."""
    from .code_desk import _lift_rows, given
    two, more = SA.live(db, "shopTwoOffers"), SA.live(db, "shopOfferMore")      # off: no offer is joined with another one; none in steps or with free pieces
    out = []; rows = [o for o in live_rows(db, S.ShopOffer) if o.state == "live" and ((o.rule or {}).get("for") or "shop") == what]; gone = given(db, [o.id for o in rows if o.rule.get("budget")])
    for o in rows:
        if not more and (o.rule.get("tiers") or o.rule.get("buy")): continue
        room = max(0, o.rule["budget"] - gone.get(o.id, 0)) if o.rule.get("budget") else None; used = o.used if what != "lift" else len(_lift_rows(db, [o.id]))
        sc = {**((o.rule or {}).get("scope") or {}), **({"store": o.store_id} if o.store_id else {})}
        if o.rule.get("storeBps"):      # shared: only at the stores that said yes to their part
            sc["store"] = [i for i in sc.get("store") or [] if ((o.rule.get("said") or {}).get(i) or [False])[0]]
            if not sc["store"]: continue
        out.append({**{k: v for k, v in o.rule.items() if k != "joins" or two}, "name": o.name, "id": o.id, "on": True, "from": o.from_at, "until": o.until_at, "code": o.code, "scope": sc, "room": room, "left": 0 if room == 0 else None if o.most_uses is None else o.most_uses - used, "by": "store" if o.store_id else "loopvib"})
    return out
