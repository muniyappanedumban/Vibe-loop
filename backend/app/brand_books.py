"""One report over separate books (owner 17 Dec, module 59; brandBooks, OFF). LoopVib's own book is its journal (statements.py): nothing here writes into it. Every other brand of ours (brands.py, ownership
own ones too) has a book of its own (money_book.py, kind brand) that staff fill by typing or from a file, always with a second person; nothing is read from, or sent to, another brand's server.
Money is added up over the brands only in the report. What one of our brands sold to another one ("between") is taken out of the total once, so it isn't counted twice.
  GET  /admin/brand-books?span=&day=            the report of that time: each brand, then all together
  GET  /admin/brand-books/year?year=2026        month by month
  GET  /admin/brand-books/{brand}/rows          what was typed, with who and when
  POST /admin/brand-books/{brand}/rows          new rows (second person) · /file  the same from a CSV file, first only checked · /rows/{id}/{paid|void}
  GET  /admin/brand-books/file                  PDF, spreadsheet or CSV
A row has a day, in or out, one category, one brand, and may name the part of the business (module)."""
import csv, datetime as dt, hashlib, io
from collections import defaultdict
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import makerchecker as MC, models as M, money_book as MB, shop_papers as PA, statements as ST
from .activity import today
from .brands import Brand
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .money_book import DATE, MAXP, SPANS, In, MoneyBook as B, MoneyEntry as E
from .perms import perm
from .security import audit

router = APIRouter(tags=["admin"]); BASE["features"].setdefault("brandBooks", False); META.setdefault("brandBooks", ("money", "vibeloop5", "money", ["money"])); HOME = "loopvib"; MOST = 2000
READ = perm("finance.read"); WRITE = perm("finance.write"); OUT = perm("finance.export")
IN = ("Sales", "Advertising", "Plans and memberships", "Commission", "Delivery", "Travel", "Other income")
COST = ("Creators", "Payments to brands", "Salaries", "Advertising costs", "Products", "Travel costs", "Delivery costs", "Running costs", "Payment fees", "Money back", "Tax", "Other costs")
# where the accounts of LoopVib's journal stand in the report; one that isn't here shows under Other, so nothing is lost
ACCOUNT = {"revenue_commission": "Commission", "revenue_subscription": "Plans and memberships", "revenue_ads": "Advertising", "creator_rewards": "Creators", "gateway_fees": "Payment fees", "shop_delivery_cost": "Delivery costs"}

def _on(db: Session, a: M.User) -> None:
    if not MB._on(db, a, "brandBooks"): raise HTTPException(409, "Turn on \"Books of our brands\" first")

def ours(db: Session) -> list[Brand]: return list(db.scalars(select(Brand).where(Brand.ownership == "own", Brand.status == "active").order_by(Brand.name)))
def is_home(b: Brand) -> bool: return b.slug.replace("-", "") in ("loopvib", "vibeloop")      # LoopVib itself: its book is the journal

def brand(db: Session, bid: str, home: bool = False) -> Brand:
    x = db.get(Brand, bid)
    if not x or x.ownership != "own" or x.status != "active": raise HTTPException(404, "This brand isn't one of ours")
    if is_home(x) and not home: raise HTTPException(409, "LoopVib's own figures come from its books and aren't typed here")
    return x

def book(db: Session, x: Brand, lock: bool = False) -> B:
    b = db.scalar(select(B).where(B.kind == "brand", B.owner_id == x.id))
    if not b:
        from .kvutil import kv_lock
        kv_lock(db, "moneybook", f"brand:{x.id}", {}); b = db.scalar(select(B).where(B.kind == "brand", B.owner_id == x.id))
        if not b: b = B(kind="brand", name=x.name[:80], owner_id=x.id, look={}, limits=[], series={}); db.add(b); db.flush()
    return db.scalar(select(B).where(B.id == b.id).with_for_update().execution_options(populate_existing=True)) if lock else b


# ---------------------------------------------------------------- the report
def _home(db: Session, a: int, z: int) -> dict:
    p = ST.profit_and_loss(db, a, z, False); f = lambda rows, other: [(ACCOUNT.get(r["account"], other), r["amount"], r["label"]) for r in rows]  # noqa: E731
    return {"in": f(p["income"], "Other income"), "out": f(p["costs"], "Other costs")}

