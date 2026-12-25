"""Every admin report as CSV, Excel or PDF (owner, 26 Dec: "date filters and export options such as CSV, Excel and PDF"; vl5). Switch reportFiles OFF.
Nothing is counted here. A report's file is what its own page address answers, with the page's own filters: the address is asked again inside the
server with the caller's sign-in, so its permission, its own switch and its limits hold exactly as on the page. The file itself is made by the
exporter that was there before (money_book.as_file). Pages that already offer all three keep their own button.
  GET /admin/export/reports                                       which reports there are
  GET /admin/export/reports/{name}?fmt=csv|xlsx|pdf&<filters>     the file; "export" in the address: perms and staff scope treat it as an export
                                                                 an address with {id} (one creator, one Shop desk) takes it as &id=
A column is (key, heading, kind): "" text, "m" paise shown as rupees and added up, "M" paise not added up, "r" rupees added up, "n" a number added up, "t" a time, "y" yes or no."""
import csv, io, json, re
import datetime as dt
from typing import Literal
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("reportFiles", False); META.setdefault("reportFiles", ("money", "vibeloop5", "normal", []))
router = APIRouter(tags=["admin"])
MOST, MOST_PDF = 20_000, 2_000      # rows in one file; a longer PDF is hundreds of pages nobody reads
IST = ZoneInfo("Asia/Kolkata")


class Rep:
    """at: the page's address. rows: where the list is in its answer (None: the answer is a CSV file). most: the most the address gives, said in the file when it is reached. more: the next page's filters."""
    def __init__(self, title, key, at, rows=None, cols=(), most=0, more=None, always=None, fix=None, page=None, drop=False):
        self.page, self.drop = page or at.removesuffix(".csv"), drop      # page: the address the admin page itself loads, its button shows there. drop: that page's filters are not this report's
        self.title, self.key, self.at, self.rows, self.cols, self.most, self.more, self.always, self.fix = title, key, at, rows, cols, most, more, always or {}, fix or {}


def _lines(d) -> list[dict]:
    """One row per line of a journal entry: that is what a CA reads."""
    return [{**{k: e[k] for k in ("id", "at", "kind", "ref", "memo", "by")}, "test": "test" if e["testMode"] else "", **ln} for e in d["items"] for ln in e["lines"]]
def _offset(n: int): return lambda d, asked: {"offset": str(int(asked.get("offset", 0)) + n)} if len(d) >= n else None
def _keyed(name: str, d: dict) -> list[dict]: return [{name: k, **v} for k, v in d.items()]
def _cohorts(d) -> list[dict]: return [{"cohort": c["cohort"], "size": c["size"], **{f"p{i}": f"{v}%" for i, v in enumerate(c["periods"]) if v is not None}} for c in d["cohorts"]]
def _flows(d) -> list[dict]: return [{**{k: v for k, v in x.items() if k != "recognised"}, "earned": x["recognised"]["total"]} for x in d["months"]]
def _bi(d) -> list[dict]:
    a, e, m, s = d["acquisition"], d["engagement"], d["monetisation"], d["shop"]; rs = lambda p: f"{p / 100:.2f}"      # noqa: E731
    return [{"part": p, "what": w, "value": v} for p, w, v in (("People", "New accounts", a["newUsers"]), ("People", "All accounts", a["totalUsers"]), ("People", "Active today", e["dau"]), ("People", "Active in 7 days", e["wau"]),
            ("People", "Active in 30 days", e["mau"]), ("Creators", "Creators", d["creators"]["total"]), ("Creators", "Who posted", d["creators"]["active"]), ("Creators", "Posts", d["creators"]["posts"]),
            ("Money", "People who paid", m["payingUsers"]), ("Money", "Paid (₹)", rs(m["gross"])), ("Shop", "Orders", s["orders"]), ("Shop", "Paid orders", s["paidOrders"]), ("Shop", "Paid (₹)", rs(s["paidTotalPaise"])),
            *((("Paid for", f"{k} (₹)", rs(v["gross"])) for k, v in m["byProduct"].items())), *((("New accounts, how far", x["step"], x["users"]) for x in d["funnel"])))]


