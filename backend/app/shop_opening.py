"""Before we go live, Before the shop opens, and the rules that always hold (owner 16 Dec ~17:10; OWN_APPS_PLAN.md). It extends Launch control: the same switches, the same history, no second checklist.

LINES: what is still needed, who gives it and which parts wait for it. A line is done when its amounts are set, or when staff wrote down who said yes, when, and added the paper.
refuse(): the one door of every settings change (routes_config) asks here; a part of the shop can't be turned ON for everyone, a plan or a place while one of its lines is open. Turning OFF always works.
A line has three states: not given, given, checked. "Checked" is said by a person, and not by the one who filled it in unless that is the owner. We never mark a line.
One person's own switch is allowed, so that testers can try a part on real phones before its line is done; never for online payment and home food.
Another file gives the state of a line with  done("banners", fn)   fn(db) -> (True | False, "words")      e.g. banner prices and store levels.
sending(db): when a store's, driver's or creator's money goes out (the desk "When money is sent"); shop_money and the settlement read it."""
import re
from typing import Callable
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_money as SM
from .db import get_db
from .kvutil import kv_lock
from .shop_own_apps import OPEN_ONLY, ROWS
from .security import current_user

router = APIRouter(tags=["shop"])
NS, OPENED, WORDS, SEND = "shop", "opening", "ruleWords", "sending"
def _f(key, name, kind="text", must=True, note="", **kw) -> dict: return {"key": key, "name": name, "kind": kind, "must": must, "note": note, "value": None, **kw}
PAPER = [_f("who", "Who said it"), _f("day", "Day", "date"), _f("ref", "Number or name of the paper", must=False), _f("paper", "The paper", "paper", note="A photo or scan. Only staff open it.")]
YES = [_f("who", "Who"), _f("day", "Day", "date"), _f("ref", "What was done or agreed")]
# key: (what, where it comes from, opens, parts that wait, fields)
LINES: dict[str, tuple] = {
    "stores": ("Opening amount and fee for each sale", "You", "Stores can join", ("shop",), [_f("opening", "Opening a store, paid once", "paise"), _f("sale", "Fee for each sale, in percent", "number"), _f("saleMost", "Most for one sale", "paise", must=False)]),
    "plans": ("Plans for stores", "You, in Plans and fees", "Stores can join", ("shop",), []),
    "delivery": ("Buyer's fee and delivery prices", "You", "Delivery", ("shopQuick", "shopNormal", "shopParcels"), [_f("buyer", "Buyer's fee for an order", "paise"), _f("quick", "Quick delivery, from", "paise"), _f("quickKm", "Quick, each km more", "paise"), _f("normal", "Normal delivery", "paise"), _f("normalKg", "By post, each kg", "paise")]),
    "drivers": ("First amount and plan of delivery people", "You, in Plans and fees", "Delivery people", ("shopDrivers",), []),
    "banners": ("Banner prices and store levels", "You, in Banners", "Banner bookings", ("shopFeatured",), []),
    "tax": ("GST, TCS and TDS", "Your accountant, with the paper", "Online payment and home food", ("shopUpi", "shopCards", "shopFood"), [_f("gst", "GST on our fees, in percent", "number"), *PAPER]),
    "law": ("Shop agreement, return rules and penalties", "Your lawyer, with the paper", "Stores and money off", ("shop",), PAPER),
    "food": ("Food licence for LoopVib", "Your lawyer", "Home food", ("shopFood",), [_f("who", "Who said it"), _f("day", "Day", "date"), _f("ref", "Licence number"), _f("ends", "Ends on", "date"), _f("paper", "The paper", "paper", note="A photo or scan. Only staff open it.")]),
    "company": ("The payment company says yes", "The payment company", "Online payment", ("shopUpi", "shopCards"), [_f("who", "Company"), _f("day", "Day", "date"), _f("ref", "Number of the agreement"), _f("paper", "The paper", "paper", must=False)]),
    "account": ("Company account", "You, in Company and legal", "Everything we earn", ("shop",), []),
    "messages": ("SMS and e-mail account", "You", "Messages", ("shop",), YES),
    "officer": ("Grievance officer", "You, in Company and legal", "Everything", ("shop",), []),
    "phones": ("Order alert tried on real phones", "Testers", "Quick", ("shopQuick",), YES),
    # ---- the whole of LoopVib (tab "Before we go live"); a line without parts holds nothing back by itself
    "live_papers": ("Company papers", "You", "Payments and stores", (), PAPER),
    "live_keys": ("Live payment keys", "You, in All keys. Here only that it was done, never a key", "Online payment", ("shopUpi", "shopCards"), YES),
    "live_signing": ("App signing", "You. Only that it was done, never the password", "The app in the Play Store", (), YES),
    "live_backups": ("A copy in a second place", "Backups: last good copy, and a test of bringing it back", "Everything", (), []),
    "live_server": ("Server size", "You. A warning comes at these lines", "Everything", (), [_f("disk", "Warn when the disk is so full, in percent", "number"), _f("memory", "Warn when the memory is so full, in percent", "number")]),
    "live_phones": ("Tried on real phones", "Testers, phone by phone", "Calls, alerts, live place", (), []),
    "live_words": ("Words read by a person", "Readers, in Languages", "Each language", (), []),
    "live_children": ("Children's consent", "Your lawyer, with the paper", "Accounts of children", (), PAPER),
    "live_lift": ("State permission for paid lifts", "The transport office of each state, with the paper", "Paid lifts by bike, auto and car, in that state", (), []),
    # what waits for a person, a paper or an account (owner, 16 Dec 21:10). Who, the day and what was agreed: never a key or a password
    "live_sms": ("SMS sender name and message texts", "You, at the SMS company. Put the numbers in Plugs", "Sign-in codes by SMS", (), YES),
    "live_numbers": ("Accountant's numbers for bills and payouts", "Your accountant, with the paper", "Bills with GST, sending money", (), PAPER),
    "live_terms": ("Terms, privacy and house rules read by a lawyer", "Your lawyer, with the paper", "Everything", (), PAPER),
    "live_prizes": ("Cash prizes allowed", "Your lawyer, with the paper", "Competitions with cash", (), PAPER),
    "live_audience": ("Ads for people alike allowed", "Your lawyer, with the paper", "Ads shown by what people like", (), PAPER),
    "live_leads": ("Selling leads allowed", "Your lawyer, with the paper", "Packages of leads", (), PAPER),
    "live_sim": ("Rule about the SIM in the phone", "Your lawyer, with the paper", "Sign-in kept to the SIM", (), PAPER),
    "live_play": ("Play Store account", "You. Only that it is open, never the password", "The Android app in the store", (), YES),
    "live_apple": ("Apple developer account", "You. Only that it is open, never the password", "The iPhone app in the store", (), YES),
    "live_domain": ("Web address points to our server", "You, at the company where you bought the address", "Website, web app, links", (), YES),
    "live_firebase": ("Old Firebase key locked to our app", "You, in the Google console. Only that it was done, never the key", "Messages with the app closed", (), YES),
    "live_places": ("Places staff may sign in from", "You, in General settings. Left empty, staff sign in from anywhere", "Safer admin", (), YES),
    "live_law_rental": ("Travel, parking and rental read by a lawyer", "Your lawyer, with the paper", "Paid bookings and rentals", (), PAPER),
    "live_law_staff": ("Employees: agreement, hours and leave", "Your lawyer, with the paper", "Employee accounts", (), PAPER),
    "live_law_fees": ("Commissions and rewards for collaborators", "Your lawyer, with the paper", "Special accounts with a commission", (), PAPER),
    "live_law_words": ("Policy words of each brand", "Your lawyer, with the paper", "Every brand", (), PAPER),
    "live_tax_fees": ("GST on our own fees", "Your accountant, with the paper", "Every fee we take", (), PAPER),
    "live_tax_cut": ("TCS and TDS", "Your accountant, with the paper", "Money to stores, creators and partners", (), PAPER),
    "live_tax_pay": ("Salaries: PF, ESI and tax", "Your accountant, with the paper", "Paying employees", (), PAPER),
    "live_tax_income": ("Tax on creators' income", "Your accountant, with the paper", "Creators' income", (), PAPER),
    "live_support": ("Support address", "You, in Company & legal details", "Help, bills, store pages", (), []),
    "live_songs": ("Licence for songs", "The owner of the songs, with the paper", "Songs that are not our own", (), PAPER),
    "live_callserver": ("Server for big calls", "You. Only that it is there", "Calls with more than six people, RAJI in a call", (), YES),
    "live_translators": ("Translators for languages without words", "People who speak the language, in Translations", "Those languages", (), []),
    "live_checkers": ("Named checkers: pet health, recipes, yoga, festival days", "A vet, a cook or dietitian, a yoga teacher, a person who knows the calendar", "These texts stay hidden until then", (), YES),
    **{f"live_join_{r['app']}": (f"{r['name']}: joining", "Your own yes. Not started before that", f"Orders, rides and jobs of {r['name']} inside LoopVib", (), YES) for r in ROWS if r["role"] == "buyer" and r["app"] not in OPEN_ONLY},
}
LIVE = {k for k in LINES if k.startswith("live_")}; MOST = {"live_server": 99}
TRIES = {"speech": "Speaking and listening", "listen": "Listening all day", "calls": "Calls with sound", "push": "Messages with the app closed", "alert": "Full-screen order alert", "place": "Live place", "widget": "Widget", "camera": "Camera", "offline": "RAJI without internet",
         "map": "3D map", "big": "Big text and screen reader", "battery": "Battery"}
