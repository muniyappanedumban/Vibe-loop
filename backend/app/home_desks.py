"""The admin's desks of Home services (home_services.py). Who may do it, where and why is asked by shop_admin. Fees are in "Fees", times in "All times in one place", papers in "Papers: what to ask", opening a helper in "Sellers"."""
import re
from datetime import date
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import home_services as H, models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_book as K, shop_money as MO, shop_pay as SP
from .kvutil import kv_lock

ST, BK = S.ShopStore, S.ShopBooking; GROUP = "Home services"
SIDE = {"home_help": "Home helper", "home_cook": "Home cook", "home_guide": "Tour guide"}; MODE = {"helper": "Each helper's own price", "admin": "One price for all", "talk": "Own price, and it may be talked about"}
BY = {"hour": "One hour", "day": "One day", "week": "One week", "month": "One month", "person": "One person", "work": "The whole work", "extra": "One more hour on the day"}
STATE = {"asked": "Waits for the helper", "yes": "Booked", "no": "Not possible", "came": "Finished", "missed": "Nobody at home", "cancelled": "Called off"}; STEP = {"way": "On the way", "here": "At the door", "started": "Working"}
def _f(key, name, kind="text", value=None, must=False, note="", **kw) -> dict: return {"key": key, "name": name, "kind": kind, "value": value, "must": must, "note": note, **kw}
def _home(q: SA.Ask | None, *more): f = q.where.sql(ST.state_code, ST.district) if q else None; return [ST.kind.in_(H.PART), *([] if f is None else [f]), *([ST.state_code == q.state] if q and q.state else []), *([ST.district == q.district] if q and q.district else []), *more]
def _busy(db: Session) -> bool: return db.scalar(select(BK.id).join(ST, ST.id == BK.store_id).where(ST.kind.in_(H.PART), BK.state.in_(K.LIVE)).limit(1)) is not None
def _place(s: S.ShopStore) -> dict: return {"state": s.state_code, "district": s.district}
def _money(n) -> dict | str: return {"paise": n} if n is not None else {"unset": True}


# ---------------------------------------------------------------- overview
@SA.desk("home", "Home services today", area="shop_stores", group=GROUP, busy=_busy)
def overview(db: Session, a: M.User, q: SA.Ask) -> dict:
    now = M.now_ms(); n = lambda *w: db.scalar(select(func.count()).select_from(BK).join(ST, ST.id == BK.store_id).where(*_home(q), *w)) or 0      # noqa: E731
    stores = dict(db.execute(select(ST.state, func.count()).where(*_home(q)).group_by(ST.state)).all()); wait = db.scalar(select(func.count()).select_from(ST).where(*_home(q), ST.settings["home"]["wait"]["at"].as_string().is_not(None))) or 0
    rows = [("Helpers who are open", stores.get("open", 0)), ("Helpers to check", stores.get("waiting", 0)), ("New prices to look at", wait), ("Requests without an answer", n(BK.state == "asked")), ("Visits in the next 24 hours", n(BK.state == "yes", BK.from_at >= now, BK.from_at < now + B.DAY)),
            ("Working now", n(BK.state == "yes", BK.data["home"]["step"].as_string() == "started")), ("Finished in 30 days", n(BK.state == "came", BK.state_at > now - 30 * B.DAY)), ("Called off in 30 days", n(BK.state == "cancelled", BK.state_at > now - 30 * B.DAY)), ("The helper didn't come, 30 days", n(BK.data["home"]["absent"].as_boolean().is_(True), BK.state_at > now - 30 * B.DAY))]
    return {"note": "Customers pay helpers directly. LoopVib holds no money here." + ("" if SA.live(db, H.HOME) else " Home services are off: nobody sees them."), "head": ["What", "Now"], "rows": [{"id": f"n{i}", "cells": list(r)} for i, r in enumerate(rows)], "next": None}


