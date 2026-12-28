"""Food, Catering & Events (owner's last item, 28 Dec): caterers and event planners as one kind of provider on the shop's own rows, not a second shop.
A provider is a shop_stores row (kind catering or event_plan; opening, papers, state, plans and fees as every store), an event is a shop_bookings row (what "Catering: …", data.cater),
every amount the admin types is a shop_fee_rules row (dated, ended and written again, never changed), every time is shop_times. No table of its own, nothing hard-coded.
Owner 28 Dec 11:30: only LoopVib's own income (platform fee on both sides, booking fee, commission, subscriptions) goes to the company account; food, staff, travel, items and tips the
customer pays the provider directly, as Home Helper does. 12:00: event planners get the same whole flow, one kind field on the same rows and routes.
Everything OFF: catering (under shop + shopBookings) and six parts under it, admin + per person. Part 1 (this file): switches, the names the admin edits, the times, the fee kinds and
the price engine (pure: the same numbers in, the same lines out, so a frozen quote can be checked later). Part 2: catering_routes.py (providers, bookings, quotes, papers, admin)."""
from fastapi import HTTPException
from . import shop_admin as SA, shop_money as MO, shop_papers as PA, tax_rules as TX
from .config_resolver import BASE
from .feature_registry import META
from .shop_times import TIMES

PART = "catering"; PARTS = {"quotes": "cateringQuotes", "staff": "cateringStaff", "travel": "cateringTravel", "fees": "cateringFees", "plans": "cateringPlans", "pdfs": "cateringPdfs"}
KINDS = {"catering": "Catering", "event_plan": "Event Planners"}      # the store's kind: one field, the same rows and routes for both
TYPES = ("individual", "company", "event_caterer", "restaurant", "home_based", "event_planner")
GROUP = "Catering and events"; HOUR, MIN, DAY = 3_600_000, 60_000, 86_400_000
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("glow", "vibeloop5", "normal", ["shop", "shopBookings"]))
for _p in PARTS.values(): BASE["features"].setdefault(_p, False); META.setdefault(_p, ("glow", "vibeloop5", "normal", [PART]))
SA.PARTS.setdefault(PART, ("Food, Catering & Events", "Caterers and event planners take bookings for functions: menus, guest-count prices, staff, travel, quotes and papers. Fees are rules here.", GROUP))
SA.PARTS.setdefault(PARTS["quotes"], ("Catering quotes", "A customer asks for a quote, the provider sends it, either side asks for changes; every version is kept and providers are compared.", GROUP))
SA.PARTS.setdefault(PARTS["staff"], ("Catering staff", "Servers, chefs and supervisors at the provider's own hourly rates; LoopVib suggests how many from the guests, the provider confirms.", GROUP))
SA.PARTS.setdefault(PARTS["travel"], ("Catering travel", "Distance, per-km and vehicle charges, outstation days and stay, inside the admin's frame. An estimated distance is marked so.", GROUP))
SA.PARTS.setdefault(PARTS["fees"], ("Catering fees to LoopVib", "Booking fee, platform fee on each side, commission and registration fees go to the company account. Nothing until a rule has an amount.", GROUP))
SA.PARTS.setdefault(PARTS["plans"], ("Catering plans", "Monthly, six-month and yearly plans for providers, with what each plan allows; no plan renews by itself.", GROUP))
SA.PARTS.setdefault(PARTS["pdfs"], ("Catering papers", "Quotation, confirmation, pro forma, tax invoice, receipts, settlement, credit note and refund papers, numbered and never changed.", GROUP))
TIMES.update({"caterAheadH": (48, 1, 720, "hours", "Shortest notice for an event", GROUP), "caterUrgentH": (24, 1, 168, "hours", "An event is urgent when it begins within", GROUP),
              "caterMenuFinalH": (72, 1, 720, "hours", "The menu is final this long before", GROUP), "caterGuestsFinalH": (48, 1, 720, "hours", "The guest count is final this long before", GROUP),
              "caterAdvanceH": (24, 1, 168, "hours", "The advance is due within, after the provider's yes", GROUP), "caterFinalH": (24, 0, 720, "hours", "The balance is due this long before", GROUP),
              "caterPrepH": (12, 1, 168, "hours", "Preparation starts this long before serving", GROUP), "caterArriveMin": (90, 0, 600, "min", "The team arrives this long before serving", GROUP),
              "caterSetupMin": (15, 0, 600, "min", "Set-up is done this long before serving", GROUP), "caterCleanupMin": (60, 0, 600, "min", "Clean-up ends this long after serving", GROUP),
              "caterPerDay": (2, 1, 50, "count", "Events one provider takes on one day", GROUP), "caterQuoteH": (72, 1, 720, "hours", "A quote stays valid for", GROUP),
              "caterQuotesMost": (6, 1, 20, "count", "Quote versions in one booking", GROUP), "caterChatH": (72, 0, 720, "hours", "The chat stays open after the event", GROUP),
              "caterReviewD": (14, 1, 90, "days", "Days to write a review after the event", GROUP), "caterOutstationKm": (100, 10, 2000, "count", "Outstation begins beyond this many km", GROUP),
              "caterCancelAskH": (24, 0, 720, "hours", "The provider answers a cancellation request within", GROUP)})
