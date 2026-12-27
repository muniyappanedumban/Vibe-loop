"""Bills, credit notes and reports of the shop, made from what shop_money.quote() and refund() gave. Plain functions: nothing is saved, sent or charged here.

  bills()        one bill from each seller: the store for its products and packing (and delivery when it brings them itself), LoopVib for its fee and for delivery it does.
                 "Tax invoice" only with the seller's GST number and a number from its series. A store without a GST number gives a "Bill" that shows no GST.
  credit_note()  for a refund, against one bill: every rate and each half of the GST adds up to the bill when everything came back.
  table()        a report: its columns, rows and total, the same for the screen, PDF, Excel and CSV. What stores sold is never added to what LoopVib earned."""
import datetime as dt
from fastapi import HTTPException
from . import csv_safe
from .shop_money import HOME, by_state, by_us, used_offers, who_gives

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NAMES = {"packing": "Packing", "pickup": "Collecting at the store", "delivery": "Delivery", "courier": "Courier", "buyer_fee": "LoopVib fee", "night": "Night", "festival": "Festival", "weather": "Weather", "demand": "Many orders", "convenience": "Convenience fee", "cancel_fee": "Cancellation fee"}
FEES = {**NAMES, "first": "First payment", "checking": "Checking the papers", "opening": "Opening", "plan": "Plan", "self_delivery": "Own delivery", "sale_fee": "Fee on sales", "quick_cost": "Quick delivery, paid by the store", "extra_most": "Most for night, festival, weather and demand together", "limits": "Order limits", "late_renewal": "Late renewal", "post_fee": "Product in a post", "first_place": "Shown first", "banner": "Banner", "lift_person": "Lift: what a person pays LoopVib", "lift_driver": "Lift: what a driver pays after each order", "lift_open": "Lift: opening a vehicle, once", "driver_pay": "What a delivery person gets for one delivery"}

def day_of(ms: int) -> str: return dt.datetime.fromtimestamp(ms / 1000, IST).strftime("%d %b %Y")

def rupees(n: int | None) -> str: return "" if n is None else f"{'-' if n < 0 else ''}{abs(n) // 100}.{abs(n) % 100:02d}"

# ---- bills ----
def _taxes(rows: list[dict], seller: str, buyer: str, before: list[dict] = (), us: str = "") -> list[dict]:
    """GST by rate. before: the same of earlier credit notes, so the two halves never drift by a paisa. us: the state of LoopVib, for the lines whose GST it pays itself: a row of their own."""
    out = []
    for bps, who in sorted({(r["bps"], r.get("taxBy") or "") for r in rows if r["bps"]}):      # also when the tax rounds to nothing: its "before GST" still counts
        mine = [r for r in rows if r["bps"] == bps and (r.get("taxBy") or "") == who]; tax = sum(r["tax"] for r in mine); had = [x for x in before if x["bps"] == bps and (x.get("taxBy") or "") == who]; got = sum(x["tax"] for x in had); now = by_state(got + tax, us or seller if who else seller, buyer)
        out.append({"bps": bps, "taxable": sum(r["gross"] - r["tax"] for r in mine), "tax": tax, **{k: v - sum(x[k] for x in had) for k, v in now.items()}, **({"taxBy": who} if who else {})})
    return out

def _paper(kind: str, seller: dict, buyer: dict, number: str | None, at: int, rows: list[dict], test: bool, **more) -> dict:
    """seller: {name, address, gstin?, state}; buyer: {name, address, gstin?, state}. state: the two digits GST uses."""
    g = seller.get("gstin"); tax = sum(r["tax"] for r in rows)
    payer = more.get("taxPaidBy") or {}; us = (payer.get("gstin") or payer.get("state") or "")[:2]
    if sum(r["tax"] for r in rows if not by_us(r)) and not g: raise HTTPException(409, "This seller has no GST number, so its bill can't have GST on it")
    s = (g or seller.get("state") or "")[:2]; place = (buyer.get("gstin") or buyer.get("state") or s)[:2]
    return {"kind": kind, "number": number, "at": at, "test": test, "seller": seller, "buyer": buyer, "placeOfSupply": place if g or any(by_us(r) and r["bps"] for r in rows) else "", "rows": rows,
            "taxes": _taxes(rows, s, place, more.pop("_before", ()), us), "total": sum(r["gross"] for r in rows), "tax": tax, **more}