# the page of the admin where the thing itself is done; a key is typed only there
PAGES = {"live_keys": ("allkeys", "All Keys"), "live_sms": ("plugs", "Plugs"), "live_numbers": ("taxdesk", "GST & invoices"), "live_terms": ("legaldesk", "Business name & documents"), "live_prizes": ("competitions", "Competitions"), "live_audience": ("adsdesk", "Ads Desk"), "live_leads": ("leads", "Leads"),
         "live_firebase": ("allkeys", "All Keys"), "live_places": ("settings", "General settings"), "live_support": ("companylegal", "Company & legal details"), "live_songs": ("rights", "Rights Registry"), "live_callserver": ("allkeys", "All Keys"), "live_translators": ("i18n", "Translations"), "live_words": ("i18n", "Translations"),
         "live_checkers": ("myday", "My Day"), "account": ("companylegal", "Company & legal details"), "officer": ("companylegal", "Company & legal details"), "messages": ("plugs", "Plugs"), "tax": ("taxdesk", "GST & invoices")}
SECRET = re.compile(r"(?:\b(?:sk|pk|rk|whsec)_|rzp_(?:live|test)_|\bAKIA|\bAIza|\bgh[pousr]_|\beyJ[\w-]{8}|-----BEGIN)|(?=[\w+/=-]*[a-z])(?=[\w+/=-]*[A-Z])(?=[\w+/=-]*\d)[\w+/=-]{32,}")
NOT_FOR_ONE = {"shopUpi", "shopCards", "shopFood"}
STATE: dict[str, Callable] = {}
def done(key: str, fn: Callable) -> Callable:
    if key not in LINES: raise ValueError(key)
    STATE[key] = fn; return fn

