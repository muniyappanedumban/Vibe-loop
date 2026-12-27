"""Bills (REST_23 Z3; .coord/JOIN_API.md "Bills"): one page of everything a person paid, got back, waits for or was sent, each with its bill, and the bill by itself in Hush.
Reads what is there (orders, refunds, payouts, own_bills), keeps no copy and moves no money. Switches, all OFF: transactions, billPhoto, billSend, billHush. Off: My receipts and My bills
work as before. A bill is given to its owner only; somebody else's id and one that doesn't exist get the same answer. The copy for other people (copy=share) has no order number.
The picture (PNG) and the PDF are drawn from one list of lines (invoice_pdf.bill_lines / refund_lines). Nothing here learns to which chat a person sends a bill: their phone does that."""
import datetime as dt
import logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M, shop_papers as PA
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .models_recon import Refund
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["money"]); log = logging.getLogger("vibeloop.bills")
for _k, _needs in (("txLines", ["transactions"]), ("transactions", ["money"]), ("billPhoto", ["transactions", "invoicePdf"]), ("billSend", ["transactions", "invoicePdf"]), ("billHush", ["money"])):
    BASE["features"].setdefault(_k, False); META[_k] = ("money", "vibeloop8" if _k == "txLines" else "vibeloop9", "normal", _needs)
AUTO, SET, BOT, MOST = "billauto", ("bills", "settings"), "bot_loopvib", 500
STATES = ("paid", "refunded", "failed", "waiting", "received")
ENDED = {"failed": "failed", "expired": "failed", "cancelled": "failed", "taken_back": "refunded"}      # pay_words.phase of an order that is not paid (any more); every other one is still open: "waiting"