# fees of the shop's one table: kind -> (plain name, who gets it). Nothing filled in = not charged. The provider's own prices are in its setup, not here
FEES = {"cater_adjust": ("Day or event price change", "provider"), "cater_extra_guest": ("Extra guests", "provider"), "cater_cancel": ("Called off", "provider"), "cater_advance": ("Advance", "provider"),
        "cater_travel": ("Travel", "provider"), "cater_vehicle": ("Vehicle", "provider"), "cater_outstation": ("Outstation day", "provider"), "cater_stay": ("Team stay", "provider"),
        "cater_equipment": ("Equipment", "provider"), "cater_setup": ("Set-up", "provider"), "cater_cleanup": ("Clean-up", "provider"), "cater_delivery": ("Delivery", "provider"),
        "cater_booking": ("Booking fee", "loopvib"), "cater_fee_buyer": ("LoopVib fee, customer side", "loopvib"), "cater_fee_store": ("LoopVib fee, provider side", "loopvib"), "cater_commission": ("Commission", "loopvib"),
        "cater_join_business": ("Business registration", "loopvib"), "cater_join_owner": ("Owner registration", "loopvib"), "cater_join_staff": ("Staff registration", "loopvib"), "cater_join_chef": ("Chef registration", "loopvib"),
        "cater_join_server": ("Server registration", "loopvib"), "cater_join_temp": ("Temporary staff registration", "loopvib"), "cater_renew": ("Yearly renewal", "loopvib"), "cater_verify": ("Verification", "loopvib")}
FRAMES = {"travel": "cater_travel", "vehicle": "cater_vehicle", "outstation": "cater_outstation", "stay": "cater_stay", "equipment": "cater_equipment", "setup": "cater_setup", "cleanup": "cater_cleanup", "delivery": "cater_delivery"}      # the admin's frame around a provider's own amount
OURS = ("cater_booking", "cater_fee_buyer", "cater_fee_store", "cater_commission")
MO.KINDS = (*MO.KINDS, *(k for k in FEES if k not in MO.KINDS)); PA.FEES.update({k: f"Catering: {n[0].lower() + n[1:] if not n.startswith('LoopVib') else n}" for k, (n, _) in FEES.items()})
TX.FEE_OF.update({k: "booking" for k in FEES if FEES[k][1] == "loopvib"})      # LoopVib's own GST rate for bookings applies to these, as to Home Helper's
# the lines of a price, in the order they are shown. info: shown, never added to a total (gst is inside the lines above; advance and balance split the total)
LINES = ("veg_food", "nonveg_food", "extra_items", "beverages", "live_counters", "slab_adjust", "extra_guests", "serving_staff", "chef_kitchen", "supervisor", "setup", "cleanup", "delivery", "travel", "vehicle", "outstation", "stay",
         "equipment", "decoration", "venue", "stage_sound", "photo_video", "makeup", "transport", "rituals", "entertainment", "special", "discount", "booking_fee", "fee_buyer", "fee_store", "commission", "gst", "advance", "balance", "refund")
