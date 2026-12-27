"""One help page for buyers, stores and delivery people, and RAJI in the shop (owner 16 Dec 2026, page "RAJI in the shop"). Extends rji_support: what isn't about the shop is answered by the help pages there.

  GET  /shop/help                          what the page shows: the order on its way, tickets, my stores. No switch: help and old orders stay
  POST /shop/help/ask {text, from, storeId?, partId?, productId?}    RAJI's answer with buttons (shopRaji)
  POST /shop/help/voice {url, …}           the same from a spoken clip (shopVoice)
  GET  /shop/products/{id}/raji            a short text from the buyers' own reviews; GET /shop/compare/raji?ids=   what is different, from the products' own numbers
Rules and our own records only, no model, nothing paid: an answer is a number from the database, or RAJI says it doesn't know. RAJI reads and opens pages; it never orders, pays, refunds, cancels or blocks.
PARCEL: other parts add a function (db, order, part) -> {"say", "url", "host"} | None for a parcel sent by courier or post."""
import re
from datetime import datetime
from typing import Callable, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_orders as OR, shop_view as V
from .db import get_db
from . import catering_raji  # noqa: F401  registers features.rajiCatering at start-up (its raji() is asked in buyer())
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop-help"]); I, ST, O, P, LN = S.ShopItem, S.ShopStore, S.ShopOrder, S.ShopOrderPart, S.ShopOrderLine
PARCEL: list[Callable] = []; PAID = O.pay_state.in_(("none", "paid", "back_part", "back_all"))
ID = Field(None, max_length=40)

def row(title: str, sub: str = "", to: str = "", **params) -> dict: return {"title": title, "sub": sub, "to": to, "params": params}
def clock(ms: int) -> str: return datetime.fromtimestamp(ms / 1000, B.IST).strftime("%I:%M %p").lstrip("0").lower()
def day(ms: int) -> str: t = datetime.fromtimestamp(ms / 1000, B.IST); return f"{t.day} {t.strftime('%B')}"
def when(ms: int) -> str: return clock(ms) if datetime.fromtimestamp(ms / 1000, B.IST).date() == datetime.now(B.IST).date() else f"{day(ms)}, {clock(ms)}"
def rupees(n: int) -> str:
    from .shop_papers import rupees as r
    return "₹" + r(n).removesuffix(".00")
def has(t: str, *ws: str) -> bool: return any(re.search(rf"(?<!\w){re.escape(w)}", t) for w in ws)


# ---------------------------------------------------------------- the page
@router.get("/shop/help")
def home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = db.scalar(select(O).where(O.buyer_id == u.id, O.way != "outside", PAID, select(P.id).where(P.order_id == O.id, P.state.not_in(S.OVER)).exists()).order_by(O.at.desc()).limit(1)); on = lambda p: B.on(db, u, p)  # noqa: E731
    p = next((x for x in OR.parts_of(db, o) if x.state not in S.OVER), None) if o else None
    tickets = db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.status.in_(("open", "reviewing"))))
    return {"order": {"id": o.id, "number": o.number, "say": track(db, u, o, p)["say"]} if p else None, "tickets": tickets, "stores": [{"id": s.id, "name": s.name} for s, _ in B.mine(db, u)], "driver": _driver(db, u) is not None,
            "raji": on("shopRaji"), "voice": on("shopRaji") and on("shopVoice")}

def _driver(db: Session, u: M.User):
    from . import models_shop_drivers as D
    return db.get(D.ShopDriver, u.id) if hasattr(D, "ShopDriver") else None