ITEMS = lambda d: d["items"]      # noqa: E731
ALL = lambda d: d      # noqa: E731
REPORTS: dict[str, Rep] = {
    # money in, money back, money out
    "orders": Rep("Payments", "finance.read", "/admin/money/orders.csv", fix={"amount": "m", "fee": "m", "at": "t", "paidAt": "t"}, most=50_000),
    "refunds": Rep("Refunds", "refunds.read", "/admin/money/refunds", ALL, (("at", "Asked", "t"), ("orderId", "Order", ""), ("amount", "Amount (₹)", "m"), ("status", "State", ""), ("reason", "Reason", ""), ("requestedBy", "Asked by", ""),
                   ("processedBy", "Done by", ""), ("processedAt", "Done", "t"), ("providerRef", "Reference", "")), most=500, always={"limit": "500"}),
    "refund-requests": Rep("Refund requests", "finance.read", "/admin/money/refund-requests", ALL, (("at", "Asked", "t"), ("ticket", "Request", ""), ("orderId", "Order", ""), ("orderKind", "For", ""), ("orderAmount", "Order (₹)", "m"),
                           ("status", "State", ""), ("reason", "Reason", "")), most=500),
    "disputes": Rep("Disputes", "finance.read", "/admin/money/disputes", ALL, (("at", "Opened", "t"), ("provider", "Payment company", ""), ("orderId", "Order", ""), ("amount", "Amount (₹)", "m"), ("status", "State", ""), ("reason", "Reason", ""),
                    ("dueAt", "Answer by", "t")), most=500),
    "payouts": Rep("Payouts to creators", "payouts.read", "/admin/payouts", ALL, (("at", "Asked", "t"), ("creator", "Creator", ""), ("amount", "Amount (₹)", "r"), ("status", "State", ""), ("reviewedBy", "Looked at by", "")),
                   more=_offset(100), always={"limit": "100"}),
    "matching": Rep("Payment checks", "finance.read", "/admin/money/reconcile/runs", ALL, (("at", "When", "t"), ("kind", "Check", ""), ("by", "By", ""), ("issueCount", "To look at", "n")), most=100, always={"limit": "100"}),
    "gateway-messages": Rep("Messages from payment companies", "finance.read", "/admin/money/events", lambda d: d["rows"], (("at", "When", "t"), ("gateway", "Payment company", ""), ("result", "Result", ""), ("order", "Order", ""), ("why", "Why", "")), most=300),
    "subscriptions": Rep("Plans people have", "finance.read", "/admin/subscriptions", ALL, (("handle", "Person", ""), ("planName", "Plan", ""), ("period", "Paid per", ""), ("status", "State", ""), ("renewsAt", "Renews", "t"), ("graceUntil", "Extra time until", "t"),
                         ("failedRenewals", "Failed renewals", "")), more=_offset(500), always={"limit": "500"}),
    # the books
    "money-overview": Rep("Money by month", "finance.read", "/admin/finance/overview", lambda d: d["revenue"]["byMonth"], (("month", "Month", ""), ("orders", "Orders", "n"), ("gross", "Collected (₹)", "m"), ("refunded", "Given back (₹)", "m"), ("fees", "LoopVib's fee (₹)", "m"))),
    "money-by-kind": Rep("Money by kind", "finance.read", "/admin/finance/overview", lambda d: _keyed("kind", d["revenue"]["byKind"]), (("kind", "Kind", ""), ("orders", "Orders", "n"), ("gross", "Collected (₹)", "m"), ("refunded", "Given back (₹)", "m"), ("fees", "LoopVib's fee (₹)", "m"))),
    "owed-to-creators": Rep("Owed to creators", "finance.read", "/admin/finance/overview", lambda d: d["liabilities"]["top"], (("handle", "Creator", ""), ("name", "Name", ""), ("earned", "Earned (₹)", "m"), ("paidOut", "Paid out (₹)", "m"), ("pendingPayout", "Waiting (₹)", "m"), ("owed", "Owed (₹)", "m")),
                            most=50, always={"top": "50"}),
    "journal": Rep("Account book", "finance.read", "/admin/journal", _lines, (("at", "When", "t"), ("id", "Entry", ""), ("kind", "Kind", ""), ("account", "Account", ""), ("party", "Whose", ""), ("debit", "Debit (₹)", "m"), ("credit", "Credit (₹)", "m"), ("ref", "For", ""), ("memo", "Note", ""), ("by", "By", ""), ("test", "Test", "")),
                   more=lambda d, asked: {"before": str(d["next"]), "beforeId": d["items"][-1]["id"]} if d["next"] else None, always={"limit": "200"}),
    "trial-balance": Rep("Trial balance", "finance.read", "/admin/journal/trial-balance", lambda d: d["rows"], page="/admin/journal", drop=True, cols=(("account", "Account", ""), ("type", "Type", ""), ("debit", "Debit (₹)", "m"), ("credit", "Credit (₹)", "m"))),
    "deferred": Rep("Paid ahead, not earned yet", "finance.read", "/admin/finance/deferred", lambda d: d["schedules"], (("orderId", "Order", ""), ("amount", "Paid (₹)", "m"), ("unreleased", "Not earned yet (₹)", "m"), ("startAt", "From", "t"), ("endAt", "Until", "t")), most=500),
    "position": Rep("Money by month, from the books", "finance.read", "/admin/finance/position", _flows, (("month", "Month", ""), ("billings", "Collected (₹)", "m"), ("refunds", "Given back (₹)", "m"), ("settled", "Came to the bank (₹)", "m"), ("earned", "Earned (₹)", "m"), ("gstCollected", "GST (₹)", "m"),
                    ("gatewayFees", "Payment company fees (₹)", "m"), ("payouts", "Paid out (₹)", "m"))),
    "burn-rate": Rep("Money in and out by month", "finance.read", "/admin/finance/burn-rate", lambda d: d["months"], (("month", "Month", ""), ("bills", "Bills (₹)", "m"), ("fees", "Payment fees (₹)", "m"), ("out", "Out (₹)", "m"), ("in", "In (₹)", "m"), ("burn", "Out more than in (₹)", "m"))),
    "costs": Rep("Costs by month", "finance.read", "/admin/costs", lambda d: d["months"], (("month", "Month", ""), ("total", "Bills (₹)", "m"), ("budget", "Budget (₹)", "M"))),
    "settlements": Rep("Money coming from payment companies", "finance.read", "/admin/finance/settlements", ITEMS, (("gateway", "Payment company", ""), ("taken", "Taken (₹)", "m"), ("settled", "Came to the bank (₹)", "m"), ("waiting", "Waiting (₹)", "m"), ("fees", "Fees (₹)", "m"), ("settleDays", "Days", ""))),
    "gateway-fees": Rep("Payment company fees", "finance.read", "/admin/finance/fees", ITEMS, (("gateway", "Payment company", ""), ("settled", "Came to the bank (₹)", "m"), ("fees", "Fees (₹)", "m"), ("pct", "%", ""))),
    "refund-cost": Rep("What refunds cost", "finance.read", "/admin/finance/refund-cost", ITEMS, (("reason", "Reason", ""), ("kind", "For", ""), ("count", "Refunds", "n"), ("amount", "Amount (₹)", "m"))),
    "supplier-bills": Rep("Supplier bills", "finance.read", "/admin/finance/vendor-bills", ITEMS, (("at", "Added", "t"), ("supplier", "Supplier", ""), ("billNo", "Bill", ""), ("amount", "Amount (₹)", "m"), ("status", "State", ""), ("payRef", "Payment reference", ""))),
    "affiliate": Rep("Affiliate commission", "finance.read", "/admin/affiliate/payout/statement", ITEMS, (("at", "When", "t"), ("creatorId", "Creator", ""), ("kind", "Kind", ""), ("sale", "Sale (₹)", "m"), ("commission", "Commission (₹)", "m"), ("status", "State", ""), ("note", "Note", ""))),
    "creators-income": Rep("Creators' income by source", "income_reports.read", "/admin/income/reports", ITEMS, (("name", "Source", ""), ("units", "Units", "n"), ("estimated", "Estimated (₹)", "m"), ("held", "Held (₹)", "m"), ("waiting", "Waiting (₹)", "m"), ("booked", "Booked (₹)", "m"))),
    "owed-now": Rep("Owed to each creator now", "finance.read", "/admin/books/liability", lambda d: d["creators"], (("handle", "Creator", ""), ("available", "Can be taken out (₹)", "m"), ("pending", "Not yet (₹)", "m"), ("held", "Held (₹)", "m"), ("payoutRequested", "Asked for (₹)", "m"), ("owed", "Owed (₹)", "m"), ("paidToDate", "Paid so far (₹)", "m")),
                    most=1000, always={"limit": "1000"}),
    "creator-statement": Rep("Statement of one creator", "finance.read", "/admin/books/statements/{id}", lambda d: d["lines"], (("date", "Day", ""), ("kind", "Kind", ""), ("orderId", "Order", ""), ("payoutId", "Payout", ""), ("gross", "Sale (₹)", "m"), ("commission", "LoopVib's fee (₹)", "m"), ("tax", "Tax (₹)", "m"), ("net", "For the creator (₹)", "m"),
                             ("status", "State", ""), ("reference", "Reference", ""), ("note", "Note", ""))),
    "orders-shared": Rep("Each payment: who got what", "finance.read", "/admin/books/settlement", lambda d: d["rows"], (("orderId", "Order", ""), ("paidAt", "Paid", ""), ("provider", "Payment company", ""), ("kind", "For", ""), ("creatorId", "Creator", ""), ("gross", "Paid (₹)", "m"), ("refunded", "Given back (₹)", "m"), ("creatorShare", "Creator (₹)", "m"),
                         ("platformNet", "LoopVib (₹)", "m"), ("status", "State", ""))),
    "invoices": Rep("Invoices and receipts", "finance.read", "/admin/finance/invoices", ITEMS, (("at", "Date", "t"), ("category", "For", ""), ("document", "Document", ""), ("number", "Number", ""), ("ref", "Reference", ""), ("customer", "Customer", ""), ("gross", "Total (₹)", "m"), ("taxable", "Before GST (₹)", "m"), ("cgst", "CGST (₹)", "m"), ("sgst", "SGST (₹)", "m"),
                    ("igst", "IGST (₹)", "m"), ("status", "State", ""), ("testMode", "Test", "y"))),
    **{f"plans-{k}": Rep(f"Subscriptions: {n}", "finance.read", "/admin/money/plans.csv", page="/admin/money/plans.csv", always={"by": k}) for k, n in (("plan", "by plan"), ("region", "by state"), ("renewal", "renewals"), ("cancellation", "cancellations"))},
    **{f"money-{k}": Rep(f"Money file: {n}", "finance.read", f"/admin/money/files/{k}", page="/admin/money/files", always={"format": "csv"}) for k, n in (("refunds", "refunds"), ("disputes", "disputes"), ("journal", "account book"), ("trial-balance", "trial balance"), ("credits", "credit notes"), ("service-credits", "service credits"),
       ("ad-wallet", "ad wallet"), ("gstr3b", "GST return 3B"), ("tcs-tds", "TCS and TDS"), ("payouts", "payouts"), ("utr-checks", "bank reference checks"))},
    "shop-desk": Rep("Shop: this list", None, "/admin/shop/files/{id}.csv", page="/admin/shop/desks/{id}", most=5000),
    # tax
    "gst": Rep("GST report", "finance.read", "/admin/gst/report.csv"),
    "gst-gap": Rep("GST at sale and in the books", "finance.read", "/admin/gst/mismatch", ITEMS, (("month", "Month", ""), ("sales", "At each sale (₹)", "m"), ("books", "In the books (₹)", "m"), ("gap", "Gap (₹)", "m"))),
    "reverse-charge": Rep("Reverse-charge book", "finance.read", "/admin/gst/rcm", ITEMS, (("at", "Added", "t"), ("supplier", "Supplier", ""), ("amount", "Amount (₹)", "m"), ("gst", "GST due (₹)", "m"), ("why", "Note", ""), ("by", "By", ""))),
    "ad-invoices": Rep("Ad invoices", "finance.read", "/admin/ads/invoices", lambda d: d["invoices"], (("number", "Invoice", ""), ("kind", "Kind", ""), ("month", "Month", ""), ("buyerGstin", "Buyer's GSTIN", ""), ("taxable", "Before GST (₹)", "m"), ("cgst", "CGST (₹)", "m"), ("sgst", "SGST (₹)", "m"), ("igst", "IGST (₹)", "m"), ("gross", "Total (₹)", "m")), most=500),
    "debit-notes": Rep("Debit notes", "finance.read", "/admin/finance/debit-notes", ITEMS, (("at", "Made", "t"), ("number", "Number", ""), ("ref", "For invoice", ""), ("amount", "Amount (₹)", "m"), ("reason", "Reason", ""), ("receivedAt", "Paid", "t")), most=300),
    # people, ads, help, the log
    "active-people": Rep("Active people by day", "analytics.read", "/admin/analytics/active", lambda d: d["series"], (("day", "Day", ""), ("dau", "Active people", "n"))),
    "coming-back": Rep("How many come back", "analytics.read", "/admin/analytics/retention", _cohorts, (("cohort", "Started", ""), ("size", "People", "n"), *((f"p{i}", f"{i}", "") for i in range(12)))),
    "modules": Rep("Use of each part", "analytics.read", "/admin/analytics/modules", ITEMS, (("part", "Part", ""), ("name", "What", ""), ("total", "Count", "n"), ("before", "The time before", "n"), ("peoplePerDay", "People a day", ""))),
    "overview": Rep("LoopVib in numbers", "analytics.read", "/admin/bi/overview", _bi, (("part", "Part", ""), ("what", "What", ""), ("value", "Number", ""))),
    "ads": Rep("Ads: shows, clicks and money", "finance.read", "/admin/ads/totals.csv"),
    "feed": Rep("Feed figures", "analytics.read", "/admin/fsi/analytics.csv"),
    "brands": Rep("Results for each brand", "marketing.read", "/admin/brand-cross/report.csv"),
    "help-queue": Rep("Help requests", "support.read", "/admin/support/queue", ALL, (("ticket", "Request", ""), ("statusLabel", "State", ""), ("priority", "Priority", ""), ("category", "About", ""), ("subject", "Subject", ""), ("department", "Team", ""), ("updatedAt", "Last change", "t")), most=1000, always={"limit": "1000"}),
    "help-report": Rep("Help report", "support.read", "/admin/support/reports.csv"),
    "complaints": Rep("Complaints by kind", "support.read", "/admin/speakup/report", lambda d: _keyed("category", d["byCategory"]), (("category", "Kind", ""), ("received", "Received", "n"), ("acknowledgedInTime", "Answered in time", "n"), ("resolved", "Closed", "n"), ("resolvedInTime", "Closed in time", "n"),
                      ("actioned", "Acted on", "n"), ("pending", "Open", "n"))),
    "action-log": Rep("Action log", "audit.read", "/admin/audit.csv", fix={"at_ms": "t"}, most=20_000, always={"limit": "20000"}),
}


