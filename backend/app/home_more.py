"""Home services, second part (owner's additions, 17 Dec): another helper when one can't come, "find somebody for me", a new time both say yes to, the way there, costs and shopping on the way, and who said what about the money.
Same rows, same table as home_services.py (shop_bookings). Parts, all OFF: shopHomeNow, shopHomeAny, shopHomeSwap, shopHomeFar, shopHomeCosts, shopHomeErrands, shopHomePharmacy, shopHomePause.

  GET  /home/now?kind=&pin=|lat=&lng=              helpers who can begin within homeNowMin, each with the first time
  POST /home/any/price · POST /home/any            the helpers nearest to the door are asked; the customer says the most they will pay
  GET  /home/requests?storeId= · POST /home/requests/{id}/{yes|no}      what a helper is asked: kind, time, PIN and what they get. No name, no address

A visit that looks for somebody has the state "search": it belongs to no helper then, the old one cannot open it any more. data.home.search = {kind: swap|any, state: asking|found|none, until, asked, now, wave, found}.
The first yes wins (the helper's store row and the visit are locked). A replacement keeps the customer's price; LoopVib's fee is not taken twice. Nothing is bought, changed or added to the bill without the customer's yes.
Distances: one number in metres is kept with the arrival, never a place. The live place is the chat's own (live_location.py) and ends at the door."""
import re, secrets
from datetime import timedelta
from typing import Literal
from fastapi import Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
STEPS = ("swapYes", "swapNo", "swapAgain", "swapStop", "changeYes", "changeNo", "delay", "seen", "pause", "resume", "cost", "costYes", "costNo", "budget", "paidNo", "gotNo")      # before the next line: home_services.py reads it while it loads
from . import home_services as H, models as M, models_shop as S, shop_base as B, shop_book as K, shop_papers as PA
from .crypto_store import decrypt, encrypt
from .db import get_db
from .kvutil import kv_lock
from .security import audit, current_user
from .shop_print import tell
from .shop_times import TIMES, rule

BK, ST, OFFS, G_ = S.ShopBooking, S.ShopStore, "homeoff", "Home services"; router = H.router
TIMES.update({"homeNowMin": (60, 15, 240, "min", "“Now” means it can begin within", G_), "homeAnswerMin": (5, 1, 60, "min", "A helper answers an urgent or replacement request within", G_), "homeAnswerH": (12, 1, 72, "hours", "A helper answers a usual request within", G_),
              "homeAskMost": (5, 1, 20, "count", "Helpers asked at the same time", G_), "homeReplaceMost": (3, 1, 10, "count", "Rounds of asking before we say nobody is free", G_), "homeReplaceKm": (15, 1, 100, "count", "Kilometres: we look for another helper up to", G_), "homeReplaceAsk": (1, 0, 1, "yes", "The customer says yes to another helper first", G_),
              "homeArriveM": (300, 50, 5000, "count", "Metres: “at the door” is right within", G_), "homeKmh": (20, 5, 80, "count", "Kilometres an hour, for “about … minutes”", G_), "homeWarnCount": (3, 1, 50, "count", "Staff look at a helper or a customer after this many visits called off", G_), "homeWarnDays": (30, 7, 365, "days", "…within", G_),
              "homeCostsMost": (10, 1, 50, "count", "Costs and receipts in one visit", G_)})
# never through an errand, whatever the admin adds: the law or the owner's rule
BAN = ("alcohol", "beer", "wine", "whisky", "whiskey", "rum", "vodka", "brandy", "liquor", "toddy", "daru", "sharab", "cigarette", "cigarettes", "cigar", "beedi", "bidi", "tobacco", "gutka", "gutkha", "khaini", "pan masala", "hookah", "vape", "e-cigarette", "ganja", "charas", "cannabis", "weed", "cocaine", "heroin", "drugs",
       "gun", "pistol", "bullets", "ammunition", "firecracker", "firecrackers", "explosive", "acid", "ivory", "lottery", "satta", "शराब", "दारू", "बीयर", "सिगरेट", "बीड़ी", "गुटखा", "तंबाकू", "गांजा", "மது", "சாராயம்", "பீர்", "சிகரெட்", "பீடி", "புகையிலை", "கஞ்சா")
MEDICINE = ("medicine", "medicines", "tablet", "tablets", "syrup", "capsule", "capsules", "injection", "antibiotic", "insulin", "pharmacy", "दवा", "दवाई", "गोली", "மருந்து", "மாத்திரை")
COST = {"travel": "Bus, taxi or fuel", "parking": "Parking or toll", "goods": "Things bought for you", "other": "Something else"}