NAMES = {"veg_food": "Vegetarian food", "nonveg_food": "Non-vegetarian food", "extra_items": "Extra items", "beverages": "Beverages", "live_counters": "Live counters", "slab_adjust": "Guest-count slab", "extra_guests": "Extra guests",
         "serving_staff": "Serving staff", "chef_kitchen": "Chef and kitchen", "supervisor": "Supervisor", "setup": "Set-up", "cleanup": "Clean-up", "delivery": "Delivery", "travel": "Travel", "vehicle": "Vehicle", "outstation": "Outstation day", "stay": "Team stay",
         "equipment": "Equipment", "decoration": "Decoration and flowers", "venue": "Venue", "stage_sound": "Stage, lights and sound", "photo_video": "Photo and video", "makeup": "Make-up", "transport": "Transport", "rituals": "Priest and rituals", "entertainment": "Music and anchor",
         "special": "Day or event price change", "discount": "Discount", "booking_fee": "Booking fee", "fee_buyer": "LoopVib fee", "fee_store": "LoopVib fee, provider side", "commission": "Commission", "gst": "GST", "advance": "Advance", "balance": "Balance", "refund": "Refund"}
INFO = ("gst", "advance", "balance", "refund")
GROUPS = {"beverages": "beverages", "live_counters": "live_counters", "equipment": "equipment", "setup": "setup", "cleanup": "cleanup", "delivery": "delivery", "decoration": "decoration", "flowers": "decoration", "venue": "venue", "stage": "stage_sound", "lighting": "stage_sound",
          "sound": "stage_sound", "photo": "photo_video", "video": "photo_video", "makeup": "makeup", "invitations": "extra_items", "transport": "transport", "priest": "rituals", "music": "entertainment", "anchor": "entertainment", "other": "extra_items"}      # an item of the provider's catalogue -> its line