def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key), populate_existing=True); return dict(r.value) if r and isinstance(r.value, dict) else {}

# ---- amounts typed here are the fee rules for everyone (shop_fee_rules): ended and written again, never changed
def _all(db: Session, kind: str, service: str | None = None) -> S.ShopFeeRule | None:
    now = M.now_ms(); want = {"service": service} if service else {}
    return next((r for r in db.scalars(select(S.ShopFeeRule).where(S.ShopFeeRule.kind == kind, S.ShopFeeRule.until_at.is_(None), S.ShopFeeRule.from_at <= now).order_by(S.ShopFeeRule.from_at.desc())) if (r.rule.get("scope") or {}) == want), None)
def _set(db: Session, by: str, kind: str, service: str | None = None, **nums) -> None:
    old = _all(db, kind, service); now = M.now_ms(); gst = (_kv(db, OPENED).get("tax") or {}).get("values", {}).get("gst")
    rule = {"on": True, "scope": {"service": service} if service else {}, **{k: v for k, v in nums.items() if v is not None}, **({"gstBps": round(gst * 100), "gstOnTop": kind not in SM.BUYER} if gst is not None else {})}
    SM.check_rule({**rule, "kind": kind})
    if old: old.until_at, old.ended_by = now, by
    db.add(S.ShopFeeRule(kind=kind, rule=rule, from_at=now, by_id=by))