# ---------------------------------------------------------------- small helpers
def part(db: Session, u: M.User | None, s: ST, name: str) -> bool: return H.opened(db, u, s, name)
def cust_of(db: Session, r: BK) -> M.User | None: return db.get(M.User, r.user_id) if r.user_id else None
def search_of(r: BK) -> dict: return H.h_of(r).get("search") or {}
def rows_of(db: Session, r: BK, lock: bool = False) -> list[BK]: return H.group(db, r, lock)
def door(r: BK) -> tuple: p = B.json.loads(decrypt(H.h_of(r)["place"])) if H.h_of(r).get("place") else {}; return p.get("lat"), p.get("lng")
def has_word(t: str, words) -> str | None: t = f" {t.lower()} "; return next((w for w in words if re.search(rf"(?<!\w){re.escape(w.lower())}(?!\w)", t)), None)
def banned(db: Session) -> list[str]: r = db.get(M.KV, (H.NS, "rules")); return [*BAN, *((r.value or {}).get("ban") or [] if r else [])]
def fits(db: Session, s: ST, at: int, minutes: int, but: str | None = None) -> bool:
    """The helper works then, has no other visit and not too many on that day."""
    end = at + (minutes + H.mine(s)["pause"]) * B.MIN; d = H._day(at); today = H._day(M.now_ms())
    return today <= d <= today + timedelta(days=H.mine(s)["ahead"]) and not H._full(db, s, d, but) and any(a <= at and end <= b and not K._busy(db, s, at, end, but) for x in (d, d - timedelta(days=1)) for a, b in K._open_spans(s, x))