def _show(v, kind: str) -> str:
    if v is None or v == "": return ""
    if kind in ("m", "M"): return f"{int(v) / 100:.2f}"
    if kind == "y": return "yes" if v else "no"
    if kind == "r": return f"{float(v):.2f}"
    if kind == "t": return dt.datetime.fromtimestamp(int(v) / 1000, IST).strftime("%Y-%m-%d %H:%M")
    return str(v)


def table(r: Rep, rows: list[dict], cut: bool, asked: dict) -> dict:
    """What money_book.as_file wants. Only money and counts are added up."""
    cols = r.cols; body = [[_show(x.get(k), t) for k, _, t in cols] for x in rows]
    total = [_n(len(rows))]
    for k, _, t in cols[1:]: total.append(_show(sum((x.get(k) or 0) for x in rows), t) if t in ("m", "r", "n") else "")
    return {"title": r.title, "header": [h for _, h, _ in cols], "rows": body, "total": total, "below": _below(cut, len(rows), asked)}

def _n(n: int) -> str: return "1 row" if n == 1 else f"{n} rows"

def _below(cut: bool, n: int, asked: dict) -> list[str]:
    said = ", ".join(f"{k}: {_show(v, 't') if re.fullmatch(r'1[0-9]{12}', v) else v}" for k, v in sorted(asked.items()) if v)
    return [*([f"Only the newest {n}: there may be more. Choose a shorter time or a filter."] if cut else []), *([f"Filters: {said}"[:300]] if said else []), f"Made {dt.datetime.now(IST).strftime('%Y-%m-%d %H:%M')} India time."]

