"""RAJI 1.0 help for Food & Catering and event planners (owner 28 Dec, the last item of the final list; requirement 21 of .coord/CATERING_28DEC.md).
The pattern of home_services.raji: fixed rules over the words, real rows from the server, buttons to the pages, and RAJI never books, confirms, pays or
refunds anything: the person does every step on the page. features.rajiCatering, OFF; it speaks only while the shop and the catering part are on for
this person (feature_center.may). Real data only: counts of open providers, the person's own bookings and quotes, the provider's own setup. A quantity
or staff number is always said as an estimate; the real price is the provider's quote on the page. Numbers come from the catering engine (catering.py,
vibeloop5) where it is there: suggest() for staff, deadlines() for prep time; without it RAJI says that part is not set up yet instead of guessing."""
import re
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("rajiCatering", False); META["rajiCatering"] = ("shop", "vibeloop10", "medium", ["shop"])
KINDS = ("catering", "event_plan"); LIVE = ("asked", "quoteNeed", "quoteSent", "approval", "pay", "paying", "paid", "prep", "ready", "started")
QUOTES = ("quoteSent", "approval")
NAMES = {"catering": "caterer", "event_plan": "event planner"}
ESTIMATES = {"rice": (150, "g"), "biryani": (250, "g"), "curry": (150, "g"), "gravy": (150, "g"), "sambar": (120, "g"), "rasam": (100, "g"), "dal": (100, "g"), "chicken": (180, "g"), "mutton": (150, "g"), "fish": (150, "g"), "paneer": (100, "g"),
             "vegetables": (120, "g"), "salad": (60, "g"), "curd": (80, "g"), "roti": (2, "pieces"), "chapati": (2, "pieces"), "idli": (3, "pieces"), "dosa": (2, "pieces"), "sweets": (2, "pieces"), "sweet": (2, "pieces"), "water": (1, "bottle"), "tea": (1, "cup"), "coffee": (1, "cup")}
GUESTS = re.compile(r"(\d{1,5})\s*(?:guests?|people|persons?|pax|log|per|பேர்|लोग)", re.I)
NEVER = "I never book, confirm, pay or refund anything: you do that on the page, and the price you see there is the provider's own."

def _may(db: Session, u: M.User) -> bool:
    from .feature_center import may
    return may(db, u, "shop") and may(db, u, "catering") and may(db, u, "rajiCatering")

def _engine():
    try:
        from . import catering as C; return C
    except ImportError: return None

def _estimates(db: Session, u: M.User) -> dict:
    from .user_app import setting
    try: v = setting(db, "catering.estimates", u)      # the admin's own grams a guest, once that key is in the config (catering.py); else the plain table here
    except KeyError: v = None
    return {**ESTIMATES, **{k: (int(x[0]), str(x[1])) for k, x in (v or {}).items() if isinstance(x, (list, tuple)) and len(x) == 2}} if isinstance(v, dict) else ESTIMATES

def _open(db: Session, kind: str | None = None) -> int:
    from sqlalchemy import func
    return int(db.scalar(select(func.count(S.ShopStore.id)).where(S.ShopStore.state == "open", S.ShopStore.kind.in_([kind] if kind else list(KINDS)))) or 0)

def _mine(db: Session, u: M.User) -> list:
    return list(db.scalars(select(S.ShopBooking).join(S.ShopStore, S.ShopStore.id == S.ShopBooking.store_id).where(S.ShopBooking.user_id == u.id, S.ShopStore.kind.in_(list(KINDS))).order_by(S.ShopBooking.from_at.desc()).limit(12)))

def _own(db: Session, u: M.User):
    return db.scalar(select(S.ShopStore).where(S.ShopStore.owner_id == u.id, S.ShopStore.kind.in_(list(KINDS))).order_by(S.ShopStore.at.desc()).limit(1))

def _cater(b) -> dict: return ((getattr(b, "data", None) or {}).get("cater") or {}) if b is not None else {}
def _store_name(db: Session, b) -> str: s = db.get(S.ShopStore, b.store_id); return s.name if s else "the provider"

