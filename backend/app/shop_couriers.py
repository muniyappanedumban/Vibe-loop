"""Couriers and post: the admin's list (owner 16 Dec 12:45; plan section "sending by courier or post"). It extends the couriers of shop_shipping.py: the same names, with how a
number looks, the company's own page, the usual days, and on or off for everyone, a place or one store. Every company starts OFF. No account and no key here: keys stay on All keys.

    couriers(db, state, district, store)   the companies a store may choose, [{id, name, form, page, daysState, daysIndia}]
    number_ok(c, "AB123456789IN")          does it look like this company's numbers (no form given: 4 to 40 letters, digits, dashes)
    page_of(c, number)                     the company's own page for this number, or None. The app opens it; the server never reads it"""
import re
from urllib.parse import quote, urlsplit
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA
from .kvutil import kv_lock
from .shop_shipping import settings as shipping

NS, KEY, MOST = "shop", "courierList", 60
FORM = re.compile(r"[A9*-]{4,40}"); PLAIN = re.compile(r"[A-Za-z0-9-]{4,40}")
def _f(key, name, kind="text", note="", must=False, value=None) -> dict: return {"key": key, "name": name, "kind": kind, "note": note, "must": must, "value": value}
FIELDS = [("name", "Company", "text", "", True), ("form", "How a number looks", "text", "A is a letter, 9 a digit, * either one: AA999999999AA. Empty: any number", False), ("page", "Their page for a number", "text", "https, with {number} where the number goes", False),
          ("stateFrom", "Same state, from days", "number", "", False), ("stateTo", "Same state, to days", "number", "", False), ("indiaFrom", "All India, from days", "number", "", False), ("indiaTo", "All India, to days", "number", "", False)]

def _all(db: Session) -> dict[str, dict]:
    r = db.get(M.KV, (NS, KEY), populate_existing=True); out = dict(r.value) if r and isinstance(r.value, dict) else {}; names = {c["name"].lower() for c in out.values()}
    for n in shipping(db)["couriers"]:      # written on the Shop Delivery page before this desk: kept, open as before
        if n.lower() not in names: out[_id(n)] = {"name": n, "rules": {"IN": True}}
    return out
def _id(name: str) -> str: return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "x"

def open_for(c: dict, state=None, district=None, store=None) -> bool:
    """The closest rule wins: the store, the city, the state, all India."""
    r = c.get("rules") or {}; return next((r[k] for k in (f"store:{store}" if store else None, district, state, "IN") if k and k in r), False) is True
def _shown(i: str, c: dict) -> dict:
    d = lambda a, b: [c[a], c[b]] if c.get(a) is not None and c.get(b) is not None else None  # noqa: E731
    return {"id": i, "name": c["name"], "form": c.get("form"), "page": c.get("page"), "daysState": d("stateFrom", "stateTo"), "daysIndia": d("indiaFrom", "indiaTo")}
def couriers(db: Session, state: str | None = None, district: str | None = None, store: str | None = None) -> list[dict]:
    return sorted((_shown(i, c) for i, c in _all(db).items() if open_for(c, state, district, store)), key=lambda c: c["name"].lower())

def number_ok(c: dict, number: str) -> bool:
    n = number.strip(); f = c.get("form")
    if not PLAIN.fullmatch(n): return False
    ok = {"A": str.isalpha, "9": str.isdigit, "*": str.isalnum, "-": lambda x: x == "-"}
    return not f or len(n) == len(f) and all(ok[k](x) for k, x in zip(f, n))
def page_of(c: dict, number: str) -> str | None: return c["page"].replace("{number}", quote(number.strip(), safe="")) if c.get("page") and number_ok(c, number) else None


def _clean(v: dict) -> dict:
    if set(v) - {f[0] for f in FIELDS}: raise HTTPException(422, "Unknown field")
    out = {k: (x.strip() if isinstance(x, str) else x) or (0 if x == 0 and not isinstance(x, bool) else None) for k, x in v.items()}; n = out.get("name")
    if not isinstance(n, str) or not 2 <= len(n) <= 60: raise HTTPException(422, "Company: 2 to 60 letters")
    if (f := out.get("form")) and not (isinstance(f, str) and FORM.fullmatch(f)): raise HTTPException(422, "How a number looks: only A, 9, * and -, 4 to 40 of them")
    if p := out.get("page"):
        try: u = urlsplit(p) if isinstance(p, str) else None; ok = u and u.scheme == "https" and u.hostname and "." in u.hostname and "{" not in u.netloc and not u.username and p.count("{number}") == 1 and len(p) <= 300 and not re.search(r"[\s<>\"']", p)
        except ValueError: ok = False
        if not ok: raise HTTPException(422, "Their page: an address with https and {number} once")
    for a, b, word in (("stateFrom", "stateTo", "Same state"), ("indiaFrom", "indiaTo", "All India")):
        x, y = out.get(a), out.get(b)
        if x is None and y is None: continue
        if any(isinstance(d, bool) or not isinstance(d, int) or not 0 <= d <= 60 for d in (x, y)) or x > y: raise HTTPException(422, f"{word}: both days, whole numbers from 0 to 60, the smaller one first")
    return out