def _num(db, kind, key, service=None):
    r = _all(db, kind, service); return r.rule.get(key) if r else None
def _amounts(db: Session, key: str) -> dict:
    if key == "stores": b = _num(db, "sale_fee", "bps"); return {"opening": _num(db, "opening", "amount"), "sale": None if b is None else b / 100, "saleMost": _num(db, "sale_fee", "most")}
    if key == "delivery": return {"buyer": _num(db, "buyer_fee", "amount"), "quick": _num(db, "delivery", "amount", "quick"), "quickKm": _num(db, "delivery", "perKm", "quick"), "normal": _num(db, "delivery", "amount", "standard"), "normalKg": _num(db, "courier", "perKg")}
    return {}
def _plan(db: Session, side: str) -> bool: return db.scalar(select(S.ShopPlan.id).where(S.ShopPlan.side == side, S.ShopPlan.price.is_not(None)).limit(1)) is not None

def line(db: Session, key: str) -> tuple[bool, dict]:
    """(done, what is filled in)."""
    if key in STATE: ok, words = STATE[key](db); return ok is True, {"words": words}
    saved = _kv(db, OPENED).get(key) or {}; v = saved.get("values") or {}; need = [f["key"] for f in LINES[key][4] if f["must"]]
    if key in ("stores", "delivery"): v = _amounts(db, key)
    elif key == "plans": return _plan(db, "store"), {}
    elif key == "drivers": return _plan(db, "driver"), {}
    elif key == "banners": return False, {}
    elif key == "account":
        from .legal_settings import company_account
        c = company_account(db); return bool(c and c["matches"]), {"words": f"{c['bank']}, ending {c['last4']}" if c and c["matches"] else "The company's name has changed: enter the account again" if c else ""}
    elif key == "officer":
        from .legal_settings import company
        g = company(db)["grievanceOfficer"]; return bool(g["name"] and g["email"]), {"words": g["name"]}
    elif key == "live_phones":
        t = saved.get("tries") or []; left = [n for k, n in TRIES.items() if not any(x["what"] == k and x["ok"] for x in t)]; bad = sum(not x["ok"] for x in t)
        return not left and not bad, {"words": f"{len(TRIES) - len(left)} of {len(TRIES)} things work on a phone" + (f", {bad} did not work" if bad else "") if t else "", "tries": t, "by": saved.get("by"), "at": saved.get("at")}
    elif key == "live_words":
        from .i18n_admin import pack_meta
        from . import config_resolver as R
        ls = [x for x in R.languages(db)["available"] if x != "en"]; n = sum(pack_meta(db, x)["reviewed"] for x in ls); return bool(ls) and n == len(ls), {"words": f"{n} of {len(ls)} languages read"}
    elif key == "live_translators":
        from .i18n_admin import waiting
        from .shop_languages import MORE
        w = waiting(db); return not w, {"words": f"Waits for a translator: {', '.join(MORE.get(x, x) for x in w)}" if w else "Every language has words"}
    elif key == "live_support":
        from .legal_settings import company
        e = (company(db)["supportEmail"] or "").strip(); return bool(e), {"words": e}
    elif key == "live_lift":
        from . import lift_permits as LP
        ok, w = LP.line(db); return ok, {"words": w}
    elif key == "live_backups": return False, {}      # its own file says it: done("live_backups", fn)
    ok = all(v.get(k) is not None for k in need)
    if key == "tax":      # TCS and TDS have one home, where two people set them
        from .shop_pay import tax_rates
        r = dict(zip(("TCS", "TDS"), tax_rates(db))); no = [k for k, n in r.items() if n is None]; v = {k: x for k, x in v.items() if k not in ("tcs", "tds")}
        return ok and not no, {"values": v, "by": saved.get("by"), "at": saved.get("at"), "words": f"{' and '.join(no)}: not set yet. Switch on Tax rules, then fill them in under GST & invoices" if no else ", ".join(f"{k} {n / 100:g}%" for k, n in r.items())}
    if ok and key == "food" and v["ends"] < _today(): ok = False      # a licence that ended opens nothing
    return ok, {"values": v, "by": saved.get("by"), "at": saved.get("at")}