# ---------------------------------------------------------------- a buyer
def track(db: Session, u: M.User, o: O, p: P) -> dict:
    """Where an order is, from its own steps. Never a guessed place or minute."""
    s = db.get(ST, p.store_id); j = next(x for x in OR.order_json(db, o, u)["parts"] if x["id"] == p.id); first = j["lines"][0]["name"] if j["lines"] else "Your order"; what = first if len(j["lines"]) < 2 else f"{first} and {len(j['lines']) - 1} more"; open_ = row("Open the order", o.number, "ShopOrder", id=o.id)
    if o.way == "outside": return {"say": f"{what}: you bought that at {s.name}'s own page, so only they can follow it.", "rows": [open_, row("Write to the store", s.name, "ShopStorePage", id=s.id)]}
    for f in PARCEL:
        if x := f(db, o, p): return {"say": f"{what}: {x['say']}", "rows": [open_, *([{**row("The courier's own page", x.get("host") or ""), "url": x["url"]}] if x.get("url") else [])]}
    d = j["driver"]; t = {"placed": f"{s.name} hasn't answered yet." + (f" It has until {when(p.answer_by)}, or you get everything back." if p.answer_by else ""), "accepted": f"{s.name} said yes and is getting it ready.",
        "packed": "It is packed. Collect it with your code." if p.service == "collect" else "It is packed and waits to be brought.", "picked_up": f"{d['name']} is bringing it." if d else "It is on its way.", "delivered": f"It came {when(p.state_at)}.",
        "refused": f"{s.name} couldn't take the order.", "cancelled": "It was cancelled.", "came_back": "It went back to the store."}[p.state]
    return {"say": f"{what}: {t}" + (f" Planned: {p.reach}." if p.reach and p.state in ("accepted", "packed", "picked_up") and p.service != "collect" else ""), "rows": [open_]}

def _orders(db: Session, u: M.User, t: str, part: str | None) -> list[tuple[O, P]]:
    q = select(O, P).join(P, P.order_id == O.id).where(O.buyer_id == u.id, O.pay_state != "failed").order_by(O.at.desc())
    if part: return [tuple(r) for r in db.execute(q.where(P.id == part))]
    if m := re.search(r"lv-?([2-9a-z]{4})-?([2-9a-z]{4})", t): return [tuple(r) for r in db.execute(q.where(O.number == f"LV-{m[1]}-{m[2]}".upper()))]
    rows = [tuple(r) for r in db.execute(q.limit(30))]; names: dict = {}
    for l in db.scalars(select(LN).where(LN.part_id.in_([p.id for _, p in rows]))): names.setdefault(l.part_id, set()).update(re.findall(r"\w{4,}", l.name.lower()))
    said = set(re.findall(r"\w{4,}", t)); hit = [r for r in rows if names.get(r[1].id, set()) & said]
    return hit or [r for r in rows if r[1].state not in S.OVER and r[0].way != "outside"] or rows[:1]

BAD = {"spoilt": ("spoil", "not fresh", "rotten", "smell", "kharab", "kettu", "खराब", "கெட்டு"), "damaged": ("broken", "damage", "torn", "leak", "toota", "udain", "टूट", "உடைந்"), "wrong": ("wrong", "different product", "galat", "thappu", "गलत", "தவறான"), "missing": ("missing", "not in the", "kam hai", "illai", "कम है")}
LIST = ("where is", "where's", "track", "when will", "has not come", "hasn't come", "not come", "not arrived", "late", "kahan", "kab aa", "enga", "eppo varum", "कहाँ", "कहां", "कब आ", "எங்கே", "எப்போ", "my order", "my parcel", "parcel")
LITTLE = set("a an the for my me i want need find show get buy please some with and or of to in is are do you have any under below less than upto within before by rupees rs inr cheap cheapest good best new near today tomorrow week monday tuesday wednesday thursday friday saturday sunday amma appa mother father wife husband him her it that this something like looking raji hi hello can could".split())
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