def _on(db: Session, u: M.User | None, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def need(db: Session, u: M.User) -> None:
    if not _on(db, u, "transactions"): raise HTTPException(404, "Not available")

def settings(db: Session) -> dict:
    r = db.get(M.KV, SET); v = r.value if r and isinstance(r.value, dict) else {}
    return {"words": str(v.get("words") or ""), "logo": v.get("logo") is not False, "kinds": v.get("kinds") if isinstance(v.get("kinds"), dict) else {}}

def name_of(kind: str) -> str:
    from .routes_my_orders import LABEL
    return LABEL.get(kind) or kind.replace("_", " ").capitalize()


# ---------------------------------------------------------------- the list
def _row(id_, kind, what, state, amount, currency, at, test=False, bill=False, open_=None, phase=None, way="") -> dict:
    """phase: what became of it more exactly (pay_words; refund_sent, refund_coming, refund_failed for money going back). credits: paid with service credits, so no money moved: shown, not counted."""
    return {"id": id_, "kind": kind, "what": what, "state": state, "amount": amount, "currency": currency, "at": at, "test": bool(test), "hasBill": bill, "open": open_, "phase": phase, "credits": way == "credits"}

def _rows(db: Session, u: M.User, span: tuple[int, int] | None = None, only: str | None = None) -> list[dict]:
    """Newest first, at most MOST of each sort. only: one payment or refund id, whatever its day."""
    from .money_limits import pending_ttl_ms
    from . import own_bills as OB, pay_words as W
    out = []; now = M.now_ms(); old = pending_ttl_ms(db); at = func.coalesce(M.Order.paid_at, M.Order.at); inside = lambda q, c: q.where(c >= span[0], c < span[1]) if span else q      # noqa: E731
    if only is None or only.startswith("ord_"):
        q = inside(select(M.Order).where(M.Order.user_id == u.id, M.Order.provider != "parts"), at)      # paid in parts: each part is a payment of its own here
        if only: q = q.where(M.Order.id == only)
        os_ = db.scalars(q.order_by(at.desc(), M.Order.id.desc()).limit(MOST)).all()
        back = set(db.scalars(select(Refund.order_id).where(Refund.order_id.in_([o.id for o in os_] or [""]), Refund.status == "processed")))
        for o in os_:
            ok = o.status in ("paid", "refunded") and o.paid_at is not None; ph = W.phase(db, o)
            state = ("refunded" if o.status == "refunded" and o.id not in back else "paid") if ok else ENDED.get(ph) or ("failed" if ph == "unpaid" and now - o.at > old else "waiting")      # "failed" reads "Not paid": never said of a payment that may have been taken
            out.append(_row(o.id, o.kind, name_of(o.kind), state, o.amount, o.currency, o.paid_at or o.at, o.test_mode, ok, phase=ph, way=o.provider))
    if only is None or only.startswith("back:"):
        when = func.coalesce(Refund.processed_at, Refund.at); q = inside(select(Refund, M.Order).join(M.Order, M.Order.id == Refund.order_id).where(M.Order.user_id == u.id, M.Order.provider != "parts", Refund.status != "rejected"), when)
        if only: q = q.where(Refund.id == only[5:])
        got = db.execute(q.order_by(when.desc(), Refund.id.desc()).limit(MOST)).all()
        from .routes_recon import over
        past = over(db, {r.order_id for r, _ in got if r.status == "failed"})      # done again since, or written down by mistake: nobody waits for that one
        for r, o in got:
            if r.id in past: continue
            done = r.status == "processed"; out.append(_row(f"back:{r.id}", o.kind, name_of(o.kind), "refunded" if done else "failed" if r.status == "failed" else "waiting", r.amount, o.currency, r.processed_at or r.at, o.test_mode, done,
                                                            phase="refund_sent" if done else "refund_failed" if r.status == "failed" else "refund_coming", way=o.provider) | {"owed": o.status == "voided"})      # owed: it was never counted as paid
    if only is None or only.startswith("out:"):
        q = inside(select(M.Payout).where(M.Payout.creator_id == u.id, M.Payout.status == "paid"), M.Payout.at)
        if only: q = q.where(M.Payout.id == only[4:])
        from .payout_tax import many, rs
        gone = db.scalars(q.order_by(M.Payout.at.desc()).limit(MOST)).all(); tax = {i: int(v.get("tax") or 0) for i, v in many(db, [p.id for p in gone]).items()}
        for p in gone: out.append(_row(f"out:{p.id}", "payout", "Earnings sent to you" + (f" ({rs(t)} tax held back)" if (t := tax.get(p.id)) else ""), "received", p.amount_paise - (t or 0), "INR", p.at))
    if only is None and _on(db, u, "ownBills"):
        from .models_shop import ShopOrder, ShopOrderPart
        mine = OB.items(db, u, "", span=span); parts = [x["id"] for x in mine if x["source"] == "shop"]
        online = set(db.scalars(select(ShopOrderPart.id).join(ShopOrder, ShopOrder.id == ShopOrderPart.order_id).join(M.Order, M.Order.id == ShopOrder.pay_order_id).where(ShopOrderPart.id.in_(parts or [""]), M.Order.paid_at.is_not(None))))
        for x in mine:      # an order of the shop paid online is in the list already, as a payment
            if x["id"] not in online: out.append(_row(f"{x['source']}:{x['id']}", x["source"], x["title"], "paid", x["amount"], "INR", x["at"], x["test"], False, x.get("open")))
    return sorted(out, key=lambda x: (-x["at"], x["id"]))

def span_of(month: str | None) -> tuple[int, int] | None: return PA.period("month", f"{month}-01") if month else None

def mine(db: Session, u: M.User, month: str | None = None, limit: int = 50) -> list[dict]:
    """For RAJI and others in the server: the person's own rows, nothing written."""
    return _rows(db, u, span_of(month))[:limit]

def can(db: Session, u: M.User) -> dict:
    pdf = _on(db, None, "invoicePdf"); return {"file": pdf, "photo": pdf and _on(db, u, "billPhoto"), "send": pdf and _on(db, u, "billSend"), "auto": _on(db, u, "billHush")}

@router.get("/me/transactions")
def listing(month: str | None = Query(None, pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), state: Literal["paid", "refunded", "failed", "waiting", "received"] | None = None, kind: str | None = Query(None, max_length=32),
            q: str | None = Query(None, max_length=60), before: str | None = Query(None, max_length=90, pattern=r"^\d{1,15}~.{1,70}$"), limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); every = _rows(db, u, span_of(month)); names = {x["kind"]: x["what"] if x["state"] != "received" and ":" not in x["id"] else "Earnings" if x["kind"] == "payout" else name_of(x["kind"]) for x in reversed(every)}
    rows = [x for x in every if (not state or x["state"] == state) and (not kind or x["kind"] == kind)]
    if q and (w := q.strip().lower()): rows = [x for x in rows if w in x["what"].lower() or w in x["id"].lower() or (x["amount"] is not None and w.replace(",", "").lstrip("₹") in f"{x['amount'] / 100:.2f}")]
    if before: t, last = before.split("~", 1); rows = [x for x in rows if (-x["at"], x["id"]) > (-int(t), last)]
    tot = lambda s: sum(x["amount"] or 0 for x in every if x["state"] == s and not x["test"] and not x["credits"] and not x.get("owed") and x["currency"] == "INR")      # noqa: E731
    return {"items": rows[:limit], "next": f"{rows[limit - 1]['at']}~{rows[limit - 1]['id']}" if len(rows) > limit else None, "kinds": [{"id": k, "name": n} for k, n in sorted(names.items(), key=lambda x: x[1])],
            "totals": {s: tot(s) for s in ("paid", "refunded", "received")} if month else None, "can": can(db, u), "auto": auto_on(db, u.id)}


# ---------------------------------------------------------------- one bill
def _one(db: Session, u: M.User, tid: str) -> dict:
    x = next(iter(_rows(db, u, only=tid)), None) if tid.startswith(("ord_", "back:", "out:")) else None
    if not x: raise HTTPException(404, "Payment not found")
    return x

def lines(db: Session, u: M.User, x: dict, share: bool) -> dict:
    """The one list of lines: the page, the PDF and the picture say exactly this."""
    from . import invoice_pdf as P
    from .gst import seller_now
    from .gst_series import number_for
    from .routes_my_orders import _doc
    from .tax_rules import sac_for
    s = settings(db); who = u.name or u.handle
    if x["id"].startswith("back:"):
        r = db.get(Refund, x["id"][5:])
        out = P.refund_lines({"id": r.id, "orderId": r.order_id, "amount": r.amount, "reason": r.reason, "providerRef": r.provider_ref, "processedAt": r.processed_at, "number": number_for(db, f"refund:{r.id}"),
                              "invoiceNo": number_for(db, f"sale:{r.order_id}"), "testMode": x["test"]}, seller_now(db), who, share)
    else: d = _doc(db, db.get(M.Order, x["id"]), True); out = P.bill_lines({**d, "sac": sac_for(db, d["kind"])}, seller_now(db), who, share)
    if s["words"]: out["below"] = [*out["below"], s["words"]]
    return {**out, "logo": s["logo"]}

def shown(L: dict) -> list[list[str]]:
    """What stands on it, for the person to read before it goes to somebody."""
    return [["Paper", L["title"]], *[["From" if i == 0 else "", w] for i, w in enumerate(L["left"])], *[["", w] for w in L["right"]], *[["To" if i == 0 else "", w] for i, w in enumerate(L["to"])], *L["rows"][1:], *[["", w] for w in L["below"]]]

def told(db: Session, o: M.Order) -> dict:
    """Who got it, the payer's own bank number (UTR) and what happened when. "checking" is not paid: only paid_at says paid. The payer's bank or UPI ID isn't here, because nobody tells the server."""
    from . import pay_direct as PD
    v = {}; to = None
    if o.provider == PD.PROVIDER:
        r, s = db.get(M.KV, (PD.NS, o.id)), db.get(M.KV, ("order_upi", o.id)); v, s = dict(r.value or {}) if r else {}, dict(s.value or {}) if s else {}
        to = {"name": s.get("payee") or PD.seller(db), "upiId": v.get("to") or s.get("upiId")}
    steps = [("started", o.at)]
    for b in v.get("before") or []: steps += [("sent", b.get("at")), ("not_found", None)]
    if v.get("utr"): steps.append(("sent", v.get("at")))
    if v.get("state") == "refused": steps.append(("not_found", v.get("done")))
    checking = o.status == "created" and v.get("state") == "waiting"
    if checking: steps.append(("checking", None))
    if o.paid_at: steps.append(("paid", o.paid_at))
    elif o.status in ("failed", "voided"): steps.append((o.status, None))
    for r in db.scalars(select(Refund).where(Refund.order_id == o.id, Refund.status.in_(("requested", "processed"))).order_by(Refund.at)):
        steps.append(("refund_asked", r.at, r.amount))
        if r.status == "processed": steps.append(("refunded", r.processed_at, r.amount))
    return {"to": to, "utr": v.get("utr"), "checking": checking, "steps": [{"key": k, "at": at, **({"amount": more[0]} if more else {})} for k, at, *more in steps]}

def detail(db: Session, u: M.User, x: dict, bill: dict | None) -> dict:
    """txLines (OFF): what one payment was made of, as the server keeps it: the order's own cost lines, GST from the bill, how it was paid, its reference, its time.
    A line the server doesn't know is left out, never guessed. The person's own view only: none of it goes on the copy for others."""
    tid, out = x["id"], {"at": x["at"], "lines": [], "gst": None, "way": None, "ref": None, "number": None, "by": {"name": u.name, "handle": u.handle}}
    if tid.startswith("ord_"):
        from .models_shop import ShopOrder, ShopOrderPart
        from .routes_my_orders import label_of
        from .shop_pay import papers
        o = db.get(M.Order, tid); so = db.get(ShopOrder, o.ref_id) if o.kind == "shop_order" and o.ref_id else None
        if so and so.buyer_id == u.id:
            out |= {"lines": [{"key": str(c.get("key") or ""), "name": str(c.get("name") or ""), "amount": int(c["amount"])} for c in so.costs or [] if isinstance(c, dict) and c.get("amount")], "number": so.number, "way": so.pay_way or None}
            ds = [d for p in db.scalars(select(ShopOrderPart).where(ShopOrderPart.order_id == so.id)) for d in papers(db, p) if d.get("kind") == "bill"]
            if ds and (t := sum(int(d.get("tax") or 0) for d in ds)): out["gst"] = {"tax": t, "taxable": sum(int(d["total"]) for d in ds) - t}
        else: out["lines"] = [{"key": "item", "name": label_of(db, o), "amount": o.amount}]
        if (tax := (bill or {}).get("tax")) and not out["gst"]: out["gst"] = {"tax": tax["cgst"] + tax["sgst"] + tax["igst"], "taxable": tax["taxable"], "cgst": tax["cgst"], "sgst": tax["sgst"], "igst": tax["igst"], "rateBps": tax.get("rateBps")}
        if o.paid_at: out |= {"way": out["way"] or ("credits" if o.provider == "credits" else "online"), "ref": o.provider_ref or None, "at": o.paid_at}
        out |= told(db, o)
    elif tid.startswith("back:") and (r := db.get(Refund, tid[5:])):
        out |= {"lines": [{"key": "refund", "name": "", "amount": r.amount}], "way": "back", "ref": r.provider_ref if r.status == "processed" else None}
    return out

@router.get("/me/transactions/{tid}")
def one(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); x = _one(db, u, tid); bill = None
    if x["hasBill"] and tid.startswith("ord_"):
        from .routes_my_orders import _doc
        bill = _doc(db, db.get(M.Order, tid), True)
    return {**x, "bill": bill, "shared": shown(lines(db, u, x, True)) if x["hasBill"] else [], "can": can(db, u), **({"detail": detail(db, u, x, bill)} if _on(db, u, "txLines") else {})}

@router.get("/me/transactions/{tid}/file")
def file(tid: str, format: Literal["pdf", "png"] = "pdf", copy: Literal["own", "share"] = "own", u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from . import invoice_pdf as P
    need(db, u); c = can(db, u)
    if not c["file"] or (format == "png" and not c["photo"]): raise HTTPException(404, "Not available")
    x = _one(db, u, tid)
    if not x["hasBill"]: raise HTTPException(404, "There is no bill for this one yet")
    L = lines(db, u, x, copy == "share"); body = P.picture(L) if format == "png" else P.render_lines(L); name = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in L["no"])[:60]
    return Response(body, media_type="image/png" if format == "png" else "application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.{format}"', "Cache-Control": "private, no-store"})


# ---------------------------------------------------------------- the bill by itself in Hush
def _pair(uid: str) -> str: return f"loopvib:{uid}"

def _conv(db: Session, uid: str) -> M.Conv | None: return db.scalar(select(M.Conv).where(M.Conv.pair_key == _pair(uid)))

def auto_on(db: Session, uid: str) -> bool:
    """On unless they turned it off here or left the chat."""
    r = db.get(M.KV, (AUTO, uid)); c = _conv(db, uid)
    return not (r and isinstance(r.value, dict) and r.value.get("off")) and (c is None or uid in c.members)

class AutoIn(BaseModel): on: bool

@router.put("/me/transactions/auto")
def auto(b: AutoIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    need(db, u); r = kv_lock(db, AUTO, u.id, {}); r.value = {} if b.on else {"off": True}; c = _conv(db, u.id)
    if b.on and c is not None and u.id not in c.members: c.members = [u.id]
    db.commit(); return {"auto": auto_on(db, u.id)}

def _tell(conv: str, mid: str) -> None:
    from .db import SessionLocal
    from .routes_chat import publish_msg
    with SessionLocal() as db:
        if (c := db.get(M.Conv, conv)) and (m := db.get(M.ChatMsg, mid)): publish_msg(db, c, m)

# The owner's six messages (REST_23 Z6, section 11). what: the letters of the message's id, the words, what the button under it opens.
SAID = {"paid": ("bill", "Payment successful!\n\nYour payment of {a} for {n} has been verified.\nOrder ID: {o}\n\nYour receipt is here. You can go on following your order in LoopVib."),
        "wait": ("wait", "Your payment of {a} for {n} is being verified. Please don't pay again until the status is confirmed.\nOrder ID: {o}"),
        "over": ("over", "Your payment of {a} for {n} was unsuccessful. You can try again securely from the same order.\nOrder ID: {o}"),
        "asked": ("ask", "Your refund for {n} has been requested. You can see its status here.\nOrder ID: {o}"),
        "refund": ("back", "Your refund for {n} has been sent. Banks usually show it after a few working days.\nOrder ID: {o}")}

def _post(db: Session, uid: str, mid: str, text: str, go: dict) -> bool:
    """One line in the person's own chat with LoopVib, never the same one twice. No advertising: the admin's words go on the bill only."""
    from . import push
    from .session_end import after_commit
    c = _conv(db, uid)
    if c is None:
        c = M.Conv(title="LoopVib", group=True, members=[uid], created_by=BOT, pair_key=_pair(uid), state={"_g": {"owner": BOT, "admins": [], "onlyAdminsPost": True, "official": True}}); db.add(c); db.flush()
    if db.get(M.ChatMsg, mid): return False
    db.add(M.ChatMsg(id=mid, conv_id=c.id, sender=BOT, kind="text", text=text, ref={"type": "bot", "id": "loopvib", "name": "LoopVib", **go})); c.last_at = M.now_ms()
    db.flush(); after_commit(db, push.POOL.submit, _tell, c.id, mid); return True

def forget(db: Session, uid: str) -> None:
    """Erasing an account: LoopVib's chat with them holds only their own payments and nobody else is in it, so all of it goes (receipts go by the database)."""
    if c := _conv(db, uid): db.execute(delete(M.ChatMsg).where(M.ChatMsg.conv_id == c.id)); db.delete(c)

def _words(o: M.Order, what: str) -> str:
    from .pay_notices import money
    return SAID[what][1].format(a=money(o.amount) if o.currency == "INR" else f"{o.currency} {o.amount / 100:.2f}", n=name_of(o.kind), o=o.id)

def say(db: Session, o: M.Order, what: str, key: str | None = None) -> None:
    """From pay_notices.tell only: after the server's own event, under the order's lock, saved with it. Each event once. One that can't be posted never holds up a payment."""
    from .config import IS_PROD
    try:
        u = db.get(M.User, o.user_id)
        if what not in SAID or u is None or (o.test_mode and IS_PROD) or settings(db)["kinds"].get(o.kind) is False or not _on(db, u, "billHush") or not auto_on(db, u.id): return
        of = (key or "").split(":")[0] if what in ("asked", "refund") else ""
        with db.begin_nested(): new = _post(db, u.id, f"cm_{SAID[what][0]}_{of or o.id}"[:40], _words(o, what), {"bill": f"back:{of}" if of else o.id})
        if new and what == "paid" and not _on(db, None, "invoiceNotice"): db.add(M.Notice(user_id=u.id, kind="payment", title="Your bill is ready", body="Open it in Transactions.", route="Transactions"))
    except Exception as e: log.warning("not said in Hush: %s", type(e).__name__)      # noqa: BLE001

def _accepted(db: Session, o, p, frm: str, to: str) -> None:
    """shop_orders.move: the store said yes. Not when the order was only placed or paid."""
    if (frm, to) != ("placed", "accepted"): return
    try:
        u = db.get(M.User, o.buyer_id)
        if u is None or not _on(db, u, "billHush") or not auto_on(db, u.id): return
        with db.begin_nested(): _post(db, u.id, f"cm_yes_{p.id}"[:40], f"Your order has been confirmed by the store. You can follow it here.\nOrder: {o.number}", {"order": o.id})
    except Exception as e: log.warning("not said in Hush: %s", type(e).__name__)      # noqa: BLE001

def _listen() -> None:
    from . import shop_orders
    if _accepted not in shop_orders.ON_MOVE: shop_orders.ON_MOVE.append(_accepted)
_listen()


# ---------------------------------------------------------------- staff
def _kinds(db: Session) -> list[dict]:
    from .money_pauses import KINDS
    s = settings(db)["kinds"]; return [{"kind": k, "name": name_of(k), "auto": s.get(k) is not False} for k in KINDS]

@router.get("/admin/bills")
def staff(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)): s = settings(db); return {"words": s["words"], "logo": s["logo"], "kinds": _kinds(db), "photoReady": True}

class SetIn(BaseModel): words: str | None = Field(None, max_length=300); logo: bool | None = None; kinds: dict[str, bool] | None = Field(None, max_length=60); reason: str = Field(min_length=3, max_length=300)

@router.put("/admin/bills")
def staff_set(b: SetIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    from .money_pauses import KINDS
    if bad := [k for k in b.kinds or {} if k not in KINDS]: raise HTTPException(422, f"Unknown kind: {', '.join(bad)[:100]}")
    r = kv_lock(db, *SET, {}); v = dict(r.value or {})
    if b.words is not None: v["words"] = " ".join(b.words.split())
    if b.logo is not None: v["logo"] = b.logo
    if b.kinds: v["kinds"] = {**(v.get("kinds") or {}), **b.kinds}
    r.value = v; audit(db, a.handle, "bills.settings", f"{', '.join(k for k in ('words', 'logo', 'kinds') if getattr(b, k) is not None)}: {b.reason}"); db.commit(); return staff(a, db)

class AgainIn(BaseModel): reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/bills/{oid}/again")
def again(oid: str, b: AgainIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    o = db.scalar(select(M.Order).where(M.Order.id == oid).with_for_update()); u = db.get(M.User, o.user_id) if o else None
    if not o or not u or o.status not in ("paid", "refunded") or not o.paid_at: raise HTTPException(404, "No bill for this payment")
    if not _on(db, u, "billHush") or not auto_on(db, u.id): raise HTTPException(409, "This person gets no bills in Hush")
    n = db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.sender == BOT, M.ChatMsg.id.startswith(f"cmb{o.id[4:]}", autoescape=True))); _post(db, u.id, f"cmb{o.id[4:]}_{n + 1}"[:40], _words(o, "paid"), {"bill": o.id})
    audit(db, a.handle, "bills.again", f"{o.id}: {b.reason}"); db.commit(); return {"sent": True, "at": dt.datetime.now(dt.timezone.utc).isoformat()}