def state(db: Session, key: str) -> str:
    ok, _ = line(db, key)
    if key == "live_lift": return "Checked" if ok else "Not given"      # each paper has its own check
    c = (_kv(db, OPENED).get("checked") or {}).get(key); return "Not given" if not ok else "Checked" if c else "Given"

def now_used() -> dict:
    """How full this server is, in percent. None: not known on this machine."""
    import os, shutil
    u = shutil.disk_usage(os.environ.get("MEDIA_DIR") or "."); out = {"disk": round((u.total - u.free) * 100 / u.total), "memory": None}
    try:
        with open("/proc/meminfo") as f: m = {x.split(":")[0]: int(x.split()[1]) for x in f}
        out["memory"] = round((m["MemTotal"] - m["MemAvailable"]) * 100 / m["MemTotal"])
    except (OSError, KeyError, ValueError, IndexError): pass
    return out
def warn_at(db: Session) -> dict: v = (_kv(db, OPENED).get("live_server") or {}).get("values") or {}; return {"disk": v.get("disk") or 90, "memory": v.get("memory")}

def _today() -> str:
    from datetime import datetime, timedelta, timezone
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")

def waits(db: Session, part: str) -> list[str]:
    """The names of the open lines of this part; none: it may be turned on."""
    return [LINES[k][0] for k in LINES if part in LINES[k][3] and not line(db, k)[0]]

def refuse(db: Session, layer: str, before: dict | None, after: dict | None) -> None:
    old, new = ((x or {}).get("features") or {} for x in (before, after)); mine = [k for k in (SA.MASTER, *SA.PARTS) if new.get(k) is True and old.get(k) is not True]
    if layer.startswith("user:"): mine = [k for k in mine if k in NOT_FOR_ONE]
    for k in mine:
        if w := waits(db, k): raise HTTPException(409, f"{SA.PARTS[k][0] if k in SA.PARTS else 'Shop'} can't be turned on yet. Still needed: {', '.join(w)}. See Shop, Before the shop opens")

# ---------------------------------------------------------------- the desk
@SA.desk("opening", "Before the shop opens", area="config", group="Switches", by_place=False)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    live = q.tab == "live"; keys = [k for k in LINES if (k in LIVE) is live]; st = {k: state(db, k) for k in keys}; n = sum(x != "Not given" for x in st.values())
    return {"note": f"{n} of {len(keys)} given. " + ("You and your staff fill this in. We mark nothing." if live else "A part can be turned on only when its lines are given."), "tabs": [["", "Before the shop opens"], ["live", "Before we go live"]], "head": ["What", "Where it comes from", "State", "Opens when done"],
            "rows": [{"id": k, "cells": [x[0], x[1], st[k], x[2]]} for k, x in ((k, LINES[k]) for k in keys) if q.q.lower() in f"{x[0]} {x[1]} {x[2]}".lower()], "next": None}

def _cell(f: dict, v):
    if v is None: return {"unset": True}
    return {"paise": v} if f["kind"] == "paise" else f"{v:g}%" if f["kind"] == "number" else "Added" if f["kind"] == "paper" else v