def _plain(v: str) -> str: return v[1:] if v[:1] == "'" and v[1:2] in ("=", "+", "-", "@", "\t", "\r") else v      # csv_safe's mark: as_file puts it back in a CSV, Excel and PDF don't need it

def table_of_csv(r: Rep, text: str, asked: dict) -> dict:
    """An address that already answers a CSV file: the same rows."""
    rs = [x for x in csv.reader(io.StringIO(text.lstrip("﻿"))) if x] or [[r.title]]
    head, body = rs[0], rs[1:]; n = max(map(len, rs)); head = head + [""] * (n - len(head))
    kinds = [r.fix.get(h, "") for h in head]; body = [[_show(v, k) if k and v.lstrip("-").isdigit() else v for v, k in zip(map(_plain, x + [""] * (n - len(x))), kinds)] for x in body]
    total = [_n(len(body))] + [f"{sum(float(x[i] or 0) for x in body):.2f}" if k == "m" else "" for i, k in enumerate(kinds) if i]
    return {"title": r.title, "header": head, "rows": body, "total": total, "below": _below(bool(r.most) and len(body) >= r.most, len(body), asked)}


async def _ask(request: Request, path: str, q: dict) -> tuple[int, dict, bytes]:
    """The page's address, asked again inside the server: same person, same headers, so the same yes or no."""
    scope = {k: v for k, v in request.scope.items() if k not in ("route", "endpoint", "path_params", "router")}
    full = scope.get("root_path", "") + path
    scope |= {"method": "GET", "path": full, "raw_path": full.encode(), "query_string": urlencode(q).encode(), "path_params": {}}
    got: dict = {"status": 500, "headers": {}}; body = bytearray()
    async def receive(): return {"type": "http.request", "body": b"", "more_body": False}
    async def send(m):
        if m["type"] == "http.response.start": got.update(status=m["status"], headers={k.decode().lower(): v.decode("latin-1") for k, v in m.get("headers", [])})
        elif m["type"] == "http.response.body": body.extend(m.get("body", b""))
    from .flags_enforce import FeatureGateMiddleware      # a part an admin closed stays closed here too
    await FeatureGateMiddleware(request.app.router)(scope, receive, send)
    return got["status"], got["headers"], bytes(body)