PER = ("event", "unit", "hour", "guest")
ROLE_LINE = {"server": "serving_staff", "chef": "chef_kitchen", "head_chef": "chef_kitchen", "kitchen": "chef_kitchen", "supervisor": "supervisor", "manager": "supervisor", "setup": "setup", "cleanup": "cleanup", "delivery": "delivery"}
# what people can ask for: the admin adds, renames and switches off (KV catering/kinds, catering_routes). No price is written here
EVENTS = {"wedding": "Wedding", "engagement": "Engagement", "birthday": "Birthday", "corporate": "Office and corporate", "house": "House function", "religious": "Religious function", "party": "Party", "bulk": "Bulk food", "custom": "Custom"}
STYLES = {"delivery": "Delivery only", "buffet": "Buffet", "served": "Served at the table", "counters": "Live counters", "full": "Full service"}
DIETS = {"jain": "Jain", "vegan": "Vegan", "eggless": "Eggless", "nonuts": "No nuts", "nogluten": "No gluten", "mild": "Mild spice", "halal": "Halal"}
SERVICES = {"delivery": "Delivery", "setup": "Set-up", "serving": "Serving", "cleanup": "Clean-up", "counters": "Live counters", "equipment": "Equipment"}
ROLES = {"manager": "Manager", "head_chef": "Head chef", "chef": "Chef", "kitchen": "Kitchen helper", "server": "Server", "supervisor": "Supervisor", "delivery": "Delivery", "setup": "Set-up", "cleanup": "Clean-up"}
GALLERY = ("logo", "owner", "chefs", "team", "kitchen", "veg", "nonveg", "buffets", "events", "past"); ASPECTS = ("food", "taste", "quantity", "hygiene", "timeliness", "staff", "serving", "setup", "overall")
CUISINES = ("South Indian", "North Indian", "Chettinad", "Andhra", "Kerala", "Hyderabadi", "Bengali", "Gujarati", "Rajasthani", "Punjabi", "Chinese", "Continental", "Arabic", "Sweets and snacks")
SLABS = [[1, 25], [26, 50], [51, 100], [101, 200], [201, 500], [501, 1000], [1001, None]]      # the bands a provider prices; the admin changes the bands
STAFFING = {"buffet": {"server": 25, "chef": 100, "supervisor": 150}, "served": {"server": 15, "chef": 100, "supervisor": 100}, "counters": {"server": 30, "chef": 60, "supervisor": 150}, "full": {"server": 15, "chef": 80, "supervisor": 100, "setup": 100, "cleanup": 100}, "delivery": {"delivery": 200}}      # one of this role for every N guests
TIMES_KEYS = tuple(k for k in TIMES if k.startswith("cater"))
from . import shop_needs as _N  # noqa: E402
_N.START.setdefault("catering", {"papers": {"fssai": "optional", "gstin": "optional"}, "by": "raji", "closed": False}); _N.START.setdefault("event_plan", {"papers": {"gstin": "optional", "business_reg": "optional"}, "by": "raji", "closed": False})      # owner 28 Dec 13:55: nothing mandatory by default; the admin makes a paper needed per type on the paper rules desk
# owner 28 Dec 13:30: which checked papers a provider page shows (per module), and the admin-typed footer line under its own on/off. The papers themselves: the Trust vault + shop_needs; which are asked and needed: shop_paper_rules (who = kind:<store kind>)
LICENCES = {"catering": {"fssai": True, "gstin": True, "business_reg": False, "udyam": False}, "event_plan": {"gstin": True, "business_reg": True, "udyam": False}, "restaurant": {"fssai": True, "gstin": True}, "shop": {"fssai": True, "gstin": True}}
FOOTER = {m: {"text": "", "on": False} for m in LICENCES}
KINDS_BASE = {"licences": LICENCES, "footer": FOOTER, "events": EVENTS, "styles": STYLES, "diets": DIETS, "services": SERVICES, "roles": ROLES, "galleryKinds": list(GALLERY), "aspects": list(ASPECTS), "cuisines": list(CUISINES), "types": list(TYPES), "slabs": SLABS, "staffing": STAFFING, "kinds": KINDS}
# the admin's own keys on a fee rule of these kinds. guestSteps: commission by guest count; cancelSteps: what stays when called off, by hours before the event
_check_rule = MO.check_rule
def check_rule(r: dict) -> dict:
    r = _check_rule(r)
    if r.get("kind") in FEES:
        for key, a, b in (("guestSteps", "from", "Guests"), ("cancelSteps", "hoursBefore", "Hours before")):
            if (ss := r.get(key)) is not None:
                if not isinstance(ss, list) or not 0 < len(ss) <= 20: raise HTTPException(422, f"Give 1 to 20 steps of {b.lower()}")
                for x in ss:
                    if not isinstance(x, dict) or set(x) - {a, "bps", "amount"} or x.get(a) is None: raise HTTPException(422, f"A step is: {b.lower()}, then percent or amount")
                    MO.whole(x[a], b, 0, 1_000_000)
                    for k, nm, most in (("bps", "Percent", 10_000), ("amount", "Amount", MO.MOST)):
                        if x.get(k) is not None: MO.whole(x[k], nm, 0, most)
                if len({x[a] for x in ss}) != len(ss): raise HTTPException(422, "The same step is there twice")
    return r
MO.check_rule = check_rule


# ---------------------------------------------------------------- the price engine. Pure: setup (the provider's own page), need (what the customer asks), the admin's rules, the times
def _line(key: str, amount: int, basis: str, payer: str, to: str, tax: int = 0) -> dict:
    return {"key": key, "name": NAMES[key], "amount": amount, "basis": basis, "payer": payer, "to": to, "tax": tax, **({"info": True} if key in INFO else {})}

def rupees(p: int) -> str: return f"₹{p // 100:,}" if p % 100 == 0 else f"₹{p / 100:,.2f}"
def tax_in(amount: int, bps: int) -> int: return -MO.tax_in(-amount, bps) if amount < 0 else MO.tax_in(amount, bps)      # a discount or a cheaper slab carries its GST back too

