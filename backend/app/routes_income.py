"""Creators' income: the person's one page (features.incomePage, OFF) and the admin desk. The engine is income.py; the addresses and shapes are in .coord/INCOME_API.md.
Seven separate rights: income_rules, income_rates, income_review, income_adjust, income_approve, income_fraud, income_reports. Amounts, budgets, limits, a change by hand and a month always
need a second person with the same right, also while the second person is off elsewhere; nobody decides about their own income."""
import csv, datetime as dt, io
from collections import defaultdict
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import income as I, ledger as L, models as M
from .activity import today
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .income import MILLI, IncomeEvent as E, IncomeRate as R, paise
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["earn"]); BASE["features"].setdefault("incomePage", False); META.setdefault("incomePage", ("money", "vibeloop5", "money", ["money"]))
BASE["features"].setdefault("finalLabels", False); META["finalLabels"] = ("money", "vibeloop8", "normal", [])   # UX gap 28: "Estimated" or "Final" beside income and ad numbers, from the months and days the server has closed, OFF
STATES = ("estimated", "held", "waiting", "approved", "available", "paid"); DATE = r"^20\d\d-(0[1-9]|1[0-2])-\d\d$"; MONTH = r"^20\d\d-(0[1-9]|1[0-2])$"; ROW = {"est": "estimated", "held": "held", "waiting": "waiting"}
ORDERS = {"month": "Monthly memberships", "year": "Memberships for longer", "gifts": "Gifts", "tips": "Tips", "courses": "Courses and sessions", "digital": "Digital products", "premium": "Plans for my videos", "brand": "Work with brands", "affiliate": "Links and recommendations", "sponsored": "Sponsored posts", "shop": "My shop", "delivery": "Deliveries", "change": "Changes by our team"}
HOW = {"views": "Counted views, for each 1,000", "ads": "Your share of an ad shown right after your video", "month": "What members paid, less our fee", "year": "What members paid, less our fee", "gifts": "What fans paid, less our fee", "tips": "What fans paid, less our fee", "courses": "What people paid, less our fee",
       "digital": "What people paid, less our fee", "brand": "What was agreed, less our fee", "shop": "Delivered orders, less our fee and tax", "delivery": "Your pay for each delivery", "change": "Written down by our team with a reason"}
def _name(k: str) -> str: return I.SOURCES[k][0] if k in I.SOURCES else ORDERS.get(k, "Other")