def _days(c: dict, a: str, b: str): return f"{c[a]} to {c[b]}" if c.get(a) is not None and c.get(b) is not None else {"unset": True}
def _where(c: dict) -> str:
    r = c.get("rules") or {}; more = len([k for k in r if k != "IN"]); return ("On" if r.get("IN") else "Off") + (f", {more} own" if more else "")

@SA.desk("couriers", "Couriers and post", area="shop_drivers", group="Delivery people", by_place=False, busy=lambda db: True)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    rows = sorted(((i, c) for i, c in _all(db).items() if q.q.lower() in c["name"].lower()), key=lambda x: x[1]["name"].lower())
    return {"note": "On or off for everyone, a place or one store. “Sent” is never possible without a slip: a photo or the number.", "head": ["Company", "Days, same state", "Days, all India", "Number looks like", "Their page", "For everyone"],
            "rows": [{"id": "new", "cells": ["Add one", "", "", "", "", ""]}] * (not q.q) + [{"id": i, "cells": [c["name"], _days(c, "stateFrom", "stateTo"), _days(c, "indiaFrom", "indiaTo"), c.get("form") or "Any", "Yes" if c.get("page") else "No", _where(c)]} for i, c in rows], "next": None}

@SA.one("couriers")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new": return {"title": "Add a company", "place": {}, "actions": [{"key": "add", "name": "Add, starts off", "fields": [_f(*f) for f in FIELDS]}]}
    c = _all(db).get(rid)
    if not c: return None
    r = c.get("rules") or {}; everyone = r.get("IN") is True
    def word(k): return "One store: " + k[6:] if k.startswith("store:") else (SA._names(db, k) or {}).get("name", k)
    return {"title": c["name"], "tags": [_where(c)], "place": {}, "facts": [["Number looks like", "", c.get("form") or "Any"], ["Their page", "Opens in one tap", c.get("page") or "No page"], ["Days, same state", "", _days(c, "stateFrom", "stateTo")], ["Days, all India", "", _days(c, "indiaFrom", "indiaTo")],
                     ["Steps by itself", "Needs an account with them. Its key goes on the All keys page", "Not here"], *([word(k), "", x] for k, x in r.items() if k != "IN")],
            "actions": [{"key": "change", "name": "Change", "fields": [{**_f(*f), "value": c.get(f[0])} for f in FIELDS]}, {"key": "everyone", "name": "Turn off for everyone" if everyone else "Turn on for everyone", "danger": everyone},
                        {"key": "place", "name": "A place or one store", "fields": [_f("where", "State code, city or store", note="TN, TN:dharmapuri or store:ID", must=True), {**_f("to", "There", "choice", must=True), "choices": [["on", "On"], ["off", "Off"], ["same", "As around it"]]}]}, {"key": "remove", "name": "Take off the list", "danger": True}]}

@SA.act("couriers")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, NS, KEY); have = _all(db); said = "Saved"; had = {c["name"] for c in have.values()}
    if action in ("add", "change"):
        x = _clean(v); same = next((i for i, c in have.items() if c["name"].lower() == x["name"].lower()), None)
        if same not in (None, rid): raise HTTPException(409, "This company is on the list already")
        if action == "add" and len(have) >= MOST: raise HTTPException(409, f"At most {MOST} companies")
        i = rid
        if action == "add":
            i = _id(x["name"]); n = 2
            while i in have or i == "new": i = f"{_id(x['name'])}-{n}"; n += 1
        have[i] = {**x, "rules": (have.get(i) or {}).get("rules") or {"IN": False}}
    elif action == "remove": have.pop(rid); said = "Off the list. Orders that were sent keep it"
    else:
        c = have[rid]; k = "IN" if action == "everyone" else str(v.get("where") or "").strip(); rules = dict(c.get("rules") or {})
        if action == "place":
            if k.startswith("store:"):
                from .models_shop import ShopStore
                if not db.get(ShopStore, k[6:]): raise HTTPException(422, "No such store")
            elif k == "IN" or not SA.KEY.match(k) or not SA._names(db, k): raise HTTPException(422, "No such place")
            if v.get("to") not in ("on", "off", "same"): raise HTTPException(422, "Choose on, off or as around it")
        to = {"on": True, "off": False}.get(v.get("to")) if action == "place" else not rules.get("IN")
        if to is None: rules.pop(k, None)
        else: rules[k] = to
        have[rid] = {**c, "rules": rules}
    r.value = have; s = kv_lock(db, "shop", "shipping"); kept = [n for n in (s.value or {}).get("couriers") or [] if n not in had]      # the chat orders' list: the companies that are on for everyone
    s.value = {**(s.value or {}), "couriers": kept + [c["name"] for c in have.values() if (c.get("rules") or {}).get("IN") is True]}
    return {"said": said}