def wish(t: str) -> dict:
    """"A cotton sari below 1,000, for Amma, before Friday" -> words, the highest price in paise, how many days it may take. Nothing is added."""
    t = " ".join(t.lower().split()); m = re.search(r"(?:below|under|less than|upto|up to|within|max(?:imum)?|ke andar|kulla) ?(?:(?:₹|rs\.?|inr) ?)?(\d[\d,]{0,8})|(?:₹|rs\.?) ?(\d[\d,]{0,8})|(\d[\d,]{1,8}) ?(?:rupees|rs|ke andar|kulla)", t); most = int(next(g for g in m.groups() if g).replace(",", "")) * 100 if m else None
    rest = t.replace(m[0], " ") if m else t; now = datetime.now(B.IST).weekday(); d = 0 if has(rest, "today", "now", "aaj", "indru") else 1 if has(rest, "tomorrow", "kal tak") else next(((i - now) % 7 or 7 for i, x in enumerate(DAYS) if x in rest), 7 if has(rest, "this week") else None)
    return {"q": " ".join(w for w in re.findall(r"[^\W_]+", rest) if w not in LITTLE and len(w) > 1)[:80], "max": most, "days": d}

def find(db: Session, u: M.User, t: str) -> dict:
    from .routes_shop import search
    w = wish(t); ask = lambda q, reach="": search(q=q, kind="", sort="best", min=None, max=w["max"], reach=reach, shop="", store="", km=None, stock=True, stars=None, cursor="", limit=4, cuisine="", u=u, db=db)["items"]  # noqa: E731
    if not w["q"] and w["max"] is None: return {}
    reach = {0: "today", 1: "tomorrow"}.get(w["days"], "week" if w["days"] else ""); got = ask(w["q"], reach); late = False; less = False; ws = w["q"].split()
    if not got and reach: got = ask(w["q"]); late = bool(got)
    while not got and len(ws) > 1: ws = ws[1:]; got = ask(" ".join(ws)); less = bool(got)
    if not got: return {"say": "I found nothing like that in the shops you can order from. Try other words, or a higher price.", "rows": [row("Search myself", "", "ShopSearch", q=w["q"])], "exact": False}
    n = "One fits." if len(got) == 1 else f"These {len(got)} fit."
    say = f"Nothing fits all of it. Closest to “{' '.join(ws)}”:" if less else "I found it, but none says it can come in time:" if late else n
    return {"say": say, "exact": not less and bool(ws), "rows": [{**row(x["name"], x["store"]["name"] + (f", {x['stars']} stars" if x["stars"] else "") + (f", {x['reach'].lower()}" if x["reach"] else ""), "ShopProduct", id=x["id"]), "price": x["price"], "picture": x["picture"]} for x in got] + [row("See more", "", "ShopSearch", q=" ".join(ws))],
            "chips": [{"label": "Compare", "to": "ShopCompare", "params": {"ids": [x["id"] for x in got[:4]]}}] if len(got) > 1 and B.on(db, u, "shopCompare") else []}

def out_of_stock(db: Session, u: M.User, pid: str) -> dict:
    """A product that is gone: offer to tell, and what is like it and ready now."""
    r = V.one(db, u, pid)
    if not r: return {"say": "This isn't sold any more.", "rows": []}
    L = V.Look(db, u).load([r]); c = L.card(*r)
    if c["stock"] != 0: return {"say": f"{c['name']} can be ordered now." + (f" {c['stock']} are left." if c["stock"] is not None else ""), "rows": [row(c["name"], c["store"]["name"], "ShopProduct", id=pid)]}
    like = [tuple(x) for x in db.execute(V.base().where(*V.visible(u), I.kind_id == r[0].kind_id, I.product_id != pid).order_by(I.sold.desc(), I.at.desc()).limit(12))] if r[0].kind_id else []; L.load(like); ready = [x for x in (L.card(*y) for y in like) if x["stock"] != 0][:3]
    return {"say": "It is out of stock. Shall I tell you when it is back?" + (" These are like it and ready:" if ready else ""), "rows": [row("Tell me when it is back", c["name"], "ShopProduct", id=pid), *({**row(x["name"], x["store"]["name"], "ShopProduct", id=x["id"]), "price": x["price"], "picture": x["picture"]} for x in ready)]}