@SA.one("opening")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid not in LINES: return None
    name, src, opens, parts, fields = LINES[rid]; ok, d = line(db, rid); v = d.get("values") or {}; from_ = [[f["name"], f["note"], _cell(f, v.get(f["key"]))] for f in fields]
    if d.get("words"): from_.append(["Filled in", "", d["words"]])
    if d.get("by"): from_ += [["Written by", "", d["by"]], ["When", "", {"at": d["at"]}]]
    acts = [{"key": "fill", "name": "Fill in" if not ok else "Change", "fields": [{**f, "value": v.get(f["key"])} for f in fields]}] if fields else []
    if v and rid not in ("stores", "delivery"): acts.append({"key": "clear", "name": "Not true any more", "danger": True})
    if rid == "live_lift":
        from . import lift_permits as LP
        x = LP.one(db); return {"title": name, "tags": [state(db, rid), src], "place": {}, **x, "facts": [["Opens when done", "", opens], *from_, *x["facts"]]}
    if rid == "live_server":
        u = now_used(); w = warn_at(db); from_ = [[n, "", "Not known here" if u[k] is None else f"{u[k]}% full" + (", over your line" if w[k] and u[k] >= w[k] else "")] for k, n in (("disk", "Disk now"), ("memory", "Memory now"))] + from_
    if rid == "live_phones": acts = [{"key": "tried", "name": "Write down a try", "fields": [_f("phone", "Phone"), _f("what", "What", "choice", choices=[[k, n] for k, n in TRIES.items()]), _f("ok", "Did it work?", "choice", choices=[["yes", "Yes"], ["no", "No"]]), _f("note", "What happened", must=False)]}] + ([{"key": "clear", "name": "Start again", "danger": True}] if d.get("tries") else [])
    c = (_kv(db, OPENED).get("checked") or {}).get(rid)
    if ok and not c: acts.append({"key": "check", "name": "I checked it"})
    if ok and c: from_ += [["Checked by", "", c["by"]], ["Checked on", "", {"at": c["at"]}]]
    more = {"table": {"head": ["Phone", "What", "Worked", "What happened", "By", "When"], "rows": [[x["phone"], TRIES.get(x["what"], x["what"]), "Yes" if x["ok"] else "No", x.get("note") or "", x["by"], {"at": x["at"]}] for x in reversed(d["tries"])]}} if d.get("tries") else {}
    papers = [v["paper"]] if v.get("paper") else []
    from .routes_media import signed_attachment
    page = PAGES.get(rid)
    return {"title": name, "tags": [state(db, rid), src], "place": {}, **({"link": {"page": page[0], "name": page[1]}} if page else {}), "facts": [["Opens when done", "", opens], *from_], "pictures": [signed_attachment({"url": p})["url"] for p in papers], "actions": acts, **more}

def _clean(db: Session, a: M.User, fields: list[dict], v: dict, had: dict, most: int = 40) -> dict:
    out = {}; known = {f["key"] for f in fields}
    if set(v) - known: raise HTTPException(422, "Unknown field")
    for f in fields:
        x = v.get(f["key"]); x = x.strip() if isinstance(x, str) else x
        if x in (None, ""):
            if f["must"]: raise HTTPException(422, f"{f['name']}: please fill this in")
            out[f["key"]] = None; continue
        if f["kind"] == "paise": SM.whole(x, f["name"])
        elif f["kind"] == "number":
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x <= most or round(x * 100) != x * 100 and abs(round(x * 100) - x * 100) > 1e-6: raise HTTPException(422, f"{f['name']}: 0 to {most}, at most two numbers after the dot")
        elif f["kind"] == "date":
            from datetime import date
            try: date.fromisoformat(str(x))
            except ValueError: raise HTTPException(422, f"{f['name']}: a day, like 2026-12-16")
            if f["key"] == "ends" and x < _today(): raise HTTPException(422, "This paper has ended")
            if f["key"] == "day" and x > _today(): raise HTTPException(422, "The day is in the future")
        elif f["kind"] == "paper":
            if x != had.get("paper"):
                m = re.fullmatch(r"/media/([A-Za-z0-9_-]{4,60})\.[a-z0-9]{2,5}", str(x)); g = db.get(M.MediaFile, m[1]) if m else None
                if not g or g.owner_id != a.id or g.public or g.scan_status == "blocked": raise HTTPException(422, "Add the paper again")
        elif not isinstance(x, str) or len(x) > 300: raise HTTPException(422, f"{f['name']}: up to 300 letters")
        elif SECRET.search(x): raise HTTPException(422, f"{f['name']}: this looks like a key or a password. Write only that it was done; a key goes into All Keys")
        out[f["key"]] = x
    return out