# ---------------------------------------------------------------- kinds of help and their prices
@SA.desk("home-kinds", "Kinds of help and prices", area="shop_stores", group=GROUP, by_place=False)
def kinds(db: Session, a: M.User, q: SA.Ask) -> dict:
    ks = H.kinds(db); side = q.tab or "home_help"; r = db.get(M.KV, (H.NS, "rules")); days = ", ".join((r.value or {}).get("festival") or []) if r else ""
    return {"tabs": [list(x) for x in SIDE.items()], "head": ["Kind", "Who sets the price", "Price", "Counted by", "On"], "next": None,
            "rows": ([] if q.q else [{"id": "new", "cells": ["Add a kind", "", "", "", ""]}]) + [{"id": i, "cells": [k["name"], MODE[k["mode"]], _money(next((k["price"][b] for b in k["by"] if b in k["price"]), None)) if k["mode"] == "admin" else "Their own", ", ".join(BY[b] for b in k["by"]), k["on"]], "on": k["on"]} for i, k in ks.items() if k["side"] == side and q.q.lower() in k["name"].lower()],
            "settings": [_f("ban", "More things that may not be bought", "text", ", ".join((r.value or {}).get("ban") or []) if r else "", note="With commas. Alcohol, tobacco, drugs and weapons are always refused"), _f("festival", "Festival days", "text", days, note="Like 2027-01-14, 2027-10-29. The festival fee counts on these days")]}

@SA.save("home-kinds")
def kinds_save(db: Session, a: M.User, v: dict) -> None:
    out = []
    for x in re.split(r"[,\s]+", str(v.get("festival") or "").strip()):
        if not x: continue
        try: out.append(date.fromisoformat(x).isoformat())
        except ValueError: raise HTTPException(422, f"{x[:20]}: write a day like 2027-01-14")
    if len(out) > 100: raise HTTPException(422, "At most 100 days")
    r = kv_lock(db, H.NS, "rules"); ban = [x.strip().lower()[:40] for x in str(v.get("ban") or "").split(",") if x.strip()]
    if len(ban) > 200: raise HTTPException(422, "At most 200 words")
    r.value = {**(r.value or {}), "festival": sorted(set(out)), "ban": sorted(set(ban))}

def _fields(k: dict | None) -> list[dict]:
    k = k or {"name": "", "side": None, "note": "", "by": ["hour"], "mode": "talk", "price": {}, "least": None, "most": None, "gstBps": None}; new = k["side"] is None
    return [_f("name", "Name", must=True, value=k["name"]), *([_f("side", "For", "choice", must=True, choices=[list(x) for x in SIDE.items()])] if new else []), _f("note", "A line people read", value=k["note"], note="Up to 160 letters"), _f("mode", "Who sets the price", "choice", k["mode"], True, choices=[list(x) for x in MODE.items()]),
            *(_f(f"by_{b}", f"Can be booked by: {BY[b].lower()}", "switch", b in k["by"]) for b in H.BYS), *(_f(f"price_{b}", f"Our price: {BY[b].lower()}", "paise", k["price"].get(b), note="Only when there is one price for all") for b in H.RATES),
            _f("least", "A helper's lowest price", "paise", k["least"], note="Empty: no limit. For the first way it is counted"), _f("most", "A helper's highest price", "paise", k["most"], note="Empty: no limit"), _f("gstBps", "GST in the price, in hundredths of a percent", "number", k["gstBps"], note="Only for helpers with a GST number. Empty: none")]

@SA.one("home-kinds")
def kind_one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new": return {"title": "A new kind of help", "place": {}, "actions": [{"key": "add", "name": "Add, starts off", "fields": _fields(None)}]}
    if not (k := H.kinds(db).get(rid)): return None
    n = db.scalar(select(func.count()).select_from(ST).where(ST.kind == k["side"], ST.state == "open", ST.settings["home"]["kinds"].as_string().contains(f'"{rid}"'))) or 0
    facts = [["Helpers who offer it", "", n], ["A line people read", "", k["note"] or "None"]]; lines = _example(db, k, rid)
    return {"title": k["name"], "tags": [SIDE[k["side"]], "On" if k["on"] else "Off"], "place": {}, "facts": facts, **({"table": {"head": ["What a customer pays, as it is set now", "₹"], "rows": lines}} if lines else {}),
            "actions": [{"key": "off" if k["on"] else "on", "name": "Turn off" if k["on"] else "Turn on"}, {"key": "change", "name": "Change", "fields": _fields(k)}]}

def _example(db: Session, k: dict, rid: str) -> list:
    """The live result beside the fields: one unit of this kind with all fees of today."""
    b = next((b for b in k["by"] if b in k["price"]), None) if k["mode"] == "admin" else None; work = k["price"][b] if b else k["least"]
    if work is None: return []
    w = {"category": [k["side"], rid]}; now = M.now_ms(); rs = SP.rules(db); out = [[BY[b] if b else "Lowest price", {"paise": work}]]; total = work
    for f in ("home_travel", "home_fee"):
        if (l := MO.line(rs, f, w, now, base=work)) and l["gross"]: out.append([H.FEES[f][0], {"paise": l["gross"]}]); total += l["gross"]
    return [*out, ["Total", {"paise": total}], *([["LoopVib's part, from the helper", {"paise": l["gross"]}]] if (l := MO.line(rs, "home_share", w, now, base=work)) and l["gross"] else [])]

