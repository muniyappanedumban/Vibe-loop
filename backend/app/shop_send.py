"""Sending by courier or post (owner 16 Dec, SHOP_PLAN "12:45" and "13:05"). Only for parts whose service is `courier`; Quick and normal delivery keep their own way.
The admin's list of companies is shop_couriers.py, RAJI reads a slip in shop_reading.py. Here: the slip, when it must be sent, the days, and what happens when it is late.

  GET  /shop/sends/{part}           the buyer and the store's people: send by, sent, company, number, its page, the days, late
  POST /shop/sends/{part}/sent      the store: the company and the number, or a photo of the slip. Only this makes "sent" possible
  POST /shop/sends/{part}/choice    the buyer of a late one: wait, money (back) or person
  POST /shop/sends/{part}/got       the buyer has it
  GET|PUT /shop/stores/{id}/send-days   the store's own days for each company, inside the admin's limits
  GET  /shop/stores/{id}/counters   post offices near the store, from India Post's open list. Opening hours are not in it, so none are said

Every time and limit is read through rule(). What an order was promised is written on it when the store accepts it: a later change never moves it.
A place or a step of a parcel is only ever what the company itself said (ASK, needs an account). Without one: the number, their page and the day count."""
import datetime as dt, logging, re
from typing import Callable, Literal
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_orders as OR
from .db import get_db
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop-send"]); log = logging.getLogger("vibeloop.shop"); O, P = S.ShopOrder, S.ShopOrderPart
NS = "shopsend"; WRITE = write_limit("shop")
# name -> (starting value, smallest, biggest, what it is)
RULES = {"sendWithinMin": (120, 15, 2880, "Courier and post: minutes to send it after the order was accepted"), "sendLastMinute": (1080, 0, 1439, "Accepted after this minute of the day, it may go the next working day (1080 is 6 pm)"),
         "sendNextByMinute": (660, 0, 1439, "The next working day it must go by this minute of the day (660 is 11 am)"), "sendRemindMin": (30, 0, 720, "Minutes before that time RAJI reminds the store"),
         "sendAskMin": (30, 30, 1440, "With a courier account: minutes between two questions to the company"), "sendTownFrom": (1, 0, 60, "Same town: from days"), "sendTownTo": (2, 0, 60, "Same town: to days"),
         "sendStateFrom": (2, 0, 60, "Same state: from days"), "sendStateTo": (4, 0, 60, "Same state: to days"), "sendIndiaFrom": (4, 0, 60, "All India: from days"), "sendIndiaTo": (7, 0, 60, "All India: to days"),
         "sendMostDays": (15, 1, 60, "The longest a store may say"), "sendTicketDays": (2, 0, 30, "Days late before a ticket opens by itself"), "sendCountersKm": (10, 1, 50, "How far post offices are shown")}
ASK: dict[str, Callable] = {}      # company id -> f(db, number) -> {"step": "...", "place": "..."} or None. Empty until a courier account's key is there


# ---------------------------------------------------------------- the times
B.NUMBERS.update(RULES)      # the admin changes them in the Orders and stock desk
def rule(db: Session, name: str, s: S.ShopStore | None = None) -> int:
    """vibeloop4's helper when it is there (for everyone, a kind, a place, a plan or one store); else the number of that desk."""
    f = getattr(B, "rule", None); v = f(db, name, store=s) if f else None; return B.setting(db, name) if v is None else v

def _closed(db: Session) -> set[str]:
    """Public holidays on the staff's one list (Support hours)."""
    from .holidays import upcoming
    r = db.get(M.KV, ("support", "hours")); v = r.value if r and isinstance(r.value, dict) else {}
    return {h["date"] for h in upcoming(v.get("holidays"), dt.datetime.now(B.IST).date() - dt.timedelta(days=1)) if h["kind"] == "public"}