@SA.act("opening")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    if rid == "live_lift":
        from . import lift_permits as LP
        return LP.act(db, a, action, dict(values))
    fields = LINES[rid][4]; r = kv_lock(db, NS, OPENED); had = dict(r.value or {})
    seen = {k: x for k, x in (had.get("checked") or {}).items() if k != rid}
    if action == "check":
        by = (had.get(rid) or {}).get("by")
        if by == a.handle and a.role != "owner": raise HTTPException(409, "Someone else checks what you filled in")
        r.value = {**had, "checked": {**seen, rid: {"by": a.handle, "at": M.now_ms()}}}; return {"said": "Checked"}
    had["checked"] = seen      # anything new is checked again
    if action == "tried":
        phone, note = (str(values.get(k) or "").strip()[:200] for k in ("phone", "note"))
        if not phone or values.get("what") not in TRIES or values.get("ok") not in ("yes", "no"): raise HTTPException(422, "The phone, what was tried, and whether it worked")
        old = [x for x in (had.get(rid) or {}).get("tries") or [] if (x["phone"].lower(), x["what"]) != (phone.lower(), values["what"])]      # the newest try of a phone counts
        r.value = {**had, rid: {"tries": [*old, {"phone": phone, "what": values["what"], "ok": values["ok"] == "yes", "note": note, "by": a.handle, "at": M.now_ms()}][-300:], "by": a.handle, "at": M.now_ms()}}; return {"said": "Saved"}
    if action == "clear": had.pop(rid, None); r.value = had; return {"said": "Open again. A part that is on stays on until you turn it off"}
    v = _clean(db, a, fields, values, (had.get(rid) or {}).get("values") or {}, MOST.get(rid, 40)); r.value = {**had, rid: {"values": v, "by": a.handle, "at": M.now_ms()}}; db.flush()
    if rid == "stores": _set(db, a.id, "opening", amount=v["opening"]); _set(db, a.id, "sale_fee", bps=round(v["sale"] * 100), most=v["saleMost"])
    elif rid == "delivery": _set(db, a.id, "buyer_fee", amount=v["buyer"]); _set(db, a.id, "delivery", "quick", amount=v["quick"], perKm=v["quickKm"]); _set(db, a.id, "delivery", "standard", amount=v["normal"]); _set(db, a.id, "courier", perKg=v["normalKg"])
    elif rid == "tax":      # the same amounts with the accountant's GST
        for kind, service in (("opening", None), ("sale_fee", None), ("buyer_fee", None), ("delivery", "quick"), ("delivery", "standard"), ("courier", None)):
            if x := _all(db, kind, service): _set(db, a.id, kind, service, **{k: x.rule.get(k) for k in ("amount", "bps", "least", "most", "freeFrom", "perKm", "freeMetres", "perKg", "freeGrams")})
    return {"said": "Saved"}

@SA.tile
def left(db: Session, a: M.User, w: SA.Where) -> dict | None:
    n = sum(not line(db, k)[0] for k in LINES if k not in LIVE); return {"name": "Still needed", "value": n, "note": "Before the shop opens", "desk": "opening"} if n and w.all else None

# ---------------------------------------------------------------- rules that always hold: the words change, the rules have no switch
RULES: dict[str, tuple[str, str]] = {
    "sponsored": ("Paid banners say “Sponsored”, and never cover an order, a map or a payment", "Fair to buyers"), "stars": ("Stars can't be bought or changed, and a store can't delete a review", "Law"),
    "right": ("Damaged, wrong, missing or spoilt is always put right", "Law"), "person": ("RAJI points out, a person decides about money and blocking", "Fair to stores and delivery people"),
    "keys": ("A key never opens chats, phone numbers or other stores", "Privacy"), "address": ("The address is only for the store and the delivery person of that order", "Privacy"),
    "free": ("RAJI uses free models only, also in admin", "Your decision"), "about": ("The delivery time is called “about”", "True to buyers"), "others": ("Other stores: we show only what they let us see", "True to buyers")}
STAFF_ONLY = {"free"}
def words(db: Session) -> dict: w = _kv(db, WORDS); return {k: w.get(k) or n for k, (n, _) in RULES.items()}