def charges(db: Session, u: M.User) -> dict:
    """What delivery costs for the cart as it is now, from the same sums as the cart's own page. Nothing is worked out here."""
    from . import shop_cart as K
    js = K.view(db, u)[0]; say = []
    for p in js["parts"]:
        w = next((x for x in p["ways"] if x["id"] == p["way"]), None); n = p.get("next"); fee = w.get("fee") if w else None
        if w: say.append(f"{p['store']['name']}: " + ("delivery isn't set yet." if fee is None else "you pay no delivery." if not fee else f"delivery is {rupees(fee)}.") + (f" For {rupees(n['more'])} more it is {rupees(n['fee']) if n['fee'] else 'free'}." if n else ""))
    return {"say": " ".join(say) or "Delivery depends on the store, the distance and what you order. Your cart shows every part of the price before you pay.", "rows": [row("My cart", "", "ShopCart")]}

def buyer(db: Session, u: M.User, t: str, part: str | None, product: str | None) -> dict | None:
    from .home_services import raji as home
    if h := home(db, u, t): return h
    from .catering_raji import raji as cater      # Food & Catering and event planners (features.rajiCatering, OFF): real rows, never a booking or a payment
    if h := cater(db, u, t): return h
    bad = next((k for k, ws in BAD.items() if has(t, *ws)), None); back = has(t, "money back", "refund", "return", "paisa wapas", "panam thirumba", "पैसे वापस", "பணம் திரும்ப")
    if bad or back:
        rs = _orders(db, u, t, part)
        if not rs: return {"say": "I see no order of yours in the shop.", "rows": []}
        o, p = rs[0]; j = next(x for x in OR.order_json(db, o, u)["parts"] if x["id"] == p.id)
        if o.way == "outside": return track(db, u, o, p)
        if j["problem"] and j["problem"]["state"] in ("open", "staff"): return {"say": "The store has to answer first." if j["problem"]["state"] == "open" else "Our people are looking at it.", "rows": [row("Open the order", o.number, "ShopOrder", id=o.id)]}
        if j["canReport"]: return {"say": "Sorry about that. Add a photo and choose: money back or a new one.", "rows": [row("Tell the store", o.number, "ShopProblem", id=o.id, part=p.id, **({"what": bad} if bad else {}))]}
        if p.state in S.OVER: return {"say": "The time to report this in the order has passed. A person can look at it.", "rows": [row("Open the order", o.number, "ShopOrder", id=o.id)], "person": True}
        return {**track(db, u, o, p), "say": track(db, u, o, p)["say"] + " You can report it once it has come."}
    if has(t, "cancel", "radd", "रद्द", "ரத்து"):
        for o, p in _orders(db, u, t, part):
            if o.way != "outside" and next(x for x in OR.order_json(db, o, u)["parts"] if x["id"] == p.id)["canCancel"]: return {"say": "It can still be cancelled. You do it in the order, and everything goes back.", "rows": [row("Open the order", o.number, "ShopOrder", id=o.id)]}
        return {"say": "None of your orders can be cancelled now. Cancelling is free until the store accepts. Damaged, wrong, missing or not fresh can always be reported.", "rows": [row("My orders", "", "ShopOrders")]}
    if has(t, "bill", "invoice", "gst") and (rs := _orders(db, u, t, part)): o = rs[0][0]; return {"say": "The bill is in the order: price before GST, the GST and the total. Save it as PDF, Excel or a picture.", "rows": [row("The bill", o.number, "ShopBill", id=o.id)]} if o.way == "loopvib" else None
    if has(t, "free delivery", "delivery charge", "delivery cost", "delivery fee", "extra charge", "डिलीवरी", "டெலிவரி"): return charges(db, u)
    if part or has(t, *LIST) or re.search(r"lv-?[2-9a-z]{4}", t):
        if not has(t, "find", "buy") and (rs := _orders(db, u, t, part)): x = [track(db, u, o, p) for o, p in rs[:3]]; return {"say": "\n".join(y["say"] for y in x), "rows": [r for y in x for r in y["rows"]][:4]}
        if has(t, *LIST): return {"say": "I see no order of yours in the shop.", "rows": []}
    if product and has(t, "stock", "available", "back", "there", "milega", "irukk", "मिलेगा", "இருக்"): return out_of_stock(db, u, product)
    return None