def _title(seller: dict, number: str | None, tax: int) -> str:
    if not seller.get("gstin"): return "Bill"
    return ("Tax invoice" if tax else "Bill of supply") if number else "Receipt with tax details"

def _row(l: dict) -> dict: return {"id": l["kind"], "name": l.get("name") or NAMES[l["kind"]], "hsn": "", "qty": 1, "full": l.get("full", l["gross"]), "off": l.get("full", l["gross"]) - l["gross"], "gross": l["gross"], "tax": l["tax"], "bps": l["bps"], **({"taxBy": l["taxBy"]} if by_us(l) else {})}

def bills(q: dict, order: str, at: int, sellers: dict[str, dict], buyer: dict, numbers: dict[str, str] | None = None, test: bool = False) -> list[dict]:
    """sellers and numbers: by store, and "loopvib" for our own. Ask when the order is made; the answer is kept, so an old bill never changes."""
    numbers = numbers or {}; ours: list[dict] = []; out = []
    def add(who: str, rows: list[dict], part: int | None):
        if who not in sellers: raise HTTPException(409, "The seller's details are missing")
        payer = sellers.get("loopvib") if who != "loopvib" and any(by_us(r) for r in rows) else None
        out.append(_paper("bill", sellers[who], buyer, numbers.get(who), at, rows, test, who=who, order=order, part=part, **({"taxPaidBy": {k: payer.get(k) for k in ("name", "gstin", "state")}} if payer else {})))
        own = sum(r["tax"] for r in rows if not by_us(r)) if payer else out[-1]["tax"]; out[-1]["title"] = "Bill" if payer and not own else _title(sellers[who], numbers.get(who), own)
        out[-1]["noReturn"] = [i["name"] for p in q["parts"] if p["store"] == who for i in p["items"] if i["noReturn"]]
    for n, p in enumerate(q["parts"], 1):
        rows = [{"id": i["id"], "name": i["name"], "hsn": i["hsn"], "qty": i["qty"], "full": i["full"], "off": i["full"] - i["pay"], "gross": i["pay"], "tax": i["tax"], "bps": i["bps"], **({"taxBy": i["taxBy"]} if by_us(i) else {})} for i in p["items"]]
        for l in p["extra"]:
            if not l["gross"] and not l.get("full"): continue
            if l["kind"] in HOME or p["selfDelivery"]: rows.append(_row(l))
            else: ours.append({**_row(l), "id": f"{l['kind']}:{p['store']}"})
        add(p["store"], rows, n)
        if p.get("offer2"): out[-1]["offers"] = [{"name": o["name"], "off": o["off"], "who": who_gives(o, sellers[p["store"]]["name"], lambda n: f"Rs {rupees(n)}")} for o in used_offers(p)]      # two on one bill: which, how much, who pays it
    if q["buyerFee"] and q["buyerFee"]["gross"]: ours += [_row(l) for l in q["buyerFee"].get("lines") or [q["buyerFee"]]]
    if ours: add("loopvib", ours, None)
    return out