@SA.desk("always", "Rules that always hold", area="config", group="Switches", by_place=False)
def rules(db: Session, a: M.User, q: SA.Ask) -> dict:
    w = words(db); return {"note": "These rules have no switch. You can change the words people read.", "settings": [{"key": k, "name": n, "note": why, "kind": "text", "value": w[k]} for k, (n, why) in RULES.items()]}

@SA.save("always")
def save_words(db: Session, a: M.User, v: dict) -> None:
    for k, x in v.items():
        if x is not None and (not isinstance(x, str) or not 10 <= len(x.strip()) <= 200): raise HTTPException(422, f"{RULES[k][0]}: 10 to 200 letters, or empty for our words")
    r = kv_lock(db, NS, WORDS); r.value = {k: x.strip() for k, x in {**(r.value or {}), **v}.items() if x}

@router.get("/shop/rules")
def public_rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    SA.need(db, u); w = words(db); return {"rules": [{"key": k, "words": w[k]} for k in RULES if k not in STAFF_ONLY]}

# ---------------------------------------------------------------- when money is sent
SENDING = {"storeDays": ("Stores: days after delivery", "", "number", 2), "newDays": ("Stores: days, in the first month", "Counts before Gold. Empty: the same", "number", None), "goldDays": ("Stores: days, Gold and higher", "Plans with the level Gold, Platinum or Diamond. Empty: the same", "number", None),
           "driverDays": ("Delivery people: days after delivery", "", "number", 2), "creatorDays": ("Creators: days after delivery", "Affiliate payouts: added after the return window", "number", 2), "least": ("Smallest amount to send", "Less waits for the next day", "paise", None), "stopOwing": ("Open penalty: no new orders until it is paid", "", "switch", True)}
FIXED = [("feeFirst", "Our fee is taken off first", "Always"), ("problemWaits", "A buyer reported a problem: that order waits", "Always"), ("earned", "Earned money is still sent when a penalty is open", "Always")]
def sending(db: Session) -> dict: v = _kv(db, SEND); return {k: v.get(k, x[3]) for k, x in SENDING.items()}

@SA.desk("sending", "When money is sent", area="shop_money", group="Money", by_place=False)
def send_desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    from . import money_sending
    v = sending(db); T = S.ShopSettlement; day = func.to_char(func.timezone("Asia/Kolkata", func.to_timestamp(T.at / 1000)), "YYYY-MM-DD")
    rows = db.execute(select(day, func.count(), func.sum(T.amount), func.count().filter(T.state.in_(("waiting", "held")))).group_by(day).order_by(day.desc()).limit(31)).all()
    return {"note": "The payment company holds the money and sends it. LoopVib gets only its fee. Other days for one store, plan or kind: Plans, or Times and limits.", "head": ["Day", "Orders", "To stores", "Waiting"], "rows": [{"id": d, "cells": [d, n, {"paise": int(s or 0)}, w]} for d, n, s, w in rows], "next": None,
            "settings": [*({"key": k, "name": n, "note": t, "kind": kind, "value": v[k]} for k, (n, t, kind, _) in SENDING.items()), *({"key": k, "name": n, "note": t, "kind": "switch", "value": True, "locked": True} for k, n, t in FIXED), *money_sending.fields(db)]}

@SA.save("sending")
def save_sending(db: Session, a: M.User, v: dict) -> None:
    from . import money_sending
    money_sending.save_fields(db, {k: v[k] for k in v if k not in SENDING}); v = {k: x for k, x in v.items() if k in SENDING}
    if not v: return
    for k, x in v.items():
        name, _, kind, start = SENDING[k]
        if kind == "switch":
            if not isinstance(x, bool): raise HTTPException(422, f"{name}: on or off")
        elif x is None:
            if start is not None: raise HTTPException(422, f"{name}: a whole number")
        elif kind == "number":
            if isinstance(x, bool) or not isinstance(x, int) or not 0 <= x <= 60: raise HTTPException(422, f"{name}: 0 to 60 days")
        else: SM.whole(x, name)
    r = kv_lock(db, NS, SEND); r.value = {**(r.value or {}), **v}