@SA.act("home-kinds")
def kind_act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, H.NS, "kinds"); ks = H.kinds(db); had = ks.get(rid)
    if action in ("on", "off"): new = {**had, "on": action == "on"}
    else:
        name, note, mode, side = str(v.get("name") or "").strip(), str(v.get("note") or "").strip(), v.get("mode"), had["side"] if had else v.get("side")
        if not 2 <= len(name) <= 60 or len(note) > 160: raise HTTPException(422, "A name of 2 to 60 letters, and a line of at most 160")
        if mode not in MODE or side not in SIDE: raise HTTPException(422, "Choose from the list")
        if any(i != rid and k["name"].lower() == name.lower() and k["side"] == side for i, k in ks.items()): raise HTTPException(409, "This kind is there already")
        by = [b for b in H.BYS if v.get(f"by_{b}") is True]; num = lambda k, n, most: None if v.get(k) is None else MO.whole(v[k], n, 0, most)      # noqa: E731
        price = {b: n for b in H.RATES if (n := num(f"price_{b}", BY[b], MO.MOST)) is not None}; least, most_ = num("least", "Lowest price", MO.MOST), num("most", "Highest price", MO.MOST)
        if not by: raise HTTPException(422, "Choose how it can be booked")
        if least and most_ and least > most_: raise HTTPException(422, "The lowest price is more than the highest")
        if mode == "admin" and not any(b in price for b in by): raise HTTPException(422, "One price for all needs a price")
        new = {"name": name, "side": side, "on": had["on"] if had else False, "note": note, "by": by, "mode": mode, "price": price, "least": least, "most": most_, "gstBps": num("gstBps", "GST", 4000)}
        if not had: rid = M.nid("hk")[-12:].lower()
    r.value = {**(r.value or {}), rid: new}; return {"said": "Saved. Bookings that were made keep their price", "id": rid}


# ---------------------------------------------------------------- helpers and their prices
@SA.desk("home-helpers", "Helpers, cooks and guides", area="shop_stores", group=GROUP, busy=_busy)
def helpers(db: Session, a: M.User, q: SA.Ask) -> dict:
    tab = q.tab or "prices"; off = int(q.after) if q.after.isdigit() else 0; w = _home(q, *([ST.name.ilike("%" + re.sub(r"([\\%_])", r"\\\1", q.q) + "%", escape="\\")] if q.q else []))
    if tab == "prices": w.append(ST.settings["home"]["wait"]["at"].as_string().is_not(None))
    elif tab in SIDE: w.append(ST.kind == tab)
    rs = list(db.scalars(select(ST).where(*w).order_by(ST.at.desc(), ST.id).offset(off).limit(q.limit + 1))); ids = [s.id for s in rs]; st, dn = H._stars(db, ids), H._done(db, ids)
    return {"tabs": [["prices", "New prices"], *(list(x) for x in SIDE.items())], "head": ["Name", "Town", "Kind", "Finished", "Stars", "Taking visits"], "rows": [{"id": s.id, "cells": [s.name, s.town, SIDE[s.kind], dn.get(s.id, 0), st[s.id][0] if s.id in st else "", s.state == "open" and H.mine(s)["on"]], "on": H.mine(s)["on"]} for s in rs[:q.limit]], "next": str(off + q.limit) if len(rs) > q.limit else None}