def credit_note(bill: dict, back: dict, at: int, number: str | None, reason: str, earlier: list[dict] = ()) -> dict | None:
    """back: refund()'s answer for the part this bill belongs to. Only what is on this bill; None when nothing of it is. earlier: this bill's other notes, oldest first."""
    if bill["kind"] != "bill": raise HTTPException(409, "A credit note is made against a bill")
    if len(reason.strip()) < 3: raise HTTPException(422, "Say why")
    on = {r["id"]: r for r in bill["rows"]}; extra = lambda k: k if k in on else f"{k}:{back.get('store')}"
    rows = [{**on[l["id"]], "qty": l["qty"], "full": l["gross"] + l["off"], "off": l["off"], "gross": l["gross"], "tax": l["tax"] if on[l["id"]]["bps"] else 0} for l in back["lines"] if l["id"] in on]
    rows += [{**on[i], "full": l["gross"], "off": 0, "gross": l["gross"], "tax": l["tax"] if on[i]["bps"] else 0} for l in back["extra"] if (i := extra(l["kind"])) in on]
    if not rows: return None
    for r in rows:
        if r["gross"] + sum(x["gross"] for n in earlier for x in n["rows"] if x["id"] == r["id"]) > on[r["id"]]["gross"]: raise HTTPException(409, "More than is on the bill")
    real = bool(number and bill["number"] and bill["seller"].get("gstin")); c = _paper("credit", bill["seller"], bill["buyer"], number if real else None, at, rows, bill["test"], who=bill["who"], order=bill["order"], part=bill["part"],
                                                                                      against=bill["number"] or bill.get("storeNo") or bill["order"], reason=reason.strip()[:300], _before=[t for n in earlier for t in n["taxes"]], **({"taxPaidBy": bill["taxPaidBy"]} if bill.get("taxPaidBy") else {}))
    return {**c, "title": "Credit note" if real else "Money back receipt"}

def words(d: dict) -> list[str]:
    """The small lines under the sums, in plain words."""
    out = [f"LoopVib's fees of {d['order']}" if d.get("month") else f"Order {d['order']}" + (f", part {d['part']}" if d.get("part") else "")]
    if d["kind"] == "credit": out += [f"For {d['against']}. Why: {d['reason']}", "Less: our fee on what went back to buyers." if d.get("month") else "Less: what went back to the buyer."]
    if (t := d.get("taxPaidBy")): out.append("GST on the lines of this paper that " + f"{t.get('name') or 'LoopVib'} pays to the government itself: Rs {rupees(sum(x['tax'] for x in d['taxes'] if x.get('taxBy')))}" + (f". GST number {t['gstin']}." if t.get("gstin") else "."))
    elif d["kind"] != "credit" and not d["seller"].get("gstin"): out.append("This seller has no GST number. No GST was taken.")
    out += [f"Offer {o['name']}: Rs {rupees(o['off'])} less, {o['who']}." for o in d.get("offers") or []]
    if d.get("noReturn"): out.append("No return, unless it came damaged, wrong, spoilt or not at all: " + ", ".join(d["noReturn"]))
    return [*out, "TEST: no real payment."] if d["test"] else out

# ---- reports ----
def period(kind: str, day: str, to: str | None = None) -> tuple[int, int]:
    """(start, end) in ms for day, week (from Monday), month, year, gstyear (from April) or dates (both days inside), India time. end is not inside."""
    try: d = dt.date.fromisoformat(day); e = dt.date.fromisoformat(to) if to else d
    except ValueError: raise HTTPException(422, "Give the day as 2026-12-16")
    if kind == "day": a, b = d, d + dt.timedelta(1)
    elif kind == "week": a = d - dt.timedelta(d.weekday()); b = a + dt.timedelta(7)
    elif kind == "month": a = d.replace(day=1); b = (a + dt.timedelta(32)).replace(day=1)
    elif kind == "year": a = d.replace(month=1, day=1); b = a.replace(year=a.year + 1)
    elif kind == "gstyear": a = dt.date(d.year - (d.month < 4), 4, 1); b = a.replace(year=a.year + 1)
    elif kind == "dates" and to and d <= e and (e - d).days <= 1100: a, b = d, e + dt.timedelta(1)
    else: raise HTTPException(422, "Choose day, week, month, year or your own dates (up to 3 years)")
    ms = lambda x: int(dt.datetime(x.year, x.month, x.day, tzinfo=IST).timestamp() * 1000)
    return ms(a), ms(b)