def menu_of(setup: dict, need: dict) -> dict | None:
    """The menu or package asked for, or the provider's plain per-guest rates for a custom menu. None: no food (an event planner, or nothing asked)."""
    for key, where in (("menuId", "menus"), ("packageId", "packages")):
        if mid := need.get(key):
            m = next((x for x in setup.get(where) or [] if x.get("id") == mid), None)
            if not m: raise HTTPException(404, "That menu is not on this provider's page any more")
            return m
    if need.get("custom"):
        r = setup.get("rates") or {}
        if r.get("veg") is None and r.get("nonveg") is None: raise HTTPException(409, "This provider has no per-guest price for a custom menu. Ask for a quote")
        return {"id": "custom", "name": "Custom menu", "perGuest": {"veg": r.get("veg"), "nonveg": r.get("nonveg")}, "slabs": setup.get("slabs") or []}
    return None

def slab_of(m: dict, guests: int) -> dict | None: return next((s for s in m.get("slabs") or [] if (s.get("from") or 1) <= guests and (s.get("to") is None or guests <= s["to"])), None)

def _frame(rules: list[dict], kind: str, where: dict, at: int) -> tuple[dict | None, bool]:
    """The admin's frame around a provider's own amount: (rule, found). A rule that is OFF switches the line off there; no rule: the provider's own numbers alone."""
    ok = [r for r in rules if r["kind"] == kind and MO._live(r, at) and MO.fits(r.get("scope"), where) and MO.now_is(r, where, at)]
    r = max(ok, key=lambda r: (r.get("rank") or 0, sum(MO.WEIGHT[k] for k in r.get("scope") or {}), r.get("from", 0), str(r.get("id"))), default=None)
    return r, r is not None

def framed(rules: list[dict], kind: str, where: dict, at: int, own: dict, **on) -> int | None:
    """A provider's amount inside the admin's frame: the admin's numbers win where typed, the provider's fill the rest. None: switched off by the admin."""
    r, found = _frame(rules, kind, where, at)
    if found and r.get("on") is not True: return None
    merged = {"on": True, **{k: v for k, v in own.items() if v is not None}, **({k: v for k, v in r.items() if v is not None and k in MO.NUMBERS or k == "steps"} if r else {})}
    return MO.fee(merged, **on) if MO.is_set(merged) else 0

def guest_step(r: dict, guests: int) -> dict:
    """A commission by guest count: the step with the highest "from" the guests reach replaces the rule's percent or amount."""
    if not (ss := r.get("guestSteps")): return r
    s = max((x for x in ss if x["from"] <= guests), key=lambda x: x["from"], default=None)
    return {**r, "bps": s.get("bps"), "amount": s.get("amount")} if s else {**r, "bps": None, "amount": None}