@SA.one("home-helpers")
def helper_one(db: Session, a: M.User, rid: str) -> dict | None:
    s = db.get(ST, rid)
    if not H.is_home(s): return None
    h = H.mine(s); ks = H.kinds(db); new = (h["wait"] or {}).get("rates") or {}; name = lambda i: ks.get(i, {}).get("name", i)      # noqa: E731
    rows = [[name(i), BY[b], _money((h["rates"].get(i) or {}).get(b)), _money((new.get(i) or {}).get(b)) if h["wait"] else ""] for i in dict.fromkeys([*h["rates"], *new]) for b in H.RATES if b in (h["rates"].get(i) or {}) or b in (new.get(i) or {})]
    miss = db.scalar(select(func.count()).select_from(BK).where(BK.store_id == s.id, BK.data["home"]["absent"].as_boolean().is_(True))) or 0
    return {"title": s.name, "tags": [SIDE[s.kind], s.state], "place": _place(s), "facts": [["Languages", "", ", ".join(h["languages"]) or "Not given"], ["Comes up to", "", f"{h['km']} km" if h["km"] else "Not given"], ["Didn't come", "What customers said", miss], ["Takes visits", "", "Yes" if h["on"] else "No"], ["Papers and opening", "", "Page “Sellers”"]],
            "table": {"head": ["Kind", "Counted by", "Price now", "New price"], "rows": rows}, "actions": [*([{"key": "yes", "name": "Yes to the new prices"}, {"key": "no", "name": "No to the new prices", "danger": True}] if h["wait"] else []), *([{"key": "stop", "name": "Stop new visits", "danger": True}] if h["on"] else [])]}

@SA.act("home-helpers")
def helper_act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    s = db.get(ST, rid, with_for_update=True, populate_existing=True); h = dict((s.settings or {}).get("home") or {})
    if s.owner_id == a.id: raise HTTPException(403, "Another person decides about your own page")
    if action == "stop": h["on"] = False; say = "Your page takes no new visits now"
    elif not h.get("wait"): raise HTTPException(409, "There are no new prices now")
    elif action == "yes": h["rates"] = h["wait"]["rates"]; h["wait"] = None; say = "Your new prices work now"
    else: h["wait"] = None; say = "Your new prices were not accepted"
    s.settings = {**(s.settings or {}), "home": h}; B.tell(db, s.owner_id, say, reason, "HomeSetup", s.id); return {"said": "Saved, and the helper was told"}


# ---------------------------------------------------------------- visits
@SA.desk("home-visits", "Visits", area="shop_help", group=GROUP, busy=_busy)
def visits(db: Session, a: M.User, q: SA.Ask) -> dict:
    """No address and no name of the customer here: those are in the booking of the two people only."""
    tab = q.tab or "now"; now = M.now_ms(); off = int(q.after) if q.after.isdigit() else 0
    w = {"now": [BK.state == "yes", BK.from_at < now + B.DAY], "asked": [BK.state == "asked"], "next": [BK.state == "yes", BK.from_at >= now + B.DAY], "over": [BK.state.not_in(K.LIVE)], "help": [BK.data["home"]["ticket"].as_string().is_not(None)]}.get(tab, [])
    rs = db.execute(select(BK, ST).join(ST, ST.id == BK.store_id).where(*_home(q), *w, *([func.lower(ST.name).contains(q.q.lower(), autoescape=True) | (BK.id == q.q)] if q.q else [])).order_by(BK.from_at.desc() if tab in ("over", "help") else BK.from_at, BK.id).offset(off).limit(q.limit + 1)).all()
    return {"tabs": [["now", "Today"], ["asked", "Waiting"], ["next", "Later"], ["over", "Over"], ["help", "With a problem"]], "head": ["Helper", "What", "When", "Town", "State"], "rows": [{"id": r.id, "cells": [s.name, r.what, {"at": r.from_at}, s.town, STEP.get(H.h_of(r).get("step"), STATE.get(r.state, r.state)) if r.state == "yes" else STATE.get(r.state, r.state)]} for r, s in rs[:q.limit]], "next": str(off + q.limit) if len(rs) > q.limit else None}

@SA.one("home-visits")
def visit_one(db: Session, a: M.User, rid: str) -> dict | None:
    r = db.get(BK, rid); s = db.get(ST, r.store_id) if r else None
    if not r or not H.is_home(s): return None
    h = H.h_of(r); g = H.group(db, r); hd = H.h_of(g[0]); q = hd.get("bill") or {}; t = h.get("t") or {}; said = lambda k: "The helper got it" if (hd.get("got") or {}).get(k) else "The customer says so" if (hd.get("paid") or {}).get(k) else "Nobody said"      # noqa: E731
    facts = [["Helper", "", s.name], ["When", "", {"at": r.from_at}], ["Days in this booking", "", len(g)], *([n, "", {"at": t[k]}] for k, n in (("way", "On the way"), ("here", "At the door"), ("started", "Started"), ("ended", "Finished")) if t.get(k)), *([["Why", "", r.why]] if r.why else []),
             *([n, "Paid directly", said(k)] for k, n in (("first", "Paid before"), ("rest", "Paid after")) if q.get(k)), *([["Help ticket", "", h["ticket"]]] if h.get("ticket") else [])]
    return {"title": f"{r.what}, {s.name}", "tags": [STATE.get(r.state, r.state)], "place": _place(s), "facts": facts, "table": {"head": ["Line", "For", "₹"], "rows": [[x["name"], "LoopVib" if x["to"] == "loopvib" else "Helper", {"paise": x["amount"]}] for x in q.get("lines", [])] + ([["Total", "", {"paise": q["total"]}]] if q else [])},
            "actions": [{"key": "stop", "name": "Call off this visit", "danger": True}] if r.state in K.LIVE and h.get("step") != "started" else []}