def report(db: Session, a: int, z: int, owed: bool = True) -> dict:
    """a, z in ms, z not inside."""
    d0, d1 = today(a), today(z - 1); bs = ours(db); books = {b.owner_id: b for b in db.scalars(select(B).where(B.kind == "brand", B.owner_id.in_([x.id for x in bs])))} if bs else {}; known = {x.id for x in bs} | {HOME}; home = next((x for x in bs if is_home(x)), None)
    lines: list[dict] = []; pair: dict = defaultdict(lambda: {"sold": 0, "bought": 0}); names = {HOME: "LoopVib", **{x.id: x.name for x in bs}}; hid = home.id if home else HOME
    def put(bid, name, typed, rows, wait):
        g: dict = defaultdict(int); mods: dict = defaultdict(lambda: [0, 0])
        for way, cat, n, mod in rows:
            g[(way, cat)] += n
            if mod: mods[mod][way == "out"] += n
        i, o = (sum(v for (w, _), v in g.items() if w == x) for x in ("in", "out"))
        lines.append({"id": bid, "name": name, "typed": typed, "in": i, "out": o, "left": i - o, "income": [{"name": c, "amount": v} for (w, c), v in sorted(g.items()) if w == "in"], "costs": [{"name": c, "amount": v} for (w, c), v in sorted(g.items()) if w == "out"], "modules": [{"name": k, "in": v[0], "out": v[1]} for k, v in sorted(mods.items())], **wait})
    h = _home(db, a, z); put(hid, "LoopVib", False, [(w, c, n, label) for w in ("in", "out") for c, n, label in h[w]], {"toGet": 0, "toPay": 0, "rows": 0, "last": None})
    for x in bs:
        if x is home: continue
        b = books.get(x.id); rows = []; wait = {"toGet": 0, "toPay": 0, "rows": 0, "last": None}
        if b:
            for w, c, n, mod, other, k in db.execute(select(E.way, E.category, func.sum(E.amount), E.module, E.between, func.count()).where(E.book_id == b.id, E.state == "ok", E.day >= d0, E.day <= d1).group_by(E.way, E.category, E.module, E.between)):
                rows.append((w, c, int(n), mod)); wait["rows"] += k
                if other:
                    seller, buyer = (x.id, other) if w == "in" else (other, x.id); pair[tuple(hid if i in (HOME, hid) else i for i in (seller, buyer))]["sold" if w == "in" else "bought"] += int(n)
            due = dict(db.execute(select(E.way, func.sum(E.amount)).where(E.book_id == b.id, E.state == "due").group_by(E.way)).all()); wait |= {"toGet": int(due.get("in") or 0), "toPay": int(due.get("out") or 0), "last": db.scalar(select(func.max(E.day)).where(E.book_id == b.id, E.state == "ok"))}
        put(x.id, x.name, True, rows, wait)
    names[hid] = "LoopVib"; inside = []; minus = [0, 0]
    for (s, b), v in pair.items():
        # LoopVib's own book has no mark for the other brand: what the other one typed stands for both sides
        if hid in (s, b): sold = bought = v["bought"] if s == hid else v["sold"]
        else: sold, bought = v["sold"], v["bought"]
        minus[0] += sold; minus[1] += bought; inside.append({"seller": names.get(s, "Closed brand"), "buyer": names.get(b, "Closed brand"), "sold": sold, "bought": bought, "same": sold == bought})
    i, o = sum(x["in"] for x in lines), sum(x["out"] for x in lines)
    out = {"from": d0, "to": d1, "brands": lines, "inside": inside, "all": {"in": i - minus[0], "out": o - minus[1], "left": i - minus[0] - (o - minus[1]), "between": {"in": minus[0], "out": minus[1]}}}
    if owed: s = ST.balance_sheet(db, min(z, M.now_ms() + 1), False); out["owed"] = {"liabilities": s["liabilities"], "total": s["totalLiabilities"]}      # LoopVib: creators, advertisers' wallets, tax, stores
    return out