_W, _D, _O, _S = ("at", "When", "time"), ("driver", "Driver", "text"), ("order", "Order", "text"), ("store", "Store", "text")
_F, _T = ("fee", "Our fee", "money"), ("feeTax", "GST on our fee", "money")
REPORTS: dict[str, tuple[str, list[tuple[str, str, str]]]] = {
    "services": ("By service", [("service", "Service", "text"), ("sold", "Sold by others", "money"), _F, _T, ("back", "Money back", "money"), ("cost", "Our cost", "money"), ("left", "Left for us", "money")]),
    "collected": ("Payments collected", [_W, _O, _S, ("goods", "Products", "money"), ("delivery", "Delivery", "money"), ("packing", "Packing", "money"), ("buyerFee", "LoopVib fee", "money"), ("total", "Paid", "money"), ("paidBy", "Paid by", "text"), ("state", "State", "text")]),
    "store_sales": ("What stores sold", [_S, ("city", "City", "text"), ("orders", "Orders", "count"), ("sold", "Sold", "money"), ("back", "Money back", "money"), ("net", "Sold, less money back", "money")]),
    "store_fees": ("Fees on sales", [_S, ("sold", "Sold", "money"), _F, _T]),
    "to_stores": ("Money to stores", [_W, _O, _S, ("sold", "Sold", "money"), ("packing", "Packing", "money"), ("delivery", "Delivery", "money"), ("storePays", "Quick delivery the store paid", "money"), _F, ("tcs", "TCS", "money"), ("tds", "TDS", "money"), ("gstByUs", "GST LoopVib pays itself", "money"), ("tookCash", "Cash the store took", "money"), ("toStore", "To the store", "money"), ("comes", "Comes on", "time"), ("state", "State", "text"), ("reference", "Reference", "text")]),
    "driver_earnings": ("What drivers earned", [_D, ("vehicle", "Vehicle", "text"), ("jobs", "Jobs", "count"), ("earned", "Earned", "money"), ("tips", "Tips", "money"), ("cash", "Cash still with the driver", "money")]),
    "to_drivers": ("Money to drivers", [_W, _D, ("job", "Job", "text"), ("earned", "Earned", "money"), ("comes", "Comes on", "time"), ("state", "State", "text"), ("reference", "Reference", "text")]),
    "driver_deductions": ("Taken from drivers", [_W, _D, ("why", "Why", "text"), ("amount", "Amount", "money"), ("decidedBy", "Decided by", "text"), ("givenBack", "Given back", "money")]),
    "opening": ("Opening amounts", [_W, ("who", "Who", "text"), ("what", "What", "text"), ("amount", "Paid", "money"), ("tax", "GST inside", "money"), ("back", "Given back", "money")]),
    "plans": ("Plans", [_W, ("who", "Who", "text"), ("plan", "Plan", "text"), ("until", "Until", "time"), ("amount", "Paid", "money"), ("tax", "GST inside", "money")]),
    "delivery": ("Delivery", [("city", "City", "text"), ("service", "How", "text"), ("jobs", "Jobs", "count"), ("amount", "Paid by buyers", "money"), ("stores", "Paid by stores", "money"), ("toDriver", "To drivers", "money"), ("left", "Left for us", "money")]),
    "pickups": ("Collected at the store", [("day", "Day", "text"), _S, ("orders", "Orders to collect", "count"), ("collected", "Collected", "count"), ("missed", "Ready, never collected", "count"), ("waited", "Minutes they waited after ready, about", "text"), ("amount", "Paid for collecting", "money")]),
    "courier": ("Parcels", [_W, _O, ("courier", "Courier", "text"), ("amount", "Paid by buyers", "money"), ("cost", "To the courier", "money"), ("left", "Left for us", "money")]),
    "printing": ("Xerox and printing", [_S, ("pages", "Pages", "count"), ("sold", "Sold", "money"), _F, _T]),
    "lift_driver": ("My lifts", [_W, ("number", "Lift", "text"), ("km", "Km", "count"), ("fare", "Fare, to you", "money"), ("driverFee", "LoopVib fee", "money"), ("driverGst", "GST inside the fee", "money"), ("tip", "Thank-you, to you", "money")]),
    "lifts": ("Lifts", [_W, ("number", "Lift", "text"), ("service", "Kind", "text"), ("city", "Place", "text"), ("fare", "Fare, to the driver (not ours)", "money"), ("personFee", "Person's fee", "money"), ("personGst", "GST inside the person's fee", "money"), ("driverFee", "Driver's fee", "money"), ("driverGst", "GST inside the driver's fee", "money"), ("tip", "Thank-you, to the driver (not ours)", "money")]),
    "rides": ("Rides", [("city", "City", "text"), ("opened", "NXA Ride opened", "count")]),
    "gst": ("GST", [("paper", "Bill or credit note", "text"), _W, ("gstin", "Buyer's GST number", "text"), ("place", "Place of supply", "text"), ("rate", "Rate", "rate"), ("taxable", "Before GST", "money"), ("cgst", "CGST", "money"), ("sgst", "SGST", "money"), ("igst", "IGST", "money")]),
    "money_back": ("Money back", [_W, _O, _S, ("why", "Why", "text"), ("amount", "Amount", "money"), ("tax", "GST inside", "money"), ("paidBy", "Who bears it", "text"), ("state", "State", "text")]),
    "cash_book": ("Cash book", [_W, ("what", "What", "text"), ("who", "Who", "text"), ("in", "Cash in", "money"), ("out", "Cash out", "money")])}