# ---------------------------------------------------------------- the person's page
def _span(period: str, at: str | None) -> tuple[str, str]:
    try: d = dt.date.fromisoformat(at or today())
    except ValueError: raise HTTPException(422, "Use a real day, YYYY-MM-DD")
    if period == "day": a = z = d
    elif period == "week": a = d - dt.timedelta(days=d.weekday()); z = a + dt.timedelta(days=6)
    elif period == "month": a = d.replace(day=1); z = (a + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
    else: a, z = d.replace(month=1, day=1), d.replace(month=12, day=31)
    return a.isoformat(), z.isoformat()
def _need(db: Session, u: M.User) -> None:
    from .realtime import feature
    if feature(db, u, "incomePage") is not True: raise HTTPException(404, "Not available")

def _order_source(o) -> str:
    from .creator_income import of
    if o is None: return "change"
    if o.kind == "membership": return "month" if of(o.note)["days"] == 30 else "year"
    return {"tip": "tips", "gift": "gifts", "coaching": "courses", "ticket": "courses", "brief": "brand", "subscription": "premium"}.get(o.kind, "digital")

def _ledger(db: Session, uid: str) -> dict[str, tuple[str, int, int, int]]:
    """Every row in the person's books: id -> (state, net, the part of it that was paid, gross). Payouts are taken from the oldest available rows first, so one paisa is in exactly one state."""
    X = L.LedgerEntry; left = -int(db.scalar(select(func.coalesce(func.sum(X.net), 0)).where(X.account == "creator", X.creator_id == uid, X.kind == "payout", X.status == "paid")) or 0); out = {}
    for i, st, n, g in db.execute(select(X.id, X.status, X.net, X.gross).where(X.account == "creator", X.creator_id == uid, X.kind != "payout").order_by(X.at, X.id)):
        p = min(left, n) if st == "available" and n > 0 else 0; left -= p; out[i] = ({"pending": "approved", "held": "held"}.get(st, "available"), n, p, g)
    return out

def parts(db: Session, u: M.User, a: str, z: str, key: str | None = None) -> list[dict]:
    """Everything between two days, one line for each thing: {key, id, ref, day, at, gross, fee, tax, net (milli), state}. A line that is partly paid becomes two."""
    book = _ledger(db, u.id); ms, me = I._day_ms(a), I._day_ms(z) + I.DAY; out: list[dict] = []; bps: dict = {}
    def put(st, net, paid, **x):
        if paid and net - paid: f = lambda v, n: v * n // net; one = {k: f(x[k], paid) for k in ("gross", "fee", "tax")}; out.append({**x, **one, "net": paid, "state": "paid"}); out.append({**x, **{k: x[k] - one[k] for k in one}, "net": net - paid, "state": st})  # noqa: E702, E731
        else: out.append({**x, "net": net, "state": "paid" if paid else st})
    if key is None or key in I.SOURCES:
        for s, ref, d, st, lid, n, t in db.execute(select(E.source, E.ref, E.day, E.state, E.ledger_id, func.sum(E.milli), func.max(E.at)).where(E.creator_id == u.id, E.day >= a, E.day <= z, E.state != "out", *([E.source == key] if key else [])).group_by(E.source, E.ref, E.day, E.state, E.ledger_id).order_by(E.day.desc(), E.source, E.ref)):
            n = int(n); x = {"key": s, "id": f"{s}:{d}:{ref}", "ref": ref, "day": d, "at": t, "gross": n, "tax": 0}
            if st == "booked" and (b := book.get(lid)) and b[3]: net = n * b[1] // b[3]; put(b[0], net, net * b[2] // b[1] if b[1] else 0, fee=n - net, **x)  # noqa: E702
            else:
                if s not in bps: bps[s] = I.share(db, u.id, s)[0]
                f = n * bps[s] // 10_000 if n > 0 else 0; put(ROW.get(st, "approved"), n - f, 0, fee=f, **x)
    X = L.LedgerEntry
    if key is None or key not in I.SOURCES:
        rs = list(db.scalars(select(X).where(X.account == "creator", X.creator_id == u.id, X.at >= ms, X.at < me, X.kind != "payout", X.idem.not_like("income:%")).order_by(X.at.desc(), X.id).limit(20_000))); ids = list({r.order_id for r in rs if r.order_id}); os = {o.id: o for i in range(0, len(ids), 1000) for o in db.scalars(select(M.Order).where(M.Order.id.in_(ids[i:i + 1000])))}
        for r in rs:
            k = _order_source(os.get(r.order_id))
            if key and k != key: continue
            st, n, p, _ = book.get(r.id, ("available", r.net, 0, 0)); put(st, n * MILLI, p * MILLI, key=k, id=r.id, ref=r.order_id or r.id, day=today(r.at), at=r.at, gross=r.gross * MILLI, fee=r.commission * MILLI, tax=r.tax * MILLI)
        from . import models_shop as S
        if key in (None, "shop"):
            SE = S.ShopSettlement
            for x in db.scalars(select(SE).where(SE.store_id.in_(select(S.ShopStore.id).where(S.ShopStore.owner_id == u.id)), SE.at >= ms, SE.at < me).order_by(SE.at.desc()).limit(20_000)):
                g = lambda n: int((x.sums or {}).get(n) or 0)  # noqa: B023, E731
                put({"waiting": "approved", "ready": "available"}.get(x.state, "paid"), (g("toStore") + g("tookCash")) * MILLI, 0, key="shop", id=x.id, ref=x.part_id, day=today(x.at), at=x.at, gross=(g("sold") + g("packing") + g("delivery")) * MILLI, fee=g("fee") * MILLI, tax=(g("tcs") + g("tds")) * MILLI)
        if key in (None, "delivery"):
            from .shop_pay import driver_rows
            for j in driver_rows(db, u.id, ms, me):
                if j["earned"]: put({"Sent": "paid", "Ready": "available", "Waits for a complaint": "held"}.get(j["state"], "approved"), j["earned"] * MILLI, 0, key="delivery", id=j["id"], ref=j["job"], day=today(j["at"]), at=j["at"], gross=j["earned"] * MILLI, fee=0, tax=0)
    return out

def closed_months(db: Session, a: str, z: str) -> bool:
    """finalLabels: is every month of the period closed (income.close_month)? Read only: the month row is never locked here."""
    r = db.get(M.KV, (I.CAP, "month")); closed = set(((r.value if r else None) or {}).get("closed") or [])
    y, m = int(a[:4]), int(a[5:7]); months = set()
    while f"{y:04d}-{m:02d}" <= z[:7]: months.add(f"{y:04d}-{m:02d}"); y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return months <= closed

def _sum(xs: list[dict]) -> dict[str, int]: return {s: paise(sum(x["net"] for x in xs if x["state"] == s)) for s in STATES}
def _views(db: Session, u: M.User, a: str, z: str, ref: str | None = None) -> dict | None:
    ok, why = 0, defaultdict(int)
    for st, w, n in db.execute(select(E.state, E.why, func.sum(E.units)).where(E.creator_id == u.id, E.source == "views", E.day >= a, E.day <= z, E.kind != "watch", *([E.ref == ref] if ref else [])).group_by(E.state, E.why)):
        if st == "out": why[w] += int(n)
        else: ok += int(n)
    return {"all": ok + sum(why.values()), "counted": ok, "leftOut": [{"why": k, "words": I.WHY.get(k, I.WHY["check"]), "count": n} for k, n in sorted(why.items(), key=lambda i: -i[1])]} if ok or why else None

@router.get("/me/income")
def mine(period: Literal["day", "week", "month", "year"] = "month", at: str | None = Query(None, pattern=DATE), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    _need(db, u); a, z = _span(period, at); xs = parts(db, u, a, z); by: dict[str, list] = defaultdict(list); bars: dict[str, int] = defaultdict(int)
    for x in xs: by[x["key"]].append(x); bars[x["day"][:7] if period == "year" else x["day"]] += x["net"]
    no = {k: I.may(db, u, k) for k in I.SOURCES}; keys = [k for k in I.SOURCES if by.get(k) or not no[k]] + [k for k in ORDERS if by.get(k)]; src = []
    for k in keys: src.append({"key": k, "name": _name(k), **_sum(by.get(k, [])), "how": HOW.get(k, "A reward our team made, with its own rules"), **({"mine": I.said_yes(db, u.id, k).get("on") is True} if k in I.OWN_YES else {})})
    r = I.rate_at(db, u, "views", "video", M.now_ms()) if not no["views"] and I.rules(db)["pay"] == "views" else None; v = _views(db, u, a, z); tot = {s: sum(x[s] for x in src) for s in STATES}
    return {"on": True, "eligible": not all(no.values()), "whyNot": sorted(set(no.values()) - {"", "This way to earn isn't open"}) if all(no.values()) else [], "from": a, "to": z, "total": tot, "sources": src, "views": {**(v or {"all": 0, "counted": 0, "leftOut": []}), "perThousand": r.amount if r else None} if v or r else None,
            "bars": [{"from": k if len(k) == 10 else k + "-01", "net": paise(n)} for k, n in sorted(bars.items())], **({"closed": closed_months(db, a, z)} if feature(db, u, "finalLabels") is True else {})}

@router.get("/me/income/rules")
def my_rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); s = I.rules(db); now = M.now_ms(); me = I.who_of(db, u); rates, seen = [], set(); open_ = [k for k in I.SOURCES if not I.may(db, u, k)]
    for k in open_:
        rs = I.rates_at(db, k, now)
        for kind in I.KINDS[1:]:
            r = I.pick(rs, me, kind)
            if r and r.id not in seen and k != "ads": seen.add(r.id); rates.append({"name": f"{_name(k)}: {'all' if r.kind == 'any' else r.kind}", "perThousand": r.amount, "from": r.starts_at})
            elif r and k == "ads" and r.id not in seen: seen.add(r.id); rates.append({"name": "Share of ads", "percent": r.amount / 100, "from": r.starts_at})
    mo = L.money_settings(db); words = [("Who can earn", "People of 18 and older whose Earn application was approved and whose account is in good standing."), ("What counts", "A real person counts once a day for each video or post, and once for a story. Your own views, views by our team and views from a paid promotion don't count."),
        ("What doesn't", "Bought or automatic views, copied videos and content that was removed earn nothing. If it was counted already, it is taken off again."), ("One thing earns once", "A view earns as a view or with the ad after it, never both."),
        ("When it is final", "The amount is an estimate until the month is over and two people of our team have looked at it."), ("Rounding", "A month is added up exactly and then cut down to whole paise."), ("Something wrong?", "Tell us in Help and choose payments. Write the reference of the line.")]
    words.insert(2, ("Views or minutes", f"We pay by {s['pay']}. The same viewing is never paid in both ways."))
    if s["dayMax"] and s["monthMax"]: words.append(("The most you can earn", f"₹{s['dayMax'] / 100:g} a day and ₹{s['monthMax'] / 100:g} a month in this way."))
    ch = [{"at": r.starts_at, "words": f"{_name(r.source)}: {f'{r.amount / 100:g}%' if r.source == 'ads' else f'₹{r.amount / 100:g} for 1,000'} from this day"} for r in db.scalars(select(R).where(R.source.in_(open_), R.starts_at > now - 365 * I.DAY).order_by(R.starts_at.desc()).limit(200)) if r.who == "everyone" or (r.who_id in me["in"]([r.who_id]) if r.who == "group" else me.get(r.who, "").lower() == r.who_id.lower())][:30]
    return {"rules": [{"title": a, "words": b} for a, b in words], "rates": rates, "minPayout": mo.get("minPayout"), "payDays": L.hold_days(db), "changes": ch}

@router.get("/me/income/calculator")
def calculator(views: int = Query(ge=0, le=10**9), kind: Literal["video", "short", "long", "premium", "post", "story", "live", "watch"] = "video", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); r = None if I.may(db, u, "views") or (kind == "watch") != (I.rules(db)["pay"] == "minutes") else I.rate_at(db, u, "views", kind, M.now_ms())
    if not r: return {"amount": None, "fee": None, "words": "No amount is set for this"}
    g = paise(views * r.amount); f = g * I.share(db, u.id, "views")[0] // 10_000; return {"amount": g - f, "fee": f, "words": "An estimate, not a promise. Only views that count are paid, and limits apply"}

def _items(db: Session, u: M.User, xs: list[dict]) -> list[dict]:
    ids = list({x["ref"] for x in xs if x["key"] in ("views", "ads")}); ps = {p.id: (p.text or "").strip()[:60] for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids), M.Post.author_id == u.id))} if ids else {}
    return [{"id": x["id"], "ref": x["ref"], "title": ps.get(x["ref"]) or _name(x["key"]), "postId": x["ref"] if x["ref"] in ps else None, "at": x["at"], "gross": paise(x["gross"]), "fee": paise(x["fee"]), "tax": paise(x["tax"]), "net": paise(x["net"]), "state": x["state"]} for x in xs]