@router.get("/admin/brand-books")
def show(span: SPANS = "month", day: str | None = Query(None, pattern=DATE), to: str | None = Query(None, pattern=DATE), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    f, z = PA.period(span, day or today(), to)
    return {**report(db, f, z), "on": MB._on(db, a, "brandBooks"), "categories": {"in": IN, "out": COST}, "choices": [{"id": HOME, "name": "LoopVib"}, *({"id": x.id, "name": x.name} for x in ours(db) if not is_home(x))], "note": "LoopVib's figures come from its own books. The others were typed or loaded by staff and confirmed by a second person."}

@router.get("/admin/brand-books/year")
def year(year: int = Query(ge=2020, le=2099), gst: bool = False, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """Twelve months, each with every brand and the total. gst: from April."""
    out = []
    for k in range(12):
        m = (3 if gst else 0) + k; d = f"{year + m // 12}-{m % 12 + 1:02d}-01"
        if d > today(): break
        r = report(db, *PA.period("month", d), owed=False); out.append({"month": d[:7], "all": r["all"], "brands": [{x: b[x] for x in ("id", "name", "in", "out", "left")} for b in r["brands"]]})
    return {"months": out, "total": {k: sum(m["all"][k] for m in out) for k in ("in", "out", "left")}}

@router.get("/admin/brand-books/file")
def file(by: Literal["brand", "category"] = "category", span: SPANS = "month", day: str | None = Query(None, pattern=DATE), to: str | None = Query(None, pattern=DATE), format: Literal["pdf", "xlsx", "csv"] = "pdf", a: M.User = Depends(OUT), db: Session = Depends(get_db)):
    r = report(db, *PA.period(span, day or today(), to)); rs = PA.rupees; rows = []
    for b in r["brands"]:
        if by == "category": rows += [[b["name"], x["name"], rs(x["amount"]), ""] for x in b["income"]] + [[b["name"], x["name"], "", rs(x["amount"])] for x in b["costs"]]
        else: rows.append([b["name"], "Typed by staff" if b["typed"] else "From its own books", rs(b["in"]), rs(b["out"])])
    bt = r["all"]["between"]
    if any(bt.values()): rows.append(["Between our own brands", "Taken out once", rs(-bt["in"]), rs(-bt["out"])])
    audit(db, a.handle, "brandbooks.file", f"{r['from']} {r['to']} {format}"); db.commit()
    return MB.as_file({"title": f"All our brands, {r['from']} to {r['to']}", "header": ["Brand", "What", "In (₹)", "Out (₹)"], "rows": rows, "total": ["Total", "", rs(r["all"]["in"]), rs(r["all"]["out"])], "below": [f"Left: {rs(r['all']['left'])}", "LoopVib's figures come from its own books; the others were typed or loaded by staff. This is not an audited statement."]}, f"brands-{r['from']}-{r['to']}", format)


# ---------------------------------------------------------------- typing and loading, with a second person
class RowIn(In):
    day: str = Field(pattern=DATE); way: Literal["in", "out"]; category: str = Field(max_length=40); amount: int = Field(ge=1, le=MAXP); note: str = Field("", max_length=300); party: str = Field("", max_length=120); module: str = Field("", max_length=40); between: str = Field("", max_length=40); due: bool = False; ref: str = Field("", max_length=40)
class RowsIn(In): rows: list[RowIn] = Field(min_length=1, max_length=MOST); reason: str = Field(min_length=5, max_length=300); brand: str = Field("", max_length=40); same: bool = False

def _key(b: B, x: RowIn) -> str | None: return f"brand:{b.id}:{hashlib.sha256(x.ref.strip().lower().encode()).hexdigest()[:32]}" if x.ref.strip() else None

def check(db: Session, x: Brand, b: B, rows: list[RowIn]) -> list[dict]:
    """What is wrong, row by row. ref is the number the brand itself uses: the same one is never taken in twice."""
    bad = []; ok = {HOME} | {o.id for o in ours(db) if o.id != x.id}; keys = [_key(b, r) for r in rows]; real = [k for k in keys if k]; had = {k for i in range(0, len(real), 500) for k in db.scalars(select(E.key).where(E.key.in_(real[i:i + 500])))}; seen: set = set()
    for n, (r, k) in enumerate(zip(rows, keys), 1):
        try: dt.date.fromisoformat(r.day); why = None
        except ValueError: why = "not a real day"
        if not why and r.day > today() and not r.due: why = "the day is in the future"
        elif not why and r.category not in (IN if r.way == "in" else COST): why = "the category isn't in the list"
        elif not why and r.between and r.between not in ok: why = "the other brand isn't one of ours"
        elif not why and k and (k in had or k in seen): why = "this number is there already"
        if k: seen.add(k)
        if why: bad.append({"row": n, "why": why})
    return bad

@router.post("/admin/brand-books/{bid}/rows")
def add(bid: str, x: RowsIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _on(db, a); br = brand(db, bid); b = book(db, br, lock=True); bad = check(db, br, b, x.rows)
    if bad: raise HTTPException(400, {"code": "rows", "message": f"{len(bad)} rows need a look. The first: row {bad[0]['row']}, {bad[0]['why']}", "rows": bad[:100]})
    i, o = (sum(r.amount for r in x.rows if r.way == w) for w in ("in", "out"))
    if r := MC.gate(db, a, "finance", "brandbooks.rows", {**x.model_dump(), "brand": bid, "_by": a.id}, min(i + o, 2**31 - 1), f"{br.name}: {len(x.rows)} rows, in {PA.rupees(i)}, out {PA.rupees(o)} rupees. {x.reason}", always=True): return r
    return _write(db, br, b, x, a.id, a)

def _write(db: Session, br: Brand, b: B, x: RowsIn, by: str, ok: M.User) -> dict:
    for r in x.rows: MB.add_row(db, b, way=r.way, amount=r.amount, category=r.category, day=r.day, note=r.note.strip(), party=r.party.strip(), module=r.module.strip(), between=r.between, state="due" if r.due else "ok", due_day=r.day if r.due else "", key=_key(b, r), by=by, decided=ok.id, why=x.reason[:300])
    audit(db, ok.handle, "brandbooks.rows", f"{br.id} {len(x.rows)} rows"); db.commit(); return {"added": len(x.rows)}

def _approved(db: Session, p: dict, ap: M.User):
    br = brand(db, p["brand"]); b = book(db, br, lock=True); x = RowsIn(**{k: v for k, v in p.items() if not k.startswith("_")}); bad = check(db, br, b, x.rows)      # asked again: days may have passed since
    if bad: raise HTTPException(409, f"Row {bad[0]['row']}: {bad[0]['why']}. Nothing was taken in")
    return _write(db, br, b, x, p.get("_by") or ap.id, ap)

class FileIn(In): text: str = Field(min_length=10, max_length=2_000_000)
COLUMNS = ("day", "way", "category", "amount", "note", "party", "module", "between", "due", "ref")
@router.post("/admin/brand-books/{bid}/check-file")
def check_file(bid: str, x: FileIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Reads a CSV with these columns and answers the rows and what is wrong. Nothing is saved. amount in rupees; way: in or out; between: the name of our other brand."""
    _on(db, a); br = brand(db, bid); b = book(db, br); rd = csv.DictReader(io.StringIO(x.text.lstrip("﻿"))); head = [(h or "").strip().lower() for h in rd.fieldnames or []]
    if not {"day", "way", "category", "amount"} <= set(head): raise HTTPException(400, "The first line must have: " + ", ".join(COLUMNS))
    rd.fieldnames = head; names = {o.name.strip().lower(): o.id for o in ours(db) if o.id != br.id} | {"loopvib": HOME}; cats = {w: {c.lower(): c for c in cs} for w, cs in (("in", IN), ("out", COST))}; good: list[RowIn] = []; bad = []; at = []
    for n, r in enumerate(rd, 1):
        if n > MOST: bad.append({"row": n, "why": f"at most {MOST} rows in one file"}); break
        v = {k: (r.get(k) or "").strip() for k in COLUMNS}
        if not any(v.values()): continue
        try:
            way = v["way"].lower(); other = names[v["between"].lower()] if v["between"] else ""
            good.append(RowIn(day=v["day"], way=way, category=cats[way][v["category"].lower()], amount=paise(v["amount"]), note=v["note"][:300], party=v["party"][:120], module=v["module"][:40], between=other, due=v["due"].lower() in ("yes", "1", "due"), ref=v["ref"])); at.append(n)
        except KeyError as e: bad.append({"row": n, "why": f"not in the list: {str(e)[1:-1][:60]}"})
        except ValueError: bad.append({"row": n, "why": "day as 2026-12-31, way in or out, amount in rupees above 0"})
    bad += [{**q, "row": at[q["row"] - 1]} for q in check(db, br, b, good)]; db.commit(); return {"rows": [g.model_dump() for g in good], "wrong": sorted(bad, key=lambda q: q["row"])[:200], "in": sum(g.amount for g in good if g.way == "in"), "out": sum(g.amount for g in good if g.way == "out")}

def paise(s: str) -> int:
    """Rupees as they are written, also 1,20,000.50, into whole paise; never through a float."""
    from decimal import Decimal, InvalidOperation
    try: d = Decimal(s.replace(",", "").replace("₹", "").strip()) * 100
    except InvalidOperation: raise ValueError(s)
    if not d.is_finite() or d != d.to_integral_value() or not 0 < d <= MAXP: raise ValueError(s)
    return int(d)

@router.get("/admin/brand-books/{bid}/rows")
def rows(bid: str, span: SPANS = "month", day: str | None = Query(None, pattern=DATE), to: str | None = Query(None, pattern=DATE), q: str = Query("", max_length=80), way: Literal["", "in", "out"] = "", category: str = Query("", max_length=40), state: Literal["", "ok", "due", "void"] = "", before: int | None = Query(None, ge=1), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    br = brand(db, bid); b = book(db, br); f, z = PA.period(span, day or today(), to); c = MB.find(db, b, "owner", None, today(f), today(z - 1), q, way, category, state=state)
    rs = list(db.scalars((c.where(E.number < before) if before else c).order_by(E.number.desc()).limit(101))); h = MB._handles(db, [e.decided for e in rs]); res = {"brand": {"id": br.id, "name": br.name}, "rows": [{**j, "confirmedBy": h[e.decided][1] if e.decided in h else ""} for e, j in zip(rs[:100], MB.shown(db, None, rs[:100], "B"))], "more": len(rs) > 100}
    db.commit(); return res

class EndIn(In): reason: str = Field(min_length=5, max_length=300); day: str = Field("", max_length=10); brand: str = Field("", max_length=40); row: str = Field("", max_length=40); what: str = Field("", max_length=8)
@router.post("/admin/brand-books/{bid}/rows/{eid}/{what}")
def end(bid: str, eid: str, what: Literal["paid", "void"], x: EndIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """paid: something that was open · void: a wrong row is taken back, it stays readable. Both with a second person."""
    _on(db, a); br = brand(db, bid); b = book(db, br, lock=True); e = db.scalar(select(E).where(E.id == eid, E.book_id == b.id).with_for_update()); day = MB._day(x.day) if x.day else today()
    if not e: raise HTTPException(404, "This row isn't there")
    if e.state != "due" if what == "paid" else e.state == "void": raise HTTPException(409, "This was done already")
    if day > today(): raise HTTPException(400, "Choose today or an earlier day")
    if r := MC.gate(db, a, "finance", "brandbooks.end", {"brand": bid, "row": eid, "what": what, "reason": x.reason, "day": day}, min(e.amount, 2**31 - 1), f"{br.name}: {'paid' if what == 'paid' else 'taken back'}, {e.category}, {PA.rupees(e.amount)} rupees. {x.reason}", always=True): return r
    if what == "paid": e.state = "ok"; e.day = day
    else: e.state = "void"; e.key = None      # the brand's own number may be used again for the right row
    e.why = x.reason; e.decided = a.id; audit(db, a.handle, f"brandbooks.{what}", f"{bid} {eid}"); db.commit(); return {"done": what}

MC.LOOK.update({"brandbooks.rows": "Brand books: are the rows in this brand's book, once, with the sums asked for?", "brandbooks.end": "Brand books: is this row marked as paid or taken back, as asked?"})
MC.register("brandbooks.rows")(_approved)
MC.register("brandbooks.end")(lambda db, p, ap: end(p["brand"], p["row"], p["what"], EndIn(reason=p["reason"], day=p["day"]), ap, db))