@SA.act("home-visits")
def visit_act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = db.get(BK, rid); s = db.get(ST, r.store_id, with_for_update=True, populate_existing=True); r = db.get(BK, rid, with_for_update=True, populate_existing=True)
    if r.state not in K.LIVE: raise HTTPException(409, "It is over already")
    r.state, r.state_at, r.why, r.code = "cancelled", M.now_ms(), f"LoopVib: {reason}"[:300], None; H.after(db, r, "cancelled", True)
    for i in (r.user_id, s.owner_id): B.tell(db, i, "LoopVib called off a visit", reason, "HomeBooking", r.id)
    return {"said": "Called off, and both were told"}


# ---------------------------------------------------------------- visits that look for another helper, and helpers who call off
@SA.desk("home-swap", "Looking for a helper", area="shop_help", group=GROUP, busy=lambda db: db.scalar(select(BK.id).where(BK.state == "search").limit(1)) is not None)
def swaps(db: Session, a: M.User, q: SA.Ask) -> dict:
    off = int(q.after) if q.after.isdigit() else 0; rs = db.execute(select(BK, ST).join(ST, ST.id == BK.store_id).where(*_home(q), BK.state == "search", BK.data["home"]["n"].as_integer() == 1, *([BK.id == q.q] if q.q else [])).order_by(BK.from_at).offset(off).limit(q.limit + 1)).all(); say = {"asking": "Asking helpers", "found": "Waits for the customer", "none": "Nobody found"}
    return {"note": "The first helper who says yes gets the visit. You can ask one helper yourself: nobody is sent without their yes.", "head": ["What", "When", "Town", "State", "Helpers asked"], "rows": [{"id": r.id, "cells": [r.what, {"at": r.from_at}, s.town, say.get(H.HX.search_of(r).get("state"), ""), len(H.HX.search_of(r).get("asked") or [])]} for r, s in rs[:q.limit]], "next": str(off + q.limit) if len(rs) > q.limit else None}

@SA.one("home-swap")
def swap_one(db: Session, a: M.User, rid: str) -> dict | None:
    r = db.get(BK, rid); s = db.get(ST, r.store_id) if r else None
    if not r or r.state != "search" or not H.h_of(r): return None
    v = H.HX.search_of(r); c = H.HX.cust_of(db, r); g = H.group(db, r); lat, lng = H.HX.door(r); h = H.h_of(r); side = H.kinds(db).get(h["kind"], {}).get("side") or s.kind
    ok = H.HX.near(db, c, side, h["kind"], [x.from_at for x in g], h["minutes"], h["pin"], lat, lng, [w["store"] for w in H.HX._was(r)])[:30] if c else []
    return {"title": r.what, "tags": ["Another helper" if v["kind"] == "swap" else "First helper"], "place": _place(s), "facts": [["When", "", {"at": r.from_at}], ["Days", "", len(g)], ["Asked until now", "", len(v.get("asked") or [])], ["Who could come", "Free then, open and near", len(ok)]],
            "actions": [{"key": "ask", "name": "Ask one helper", "fields": [_f("store", "Helper", "choice", must=True, choices=[[x.id, f"{x.name}, {x.town}"] for x, _ in ok])]}] if ok else []}