def by_service(recs: list[dict]) -> list[dict]:
    """One row for each service. recs: {service, sold?, fee, feeTax, back?, cost?}; fee is without GST. Left for us = our fees less our cost: never what others sold."""
    out: dict[str, dict] = {}
    for x in recs:
        r = out.setdefault(x["service"], {"service": x["service"], "sold": None, "fee": 0, "feeTax": 0, "back": 0, "cost": 0})
        for k in ("fee", "feeTax", "back", "cost"): r[k] += x.get(k) or 0
        if x.get("sold") is not None: r["sold"] = (r["sold"] or 0) + x["sold"]
    return [{**r, "left": r["fee"] - r["cost"]} for r in sorted(out.values(), key=lambda r: r["service"])]

def gst_rows(papers: list[dict]) -> list[dict]:
    """The GST report from bills and credit notes: a credit note counts as less."""
    return [{"paper": (d["number"] or d["order"]) + (" (GST LoopVib pays itself)" if t.get("taxBy") else ""), "at": d["at"], "gstin": d["buyer"].get("gstin") or "", "place": d["placeOfSupply"], "rate": t["bps"], **{k: t[k] * (-1 if d["kind"] == "credit" else 1) for k in ("taxable", "cgst", "sgst", "igst")}}
            for d in papers if not d["test"] for t in d["taxes"]]

def table(name: str, rows: list[dict]) -> dict:
    """{title, header, rows, total}: text ready for a file. An amount that isn't known stays empty, it is never shown as 0."""
    from .shop_reports_more import MORE      # the reports of 27 Dec, behind their own switch
    if name not in REPORTS and name not in MORE: raise HTTPException(404, "No such report")
    title, cols = REPORTS.get(name) or MORE[name]; cols = [c for c in cols if c[0] != "gstByUs" or any(r.get("gstByUs") for r in rows)]      # its column only when there is some
    def show(kind, v):
        if v is None: return ""
        if kind == "money": return rupees(v)
        if kind == "rate": return f"{v / 100:g}%"
        if kind == "time": return dt.datetime.fromtimestamp(v / 1000, IST).strftime("%d %b %Y, %H:%M")
        return csv_safe.cell(str(v))
    sums = [sum(r.get(k) or 0 for r in rows) if kind in ("money", "count") else None for k, _t, kind in cols]
    return {"title": title, "header": [t for _k, t, _kind in cols], "rows": [[show(kind, r.get(k)) for k, _t, kind in cols] for r in rows],
            "total": ["Total" if n == 0 else show(cols[n][2], s) for n, s in enumerate(sums)]}