def quarter(ms: int) -> int: q = 15 * B.MIN; return -(-ms // q) * q


# ---------------------------------------------------------------- who could come
def near(db: Session, cust: M.User, side: str, kind: str, ats: list[int], minutes: int, pin: str, lat, lng, skip=(), far_km: int | None = None, new: bool = True) -> list[tuple[ST, float | None]]:
    at = B.where_pin(db, pin) or {}; q = select(ST).where(ST.state == "open", ST.kind == side, ST.owner_id != cust.id, ST.settings["home"]["on"].as_boolean().is_(True)); k = H.kinds(db).get(kind)
    q = q.where(or_(ST.pin == pin, *([ST.district == at["district"]] if at.get("district") else []), *([ST.lat.between(lat - .5, lat + .5) & ST.lng.between(lng - .55, lng + .55)] if lat is not None and lng is not None else []))); out = []
    for s in db.scalars(q.order_by(ST.at).limit(300)):
        h = H.mine(s); km = B.km(lat, lng, s.lat, s.lng)
        if s.id in skip or kind not in h["kinds"] or not k or not H.rates(k, h, kind) or (km is not None and (far_km and km > far_km or km > H.reach(db, cust, s))): continue
        try: H.helper(db, cust, s.id, new)
        except HTTPException: continue
        if all(fits(db, s, a, minutes) for a in ats): out.append((s, km))
    st = H._stars(db, [s.id for s, _ in out]); out.sort(key=lambda x: (x[0].pin != pin, x[1] if x[1] is not None else 999, -(st.get(x[0].id, (0,))[0] or 0), x[0].id)); return out

@H.router.get("/home/now")
def now_list(kind: str = Query(max_length=40), pin: str = Query("", pattern=r"^(\d{6})?$"), lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k = H.kinds(db).get(kind)
    if not k or not k["on"] or not H._may(db, u, H.PART[k["side"]]) or not H._may(db, u, H.EXTRA["now"]): raise HTTPException(404, "Not available")
    first = quarter(M.now_ms() + B.MIN); last = M.now_ms() + rule(db, "homeNowMin") * B.MIN; ks = H.kinds(db); out = []
    for s, km in near(db, u, k["side"], kind, [], 0, pin, lat, lng):
        at = next((t for t in range(first, last + 1, 15 * B.MIN) if fits(db, s, t, rule(db, "homeLeastMin", s))), None) if part(db, u, s, "now") else None
        if at: out.append({**H.card(db, s, ks, kind, H._stars(db, [s.id]), H._done(db, [s.id]), km), "at": at})
    return {"items": out[:50]}


# ---------------------------------------------------------------- a visit looks for somebody
def _bill_apart(q: dict, k: int, n: int) -> tuple[dict, dict]:
    """(what k of the n days take with them, what stays). Lines of one day only (more time, costs) and LoopVib's fee for the booking stay."""
    part_ = lambda x: 0 if x["key"] in ("more", "cost", "goods", "home_fee") else (1 if x["amount"] >= 0 else -1) * (abs(x["amount"]) * k // n)      # noqa: E731
    go = [{**x, "amount": part_(x), "tax": x["tax"] * k // n} for x in q["lines"] if part_(x)]; m = {x["key"]: x for x in go}
    stay = [{**x, "amount": x["amount"] - part_(x), "tax": x["tax"] - (x["tax"] * k // n if x["key"] in m else 0)} for x in q["lines"]]; a, b = sum(x["amount"] for x in go), sum(x["amount"] for x in stay); w = q["work"] * k // n; first = min(q["first"], b)
    return {**q, "lines": go, "total": a, "work": w, "first": 0, "rest": a, "offer": None, "cancelFee": min(q["cancelFee"], a), "missedFee": min(q["missedFee"], a)}, {**q, "lines": stay, "total": b, "work": q["work"] - w, "first": first, "rest": b - first}

def apart(db: Session, rows: list[BK], g: list[BK]) -> None:
    """These days leave the first helper's booking and become a booking of their own, with their part of the same price."""
    gid = M.nid("hv"); head = g[0]; h = H.h_of(head); ids = {x.id for x in rows}; left = [x for x in g if x.id not in ids]; said = lambda k: (h.get("paid") or {}).get(k) or (h.get("got") or {}).get(k)      # noqa: E731
    if left:
        q, stay = _bill_apart(h["bill"], len(rows), len(g)); keep = {k: h.get(k) for k in ("ask", "offers", "paid", "got", "no", "tip") if h.get(k)}
        if left[0] is not head: H.put(left[0], **keep)
        H.put(left[0], bill=stay)
        for i, x in enumerate(left): H.put(x, n=i + 1, of=len(left))
        back = q["total"] if said("rest") else None
    else:
        ls = [x for x in (h.get("bill") or {}).get("lines", []) if x["key"] not in ("more", "cost", "goods")]; n = sum(x["amount"] for x in ls); q = {**h["bill"], "lines": ls, "total": n, "first": 0, "rest": n} if h.get("bill") else None; back = sum(h["bill"][k] for k in ("first", "rest") if said(k)) if h.get("bill") else None      # the first helper gives back what they were given
    for i, x in enumerate(rows): H.put(x, group=gid, n=i + 1, of=len(rows), bill=q if i == 0 else None, ask=h.get("ask") if i == 0 else None, offers=[], paid={}, got={}, no={}, tip=None, step=None, t={}, shift=None, costs=[], seen=None, delay=None, arrive=None, about=None, **({"back": back} if back and i == 0 else {}))

def fall(db: Session, rows: list[BK], g: list[BK], s: ST, why: str) -> bool:
    """The helper can't come, or didn't answer: the same visit looks for another helper, at once. False: the part is off, or the customer didn't want it."""
    c = cust_of(db, rows[0]); head = H.h_of(g[0]); now = M.now_ms()
    if not c or not head.get("swap") or not part(db, c, s, "swap"): return False
    old, yes = head["group"], rows[0].state == "yes"; n = H.h_of(rows[0])["minutes"]
    if yes: H._say(db, rows[0], "The helper can't come. LoopVib looks for another one.")
    apart(db, rows, g); soon = quarter(now + 30 * B.MIN)
    for x in rows:
        if x.from_at < soon: H.put(x, late=False, moved=True); x.from_at = soon      # it was about to begin: as soon as somebody can be there, and only if the customer says yes to it
        x.until_at = x.from_at + n * B.MIN; x.state, x.state_at, x.code, x.why = "search", now, None, None
        H.put(x, before=[*_was(x), {"store": s.id, "at": now, "why": why[:200]}], search={"kind": "swap", "state": "asking", "asked": [s.id], "now": [], "wave": 0, "until": now, "must": soon == x.from_at})
    if not any(x.state in K.LIVE for x in g): _close(db, old, s)
    wave(db, rows); return True

def _was(r: BK) -> list: return H.h_of(r).get("before") or []      # the helpers who could not come
def _close(db: Session, gid: str, s: ST | None) -> None:
    from .routes_groups import G, save
    c = db.get(M.Conv, H.chat_id(gid), with_for_update=True, populate_existing=True)
    if c: hide(db, c.id); save(c, {**dict((c.state or {}).get(G) or {}), "endsAt": M.now_ms() + rule(db, "homeChatH", s) * B.HOUR})
def hide(db: Session, cid: str) -> None:
    """Nobody is followed any longer: every live place of this chat ends now."""
    from . import live_location as LL
    for k in list(db.scalars(select(M.KV.key).where(M.KV.ns == LL.NS, M.KV.value["conv"].as_string() == cid))): LL._end(db, k)
def _quiet(db: Session, r: BK, sids: list[str]) -> None:
    from . import ring
    for i in sids:
        if s := db.get(ST, i): [ring.stop(db, f"home-{r.id}", x) for x in B.people_of(db, s, "orders")]

def wave(db: Session, rows: list[BK]) -> None:
    """The next helpers are asked. Nobody left, or enough rounds: the customer chooses what to do."""
    from . import ring
    head = rows[0]; h = H.h_of(head); v = search_of(head); c = cust_of(db, head); now = M.now_ms(); lat, lng = door(head); side = H.kinds(db).get(h["kind"], {}).get("side") or db.get(ST, head.store_id).kind; _quiet(db, head, v.get("now") or [])
    ok = near(db, c, side, h["kind"], [x.from_at for x in rows], h["minutes"], h["pin"], lat, lng, v["asked"], rule(db, "homeReplaceKm"), new=v["kind"] == "any") if c and v["wave"] < rule(db, "homeReplaceMost") and head.from_at > now else []
    if v["kind"] == "any": ok = [(s, km) for s, km in ok if (q := _price(db, c, s, rows)) and q["total"] <= v["most"]]
    ok = ok[:rule(db, "homeAskMost")]; ids = [s.id for s, _ in ok]; secs = rule(db, "homeAnswerMin") * 60
    new = {**v, "state": "asking" if ids else "none", "now": ids, "asked": [*v["asked"], *ids], "wave": v["wave"] + 1, "until": min(now + secs * 1000, head.from_at) if ids else None, "found": None}
    for x in rows: H.put(x, search=new)
    for s, _ in ok:
        team = B.people_of(db, s, "orders"); n = ring.start(db, f"home-{head.id}", team, "order", "HomeRequests", {"storeId": s.id}, secs)
        if n < len(team): [tell(db, i, "A visit is waiting", f"{head.what}, {K.when(head.from_at)}. Can you come?", "HomeRequests", s.id) for i in team]
    if not ids: tell(db, head.user_id, "Nobody is free yet", f"{head.what}, {K.when(head.from_at)}. Open it to look again or to call it off.", "HomeBooking", head.id)

def _price(db: Session, c: M.User, s: ST, rows: list[BK]) -> dict | None:
    """What this helper would cost. A replacement keeps the price the customer said yes to."""
    h = H.h_of(rows[0])
    if h.get("bill"): return h["bill"]
    try: return H.bill(db, c, s, H.Need(**{**h["ask"], "at": [x.from_at for x in rows]}), h["minutes"], asked_at=rows[0].at)
    except HTTPException: return None

def give(db: Session, rows: list[BK], s: ST, q: dict) -> None:
    """The new helper is on the visit. The caller holds the store and the rows."""
    now = M.now_ms(); head = rows[0]; pause = H.mine(s)["pause"]; _quiet(db, head, search_of(head).get("now") or [])
    if q.get("offer") and not H.h_of(head).get("bill") and not H._use_offer(db, q["offer"]): raise HTTPException(409, "This offer is used up")
    for i, x in enumerate(rows): x.store_id, x.state, x.state_at, x.code, x.until_at = s.id, "asked", now, encrypt(f"{secrets.randbelow(10**6):06d}"), x.from_at + (H.h_of(x)["minutes"] + pause) * B.MIN; H.put(x, search=None, pause=pause, **({"bill": q} if i == 0 else {}))
    db.flush(); H._yes(db, s, rows)


# ---------------------------------------------------------------- the helper's side
def _asked(r: BK, sid: str) -> bool: v = search_of(r); return r.state == "search" and v.get("state") == "asking" and sid in (v.get("now") or []) and (v.get("until") or 0) > M.now_ms()
@H.router.get("/home/requests")
def requests(storeId: str = Query(max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, storeId, "orders"); out = []
    if not H.is_home(s): raise HTTPException(404, "Not found")
    for r in db.scalars(select(BK).where(BK.state == "search", BK.from_at > M.now_ms(), BK.data["home"]["search"]["now"].as_string().contains(f'"{s.id}"'), BK.data["home"]["n"].as_integer() == 1).order_by(BK.from_at).limit(50)):
        c = cust_of(db, r)
        if not c or not _asked(r, s.id): continue
        g = rows_of(db, r); q = _price(db, c, s, g); h = H.h_of(r); lat, lng = door(r)
        if q: out.append({"id": r.id, "what": r.what, "at": [x.from_at for x in g], "minutes": h["minutes"], "people": r.people, "pin": h["pin"], "km": B.km(lat, lng, s.lat, s.lng), "gets": sum(x["amount"] for x in q["lines"] if x["to"] == "helper"), "total": q["total"], "wants": {k: v for k, v in (h.get("wants") or {}).items() if k != "meet"}, "errand": h.get("errand"), "until": search_of(r)["until"], "swap": search_of(r)["kind"] == "swap"})
    return {"items": out}

class AnswerIn(BaseModel): storeId: str = Field(max_length=40)
@H.router.post("/home/requests/{bid}/{word}")
def answer(bid: str, word: Literal["yes", "no"], b: AnswerIn, u: M.User = Depends(H.WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, b.storeId, "orders", lock=True); r = db.get(BK, bid[:40], with_for_update=True, populate_existing=True)
    if r and r.store_id == s.id and r.state == "yes" and H.h_of(r): return H.view(db, r, u, True)      # pressed twice
    if not H.is_home(s) or not r or not H.h_of(r): raise HTTPException(404, "Not found")
    if (f := search_of(r).get("found")) and f["store"] == s.id and word == "yes": return {"ok": True, "waits": True}
    if not _asked(r, s.id): raise HTTPException(409, "Somebody else has this visit now, or the time to answer is over")
    g = rows_of(db, r, True); c = cust_of(db, r); v = search_of(r); now = M.now_ms()
    if word == "no":
        for x in g: H.put(x, search={**v, "now": [i for i in v["now"] if i != s.id]})
        _quiet(db, r, [s.id])
        if len(v["now"]) == 1: wave(db, g)
        audit(db, u.handle, "home.request.no", r.id); db.commit(); return {"ok": True}
    H.helper(db, c, s.id, v["kind"] == "any"); q = _price(db, c, s, g)      # still open, papers good, not blocked
    if not q or (v["kind"] == "any" and q["total"] > v["most"]): raise HTTPException(409, "Your price is different now. This visit is for somebody else")
    if not all(fits(db, s, x.from_at, H.h_of(x)["minutes"]) for x in g): raise HTTPException(409, "You have another visit then")
    if rule(db, "homeReplaceAsk", s) or v.get("must"):
        for x in g: H.put(x, search={**v, "state": "found", "now": [], "found": {"store": s.id, "at": now, "total": q["total"]}, "until": min(now + 3 * rule(db, "homeAnswerMin", s) * B.MIN, g[0].from_at)})
        _quiet(db, r, v["now"]); tell(db, r.user_id, f"{s.name} can come", f"{r.what}, {K.when(r.from_at)}, ₹{PA.rupees(q['total'])}. Open it and say yes.", "HomeBooking", r.id); out = {"ok": True, "waits": True}
    else: give(db, g, s, q); tell(db, r.user_id, f"{s.name} comes to you", f"{r.what}, {K.when(r.from_at)}", "HomeBooking", r.id); out = None
    audit(db, u.handle, "home.request.yes", r.id); db.commit(); return out or H.view(db, r, u, True)

def choose(db: Session, u: M.User, r: BK, step: str) -> None:
    """The customer's side of a search. Only the customer comes here."""
    g = rows_of(db, r, True); v = search_of(r)
    if step == "swapYes":
        s = db.get(ST, v["found"]["store"]); H.helper(db, u, s.id, v["kind"] == "any"); q = _price(db, u, s, g)
        if not q or q["total"] != v["found"]["total"]: raise HTTPException(409, "The price is different now. Look for another helper")
        if not all(fits(db, s, x.from_at, H.h_of(x)["minutes"]) for x in g): raise HTTPException(409, "This helper is taken now. Look for another one")
        give(db, g, s, q); [tell(db, i, "The customer said yes", f"{r.what}, {K.when(g[0].from_at)}", "HomeBooking", g[0].id) for i in B.people_of(db, s, "orders")]
    elif step in ("swapNo", "swapAgain"):
        if step == "swapAgain": v = {**v, "wave": 0, "asked": [w["store"] for w in _was(r)]}
        for x in g: H.put(x, search={**v, "found": None})
        wave(db, g)
    else:      # swapStop: never a fee, it was not the customer who could not come
        _quiet(db, g[0], v.get("now") or [])
        for x in g: x.state, x.state_at, x.why = "cancelled", M.now_ms(), None; H.put(x, search=None, late=False); H.after(db, x, "cancelled", True)


# ---------------------------------------------------------------- "find somebody for me"
class AnyIn(H.BookIn): most: int = Field(ge=1, le=H.MO.MOST); total: int = 0
def _any(db: Session, u: M.User, b: H.Need) -> tuple[dict, int, list]:
    k = H.kinds(db).get(b.kind)
    if not k or not k["on"] or not H._may(db, u, H.PART[k["side"]]) or not H._may(db, u, H.EXTRA["any"]): raise HTTPException(404, "Not available")
    if not b.pin: raise HTTPException(422, "Write the PIN code")
    n = rule(db, "homeDayMin") if b.by == "day" else b.minutes or rule(db, "homeLeastMin"); out = []
    for s, km in near(db, u, k["side"], b.kind, sorted(set(b.at)), n, b.pin, b.lat, b.lng, far_km=rule(db, "homeReplaceKm"))[:60]:
        if not part(db, u, s, "any"): continue
        try: out.append((s, km, H.bill(db, u, s, b, H._length(db, s, b.by, b.minutes))))
        except HTTPException: continue
    return k, n, out
@H.router.post("/home/any/price")
def any_price(b: H.Need, u: M.User = Depends(H.WRITE), db: Session = Depends(get_db)):
    _k, n, ok = _any(db, u, b); t = sorted(q["total"] for *_x, q in ok); return {"minutes": n, "helpers": len(t), "from": t[0] if t else None, "to": t[-1] if t else None}
@H.router.post("/home/any")
def any_book(b: AnyIn, u: M.User = Depends(H.WRITE), db: Session = Depends(get_db)):
    if old := H.ready(db, u, b): return old
    b.offer = b.code = None; b.at = sorted(set(b.at)); k, n, ok = _any(db, u, b); ok = [x for x in ok if x[2]["total"] <= b.most]; now = M.now_ms()
    if b.at[0] <= now or any(y - x < n * B.MIN for x, y in zip(b.at, b.at[1:])): raise HTTPException(409, "Choose another time")
    if len(b.at) > 1 and not H._may(db, u, H.EXTRA["dates"]): raise HTTPException(404, "One day at a time here")
    if db.scalar(select(func.count()).select_from(BK).where(BK.user_id == u.id, BK.state == "search")) >= 5: raise HTTPException(409, "We are looking for somebody already")
    if not ok: raise HTTPException(409, "Nobody is free then at this price. Choose another time or a higher price")
    rows = H.make(db, u, b, ok[0][0], n, 0, None, "search", {"search": {"kind": "any", "state": "asking", "asked": [], "now": [], "wave": 0, "until": now, "most": b.most}}); wave(db, rows); audit(db, u.handle, "home.any", rows[0].id); db.commit(); return H.view(db, rows[0], u, False)


# ---------------------------------------------------------------- shopping and costs
def errand(db: Session, u: M.User, s: ST | None, e: H.Errand | None) -> dict | None:
    """What may be bought and up to how much. The money is the customer's: the helper shows each receipt and the customer says yes."""
    if not e: return None
    on = (lambda n: part(db, u, s, n)) if s else (lambda n: H._may(db, u, H.EXTRA[n]))
    if not on("errands"): raise HTTPException(404, "Shopping isn't open here")
    items = [x.strip()[:120] for x in e.items if x.strip()]; text = " · ".join([*items, e.shop])
    if not items: raise HTTPException(422, "Write what to buy")
    allowed(db, text, on("pharmacy")); return {"items": items, "shop": e.shop.strip(), "most": e.most, "swap": e.swap, "medicine": bool(has_word(text, MEDICINE))}
def allowed(db: Session, text: str, pharmacy: bool) -> None:
    if w := has_word(text, banned(db)): raise HTTPException(422, f"“{w}” can't be bought through LoopVib")
    if not pharmacy and (w := has_word(text, MEDICINE)): raise HTTPException(422, "Medicine can't be ordered here. Please buy it from a pharmacy yourself")

def spent(h: dict) -> int: return sum(x["amount"] for x in h.get("costs") or [] if x.get("yes") and x["what"] == "goods")
def cost(db: Session, u: M.User, s: ST, r: BK, b) -> dict:
    h = H.h_of(r); list_ = h.get("costs") or []; e = h.get("errand")
    if not b.what or not b.amount: raise HTTPException(422, "Write what it was and how much")
    if len(list_) >= rule(db, "homeCostsMost", s): raise HTTPException(409, "That is enough for one visit. Talk to the customer in the chat")
    if b.what == "goods":
        if not e: raise HTTPException(409, "The customer didn't ask you to buy something")
        if not b.photos: raise HTTPException(422, "Add a photo of the receipt")
        allowed(db, b.note, bool(e.get("medicine")))
        if spent(h) + b.amount > e["most"]: raise HTTPException(409, {"code": "over_budget", "message": f"The customer agreed to at most ₹{PA.rupees(e['most'])}. Ask them in the chat to raise it first"})
    elif not part(db, cust_of(db, r), s, "costs"): raise HTTPException(404, "Not available")
    B.private_files(db, u, b.photos, 3, r.id); x = {"n": len(list_) + 1, "what": b.what, "amount": b.amount, "note": b.note.strip(), "photos": b.photos, "at": M.now_ms()}; H.put(r, costs=[*list_, x]); return x


# ---------------------------------------------------------------- calling off, and what staff see of it
def noted(db: Session, s: ST, r: BK, why: str, emergency: bool) -> None:
    """A helper called off a visit they had said yes to. Counted for staff; nothing is taken and nobody is stopped by a machine."""
    from .shop_cases import point_out
    now = M.now_ms(); k = kv_lock(db, OFFS, s.owner_id); n = rule(db, "homeWarnCount", s); since = now - rule(db, "homeWarnDays", s) * B.DAY
    l = [x for x in (k.value or {}).get("l", []) if x["at"] > now - 365 * B.DAY][-199:] + [{"at": now, "store": s.id, "visit": r.id, "before": max(0, (r.from_at - now) // B.MIN), "why": why[:200], "emergency": emergency}]; k.value = {**(k.value or {}), "l": l}; c = sum(x["at"] > since and not x["emergency"] for x in l)
    if c >= n and c % n == 0:
        point_out(db, "store", s.id, "other", f"{c} visits called off by the helper in {rule(db, 'homeWarnDays', s)} days, emergencies not counted", order=r.id)
        tell(db, s.owner_id, "Several visits were called off", "Customers had to look for somebody else. A person at LoopVib looks at it. Was it an emergency? Write to us and say so.", "HomeSetup", s.id)

def called_off(db: Session, since: int, uid: str | None = None, *more) -> dict[str, dict[str, BK]]:
    """Visits customers called off after the helper's yes and before it began; several days at once are one. From the time itself on it may be the helper who is late: not counted."""
    out: dict = {}
    for r in db.scalars(select(BK).join(ST, ST.id == BK.store_id).where(BK.state == "cancelled", BK.state_at > since, BK.from_at > BK.state_at, BK.data["home"]["off"].as_string() == "customer", BK.data["home"]["was"].as_string() == "yes", *([BK.user_id == uid] if uid else []), *more).order_by(BK.state_at)):
        out.setdefault(r.user_id, {})[f"{H.h_of(r).get('group') or r.id}:{r.state_at}"] = r
    return out

def noted_customer(db: Session, s: ST, r: BK) -> None:
    """The same for a customer: counted for staff; nothing is taken and nobody is stopped by a machine."""
    from .shop_cases import point_out
    days, n = rule(db, "homeWarnDays", s), rule(db, "homeWarnCount", s); l = called_off(db, M.now_ms() - days * B.DAY, r.user_id).get(r.user_id) or {}
    if H.h_of(r).get("was") == "yes" and len(l) >= n and len(l) % n == 0: point_out(db, "buyer", r.user_id, "other", f"{len(l)} visits called off by the customer in {days} days", order=r.id)


# ---------------------------------------------------------------- steps of a visit
def can(db: Session, u: M.User, s: ST, r: BK, h: dict, head: dict, store: bool, had: list[str]) -> list[str]:
    if r.state == "search": return [] if store else {"found": ["swapYes", "swapNo"], "none": ["swapAgain"]}.get(search_of(r).get("state"), []) + ["swapStop"]
    out = [x for x in had if not (x == "change" and h.get("shift"))]; c = cust_of(db, r); step = h.get("step"); live = r.state == "yes"; q = head.get("bill") or {}; paid, got, no = (head.get(k) or {} for k in ("paid", "got", "no"))
    if live and store and h.get("shift"): out += ["changeYes", "changeNo"]
    if live and store and step in (None, "way"): out.append("delay")
    if live and store and step in ("way", "here") and "cancel" not in out: out.append("cancel")      # an emergency on the way: they say so, and another helper is looked for
    if live and not store and step in ("way", "here") and "cancel" not in out: out.append("cancel")      # the customer may stop until the work begins; the late fee counts then, if there is one
    if live and not store and step == "here" and not h.get("seen"): out.append("seen")
    if live and store and step == "started" and part(db, c, s, "pause"): out.append("resume" if _open_pause(h) else "pause")
    if live and store and step in ("way", "here", "started") and (h.get("errand") or part(db, c, s, "costs")): out.append("cost")
    if not store and r.state in ("yes", "came"):
        if any(x.get("yes") is None for x in h.get("costs") or []): out += ["costYes", "costNo"]
        if live and h.get("errand"): out.append("budget")
    if r.state in ("yes", "came"): out += [f"paidNo:{k}" for k in ("first", "rest") if not store and got.get(k) and not paid.get(k) and not no.get(k)] + [f"gotNo:{k}" for k in ("first", "rest") if store and q.get(k) and paid.get(k) and not got.get(k) and not no.get(k)]
    return out
def _open_pause(h: dict) -> bool: p = h.get("pauses") or []; return bool(p) and not p[-1].get("to")

def pay_state(head: dict) -> list[dict]:
    """LoopVib has seen no money: each state is what one of the two said."""
    q = head.get("bill") or {}; paid, got, no = (head.get(k) or {} for k in ("paid", "got", "no"))
    return [{"which": k, "amount": q[k], "state": "disputed" if no.get(k) and not (paid.get(k) and got.get(k)) else "both" if paid.get(k) and got.get(k) else "helper" if got.get(k) else "customer" if paid.get(k) else "open", "how": (head.get("how") or {}).get(k)} for k in ("first", "rest") if q.get(k)]

def extra(db: Session, u: M.User, r: BK, h: dict, head: dict, store: bool) -> dict:
    v = search_of(r) if r.state == "search" else None; out = {"pays": pay_state(head), "errand": h.get("errand"), "shift": h.get("shift"), "arrive": h.get("arrive"), "about": h.get("about"), "delay": h.get("delay"), "seen": h.get("seen"), "paused": _open_pause(h), "back": head.get("back") if not store else None, "budgetLeft": max(0, h["errand"]["most"] - spent(h)) if h.get("errand") else None,
                                                                           "costs": [{**x, "photos": [B.shown(db, u, p) for p in x["photos"]]} for x in h.get("costs") or []], "changed": len(_was(r)), "search": None}
    if v and not store:
        f = db.get(ST, v["found"]["store"]) if v.get("found") else None; out["search"] = {"state": v["state"], "kind": v["kind"], "asked": len(v.get("now") or []), "until": v.get("until"), "most": v.get("most"), "found": {**H.card(db, f, H.kinds(db), h["kind"], H._stars(db, [f.id]), H._done(db, [f.id])), "total": v["found"]["total"]} if f else None}
    if v and store: out |= {"state": "cancelled", "bill": None, "price": None, "wants": {}, "days": [], "errand": None, "costs": [], "pays": [], "pin": "", "note": "", "with": None}
    return out

def arrived(db: Session, s: ST, r: BK, b) -> dict:
    """The phone's own point beside the door: metres, or the helper's word when the phone has no place."""
    lat, lng = door(r); km = B.km(lat, lng, b.lat, b.lng) if b.lat is not None and b.lng is not None and lat is not None else None
    return {"metres": None if km is None else round(km * 1000), "far": km is not None and km * 1000 > rule(db, "homeArriveM", s)}
def about(db: Session, s: ST, r: BK, b) -> int | None:
    lat, lng = door(r); km = B.km(lat, lng, b.lat, b.lng) if b.lat is not None and b.lng is not None and lat is not None else None
    return None if km is None else max(1, round(km * 1.3 / rule(db, "homeKmh", s) * 60))      # roads are longer than the straight line

def ticket(db: Session, r: BK, uid: str, text: str) -> str:
    from .routes_speakup import new_code
    t = M.Ticket(code=new_code(db), reporter_id=uid, category="other", target_type="none", target_id=None, details=f"[Home services {r.id}]\n{text}", evidence=[], priority="high", history=[{"at": M.now_ms(), "status": "open", "public": "We got it. A person will reply here."}]); db.add(t); db.flush(); H.put(r, ticket=t.code); return t.code

def move_time(db: Session, r: BK, s: ST, at: int, q: dict | None, head: BK) -> None:
    r.from_at, r.until_at, r.state_at = at, at + (H.h_of(r)["minutes"] + H.mine(s)["pause"]) * B.MIN, M.now_ms(); H.put(r, moved=True, shift=None); r.data = {k: v for k, v in r.data.items() if k != "reminded"}
    if q:
        if q["total"] != H.h_of(head)["bill"]["total"]: H.grew(head)
        H.put(head, bill=q)

def do(db: Session, u: M.User, r: BK, g: list[BK], s: ST, step: str, b, store: bool, other) -> None:
    head = g[0]; h = H.h_of(r); now = M.now_ms(); note = b.note.strip()
    if step.startswith("swap"): choose(db, u, r, step)
    elif step == "changeYes":
        x = h["shift"]
        if x["at"] <= now or not fits(db, s, x["at"], h["minutes"], r.id): raise HTTPException(409, "This time is taken now. Say no, and the old time stays")
        move_time(db, r, s, x["at"], x.get("bill"), head); other("Yes to the new time", f"{r.what}, {K.when(r.from_at)}"); H._say(db, r, f"New time: {K.when(r.from_at)}. Both said yes.")
    elif step == "changeNo": H.put(r, shift=None); other("The old time stays", f"{r.what}, {K.when(r.from_at)}")
    elif step == "delay":
        if not b.minutes: raise HTTPException(422, "Choose how many minutes")
        H.put(r, delay={"minutes": b.minutes, "at": now}); other(f"{s.name} is about {b.minutes} minutes late", note); H._say(db, r, f"The helper is about {b.minutes} minutes late.")
    elif step == "seen": H.put(r, seen=now); other("The customer says you are here")
    elif step == "pause": H.put(r, pauses=[*(h.get("pauses") or []), {"from": now}]); other("The work is paused", note); H._say(db, r, "The work is paused.")
    elif step == "resume": H.put(r, pauses=[*h["pauses"][:-1], {**h["pauses"][-1], "to": now}]); other("The work goes on"); H._say(db, r, "The work goes on.")
    elif step == "cost": x = cost(db, u, s, r, b); other("A cost needs your yes", f"{COST[x['what']]}: ₹{PA.rupees(x['amount'])}")
    elif step in ("costYes", "costNo"):
        x = next((x for x in h["costs"] if x.get("yes") is None and (b.n is None or x["n"] == b.n)), None)
        if not x: raise HTTPException(409, "You have answered this already")
        yes = step == "costYes"; H.put(r, costs=[{**y, "yes": yes, "said": now} if y is x else y for y in h["costs"]])
        if yes: H.grew(head); q = H.h_of(head)["bill"]; goods = x["what"] == "goods"; H.put(head, bill={**q, "lines": [*q["lines"], {"key": "goods" if goods else "cost", "name": x["note"][:80] or COST[x["what"]], "amount": x["amount"], "to": "store" if goods else "helper", "tax": 0}], "total": q["total"] + x["amount"], "rest": q["rest"] + x["amount"]})
        other("Yes to the cost" if yes else "No to the cost", f"{COST[x['what']]}: ₹{PA.rupees(x['amount'])}")
    elif step == "budget":
        if not b.amount or b.amount < spent(h): raise HTTPException(422, "Write an amount that is not below what was bought already")
        H.put(r, errand={**h["errand"], "most": b.amount}); other("A new limit for the shopping", f"At most ₹{PA.rupees(b.amount)}")
    elif step in ("paidNo", "gotNo"):
        w = b.which or "rest"; n = PA.rupees(H.h_of(head)["bill"][w]); H.put(head, no={**(H.h_of(head).get("no") or {}), w: {"by": "helper" if store else "customer", "at": now}})
        ticket(db, r, u.id, f"{'The helper says it did not come' if store else 'The customer says they did not pay this'}: ₹{n}. {note}"); other("You two say different things about the money", f"₹{n}. A person at LoopVib looks at it.")


# ---------------------------------------------------------------- the clock (shop_book.sweep calls it every minute)
def sweep(db: Session) -> int:
    now = M.now_ms(); n = 0; lock = lambda i: db.scalar(select(BK).where(BK.id == i).with_for_update(skip_locked=True).execution_options(populate_existing=True))      # noqa: E731
    for i in list(db.scalars(select(BK.id).where(BK.state == "search", BK.data["home"]["n"].as_integer() == 1).order_by(BK.from_at).limit(500))):
        r = lock(i)
        if not r or r.state != "search": db.rollback(); continue
        v = search_of(r); g = rows_of(db, r, True)
        if r.from_at <= now:
            _quiet(db, r, v.get("now") or [])
            for x in g: x.state, x.state_at, x.why = "cancelled", now, "Nobody was free"; H.put(x, search=None); H.after(db, x, "cancelled", True)
            tell(db, r.user_id, "Nobody was free", f"{r.what}, {K.when(r.from_at)}. Nothing is to be paid.", "HomeBooking", r.id)
        elif v.get("until") and v["until"] <= now: wave(db, g)
        else: db.rollback(); continue
        n += 1; db.commit()
    quick, slow = TIMES["homeAnswerMin"][1] * B.MIN, TIMES["homeAnswerH"][1] * B.HOUR
    for i, at, frm in db.execute(select(BK.id, BK.at, BK.from_at).where(BK.state == "asked", BK.from_at > now, BK.at <= now - min(quick, slow), BK.data["home"]["n"].as_integer() == 1).order_by(BK.at).limit(500)).all():
        if not (r := lock(i)) or r.state != "asked": db.rollback(); continue
        s = db.get(ST, r.store_id); urgent = frm - at <= rule(db, "homeSoonMin", s) * B.MIN; of = H.h_of(r).get("offers") or []; since = max(at, of[-1]["at"] if of else 0, r.state_at)
        if now < since + (rule(db, "homeAnswerMin", s) * B.MIN if urgent else rule(db, "homeAnswerH", s) * B.HOUR) or (of and of[-1]["by"] == "helper"): db.rollback(); continue
        g = rows_of(db, r, True)
        if fall(db, g, g, s, "No answer in time"): tell(db, r.user_id, "We look for another helper", f"{s.name} didn't answer. {r.what}, {K.when(r.from_at)}", "HomeBooking", r.id)
        elif urgent:
            for x in g: x.state, x.state_at, x.why, x.code = "cancelled", now, "The helper didn't answer in time", None; H.after(db, x, "cancelled", True)
            tell(db, r.user_id, "Your request ended", "The helper didn't answer in time. Nothing is to be paid.", "HomeBooking", r.id)
        else: db.rollback(); continue
        n += 1; db.commit()
    return n