def _on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "reportFiles") is True


def _may(name: str, request: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> tuple[Rep, str]:
    """Sync, before the page's own check: the switch, and the right to take this area's data out ("export")."""
    r = REPORTS.get(name)
    if not r or not _on(db): raise HTTPException(404, "Not available")
    a = perm(r.key)(request, u, db); who = a.handle
    db.commit(); return r, who      # no connection is held while the page's address is asked


@router.get("/admin/export/reports")
def every(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    """The reports this person may take out as a file, each with the address its page loads (the admin's button shows by it)."""
    from .perms import ALL as RIGHTS, user_perms
    if not _on(db): return {"on": False, "reports": []}
    mine = user_perms(db, a); out = lambda k: f"{k.split('.')[0]}.export"      # noqa: E731
    return {"on": True, "reports": [{"name": k, "title": r.title, "page": r.page} for k, r in REPORTS.items() if a.role == "owner" or r.key is None or r.key in mine and (out(r.key) in mine or out(r.key) not in RIGHTS or a.role == "auditor")]}


@router.get("/admin/export/reports/{name}")
async def one(name: str, request: Request, fmt: Literal["csv", "xlsx", "pdf"] = "csv", got: tuple = Depends(_may), db: Session = Depends(get_db)):
    r, who = got; asked = {k: v for k, v in request.query_params.items() if k not in ("fmt", "format", "limit", "offset", "before", "beforeId", "after")}
    if r.drop: asked = {}
    at, q = r.at, {**asked, **r.always}
    if "{id}" in at:
        if not re.fullmatch(r"[\w-]{1,40}", i := q.pop("id", "")): raise HTTPException(422, "Which one?")
        at = at.replace("{id}", i)
    rows: list = []; t = None; cut = False
    while True:
        code, head, body = await _ask(request, at, q)
        if code != 200:
            try: why = json.loads(body).get("detail")
            except (ValueError, AttributeError): why = None
            raise HTTPException(code if code >= 400 else 502, why or "This report can't be read now")
        if r.rows is None: t = table_of_csv(r, body.decode("utf-8-sig"), asked); break
        d = json.loads(body); new = r.rows(d); rows += new
        nxt = r.more(d, q) if r.more else None
        if not nxt: cut = bool(r.most) and len(rows) >= r.most; break
        if len(rows) >= MOST: cut = True; break
        q = {**q, **nxt}
    if t is None: t = table(r, rows, cut, asked)
    if fmt == "pdf" and len(t["rows"]) > MOST_PDF: raise HTTPException(400, f"{len(t['rows'])} rows are too many for a PDF. Take Excel, or choose a shorter time")
    def make():
        from .money_book import as_file
        f = as_file(t, f"{name}-{dt.datetime.now(IST).date().isoformat()}", fmt)
        audit(db, who, "report.export", f"{name} {fmt} {len(t['rows'])} rows {urlencode(asked)}"[:300]); db.commit(); return f
    return await run_in_threadpool(make)