@SA.act("home-swap")
def swap_act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = db.get(BK, rid, with_for_update=True, populate_existing=True); sid = str(v.get("store") or "")
    if not r or r.state != "search": raise HTTPException(409, "This visit has a helper now")
    g = H.group(db, r, True); c = H.HX.cust_of(db, r); s = db.get(ST, sid); x = H.HX.search_of(r); now = M.now_ms(); lat, lng = H.HX.door(r); h = H.h_of(r)
    if action != "ask" or not s or s.id not in {y.id for y, _ in H.HX.near(db, c, s.kind, h["kind"], [d.from_at for d in g], h["minutes"], h["pin"], lat, lng)}: raise HTTPException(409, "This helper can't come then")
    for d in g: H.put(d, search={**x, "state": "asking", "found": None, "now": [*dict.fromkeys([*(x.get("now") or []), sid])], "asked": [*dict.fromkeys([*x["asked"], sid])], "until": min(now + 3 * H.rule(db, "homeAnswerMin", s) * B.MIN, r.from_at)})
    for i in B.people_of(db, s, "orders"): B.tell(db, i, "A visit is waiting", f"{r.what}, {K.when(r.from_at)}. Can you come?", "HomeRequests", s.id)
    return {"said": "Asked. The visit is theirs when they say yes"}

@SA.desk("home-offs", "Who calls off visits", area="shop_help", group=GROUP)
def offs(db: Session, a: M.User, q: SA.Ask) -> dict:
    """Counted, never punished by a machine. A warning or a stop is written in "Cases", with an answer and an appeal."""
    since = M.now_ms() - H.rule(db, "homeWarnDays") * B.DAY; tabs = [["helpers", "Helpers"], ["customers", "Customers"]]; off = int(q.after) if q.after.isdigit() else 0
    if q.tab == "customers":
        l = sorted(H.HX.called_off(db, since, None, *_home(q)).items(), key=lambda x: (-len(x[1]), x[0])); who = {i: h for i, h in db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_([i for i, _ in l[off:off + q.limit]])))}
        return {"tabs": tabs, "head": ["Customer", "Called off", "Shortest notice, minutes", "Last"], "rows": [{"id": f"c:{i}", "cells": ["@" + who.get(i, "").lstrip("@"), len(v), min((r.from_at - r.state_at) // B.MIN for r in v.values()), {"at": max(r.state_at for r in v.values())}]} for i, v in l[off:off + q.limit]], "next": str(off + q.limit) if len(l) > off + q.limit else None}
    ids = list(db.execute(select(ST.id, ST.name, ST.town, ST.owner_id).where(*_home(q)))); own = {i: (n, t, o) for i, n, t, o in ids}; out = []
    for k in db.scalars(select(M.KV).where(M.KV.ns == H.HX.OFFS)):
        for sid in {x["store"] for x in k.value.get("l", []) if x["at"] > since} & set(own):
            l = [x for x in k.value["l"] if x["store"] == sid and x["at"] > since]; out.append({"id": sid, "cells": [own[sid][0], own[sid][1], len(l), sum(x["emergency"] for x in l), min(x["before"] for x in l), {"at": l[-1]["at"]}]})
    out.sort(key=lambda x: -x["cells"][2]); return {"tabs": tabs, "head": ["Helper", "Town", "Called off", "Emergencies", "Shortest notice, minutes", "Last"], "rows": out[off:off + q.limit], "next": str(off + q.limit) if len(out) > off + q.limit else None}

@SA.one("home-offs")
def off_one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid.startswith("c:"):
        w = db.get(M.User, rid[2:]); l = [*(H.HX.called_off(db, M.now_ms() - 365 * B.DAY, rid[2:], *_home(None)).get(rid[2:]) or {}).values()][-50:]
        return {"title": f"@{w.handle.lstrip('@')}", "tags": ["Customer"], "place": {"state": None, "district": None}, "facts": [["Called off", "In one year", len(l)], ["What to do", "", "Read the reasons. A warning is written in Cases, and the customer can answer"]],
                "table": {"head": ["When", "Minutes before", "Why"], "rows": [[{"at": r.state_at}, (r.from_at - r.state_at) // B.MIN, r.why or ""] for r in reversed(l)]}, "actions": []} if w and l else None
    s = db.get(ST, rid)
    if not H.is_home(s): return None
    k = db.get(M.KV, (H.HX.OFFS, s.owner_id)); l = [x for x in (k.value if k else {}).get("l", []) if x["store"] == s.id][-50:]
    return {"title": s.name, "tags": [SIDE[s.kind]], "place": _place(s), "facts": [["Called off", "In one year", len(l)], ["What to do", "", "Read the reasons. A warning or a stop is written in Cases, and the helper can answer"]], "table": {"head": ["When", "Minutes before", "Why", "Emergency"], "rows": [[{"at": x["at"]}, x["before"], x["why"], "Yes" if x["emergency"] else ""] for x in reversed(l)]}, "actions": []}