def suggest(kinds: dict, style: str | None, guests: int) -> list[dict]:
    """How many of each role, from the guests and the style: a suggestion the provider confirms, never a charge by itself."""
    return [{"role": role, "count": -(-guests // per)} for role, per in ((kinds.get("staffing") or {}).get(style or "") or {}).items() if per]

def price(setup: dict, need: dict, rules: list[dict], where: dict, at: int, now: int, km: float | None = None, gst_bps: int | None = None, fixed: int | None = None, discount: int = 0, parts: dict | None = None,
          times: dict | None = None, kinds: dict | None = None, estimated: bool = True, offer: dict | None = None) -> dict:
    """Everything the customer pays, line by line, with who pays and who gets it. The customer pays the provider directly (total); LoopVib's own lines are fees (customer) and owed (provider).
    fixed: the guest count fixed at the deadline (more guests are extra, fewer are still paid). gst_bps: the provider's GST rate when it has a number, else None and it takes none. Never raises on money: on what is asked."""
    parts, times, kinds = parts or {}, times or {}, kinds or KINDS_BASE; g = need.get("guests") or {}; veg, nonveg = int(g.get("veg") or 0), int(g.get("nonveg") or 0); guests = veg + nonveg; lines: list[dict] = []; explain: list[str] = []
    if guests < 1: raise HTTPException(422, "How many guests?")
    gl = setup.get("guests") or {}; billed = max(guests, fixed or 0)
    if gl.get("least") and billed < gl["least"]: raise HTTPException(409, f"This provider takes at least {gl['least']} guests")
    if gl.get("most") and billed > gl["most"]: raise HTTPException(409, f"This provider takes up to {gl['most']} guests")
    to_p = lambda key, amount, basis: lines.append(_line(key, amount, basis, "customer", "provider")) if amount else None      # noqa: E731
    m = menu_of(setup, need); food = 0
    if m:
        pg = m.get("perGuest") or {}; s = slab_of(m, billed); bv, bn = pg.get("veg"), pg.get("nonveg")
        if veg and bv is None: raise HTTPException(422, f"{m['name']} has no vegetarian price")
        if nonveg and bn is None: raise HTTPException(422, f"{m['name']} is vegetarian only")
        fv, fn = veg * (bv or 0), nonveg * (bn or 0)
        if fixed and guests < fixed: fv, fn = ((veg + fixed - guests) * bv, fn) if bv is not None else (fv, (nonveg + fixed - guests) * (bn or 0)); explain.append(f"The count was fixed at {fixed} guests; {guests} are coming, {fixed} are paid")
        if fixed and guests > fixed: fv, fn = min(veg, fixed) * (bv or 0), max(0, fixed - min(veg, fixed)) * (bn or 0)
        to_p("veg_food", fv, f"{m['name']}: {rupees(bv or 0)} a guest × {fv // bv if bv else 0}"); to_p("nonveg_food", fn, f"{m['name']}: {rupees(bn or 0)} a guest × {fn // bn if bn else 0}")
        if s and (s.get("veg") is not None or s.get("nonveg") is not None):
            adj = (fv // bv if bv else 0) * ((s.get("veg") if s.get("veg") is not None else bv) - bv) if bv else 0; adj += (fn // bn if bn else 0) * ((s.get("nonveg") if s.get("nonveg") is not None else bn) - bn) if bn else 0
            if adj: lines.append(_line("slab_adjust", adj, f"{s.get('from') or 1}–{s['to'] if s.get('to') else 'more'} guests: the slab price instead of the plain one", "customer", "provider"))
        food = sum(l["amount"] for l in lines)
        if fixed and guests > fixed:
            extra = guests - fixed; per = (bn if nonveg > min(nonveg, max(0, fixed - veg)) else bv) or bv or bn or 0; r = MO.pick(rules, "cater_extra_guest", where, at); more = MO.fee(r, base=food, guests=extra) if r else 0
            to_p("extra_guests", extra * per + more, f"{extra} more than the {fixed} fixed: {rupees(per)} a guest" + (f" + {rupees(more)} extra-guest charge" if more else "")); food += extra * per + more
    cat = {x["id"]: x for x in setup.get("items") or [] if x.get("id")}; by_line: dict[str, list] = {}
    for it in need.get("items") or []:
        x = cat.get(it.get("id"))
        if not x: raise HTTPException(404, "That item is not on this provider's page any more")
        qty = int(it.get("qty") or 1); n = x["amount"] * (billed if x.get("per") == "guest" else qty); by_line.setdefault(GROUPS.get(x.get("group") or "other", "extra_items"), []).append((x["name"], n, qty, x.get("per")))
    for key, xs in by_line.items():
        n = sum(a for _, a, _, _ in xs); frame = FRAMES.get(key)
        if frame:
            r, found = _frame(rules, frame, where, at)
            if found and r.get("on") is not True: explain.append(f"{NAMES[key]} is switched off here"); continue
            if r and r.get("least") is not None: n = max(n, r["least"])
            if r and r.get("most") is not None: n = min(n, r["most"])
        to_p(key, n, "; ".join(f"{nm} × {q if p != 'guest' else billed}" for nm, _, q, p in xs))
    if xs := [(x.get("name") or "Extra", int(x.get("amount") or 0)) for x in need.get("extras") or [] if int(x.get("amount") or 0) > 0]:      # agreed between the two in a quote: named, never a bare number
        old = next((l for l in lines if l["key"] == "extra_items"), None); n = sum(a for _, a in xs); by = "; ".join(f"{nm} {rupees(a)}" for nm, a in xs)
        if old: old["amount"] += n; old["basis"] += "; " + by
        else: to_p("extra_items", n, by)
    chosen = []
    if parts.get("staff"):
        rates = setup.get("staffRates") or {}
        for st in need.get("staff") or []:
            role, count = st.get("role"), int(st.get("count") or 0); r = rates.get(role)
            if not count or role not in ROLE_LINE: continue
            if not r or r.get("perHour") is None: raise HTTPException(409, f"This provider has no rate for {(kinds.get('roles') or ROLES).get(role, role).lower()}s")
            hours = max(int(st.get("hours") or 0), int(r.get("minHours") or 0)) or int(r.get("minHours") or 1); over_after = r.get("overtimeAfterH"); normal = min(hours, over_after) if over_after else hours; over = hours - normal
            each = r["perHour"] * normal + MO.half_up(r["perHour"] * over * (10_000 + (r.get("overtimeBps") or 0)), 10_000) + (r.get("meals") or 0); n = count * each; chosen.append({"role": role, "count": count, "hours": hours, "amount": n})
            by = f"{count} × {hours} h × {rupees(r['perHour'])}" + (f", {over} h overtime" if over else "") + (f", meals {rupees(r['meals'])} each" if r.get("meals") else "")
            old = next((l for l in lines if l["key"] == ROLE_LINE[role]), None)
            if old: old["amount"] += n; old["basis"] += "; " + by
            else: to_p(ROLE_LINE[role], n, by)
    staff_heads = sum(c["count"] for c in chosen)
    if parts.get("travel") and km is not None:
        tr = setup.get("travel") or {}; metres = round(km * 1000); where_km = f"{km:g} km" + (", estimated from the map" if estimated else "")
        own = {"perKm": tr.get("perKm"), "freeMetres": (tr["freeKm"] * 1000) if tr.get("freeKm") is not None else None, "amount": tr.get("fixed")}
        if (n := framed(rules, "cater_travel", where, at, own, base=food, metres=metres)) is None: explain.append("Travel is switched off here")
        else: to_p("travel", n, where_km + (f", first {tr['freeKm']} km free" if tr.get("freeKm") else ""))
        if (n := framed(rules, "cater_vehicle", where, at, {"amount": tr.get("vehicle")}, base=food, metres=metres)) is not None: to_p("vehicle", n, "One vehicle, both ways")
        if km > (times.get("caterOutstationKm") or TIMES["caterOutstationKm"][0]):
            if (n := framed(rules, "cater_outstation", where, at, {"amount": tr.get("outstationPerDay")}, base=food, metres=metres)) is not None: to_p("outstation", n, f"Outstation: {where_km}, one day")
            if staff_heads and (n := framed(rules, "cater_stay", where, at, {"amount": tr.get("stayPerNight")}, base=food, metres=metres)) is not None: to_p("stay", n * staff_heads, f"{staff_heads} people, one night × {rupees(n)}")
    if (r := MO.pick(rules, "cater_adjust", where, at)) and (n := MO.fee(r, base=food, guests=billed)): lines.append(_line("special", n, r.get("name") or ("Percent of the food" if r.get("bps") else "For this day or event"), "customer", "provider"))
    if offer and offer.get("off"): discount += offer["off"]
    if discount: lines.append(_line("discount", -min(discount, sum(l["amount"] for l in lines)), (offer or {}).get("name") or "Agreed with the provider", "customer", "provider"))
    if gst_bps:
        for l in lines:
            if setup.get("gstOnTop"): l["tax"] = MO.half_up(l["amount"] * gst_bps, 10_000); l["amount"] += l["tax"]
            else: l["tax"] = tax_in(l["amount"], gst_bps)
    total = sum(l["amount"] for l in lines)
    if (least := setup.get("minValue")) and total < least: raise HTTPException(409, f"This provider's smallest order is {rupees(least)}")
    if parts.get("fees"):
        rules_ = [guest_step(r, billed) if r["kind"] == "cater_commission" else r for r in rules]
        for key, kind, payer in (("booking_fee", "cater_booking", "customer"), ("fee_buyer", "cater_fee_buyer", "customer"), ("fee_store", "cater_fee_store", "provider"), ("commission", "cater_commission", "provider")):
            if (l := MO.line(rules_, kind, where, at, base=total, guests=billed)) and l["gross"]: lines.append(_line(key, l["gross"], f"{l['bps'] / 100:g}% GST inside" if l["tax"] else "No GST", payer, "loopvib", l["tax"]))
    fees = sum(l["amount"] for l in lines if l["payer"] == "customer" and l["to"] == "loopvib"); owed = sum(l["amount"] for l in lines if l["payer"] == "provider")
    tax = sum(l["tax"] for l in lines); lines.append(_line("gst", tax, "Inside the lines above, counted once" if tax else "No GST was taken", "customer", "provider"))
    adv = MO.pick(rules, "cater_advance", where, at); first = min(total, MO.fee(adv, base=total, guests=billed)) if adv else 0
    lines.append(_line("advance", first, f"{adv['bps'] / 100:g}% of the total, due after the provider's yes" if adv and adv.get("bps") else "Due after the provider's yes" if first else "No advance", "customer", "provider"))
    lines.append(_line("balance", total - first, "Due before the event", "customer", "provider")); lines.append(_line("refund", 0, "Nothing to give back", "provider", "customer"))
    lines.sort(key=lambda l: LINES.index(l["key"]))
    return {"lines": lines, "total": total, "fees": fees, "owed": owed, "perGuest": MO.half_up(total, billed), "guests": {"veg": veg, "nonveg": nonveg, "billed": billed}, "advance": first, "balance": total - first, "km": km, "estimated": estimated and km is not None,
            "staff": {"suggested": suggest(kinds, need.get("style"), billed), "chosen": chosen}, "explain": explain, "deadlines": deadlines(times, need.get("at") or at, need.get("until") or at, now, None)}

def refund_for(total: int, paid: int, hours_before: float, rules: list[dict], where: dict, at: int) -> dict:
    """What goes back when the event is called off: what was paid, less the provider's cancellation charge from the admin's rule (by hours before, or one percent or amount). Never below zero, never above what was paid."""
    r = MO.pick(rules, "cater_cancel", where, at); fee = 0
    if r:
        if ss := r.get("cancelSteps"):
            s = min((x for x in ss if hours_before < x["hoursBefore"]), key=lambda x: x["hoursBefore"], default=None)      # the tightest step the time falls under
            fee = MO.fee({**r, "bps": s.get("bps"), "amount": s.get("amount")}, base=total) if s else 0
        else: fee = MO.fee(r, base=total)
    fee = min(fee, total, paid); return {"paid": paid, "keeps": fee, "back": paid - fee}

def deadlines(times: dict, at: int, until: int, now: int, yes_at: int | None) -> dict:
    """Every time of the event, from the admin's (or the provider's) times. ms. advanceBy counts from the provider's yes; before that, from now."""
    t = lambda name: times.get(name) if times.get(name) is not None else TIMES[name][0]      # noqa: E731
    return {"menuFinal": at - t("caterMenuFinalH") * HOUR, "guestsFinal": at - t("caterGuestsFinalH") * HOUR, "advanceBy": (yes_at or now) + t("caterAdvanceH") * HOUR, "finalBy": at - t("caterFinalH") * HOUR, "prepStart": at - t("caterPrepH") * HOUR,
            "arrive": at - t("caterArriveMin") * MIN, "setupDone": at - t("caterSetupMin") * MIN, "serveFrom": at, "serveTo": until, "cleanupBy": until + t("caterCleanupMin") * MIN, "urgent": at - now < t("caterUrgentH") * HOUR}

def lead_ok(times: dict, at: int, now: int, urgent_ok: bool = False) -> None:
    """The shortest notice: a provider (or the admin for it) may take urgent events; else 409 with the earliest time."""
    least = (times.get("caterAheadH") if times.get("caterAheadH") is not None else TIMES["caterAheadH"][0]) * HOUR
    if at - now < least and not urgent_ok: raise HTTPException(409, f"This provider needs {least // HOUR} hours' notice")