def send_by(at: int, within: int, last: int, next_by: int, closed: set[str]) -> int:
    """Open day and not after the last minute: `within` minutes later. Else the next open day. Sundays and public holidays are closed."""
    t = dt.datetime.fromtimestamp(at / 1000, B.IST); shut = lambda d: d.weekday() == 6 or d.isoformat() in closed  # noqa: E731
    if not shut(t.date()) and t.hour * 60 + t.minute <= last: return at + within * B.MIN
    d = t.date() + dt.timedelta(days=1)
    while shut(d): d += dt.timedelta(days=1)
    return int(dt.datetime.combine(d, dt.time(next_by // 60, next_by % 60), B.IST).timestamp() * 1000)

def reach(db: Session, s: S.ShopStore, pin: str) -> str:
    to = B.where_pin(db, pin)
    if pin and (pin == s.pin or to.get("district") and to["district"] == s.district): return "town"
    return "state" if to.get("state_code") and to["state_code"] == s.state_code else "india"

def _own(s: S.ShopStore, cid: str, far: str) -> list[int] | None: return (((s.settings or {}).get("sendDays") or {}).get(cid) or {}).get(far)
def days(db: Session, s: S.ShopStore, c: dict | None, far: str) -> list[int]:
    """The store's own days, else the company's of the admin's list, else the admin's for that distance."""
    k = far.capitalize(); start = [rule(db, f"send{k}From", s), rule(db, f"send{k}To", s)]
    got = (_own(s, c["id"], far) if c else None) or (c or {}).get({"state": "daysState", "india": "daysIndia"}.get(far, "")) or start
    most = rule(db, "sendMostDays", s); a, b = min(got), max(got); return [min(a, most), min(b, most)]

def _day(ms: int) -> str: return dt.datetime.fromtimestamp(ms / 1000, B.IST).strftime("%-d %b")
def _when(ms: int) -> str: t = dt.datetime.fromtimestamp(ms / 1000, B.IST); return t.strftime("%-d %b, %-I:%M ") + t.strftime("%p").lower()
def _day_end(at: int, n: int) -> int:
    d = dt.datetime.fromtimestamp(at / 1000, B.IST).date() + dt.timedelta(days=n)
    return int(dt.datetime.combine(d, dt.time(23, 59), B.IST).timestamp() * 1000)


# ---------------------------------------------------------------- the number on a slip
POST = re.compile(r"[A-Z]{2}\d{9}IN")

def post_ok(n: str) -> bool:
    """The check digit of a post article number (the post's own S10 rule). One digit read wrong is found at once."""
    r = 11 - sum(int(d) * w for d, w in zip(n[2:10], (8, 6, 4, 2, 3, 5, 9, 7))) % 11
    return int(n[10]) == {10: 0, 11: 5}.get(r, r)

# ---------------------------------------------------------------- one part
def _part(db: Session, u: M.User, pid: str, side: str = "", lock: bool = False) -> tuple[P, O, S.ShopStore, bool]:
    """side: "buyer" or "store" when only they may; else either. The last value: is it the buyer."""
    p = db.scalar(select(P).where(P.id == pid).with_for_update().execution_options(populate_existing=True)) if lock else db.get(P, pid); o = db.get(O, p.order_id) if p else None
    if not p or p.service != "courier" or o.way == "outside" or o.pay_state in ("waiting", "failed"): raise HTTPException(404, "Not found")
    s = db.get(S.ShopStore, p.store_id)
    if o.buyer_id == u.id and side != "store": return p, o, s, True
    if side == "buyer": raise HTTPException(404, "Not found")
    return p, o, B.store_of(db, u, s.id, ("orders", "help") if not side else "orders"), False

def _row(db: Session, pid: str, lock: bool = False) -> M.KV | None: return db.get(M.KV, (NS, pid), with_for_update=lock or None, populate_existing=True)
def _keep(db: Session, pid: str, v: dict) -> None:
    r = _row(db, pid)
    if r: r.value = v
    else: db.add(M.KV(ns=NS, key=pid, value=v))
    db.flush()

def _plan(db: Session, s: S.ShopStore, at: int) -> dict:
    return {"by": send_by(at, *(rule(db, k, s) for k in ("sendWithinMin", "sendLastMinute", "sendNextByMinute")), _closed(db)), "remind": rule(db, "sendRemindMin", s), "ticket": rule(db, "sendTicketDays", s)}

def on_move(db: Session, o: O, p: P, frm: str, to: str) -> None:
    if p.service != "courier": return
    if to == "accepted": _keep(db, p.id, _plan(db, db.get(S.ShopStore, p.store_id), p.state_at))
    elif to == "picked_up":
        r = _row(db, p.id)
        if not r or not r.value.get("sentAt"): raise HTTPException(409, "Add the slip first: a photo or the number")
    elif to == "packed" and frm == "came_back": _keep(db, p.id, _plan(db, db.get(S.ShopStore, p.store_id), p.state_at))      # sent again: a new slip
OR.ON_MOVE.append(on_move)

def view(db: Session, me: M.User, p: P, o: O, s: S.ShopStore, buyer: bool) -> dict:
    r = _row(db, p.id); v = r.value if r else {}; now = M.now_ms(); sent = v.get("sentAt"); over = p.state in S.OVER or p.state in ("came_back", "placed")
    c = v.get("company") or {}; late = not over and bool(now > v["until"] if sent else v.get("by") and now > v["by"])
    said = v.get("said") or {}
    return {"id": p.id, "state": p.state, "store": s.name, "sendBy": None if sent or over else v.get("by"), "sentAt": sent, "company": c.get("name"), "number": v.get("number"), "page": v.get("page"), "days": v.get("days"), "from": v.get("from"), "until": v.get("until"),
            "day": (dt.datetime.fromtimestamp(now / 1000, B.IST).date() - dt.datetime.fromtimestamp(sent / 1000, B.IST).date()).days if sent and not over else None, "late": late, "step": v.get("step") if sent and not over else None,
            "ticket": "ticket" in said, "choice": v.get("choice"), "canChoose": buyer and late and v.get("choice") in (None, "wait"), "canGot": buyer and p.state == "picked_up",
            "slip": B.shown(db, me, v["slip"]) if v.get("slip") and not over else None,
            **({} if buyer else {"storeId": s.id, "companies": _companies(db, s, (o.place or {}).get("pin", "")), "canSend": p.state == "packed"})}

def _companies(db: Session, s: S.ShopStore, pin: str) -> list[dict]:
    from .shop_couriers import couriers
    far = reach(db, s, pin); return [{"id": c["id"], "name": c["name"], "form": c.get("form"), "days": days(db, s, c, far)} for c in couriers(db, s.state_code or None, s.district or None, s.id)]

def ask(db: Session, pid: str) -> None:
    """The company's own word for it, when there is an account: at most every `sendAskMin` minutes however often the page is opened. The buyer is told when it changes."""
    r = _row(db, pid); v = r.value if r else {}; f = ASK.get((v.get("company") or {}).get("id"))
    if not f or not v.get("number") or not v.get("sentAt") or v.get("asked", 0) > M.now_ms() - rule(db, "sendAskMin") * B.MIN: return
    r = _row(db, pid, True); r.value = v = {**r.value, "asked": M.now_ms()}; db.commit()      # written first: two pages open at once ask once
    try: got = f(db, v["number"])
    except Exception: log.warning("shop: %s did not answer about a parcel", v["company"]["id"]); return
    if not got or not got.get("step"): return
    step = {"text": str(got["step"])[:120], "place": str(got.get("place") or "")[:80] or None, "at": M.now_ms()}; old = v.get("step") or {}
    if (old.get("text"), old.get("place")) == (step["text"], step["place"]): return
    r = _row(db, pid, True); r.value = {**r.value, "step": step}; o = db.get(O, db.get(P, pid).order_id)
    B.tell(db, o.buyer_id, "Your parcel", f"{o.number}: {step['text']}" + (f", {step['place']}" if step["place"] else ""), "ShopOrder", o.id); db.commit()

@router.get("/shop/sends/{pid}")
def get_send(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p, o, s, buyer = _part(db, u, pid)
    if buyer and p.state == "picked_up": ask(db, pid)
    return view(db, u, p, o, s, buyer)

class SentIn(BaseModel): company: str = Field(min_length=1, max_length=60); number: str = Field("", max_length=40); photo: str | None = Field(None, max_length=300); sure: bool = False
@router.post("/shop/sends/{pid}/sent")
def sent(pid: str, b: SentIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .shop_couriers import couriers, number_ok, page_of
    p, o, s, _ = _part(db, u, pid, "store", True); n = re.sub(r"[\s]", "", b.number).upper(); r = _row(db, pid); v = dict(r.value) if r else _plan(db, s, p.state_at)
    again = p.state == "picked_up"      # the number comes later than the photo, or was typed wrong
    if not again and p.state != "packed": raise HTTPException(409, "Pack it first" if p.state == "accepted" else "This can't be done now. Open the order again to see what can")
    c = next((x for x in couriers(db, s.state_code or None, s.district or None, s.id) if x["id"] == b.company), None)
    if not c: raise HTTPException(409, "Choose one of the companies on the list")
    if not n and not b.photo and not (again and v.get("slip")): raise HTTPException(422, "Add the slip: a photo or the number")
    if n and not number_ok(c, n): raise HTTPException(422, f"That doesn't look like a number of {c['name']}. Look at the slip again")
    if n and POST.fullmatch(n) and not post_ok(n) and not b.sure: raise HTTPException(409, {"code": "check", "message": "One letter or digit may be wrong. Look at the slip again, then say it is right"})
    if b.photo: OR.proof(db, p.id, "slip", [b.photo], u); v["slip"] = b.photo
    at = v.get("sentAt") or M.now_ms(); d = days(db, s, c, reach(db, s, (o.place or {}).get("pin", "")))
    v |= {"company": {"id": c["id"], "name": c["name"]}, "number": n or (v.get("number") if again else None), "sentAt": at, "days": d, "from": _day_end(at, d[0]), "until": _day_end(at, d[1])}; v["page"] = page_of(c, v["number"]) if v["number"] else None
    if not again: v.pop("choice", None)
    _keep(db, pid, v)
    if not again: OR.move(db, pid, "picked_up", u.id, "S"); B.tell(db, o.buyer_id, "Sent", f"{o.number}: {s.name} sent it with {c['name']}. It arrives in about {_about(d)}", "ShopOrder", o.id)
    out = view(db, u, p, o, s, False); db.commit(); return out
def _about(d: list[int]) -> str: return ("1 day" if d[1] == 1 else f"{d[1]} days") if d[0] == d[1] else f"{d[0]} to {d[1]} days"

class ChoiceIn(BaseModel): choice: Literal["wait", "money", "person"]
@router.post("/shop/sends/{pid}/choice")
def choice(pid: str, b: ChoiceIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Only when it is late. Not sent yet: the order ends and the money goes back by the usual rules. Sent: a person decides, as for every problem."""
    p, o, s, _ = _part(db, u, pid, "buyer", True); now = view(db, u, p, o, s, True)
    if now["choice"] == b.choice: return now
    if not now["canChoose"]: raise HTTPException(409, "It isn't late")
    r = _row(db, pid); r.value = {**r.value, "choice": b.choice}
    if b.choice == "money" and not now["sentAt"]: OR.move(db, pid, "cancelled", u.id, "A", "It was not sent in time")
    elif b.choice != "wait": _ticket(db, p, o, s, "money" if b.choice == "money" else "new", "The buyer asks for a person" if b.choice == "person" else "The buyer asks for the money back")
    db.flush(); out = view(db, u, p, o, s, True); db.commit(); return out

@router.post("/shop/sends/{pid}/got")
def got(pid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    p, o, s, _ = _part(db, u, pid, "buyer", True); OR.move(db, pid, "delivered", u.id, "B"); out = view(db, u, p, o, s, True); db.commit(); return out

def _ticket(db: Session, p: P, o: O, s: S.ShopStore, want: str, text: str) -> None:
    """On the staff's list of problems, once. Nothing is paid back by itself."""
    if not db.scalar(select(S.ShopProblem.id).where(S.ShopProblem.part_id == p.id, S.ShopProblem.state.in_(("open", "staff"))).limit(1)):
        db.add(S.ShopProblem(part_id=p.id, buyer_id=o.buyer_id, what="missing", text=text, want=want, state="staff")); db.flush()


def parcel(db: Session, o: O, p: P) -> dict | None:
    """RAJI's answer to "where is my parcel" (shop_help.PARCEL): only what is written on it."""
    r = _row(db, p.id) if p.service == "courier" and p.state in ("accepted", "packed", "picked_up") else None; v = r.value if r else None
    if not v: return None
    if not v.get("sentAt"): return {"say": ("It was to be sent by " if M.now_ms() > v["by"] else "It will be sent by ") + _when(v["by"]) + ".", "url": None, "host": None}
    st = v.get("step"); say = f"Sent with {v['company']['name']} on {_day(v['sentAt'])}" + (f", number {v['number']}" if v.get("number") else "") + ". "
    say += f"They say: {st['text']}" + (f", {st['place']}" if st.get("place") else "") + ". " if st else ""
    return {"say": say + ("It should be there by now." if M.now_ms() > v["until"] else f"It should come by {_day(v['until'])}."), "url": v.get("page"), "host": urlsplit(v["page"]).hostname if v.get("page") else None}
try:
    from .shop_help import PARCEL
    PARCEL.append(parcel)
except ImportError: pass      # RAJI's part of the shop isn't in yet


# ---------------------------------------------------------------- the store
class DaysIn(BaseModel): company: str = Field(max_length=60); town: list[int] | None = Field(None, min_length=2, max_length=2); state: list[int] | None = Field(None, min_length=2, max_length=2); india: list[int] | None = Field(None, min_length=2, max_length=2)
def _days_json(db: Session, s: S.ShopStore) -> dict:
    from .shop_couriers import couriers
    return {"most": rule(db, "sendMostDays", s), "items": [{"id": c["id"], "name": c["name"], "own": bool(((s.settings or {}).get("sendDays") or {}).get(c["id"])), **{f: days(db, s, c, f) for f in ("town", "state", "india")}} for c in couriers(db, s.state_code or None, s.district or None, s.id)]}
@router.get("/shop/stores/{sid}/send-days")
def get_days(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _days_json(db, B.store_of(db, u, sid, "orders"))
@router.put("/shop/stores/{sid}/send-days")
def put_days(sid: str, b: DaysIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Nothing given for a company: back to the usual days."""
    from .shop_couriers import couriers
    s = B.store_of(db, u, sid, "orders", lock=True); most = rule(db, "sendMostDays", s); own = {f: getattr(b, f) for f in ("town", "state", "india") if getattr(b, f)}
    if b.company not in {c["id"] for c in couriers(db, s.state_code or None, s.district or None, s.id)}: raise HTTPException(404, "Not found")
    if any(not 0 <= x <= y <= most for x, y in own.values()): raise HTTPException(422, f"Days: 0 to {most}, the smaller one first")
    s.settings = {**(s.settings or {}), "sendDays": {k: v for k, v in {**((s.settings or {}).get("sendDays") or {}), b.company: own}.items() if v}}; db.flush(); out = _days_json(db, s); db.commit(); return out

@router.get("/shop/stores/{sid}/counters")
def counters(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .geo_india import GeoPin
    s = B.store_of(db, u, sid, "orders"); far = rule(db, "sendCountersKm", s)
    if s.lat is None or s.lng is None: return {"items": [], "why": "Add the store's place on the map first"}
    rows = db.scalars(select(GeoPin).where(GeoPin.demo == False, GeoPin.lat.between(s.lat - far / 111, s.lat + far / 111), GeoPin.lng.between(s.lng - far / 80, s.lng + far / 80)).limit(400))  # noqa: E712
    near = sorted(((B.km(s.lat, s.lng, x.lat, x.lng), x) for x in rows), key=lambda t: t[0])
    return {"items": [{"name": x.office, "pin": x.pin, "lat": x.lat, "lng": x.lng, "metres": round(k * 1000)} for k, x in near if k <= far][:10], "hours": None, "source": "India Post open data"}


# ---------------------------------------------------------------- the clock (shop_orders.loop, with the other parts of the shop)
def sweep(db: Session) -> int:
    """Reminds the store, says sorry to the buyer, opens the ticket: each once. One parcel that fails never stops the others."""
    now = M.now_ms(); n = 0
    for pid in list(db.scalars(select(P.id).where(P.service == "courier", P.state.in_(("accepted", "packed", "picked_up"))).order_by(P.state_at).limit(2000))):
        try: n += _tick(db, pid, now); db.commit()
        except Exception: db.rollback(); log.exception("shop: a parcel's clock %s", pid)
    return n

def _tick(db: Session, pid: str, now: int) -> int:
    r = _row(db, pid); v = r.value if r else None
    if not v: return 0
    due = [k for k, on in {"remind": not v.get("sentAt") and now >= v["by"] - v["remind"] * B.MIN, "late": not v.get("sentAt") and now > v["by"], "lateHere": bool(v.get("sentAt")) and now > v["until"],
                           "ticket": bool(v.get("sentAt")) and now > v["until"] + v["ticket"] * B.DAY}.items() if on and k not in (v.get("said") or {})]
    if not due: return 0
    p = db.scalar(select(P).where(P.id == pid).with_for_update(skip_locked=True).execution_options(populate_existing=True))
    if not p or p.state not in ("accepted", "packed", "picked_up"): return 0
    r = _row(db, pid, True); v = dict(r.value); o = db.get(O, p.order_id); s = db.get(S.ShopStore, p.store_id); who = B.people_of(db, s, "orders")
    if bool(v.get("sentAt")) != (p.state == "picked_up") : return 0
    if "late" in due and "remind" in due: due.remove("remind"); v["said"] = {**(v.get("said") or {}), "remind": now}
    for k in due:
        if k == "remind": [B.tell(db, x, "Send it soon", f"{o.number}: to be sent by {_when(v['by'])}", "ShopStoreOrders", s.id) for x in who]
        elif k in ("late", "lateHere"):
            line = f"{s.name} has not sent it yet" if k == "late" else "It should be there by now"
            B.tell(db, o.buyer_id, "Sorry, your order is late", f"{o.number}: {line}. You can wait, ask for your money back or talk to a person", "ShopOrder", o.id)
            for x in who: B.tell(db, x, "Why is it late?", f"{o.number}: " + ("the buyer is waiting. Send it now or tell the buyer why" if k == "late" else "it has not arrived. Ask the company and tell the buyer"), "ShopStoreOrders", s.id)
        else: _ticket(db, p, o, s, "money", "Sent, but it has not arrived. Opened by itself")
    r.value = {**v, "said": {**(v.get("said") or {}), **{k: now for k in due}}}; db.flush(); return len(due)