@router.get("/me/income/report.csv")
def report(period: Literal["day", "week", "month", "year"] = "month", at: str | None = Query(None, pattern=DATE), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .csv_safe import cell as safe
    _need(db, u); a, z = _span(period, at); f = io.StringIO(); w = csv.writer(f); w.writerow(["day", "source", "what", "reference", "gross_rupees", "fee_rupees", "tax_rupees", "yours_rupees", "state"]); xs = parts(db, u, a, z); rs = lambda n: f"{n / 100:.2f}"  # noqa: E731
    for x, i in zip(xs, _items(db, u, xs)): w.writerow([x["day"], _name(x["key"]), safe(i["title"]), x["ref"], rs(i["gross"]), rs(i["fee"]), rs(i["tax"]), rs(i["net"]), x["state"]])
    return Response(f.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="income-{a}-{z}.csv"'})

class In(BaseModel): model_config = {"str_strip_whitespace": True, "populate_by_name": True}      # blanks are no reason
class OnIn(BaseModel): on: bool
@router.put("/me/income/sources/{key}")
def say(key: str, b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if key not in I.OWN_YES: raise HTTPException(404, "Not available")
    if b.on:      # saying no always works
        _need(db, u)
        if (no := I.may(db, u, key)): raise HTTPException(403, no)
    r = kv_lock(db, "income_yes", f"{u.id}:{key}")
    if bool((r.value or {}).get("on")) != b.on: r.value = {"on": b.on, "at": M.now_ms()}
    db.commit(); return {"key": key, "mine": b.on}

@router.get("/me/income/{key}")
def one(key: str, period: Literal["day", "week", "month", "year"] = "month", at: str | None = Query(None, pattern=DATE), after: int = Query(0, ge=0, le=100_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); a, z = _span(period, at)
    if key not in I.SOURCES and key not in ORDERS: raise HTTPException(404, "Not available")
    xs = parts(db, u, a, z, key)
    if key in ("views", "ads"):      # one row for each post and state
        by: dict = {}
        for x in xs: y = by.setdefault((x["ref"], x["state"]), {**x, "id": f"{key}:{x['ref']}:{a}:{x['state']}", "gross": 0, "fee": 0, "net": 0}); y["gross"] += x["gross"]; y["fee"] += x["fee"]; y["net"] += x["net"]; y["at"] = max(y["at"], x["at"])  # noqa: E702
        xs = sorted(by.values(), key=lambda x: -x["net"])
    pg = xs[after:after + 50]; items = _items(db, u, pg)
    if key == "views": items = [{**i, "views": _views(db, u, a, z, i["ref"])} for i in items]
    return {"items": items, "next": after + 50 if len(xs) > after + 50 else None}


# ---------------------------------------------------------------- the desk
RULE, RATE, REVIEW, ADJUST, APPROVE, FRAUD, REPORT = perm("income_rules"), perm("income_rates"), perm("income_review"), perm("income_adjust"), perm("income_approve"), perm("income_fraud"), perm("income_reports")
RIGHT = {"income.rules": "income_rules.write", "income.budget": "income_rules.write", "income.rate": "income_rates.write", "income.rateEnd": "income_rates.write", "income.adjust": "income_adjust.write", "income.month": "income_approve.write"}      # makerchecker.approver_perm
def _gate(db: Session, a: M.User, action: str, target: str, b: BaseModel, amount: int, words: str):
    from . import makerchecker as MC
    return MC.gate(db, a, action, target, b.model_dump(by_alias=True), min(abs(amount), 2**31 - 1), words, always=True)
def _handles(db: Session, ids) -> dict: return dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_(set(ids)))).all()) if ids else {}

class RulesIn(In):
    dayMax: int | None = Field(None, ge=1, le=10**9); monthMax: int | None = Field(None, ge=1, le=10**9); first: Literal["ads", "views"] = "ads"; pay: Literal["views", "minutes"] = "views"; reason: str = Field(min_length=5, max_length=300)
@router.get("/admin/income/rules")
def get_rules(a: M.User = Depends(RULE), db: Session = Depends(get_db)): return {**I.rules(db), "sources": [{"key": k, "name": n, "switch": s} for k, (n, s) in I.SOURCES.items() if s in I.BASE["features"]], "countedTo": I._kv(db, "income", "run").get("day")}
@router.put("/admin/income/rules")
def put_rules(b: RulesIn, a: M.User = Depends(RULE), db: Session = Depends(get_db)):
    if b.dayMax and b.monthMax and b.dayMax > b.monthMax: raise HTTPException(422, "The limit for a day is more than the limit for a month")
    if (g := _gate(db, a, "commission", "income.rules", b, 0, f"Income limits: {b.dayMax and b.dayMax / 100} a day, {b.monthMax and b.monthMax / 100} a month. {b.reason}")): return g
    r = kv_lock(db, "income", "rules"); was = r.value; r.value = b.model_dump(exclude={"reason"}); audit(db, a.handle, "income.rules", f"{was} -> {r.value} · {b.reason}"[:900]); db.commit(); return I.rules(db)

class BudgetIn(In):
    name: str = Field(pattern=r"^[A-Za-z0-9_-]{2,40}$"); source: str = Field(max_length=14); title: str = Field(min_length=2, max_length=80); total: int = Field(ge=1, le=10**12)      # paise
    from_: int | None = Field(None, alias="from", ge=0); to: int | None = Field(None, ge=0); reason: str = Field(min_length=5, max_length=300)
@router.get("/admin/income/budgets")
def budgets(a: M.User = Depends(RULE), db: Session = Depends(get_db)):
    return {"items": [{"name": k.split(":", 1)[1], **v, "spent": -(-v.get("spent", 0) // MILLI)} for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == I.CAP, M.KV.key.like("budget:%")).order_by(M.KV.key)) if v.get("total")]}
@router.put("/admin/income/budgets")
def budget_gate(b: BudgetIn, a: M.User = Depends(RULE), db: Session = Depends(get_db)):
    if b.source not in I.SOURCES: raise HTTPException(422, "Unknown way to earn")
    if b.name in I.SOURCES and b.name != b.source: raise HTTPException(422, "This name belongs to another way to earn")
    if b.from_ and b.to and b.from_ >= b.to: raise HTTPException(422, "It ends before it begins")
    was = I.budget(db, b.name)
    if was.get("source") and was["source"] != b.source: raise HTTPException(409, "This name is used already")
    if b.total * MILLI < was.get("spent", 0): raise HTTPException(409, "More than this has been earned already")
    if (g := _gate(db, a, "commission", "income.budget", b, b.total, f"Budget for {b.title}: ₹{b.total / 100:,.2f}. {b.reason}")): return g
    r = kv_lock(db, I.CAP, f"budget:{b.name}"); v = dict(r.value or {})
    if b.total * MILLI < v.get("spent", 0): raise HTTPException(409, "More than this has been earned already")
    r.value = {"spent": v.get("spent", 0), "title": b.title, "source": b.source, "total": b.total, "from": b.from_, "to": b.to}; audit(db, a.handle, "income.budget", f"{b.name}: {v} -> {r.value} · {b.reason}"[:900]); db.commit(); return {"name": b.name, **r.value}

def _choices(db: Session) -> dict[str, list[dict]]:
    """What "for whom" can be, for the desk's lists and for the check of a new amount."""
    from .creator_rewards import plan as rewards
    from .geo_india import STATES as INDIA
    return {"place": sorted(({"id": c, "name": n} for c, n, *_ in INDIA), key=lambda x: x["name"]), "plan": [{"id": i, "name": n} for i, n in db.execute(select(M.Plan.id, M.Plan.name).order_by(M.Plan.name))],
            "level": [{"id": x["id"], "name": x.get("name") or x["id"]} for x in rewards(db)["levels"]]}

class RateIn(In):
    source: str = Field(max_length=14); who: Literal["campaign", "person", "group", "level", "plan", "place", "everyone"] = "everyone"; whoId: str = Field("", max_length=60); kind: Literal["any", "video", "short", "long", "premium", "post", "story", "live", "watch"] = "any"
    category: str = Field("", max_length=30); amount: int = Field(ge=0, le=100_000_000); from_: int | None = Field(None, alias="from", ge=0); to: int | None = Field(None, ge=0); reason: str = Field(min_length=5, max_length=300)
def _rate(r: R, now: int) -> dict: return {"id": r.id, "source": r.source, "who": r.who, "whoId": r.who_id, "kind": r.kind, "category": r.category, "amount": r.amount, "from": r.starts_at, "to": r.ends_at, "version": r.version, "before": r.supersedes, "reason": r.note, "by": r.by, "approvedBy": r.approved_by, "state": "ended" if r.ends_at and r.ends_at <= now else "coming" if r.starts_at > now else "now"}
@router.get("/admin/income/rates")
def rates(source: str = "", a: M.User = Depends(RATE), db: Session = Depends(get_db)):
    """Every version, the newest first."""
    now = M.now_ms(); return {"items": [_rate(r, now) for r in db.scalars(select(R).where(*([R.source == source] if source else [])).order_by(R.starts_at.desc(), R.version.desc()).limit(500))], "choices": _choices(db)}
@router.post("/admin/income/rates")
def rate(b: RateIn, a: M.User = Depends(RATE), db: Session = Depends(get_db)):
    """A new amount from a moment on, never from before it was agreed. 0: these earn nothing. Views: paise for 1,000. Ads: basis points."""
    from . import makerchecker as MC
    now = M.now_ms(); who = b.whoId.strip()
    if b.source not in I.SOURCES: raise HTTPException(422, "Unknown way to earn")
    if (b.who == "everyone") == bool(who): raise HTTPException(422, "Say who the amount is for")
    if b.source == "ads" and b.amount > 10_000: raise HTTPException(422, "At most 100 percent")
    if b.who == "group":
        from .people_groups import valid
        if not valid(who): raise HTTPException(422, "This group isn't known")
    if b.who in ("place", "plan", "level"):      # a word nobody has would be saved and never count: a state's name becomes its code
        who = next((x["id"] for x in _choices(db)[b.who] if who.lower() in (x["id"].lower(), x["name"].lower())), "")
        if not who: raise HTTPException(422, f"This {'state' if b.who == 'place' else b.who} isn't known. Choose it from the list")
    if b.who == "person":
        if not db.get(M.User, who): raise HTTPException(404, "That person wasn't found")
        if who == a.id: raise HTTPException(403, "Nobody sets their own amount")
    if b.from_ and b.from_ < now - 300_000 and not MC._executing.get(): raise HTTPException(400, "An amount can't begin in the past")
    if b.to and b.to <= max(b.from_ or 0, now): raise HTTPException(422, "It ends before it begins")
    if (g := _gate(db, a, "commission", "income.rate", b, 0, f"{I.SOURCES[b.source][0]}: {f'{b.amount / 100:g}%' if b.source == 'ads' else f'₹{b.amount / 100:g} for 1,000'}, {b.who} {who} {b.kind} {b.category}. {b.reason}")): return g
    kv_lock(db, I.CAP, "month"); start = _from(b.source, max(b.from_ or 0, M.now_ms())); same = (R.source == b.source, R.who == b.who, func.lower(R.who_id) == who.lower(), R.kind == b.kind, func.lower(R.category) == b.category.lower()); old = db.scalars(select(R).where(*same).order_by(R.version.desc()).limit(1)).first()
    r = R(source=b.source, who=b.who, who_id=who, kind=b.kind, category=b.category, amount=b.amount, starts_at=start, ends_at=_from(b.source, b.to) if b.to else None, version=old.version + 1 if old else 1, supersedes=old.id if old else None, note=b.reason, by=_asker(db, "income.rate") or a.handle, approved_by=a.handle)
    if not r.ends_at:      # an amount for some days leaves the ordinary one as it is (the newest start counts, then the older one again); what is planned for later stays planned
        for x in db.scalars(select(R).where(*same, R.ends_at.is_(None), R.starts_at < start)): x.ends_at = start
    db.add(r); db.flush(); audit(db, a.handle, "income.rate", f"{r.id} v{r.version} {r.source} {r.who} {r.who_id} {r.kind} {r.category}: {old.amount if old else None} -> {r.amount} from {start} · {b.reason}"); db.commit(); return _rate(r, M.now_ms())
def _from(source: str, ms: int) -> int:
    """Views are counted by whole days in India: their amount begins and ends with a day, so no view gets an amount that wasn't there yet."""
    d = today(ms); m = I._day_ms(d); return ms if source != "views" or ms == m else m + I.DAY
def _asker(db: Session, target: str) -> str | None:
    from .makerchecker import ApprovalRequest as Q
    return db.scalar(select(Q.requested_handle).where(Q.target == target, Q.status == "executing").order_by(Q.decided_at.desc()).limit(1))
class EndIn(In): id: str = Field("", max_length=40); reason: str = Field(min_length=5, max_length=300)
@router.post("/admin/income/rates/{rid}/end")
def end_rate(rid: str, b: EndIn, a: M.User = Depends(RATE), db: Session = Depends(get_db)):
    if len(rid) > 40: raise HTTPException(404, "Not found")      # a longer id is never a rate (was a 500)
    r = db.get(R, rid, with_for_update=True, populate_existing=True); b = EndIn(id=rid, reason=b.reason)
    if not r: raise HTTPException(404, "Not found")
    if r.ends_at and r.ends_at <= M.now_ms(): raise HTTPException(409, "It has ended already")
    if (g := _gate(db, a, "commission", "income.rateEnd", b, 0, f"End the amount for {_name(r.source)}, version {r.version}. {b.reason}")): return g
    r.ends_at = max(_from(r.source, M.now_ms()), r.starts_at); audit(db, a.handle, "income.rate.end", f"{r.id} · {b.reason}"); db.commit(); return _rate(r, M.now_ms())

@router.get("/admin/income/people/{uid}")
def person(uid: str, month: str | None = Query(None, pattern=MONTH), a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "Not found")
    f, z = _span("month", f"{month}-01" if month else None); xs = parts(db, u, f, z); by: dict = defaultdict(list)
    for x in xs: by[x["key"]].append(x)
    s = I.rules(db); used = lambda k: paise(I._kv(db, I.CAP, f"who:{uid}:{k}").get("milli", 0))  # noqa: E731
    return {"person": uid, "handle": u.handle, "from": f, "to": z, "whyNot": {k: I.may(db, u, k) for k in I.SOURCES}, "yes": {k: I.said_yes(db, uid, k) for k in I.OWN_YES}, "sources": [{"key": k, "name": _name(k), **_sum(v)} for k, v in by.items()], "total": _sum(xs), "views": _views(db, u, f, z), "limits": {"dayMax": s["dayMax"], "monthMax": s["monthMax"], "today": used(today()), "month": used(f[:7])}, "onHold": L.held(db, uid)}
@router.get("/admin/income/events")
def events(state: Literal["held", "est", "waiting", "booked", "out"] = "held", person: str = Query("", max_length=40), why: str = Query("", max_length=60), after: int = Query(0, ge=0, le=100_000), a: M.User = Depends(FRAUD), db: Session = Depends(get_db)):
    """One line for each person, day, content and reason: never who watched."""
    q = select(E.creator_id, E.source, E.day, E.ref, E.kind, E.why, func.sum(E.units), func.sum(E.milli)).where(E.state == state, *([E.creator_id == person] if person else []), *([E.why == why] if why else [])).group_by(E.creator_id, E.source, E.day, E.ref, E.kind, E.why).order_by(E.day.desc(), func.sum(E.units).desc(), E.ref).offset(after).limit(101); rs = db.execute(q).all(); hs = _handles(db, [r[0] for r in rs])
    return {"items": [{"person": c, "handle": hs.get(c), "source": s, "day": d, "ref": ref, "kind": k, "why": w, "words": I.WHY.get(w, w), "units": int(n), "amount": paise(int(m))} for c, s, d, ref, k, w, n, m in rs[:100]], "next": after + 100 if len(rs) > 100 else None}
class HoldIn(In): person: str = Field(max_length=40); ref: str = Field("", max_length=80); reason: str = Field(min_length=5, max_length=300)
@router.post("/admin/income/hold")
def hold(b: HoldIn, a: M.User = Depends(FRAUD), db: Session = Depends(get_db)):
    if not db.get(M.User, b.person): raise HTTPException(404, "Not found")
    n = I.hold(db, b.person, b.reason, a.handle, b.ref); db.commit(); return {"rows": n}
class FreeIn(HoldIn): real: bool; day: str = Field("", pattern=r"^(20\d\d-\d\d-\d\d)?$")
@router.post("/admin/income/free")
def free(b: FreeIn, a: M.User = Depends(FRAUD), db: Session = Depends(get_db)):
    if b.person == a.id: raise HTTPException(403, "Somebody else must look at your own income")
    n = I.free(db, b.person, b.real, b.reason, a.handle, b.ref, b.day); db.commit(); return {"rows": n}

class AdjustIn(In): person: str = Field(max_length=40); amount: int = Field(ge=-10**9, le=10**9); reason: str = Field(max_length=300); ref: str = Field("", max_length=60); key: str = Field("", max_length=40)
@router.post("/admin/income/adjust")
def adjust(b: AdjustIn, a: M.User = Depends(ADJUST), db: Session = Depends(get_db)):
    if len(b.reason.strip()) < 5: raise HTTPException(400, "Write the reason")
    if not b.amount: raise HTTPException(400, "The amount is 0")
    if not db.get(M.User, b.person): raise HTTPException(404, "Not found")
    if b.person == a.id: raise HTTPException(403, "Nobody changes their own income")
    b = b.model_copy(update={"key": b.key or M.nid("ina")})      # one request, one change, however often it is carried out
    if (g := _gate(db, a, "adjustment", "income.adjust", b, b.amount, f"Change by hand for {_handles(db, [b.person]).get(b.person)}: ₹{b.amount / 100:,.2f}. {b.reason}")): return g
    e = L.adjust(db, b.person, b.amount, f"{b.reason}{f' ({b.ref})' if b.ref else ''}", f"income:{b.key}", a.handle)
    if not e: raise HTTPException(409, "This change is in the books already")
    audit(db, a.handle, "income.adjust", f"{b.person} {b.amount} paise {b.ref} · {b.reason}"); db.commit(); return {"id": e.id, "amount": b.amount}

@router.get("/admin/income/month")
def month(month: str = Query(pattern=MONTH), a: M.User = Depends(APPROVE), db: Session = Depends(get_db)):
    xs = I.waiting(db, month); st = {s: int(n) for s, n in db.execute(select(E.state, func.sum(E.milli)).where(E.month == month, E.state.in_(("est", "held"))).group_by(E.state))}
    return {"month": month, "over": month < today()[:7], "closed": month in I._kv(db, I.CAP, "month").get("closed", []), "total": sum(x["net"] for x in xs), "fee": sum(x["fee"] for x in xs), "people": len({x["person"] for x in xs}), "estimated": paise(st.get("est", 0)), "held": paise(st.get("held", 0)), "items": sorted(xs, key=lambda x: -x["net"])[:500]}
class CloseIn(In): month: str = Field(pattern=MONTH)
@router.post("/admin/income/month/close")
def close(b: CloseIn, a: M.User = Depends(APPROVE), db: Session = Depends(get_db)): r = I.close_month(db, b.month); audit(db, a.handle, "income.month.close", f"{r}"); db.commit(); return r
class MonthIn(In): month: str = Field(pattern=MONTH); total: int; reason: str = Field(min_length=5, max_length=300)
@router.post("/admin/income/month/approve")
def approve(b: MonthIn, a: M.User = Depends(APPROVE), db: Session = Depends(get_db)):
    if b.month not in I._kv(db, I.CAP, "month").get("closed", []): raise HTTPException(409, "Close the month first")
    xs = I.waiting(db, b.month)
    if any(x["person"] == a.id for x in xs): raise HTTPException(403, "Your own income is in this month. Somebody else must do it")
    if not xs or sum(x["net"] for x in xs) != b.total: raise HTTPException(409, "The amount has changed since you saw it. Nothing was booked. Look at the month again")
    if (g := _gate(db, a, "adjustment", "income.month", b, b.total, f"Creators' income, {b.month}: ₹{b.total / 100:,.2f} for {len({x['person'] for x in xs})} people. {b.reason}")): return g
    r = I.book_month(db, b.month, b.total, a.handle, b.reason); audit(db, a.handle, "income.month", f"{r} · {b.reason}"); db.commit(); return r

@router.get("/admin/income/reports")
def reports(from_: str = Query(alias="from", pattern=DATE), to: str = Query(pattern=DATE), format: Literal["json", "csv"] = "json", a: M.User = Depends(REPORT), db: Session = Depends(get_db)):
    """By source and state for these days; what we owe in total now; and whether the rows and the books are the same."""
    from .journal import JournalEntry as J, JournalLine as JL
    X = L.LedgerEntry; by: dict = defaultdict(lambda: {"units": 0, **{s: 0 for s in ("est", "held", "waiting", "booked")}})
    for s, st, n, m in db.execute(select(E.source, E.state, func.sum(E.units), func.sum(E.milli)).where(E.day >= from_, E.day <= to, E.state != "out").group_by(E.source, E.state)): by[s]["units"] += int(n); by[s][st] += int(m)
    out = {w or "": int(n) for w, n in db.execute(select(E.why, func.sum(E.units)).where(E.day >= from_, E.day <= to, E.state == "out").group_by(E.why))}
    owe = {s: paise(int(n)) for s, n in db.execute(select(E.state, func.sum(E.milli)).where(E.state.in_(("est", "held", "waiting"))).group_by(E.state))}; books = -int(db.scalar(select(func.coalesce(func.sum(JL.amount), 0)).where(JL.account == "creator_payable")) or 0)
    rows = select(E.ledger_id.label("i"), func.sum(E.milli).label("m")).where(E.state == "booked").group_by(E.ledger_id).subquery(); wrong = [i for i, g, m in db.execute(select(X.id, X.gross, rows.c.m).outerjoin(rows, rows.c.i == X.id).where(X.idem.like("income:%")))if paise(int(m or 0)) != g]
    sub = int(db.scalar(select(func.coalesce(func.sum(X.net), 0)).where(X.idem.like("income:%"))) or 0); jr = -int(db.scalar(select(func.coalesce(func.sum(JL.amount), 0)).join(J, J.id == JL.entry_id).where(J.kind == "reward", JL.account == "creator_payable")) or 0)
    items = [{"source": s, "name": _name(s), "units": v["units"], "estimated": paise(v["est"]), "held": paise(v["held"]), "waiting": paise(v["waiting"]), "booked": paise(v["booked"])} for s, v in sorted(by.items())]
    if format == "csv":
        f = io.StringIO(); w = csv.writer(f); w.writerow(["source", "units", "estimated_rupees", "held_rupees", "waiting_rupees", "booked_rupees"])
        for x in items: w.writerow([x["name"], x["units"], *(f"{x[k] / 100:.2f}" for k in ("estimated", "held", "waiting", "booked"))])
        return Response(f.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="creators-income-{from_}-{to}.csv"'})
    return {"from": from_, "to": to, "items": items, "leftOut": [{"why": k, "words": I.WHY.get(k, k), "count": n} for k, n in sorted(out.items(), key=lambda i: -i[1])], "owe": {"estimated": owe.get("est", 0), "held": owe.get("held", 0), "waiting": owe.get("waiting", 0), "inTheBooks": books, "total": sum(owe.values()) + books}, "same": {"ok": not wrong and sub == jr, "rows": wrong[:50], "ledger": sub, "journal": jr}}

def _register():
    from . import makerchecker as MC
    for t, fn, b in (("income.rules", put_rules, RulesIn), ("income.budget", budget_gate, BudgetIn), ("income.rate", rate, RateIn), ("income.adjust", adjust, AdjustIn), ("income.month", approve, MonthIn)): MC.register(t)(lambda db, p, ap, fn=fn, b=b: fn(b(**p), ap, db))
    MC.LOOK.update({"income.rules": "Income, Limits: are the most a day and a month as asked?", "income.budget": "Income, Budgets: is this budget there with the amount asked for?",
                    "income.rate": "Income, Amounts: does the newest version show the amount asked for?", "income.rateEnd": "Income, Amounts: has this version ended?",
                    "income.adjust": "Income, this person: is the change by hand there, once, with this amount?", "income.month": "Income, this month: is it approved, once, with the total asked for?"})
    MC.register("income.rateEnd")(lambda db, p, ap: end_rate(p["id"], EndIn(**p), ap, db))
_register()