def raji(db: Session, u: M.User, t: str) -> dict | None:
    from .shop_help import has, row, rupees, when
    t = " ".join(t.lower().split())
    about = has(t, "cater", "caterer", "catering", "event planner", "event planning", "planner", "wedding food", "party food", "buffet", "food for", "feast", "sapadu", "khana for", "விருந்து", "शादी का खाना")
    if not about or not _may(db, u): return None
    kind = "event_plan" if has(t, "planner", "planning", "decor", "stage") and not has(t, "cater") else "catering"; C = _engine(); g = GUESTS.search(t); guests = int(g.group(1)) if g else None

    # ---- the provider's own side: profile, registration, menus, slabs, pricing, staff, quotes
    mine = _own(db, u)
    if has(t, "register", "registration", "list my", "become a", "set up my", "setup my", "my catering", "my menus", "my menu", "slab", "my prices", "my pricing", "staff rate", "my quotes", "my enquiries") and (mine or has(t, "register", "registration", "become a", "list my")):
        if not mine: return {"say": f"To be a {NAMES[kind]} on LoopVib you open a store of that kind, add your papers and send it; our people look at it before it opens. Then the menus, packages, guest slabs, per-guest prices, staff rates and travel area are yours to fill. " + NEVER, "rows": [row("Set up", "Catering or event planning", "CateringSetup", kind=kind)]}
        waits = [x for x, ok in (("papers", mine.sent_at), ("an open state", mine.state == "open"), ("menus or packages", (mine.settings or {}).get("cater", {}).get("menus") or (mine.settings or {}).get("cater", {}).get("packages")), ("per-guest prices", (mine.settings or {}).get("cater", {}).get("rates"))) if not ok]
        state = {"draft": "not sent yet", "sent": "under review", "open": "open", "refused": "sent back with a reason", "paused": "paused"}.get(mine.state, mine.state)
        say = f"{mine.name} is {state}." + (f" Still to fill: {', '.join(waits)}." if waits else " Your profile is complete as far as the server can see.") + " Quotes you send and the enquiries waiting are on your desk. " + NEVER
        return {"say": say, "rows": [row("My setup", mine.name, "CateringSetup", id=mine.id), row("Catering desk", "Enquiries, quotes, bookings", "CateringDesk", id=mine.id)]}

    # ---- compare quotes
    if has(t, "compare", "which quote", "best quote", "cheaper quote", "quotes"):
        qs = [b for b in _mine(db, u) if b.state in QUOTES]
        if not qs: return {"say": "You have no quote to compare yet. Ask two or three providers for a quote from their page; when they answer, I can put them side by side. " + NEVER, "rows": [row("Find providers", "", "CateringFind", kind="catering")]}
        return {"say": f"You have {len(qs)} quote{'s' if len(qs) > 1 else ''} to compare: " + "; ".join(f"{_store_name(db, b)} {rupees(int(_cater(b).get('price', {}).get('total') or 0)) if _cater(b).get('price') else '(price on the page)'}" for b in qs[:4]) + ". The comparison shows the total, the per-guest price, what is included, delivery and the cancel terms. You accept one yourself on its page.",
                "rows": [row("Compare", f"{len(qs)} quotes", "CateringCompare", ids=[b.id for b in qs[:6]])]}

    # ---- fees, advance, payment terms, receipts, GST
    if has(t, "fee", "fees", "commission", "advance", "payment terms", "how do i pay", "pay the caterer", "when do i pay", "balance", "receipt", "invoice", "bill", "gst"):
        bs = [b for b in _mine(db, u) if b.state in LIVE]; b = bs[0] if bs else None; p = _cater(b).get("price") if b else None
        if has(t, "gst") and mine: return {"say": "Your GST number and the GST on each line go in your store's papers and price settings; the quotation, invoice and receipts show them. " + NEVER, "rows": [row("My setup", mine.name, "CateringSetup", id=mine.id)]}
        say = "You pay the provider directly for the food, staff and travel. LoopVib's own charge is only what the price page lists as a booking or platform fee, before you accept. The advance and the balance are on the quote, with their due dates."
        if p: say = f"For {_store_name(db, b)}: total {rupees(int(p.get('total') or 0))} to the provider" + (f", LoopVib fee {rupees(int(p.get('fees') or 0))}" if p.get("fees") else "") + (f", advance {rupees(int(p.get('advance') or 0))}, balance {rupees(int(p.get('balance') or 0))}" if p.get("advance") is not None else "") + ". " + ("It is an estimate until the provider's quote." if p.get("estimated") else "")
        if has(t, "receipt", "invoice", "bill") and b: say += " The quotation, confirmation, invoice and receipts are papers of the booking; save or share them from there."
        return {"say": say.strip() + " " + NEVER, "rows": [row("Open the booking", b.what, "CateringBooking", id=b.id)] if b else [row("Find providers", "", "CateringFind", kind="catering")]}

    # ---- track a booking, support
    if has(t, "my booking", "where is my", "status", "track", "what happened", "confirmed", "support", "problem", "complain", "help with my") and (bs := [b for b in _mine(db, u) if b.state in LIVE or has(t, "what happened")]):
        b = bs[0]; words = {"asked": "sent, waiting for the provider", "quoteNeed": "waiting for the provider's quote", "quoteSent": "the quote is in; you accept or change it", "approval": "waiting for your yes", "pay": "waiting for your advance", "paying": "you said paid; the provider confirms", "paid": "paid and confirmed", "prep": "being prepared", "ready": "ready", "started": "under way", "done": "done", "cancelled": "cancelled"}
        return {"say": f"{b.what} with {_store_name(db, b)}: {when(b.from_at)}, {words.get(b.state, b.state)}. Questions about it go to the provider in the booking's chat; our people can look at it from there. " + NEVER, "rows": [row("Open the booking", b.what, "CateringBooking", id=b.id)]}

    # ---- staff needs, prep time
    if has(t, "staff", "servers", "waiters", "service boys", "how many people to serve", "chefs"):
        if C and hasattr(C, "suggest") and guests:
            try:
                kinds = C.KINDS_BASE if hasattr(C, "KINDS_BASE") else {}; style = next((s for s in ("buffet", "sitdown", "sit-down", "live", "plated", "banana leaf", "ilai") if s in t), "buffet"); got = C.suggest(kinds, style, guests)
                return {"say": f"An estimate for {guests} guests, {style} style: " + ", ".join(f"{v} {k}" for k, v in (got.items() if isinstance(got, dict) else got)) + ". The provider's quote has the real number and rate. " + NEVER, "rows": [row("Find providers", "", "CateringFind", kind="catering")]}
            except Exception: pass
        return {"say": ("Tell me the number of guests and the style (buffet or sit-down) and I give an estimate." if not guests else "The staff estimate is not set up on this server yet; the provider's quote lists the staff and their rates.") + " " + NEVER, "rows": [row("Find providers", "", "CateringFind", kind="catering")]}
    if has(t, "prep time", "how early", "how many days before", "lead time", "when should i book", "deadline"):
        if C and hasattr(C, "deadlines") and guests:
            try: d = C.deadlines(guests=guests); return {"say": "An estimate: " + "; ".join(f"{k}: {v}" for k, v in (d.items() if isinstance(d, dict) else d)) + ". Each provider sets its own days ahead; the page shows them. " + NEVER, "rows": [row("Find providers", "", "CateringFind", kind="catering")]}
            except Exception: pass
        return {"say": "Each provider sets how many days ahead it takes bookings and shows its free days on its page. For big events most ask for a week or more. " + NEVER, "rows": [row("Find providers", "", "CateringFind", kind="catering")]}

    # ---- quantity estimates (labelled), veg and non-veg
    if guests and has(t, "how much", "quantity", "kg", "kilo", "enough", "evlo", "kitna"):
        est = _estimates(db, u); picks = [k for k in est if re.search(rf"\b{k}", t)] or ["rice", "curry", "vegetables", "curd", "sweets", "water"]
        parts = []
        for k in picks[:6]:
            n, unit = est[k]; total = n * guests
            parts.append(f"{k}: about {total / 1000:g} kg" if unit == "g" else f"{k}: about {total} {unit}")
        return {"say": f"An estimate for {guests} guests, not a quote: " + "; ".join(parts) + ". Caterers add 10 to 15 percent for second helpings, and their quote is per guest, so the quantity is theirs to get right. " + NEVER, "rows": [row("Find providers", "", "CateringFind", kind="catering")]}
    if has(t, "veg or non", "veg and non", "non-veg", "nonveg", "non veg", "pure veg", "jain", "halal"):
        return {"say": "Each provider says if it does veg, non-veg or both, and Jain or halal needs, on its page; you choose the count of veg and non-veg guests when you ask for a price. " + NEVER, "rows": [row("Find providers", "Filter by veg, non-veg, diet", "CateringFind", kind="catering", veg="veg" if has(t, "pure veg", "jain") else "mixed")]}

    # ---- find providers and planners, packages
    n = _open(db, kind); other = _open(db, "event_plan" if kind == "catering" else "catering"); name = NAMES[kind]
    if not n and not other: return {"say": f"No {name} is open on LoopVib yet. When one is, I can show it here, and you compare and book on the page yourself. " + NEVER, "rows": [row("Food & Catering", "", "CateringHome")]}
    say = f"{n} {name}{'s are' if n != 1 else ' is'} open on LoopVib" + (f", and {other} {NAMES['event_plan' if kind == 'catering' else 'catering']}{'s' if other != 1 else ''}" if other else "") + "."
    if guests: say += f" Filter for {guests} guests and your day; the price page gives the per-guest and total price before you ask."
    if has(t, "package", "packages", "menu", "menus"): say += " Every provider lists menus and packages with what is included, per guest, and slabs by guest count."
    return {"say": say + " You choose, look at the quote and book yourself. " + NEVER, "rows": [row("Find " + ("event planners" if kind == "event_plan" else "caterers"), "Near you, by day and guests", "CateringFind", kind=kind, **({"guests": guests} if guests else {}))]}