# ---------------------------------------------------------------- a store
def open_minutes(hours: dict, a: datetime, b: datetime) -> int:
    """Minutes the store is open between two times on the same or following days."""
    from datetime import timedelta
    n = 0; d = a.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(1)
    while d < b:
        for x, y in hours.get(B.DAYS[d.weekday()], []):
            s = d + timedelta(minutes=B._minute(x)); e = d + timedelta(minutes=B._minute(y)); e = e + timedelta(1) if e <= s else e; n += max(0, int((min(e, b) - max(s, a)).total_seconds() // 60))
        d += timedelta(1)
    return n

def runs_out(db: Session, s: ST, now: datetime | None = None) -> list[dict]:
    """Products that end today or in the next days at the speed of the last 7 days. Said only with 5 pieces sold or more: less is no speed."""
    from datetime import timedelta
    now = now or datetime.now(B.IST); since = now - timedelta(7); K, T = S.ShopStockMove, S.ShopStock
    sold = dict(db.execute(select(T.id, func.sum(func.abs(K.qty))).join(K, K.stock_id == T.id).where(T.store_id == s.id, K.kind == "sold", K.at >= int(since.timestamp() * 1000)).group_by(T.id)).all()); week = open_minutes(s.hours or {}, since, now); out = []
    if not sold or not week: return []
    for r, name in db.execute(select(T, M.Product.title).join(I, I.product_id == T.product_id).join(M.Product, M.Product.id == T.product_id).where(T.id.in_([k for k, n in sold.items() if n >= 5]), I.state == "live")):
        left = r.on_hand - r.held
        if left <= 0: out.append({"productId": r.product_id, "name": name, "left": 0, "at": None, "days": 0, "add": -(-int(sold[r.id]) // 7) * 2}); continue
        need = left * week / int(sold[r.id]); t = now; close = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(1)
        if open_minutes(s.hours or {}, now, close) >= need:
            a, b = now, close
            while (b - a).total_seconds() > 60: t = a + (b - a) / 2; a, b = (t, b) if open_minutes(s.hours or {}, now, t) < need else (a, t)
            out.append({"productId": r.product_id, "name": name, "left": left, "at": int(t.timestamp() * 1000), "days": 0, "add": -(-int(sold[r.id]) // 7) * 2})
        elif (d := round(left / (int(sold[r.id]) / 7))) <= 3: out.append({"productId": r.product_id, "name": name, "left": left, "at": None, "days": max(1, d), "add": -(-int(sold[r.id]) // 7) * 2})
    return sorted(out, key=lambda x: (x["left"] > 0, x["at"] or 9e15, x["days"]))[:8]

def waits(db: Session, pid: str) -> int:
    """How many people asked to be told when it is back (vibeloop4's table, when it is there)."""
    T = getattr(S, "ShopTell", None); return int(db.scalar(select(func.count()).select_from(T).where(T.product_id == pid)) or 0) if T is not None else 0

def stock_words(db: Session, s: ST) -> tuple[str, list[dict]]:
    rs = runs_out(db, s); words, rows = [], []
    for x in rs:
        w = waits(db, x["productId"]); t = "is out of stock" if not x["left"] else f"will run out at about {clock(_half(x['at']))}" if x["at"] else f"will run out in about {x['days']} day{'s' if x['days'] > 1 else ''}"
        words.append(f"{x['name']} {t}" + (f", {w} {'people wait' if w > 1 else 'person waits'}" if w else "") + "."); rows.append(row("Add stock: " + x["name"], f"Suggested: {x['add']}", "ShopStoreStock", id=s.id, q=x["name"]))
    return " ".join(words[:3]), rows[:3]
def _half(ms: int) -> int: return round(ms / 1800_000) * 1800_000      # India's clock is half an hour off, so a half hour is the round time

def sales(db: Session, s: ST, a: int, b: int) -> tuple[int, int]:
    n, t = db.execute(select(func.count(), func.sum(P.total)).join(O, O.id == P.order_id).where(P.store_id == s.id, PAID, O.way != "outside", P.at >= a, P.at < b, P.state.not_in(("refused", "cancelled")))).one(); return int(n), int(t or 0)

def store(db: Session, u: M.User, t: str, sid: str) -> dict | None:
    from .shop_store_tools import today
    s = B.store_of(db, u, sid); d = today(sid, u, db); role = d["role"]; money = "sold" in d; stock = "low" in d
    if money and has(t, "money", "paid", "payout", "hold", "paisa", "panam", "पैसे", "பணம்"):
        try: from .shop_pay import store_money
        except ImportError: return {"say": "I can't see the money yet. Open the money page.", "rows": [row("Money", s.name, "ShopStoreMoney", id=sid)]}
        m = store_money(sid, None, 50, u, db); held = [x for x in m["items"] if x["state"] == "held"]; nxt = min((x["comes"] for x in m["items"] if x["state"] == "waiting" and x.get("comes")), default=None)
        return {"say": (f"{rupees(m['ready'])} is ready to be sent. " if m["ready"] else "") + (f"{rupees(m['coming'])} is coming" + (f", the next on {day(nxt)}. " if nxt else ". ") if m["coming"] else "") + (f"{len(held)} order{'s wait' if len(held) > 1 else ' waits'} because a buyer reported something." if held else "") or "No money is waiting now.", "rows": [row("Money", s.name, "ShopStoreMoney", id=sid)]}
    if money and has(t, "week", "sales", "sold", "how was", "hafta", "vaaram", "हफ्ते", "வாரம்"):
        now = M.now_ms(); n, r = sales(db, s, now - 7 * B.DAY, now); n0, r0 = sales(db, s, now - 14 * B.DAY, now - 7 * B.DAY)
        return {"say": f"In the last 7 days: {n} order{'' if n == 1 else 's'}, {rupees(r)}. " + (f"The 7 days before: {n0}, {rupees(r0)}." if n0 else "There was nothing in the 7 days before, so I can't compare."), "rows": [row("Reports", "PDF, Excel, CSV", "ShopStoreMoney", id=sid, tab="reports")]}
    if stock and has(t, "stock", "run out", "runs out", "running out", "finish", "khatam", "theernth", "स्टॉक", "ஸ்டாக்"):
        w, rs = stock_words(db, s); low = [x for x in d["low"]]
        return {"say": w or (f"{len(low)} product{'s are' if len(low) > 1 else ' is'} below your own mark." if low else "Nothing is almost out, as far as you count it."), "rows": rs or [row("Stock", s.name, "ShopStoreStock", id=sid, low=True)]}
    if has(t, "good morning", "today", "what to do", "what now", "pack", "orders", "aaj", "indru", "आज", "இன்று", "vanakkam", "namaste"):
        w, rs = stock_words(db, s) if stock else ("", []); say = []
        if d.get("new"): say.append(f"{d['new']} new order{'s wait' if d['new'] > 1 else ' waits'} for your answer.")
        if d.get("toPack"): say.append(f"{d['toPack']} to pack.")
        if d.get("problems"): say.append(f"{d['problems']} buyer{'s' if d['problems'] > 1 else ''} reported something.")
        rows = ([row("New orders", "Answer them", "ShopStoreOrders", id=sid, state="placed")] if d.get("new") else []) + ([row("Pack list", "", "ShopStoreOrders", id=sid, state="accepted")] if d.get("toPack") else []) + ([row("Problems", "", "ShopStoreOrders", id=sid, state="problem")] if d.get("problems") else []) + rs
        return {"say": " ".join([*say, *([w] if w else [])]) or "Nothing waits for you now.", "rows": rows or [row("Today", s.name, "ShopStoreHome", id=sid)]}
    if has(t, "paper", "fssai", "gst", "licence", "license"):
        from .shop_kinds_start import STORES
        k = next((x for x in STORES if x["id"] == s.kind), None); need = k["papers"] if k else []
        return {"say": (f"For your kind of store we need: {', '.join(need)}." if need else "Your kind of store needs no paper to open.") + (f" If you have them: {', '.join(k['ifHave'])}." if k and k["ifHave"] else ""), "rows": [row("Store details", s.name, "ShopStoreSettings", id=sid)]}
    if role in ("owner", "manager", "products") and has(t, "offer", "discount") and B.on(db, u, "shopOffers", s): return {"say": "You can make one now. It is looked at before people see it.", "rows": [row("Make an offer", s.name, "ShopStoreOffers", id=sid)]}
    if has(t, "photo", "add product", "new product"): return {"say": "Add many photos at once, say one sentence, or bring in a list.", "rows": [row("Add products", s.name, "ShopStoreAdd", id=sid)]}
    return None


# ---------------------------------------------------------------- a delivery person
def driver(db: Session, u: M.User, t: str) -> dict | None:
    if has(t, "money", "earn", "paid", "paisa", "panam", "पैसे", "பணம்"):
        try: from .shop_pay import driver_money
        except ImportError: return {"say": "I can't see the money yet.", "rows": []}
        m = driver_money(datetime.now(B.IST).date().isoformat(), "week", "json", u, db)
        return {"say": f"This week: {len(m['items'])} finished. {rupees(m['ready'])} is ready, {rupees(m['coming'])} is coming, {rupees(m['sent'])} was sent.", "rows": [row("My money", "", "ShopDriverMoney")]}
    return None


# ---------------------------------------------------------------- asking
class AskIn(BaseModel):
    text: str = Field(min_length=2, max_length=300); side: Literal["buyer", "store", "driver"] = "buyer"; storeId: str | None = ID; partId: str | None = ID; productId: str | None = ID

def answer(db: Session, u: M.User, b: AskIn) -> dict:
    t = " ".join(b.text.lower().split()); r: dict | None = None; person = has(t, "person", "human", "agent", "complain", "insaan", "aadmi", "aal venum", "आदमी", "ஆள்")
    if b.side == "store" and b.storeId: r = store(db, u, t, b.storeId)
    elif b.side == "driver": r = driver(db, u, t)
    if person: r = {"say": "I ask a person from our team. They see what you wrote here.", "rows": [], "person": True}
    if not r and B.on(db, u): r = buyer(db, u, t, b.partId, b.productId) if b.side == "buyer" else None
    if not r and b.side == "buyer" and B.on(db, u):      # words that a product has, a price, or "I need": shopping. Anything else goes to the help pages first
        f = find(db, u, t)
        if f and (f["exact"] or has(t, "find", "need", "buy", "want", "show", "chahiye", "venum", "चाहिए", "வேணும்") or wish(t)["max"]): r = f
    if not r:
        from .rji_lang import detect
        from .rji_support import answer_for
        h = answer_for(db, u, b.text, detect(b.text, "en"), None); good = h.get("answer") if not h.get("escalate") else None
        r = {"say": good, "rows": [], "from": h["source"]["title"] if h.get("source") else None} if good else {"say": "I don't know that. A person from our team can help.", "rows": [], "person": True}
    return {"say": r["say"], "rows": r.get("rows") or [], "chips": r.get("chips") or [], "from": r.get("from"), "person": bool(r.get("person"))}

@router.post("/shop/help/ask")
def ask(b: AskIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    B.need(db, u, "shopRaji"); return answer(db, u, b)

class VoiceIn(BaseModel):
    url: str = Field(max_length=300); side: Literal["buyer", "store", "driver"] = "buyer"; storeId: str | None = ID; partId: str | None = ID; productId: str | None = ID
@router.post("/shop/help/voice")
def voice(b: VoiceIn, u: M.User = Depends(write_limit("rji_voice")), db: Session = Depends(get_db)):
    from .rji_voice import config, speech_for
    from .speech import clip_to_text
    B.need(db, u, "shopRaji"); B.need(db, u, "shopVoice"); text, lang = clip_to_text(db, u, b.url, "auto", config(db)["maxClipSec"])
    if not text or len(text.strip()) < 2: return {"heard": "", "say": "I didn't hear that well. Please say it again, or type.", "rows": [], "chips": [], "from": None, "person": False}
    r = answer(db, u, AskIn(text=text.strip()[:300], side=b.side, storeId=b.storeId, partId=b.partId, productId=b.productId)); return {"heard": text[:300], **r, "speak": speech_for(db, u, r["say"][:800], "en", 1.0)}


# ---------------------------------------------------------------- short texts
def review_text(stars: int, n: int, texts: list[str]) -> str | None:
    """From 3 reviews on. Words are the buyers' own, counted; at least 3 of them have to use a word."""
    if n < 3: return None
    c: dict[str, int] = {}
    for t in texts:
        for w in {w for w in re.findall(r"[^\W\d_]{4,}", t.lower()) if w not in PLAIN}: c[w] = c.get(w, 0) + 1
    top = [w for w, k in sorted(c.items(), key=lambda x: (-x[1], x[0])) if k >= 3][:4]
    return f"{n} buyers give it {stars / n:.1f} of 5." + (f" Many of them write: {', '.join(top)}." if top else "")
PLAIN = set("this that with have very good nice product from they were been will would also just much more than them what when your like really best great quality item bought buying after before only again every there here some into about because which their other then well even".split())

@router.get("/shop/products/{pid}/raji")
def product_text(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u, "shopRaji"); B.need(db, u, "shopReviews"); r = V.one(db, u, pid)
    if not r: raise HTTPException(404, "Not found")
    R = M.Review; texts = list(db.scalars(select(R.text).where(R.type == "product", R.target_id == pid, R.status == "visible").order_by(R.at.desc()).limit(300))); return {"text": review_text(r[0].stars_sum, r[0].stars_n, texts)}

@router.get("/shop/compare/raji")
def compare_text(ids: str = Query(..., max_length=200), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What is different, from the same numbers as the table. No winner: the person decides."""
    B.need(db, u, "shopRaji"); B.need(db, u, "shopCompare"); rs = V.many(db, u, list(dict.fromkeys(x for x in ids.split(",") if x))[:4]); L = V.Look(db, u).load(rs); cs = [L.card(*r) for r in rs]; out = []
    if len(cs) < 2: return {"text": None}
    pr = [c for c in cs if c["price"]]; st = [c for c in cs if c["stars"] and (c["reviews"] or 0) >= 3]
    if len(pr) > 1 and len({c["price"] for c in pr}) > 1: a, z = min(pr, key=lambda c: c["price"]), max(pr, key=lambda c: c["price"]); out.append(f"{a['name']} from {a['store']['name']} costs the least, {rupees(z['price'] - a['price'])} less than the dearest.")
    if len(st) > 1 and len({c["stars"] for c in st}) > 1: a = max(st, key=lambda c: (c["stars"], c["reviews"])); out.append(f"{a['name']} from {a['store']['name']} has the most stars: {a['stars']} from {a['reviews']} buyers.")
    if 0 < len(q := [c for c in cs if c["way"] == "quick"]) < len(cs): out.append(f"{' and '.join(c['name'] for c in q)} can come today.")
    if 0 < len(g := [c for c in cs if c["stock"] == 0]) < len(cs): out.append(f"{' and '.join(c['name'] for c in g)}: out of stock now.")
    return {"text": " ".join(out) or None}
