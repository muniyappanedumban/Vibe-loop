"""Payment ways per kind (owner 21 Dec, "admin control button based"): gateway (today), the company's own UPI ID, or the seller's own UPI ID.
Switches, all OFF: payDirectUpi (the company's UPI ID), paySellerUpi (the seller's). Each also on/off per person (config layers).
Mode per kind: KV money/modes {kind: "gateway"|"direct"|"seller"}; anything not set, or a mode whose switch is off, is the gateway.

Company UPI (mode "direct"): the order is saved with provider "upi_direct" and no gateway is called. The phone gets a upi:// link and the
same text for a QR, with the company UPI ID the admin typed (money/direct; never filled in here). The payer types the 12-digit UTR from
their UPI app; staff with finance rights compare it with the bank statement and mark it paid or turned down. Only that staff check pays
the order, through routes_money.mark_paid, so the receipt, notices and books are the same as for a gateway. LoopVib never asks for a PIN.

  GET/PUT /admin/money/pay-modes          {modes: {kind: mode}, direct: {upiId, payee}}   finance (PUT: finance write, audited)
  POST    /me/orders/{oid}/utr            {utr}            the payer's reference, once per order (409 after); again, with other digits, when our team didn't find the first
  POST    /admin/money/upi-qr/read        {image}   finance write: reads the company's own QR picture on this server and gives back its UPI ID and name; saves nothing
  GET     /admin/money/upi-qr?upiId=&payee=         finance: the QR picture made from the typed UPI ID, to look at and scan before it is saved
  GET     /admin/money/utr-checks?state=  waiting | paid | refused
                                          refused: only payments that can still be completed, so one found later isn't lost
  POST    /admin/money/utr-checks/{oid}   {ok, note, utr?}  finance write; a UTR used on another order is refused. ok also for one that was refused before (the money came later, or was
                                          overlooked); utr: an earlier number of the payer's, when the money came with that one"""
import logging, re
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, cast, func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put, kv_lock
from .perms import perm
from .security import current_user, audit

router = APIRouter(tags=["money"]); log = logging.getLogger("vibeloop.money")
OPEN = ("created", "expired")      # a UTR is taken for both: an expired one was only closed because nobody told us of any money
PROVIDER, NS = "upi_direct", "utr_check"
UTRS = 4      # a wrong number can be sent again this often in all; then a person helps
MODES = ("gateway", "direct", "seller")
for _f in ("payDirectUpi", "paySellerUpi"): BASE["features"].setdefault(_f, False); META.setdefault(_f, ("money", "vibeloop5", "money", []))
VPA = re.compile(r"^[a-zA-Z0-9.\-_]{2,256}@[a-zA-Z]{2,64}$"); UTR = re.compile(r"^[0-9]{12}$")

def _kv(db: Session, key: str) -> dict:
    if key == "direct":
        from .pay_config import promote
        promote(db)      # a guarded change whose cooling-off is over (pay_config)
    r = db.get(M.KV, ("money", key)); return dict(r.value or {}) if r else {}

def mode(db: Session, u: M.User | None, kind: str) -> str:
    """The way this kind is paid for this person now; the gateway unless the admin chose another way AND its switch is on for them."""
    from .realtime import feature
    m = _kv(db, "modes").get(kind, "gateway")
    if m == "direct" and feature(db, u, "payDirectUpi") is True and _kv(db, "direct").get("upiId"): return "direct"
    if m == "seller" and feature(db, u, "paySellerUpi") is True: return "seller"
    return "gateway"

def stopped(db: Session) -> bool:
    """"Stop all payments" (pay_live.py) holds for every way to pay: nothing new is shown or begun. A UTR for what was begun is still taken."""
    r = db.get(M.KV, ("money", "goLive")); return bool(r and isinstance(r.value, dict) and r.value.get("stopped") is True)

def can(db: Session, u: M.User | None, kind: str) -> bool:
    """Our own UPI ID takes this kind now. Asked wherever "is there any way to pay" was only a question about payment companies."""
    return mode(db, u, kind) == "direct" and not stopped(db)

def seller(db: Session) -> str:
    """The name on our own UPI payments when finance typed none beside the UPI ID: the registered seller of the GST settings (owner, 27 Dec)."""
    from .gst import seller_now
    return seller_now(db)["legalName"].strip() or "LoopVib"

def intent(db: Session, o: M.Order) -> dict:
    from .pay_accounts import active, of
    d = of(db, o.id) or _kv(db, "direct"); name = d.get("payee") or seller(db); q = urlencode({"pa": d["upiId"], "pn": name[:50], "am": f"{o.amount / 100:.2f}", "cu": "INR", "tn": o.id[:35], "tr": o.id[:35]})
    return {"intent": f"upi://pay?{q}", "qr": f"upi://pay?{q}", "upiId": d["upiId"], "payee": name, "accounts": [{"id": x["id"], "upiId": x["upiId"], "name": x["label"] or x["payee"]} for x in active(db)], "amount": o.amount, "until": o.at + __import__("app.money_limits", fromlist=["x"]).own_upi_ttl_ms(db), "next": "Pay in your UPI app, then type the 12-digit UTR it shows"}

def start(db: Session, u: M.User, *, kind: str, ref_id: str, creator_id: str | None, amount: int, currency: str, note: str, on_created=None) -> dict | None:
    """Called by routes_money.create_order after its checks (pauses, rupees, amount, shown). None: go on with the gateway."""
    if mode(db, u, __import__("app.pay_parts", fromlist=["under"]).under(db, kind, ref_id)) != "direct": return None
    o = db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == kind, M.Order.ref_id == ref_id, M.Order.amount == amount, M.Order.provider == PROVIDER, M.Order.status == "created").limit(1))
    if not o:      # one open order for the same thing: a second tap can't make two
        from .money_settled import may_begin
        may_begin(db, u.id, creator_id)      # not for, and not to, somebody whose account is being deleted
        o = M.Order(user_id=u.id, kind=kind, ref_id=ref_id, creator_id=creator_id, amount=amount, currency=currency, provider=PROVIDER, test_mode=False, note=note[:200], status="created")
        db.add(o); db.flush()
        if on_created: on_created(o)
        from .pay_accounts import active, show
        show(db, o.id, active(db)[0])      # what this payer sees stays, also when the default changes meanwhile
        audit(db, u.handle, "order.create", f"{o.id} {kind} {amount} {currency} via company UPI")
    db.commit()
    return {"orderId": o.id, "status": o.status, "payUrl": None, "sandbox": False, "testMode": False, "direct": intent(db, o),
            "message": "Pay with your UPI app, then type the UTR. Your order is confirmed after our team checks the payment."}

def seller_vpa(db: Session, store) -> str | None:
    """The store owner's own UPI ID (the one they keep in Hush, chat_upi: encrypted, never shown to anybody else)."""
    from .chat_upi import _vpa
    o = db.get(M.User, store.owner_id); return _vpa(o) if o else None

@router.get("/shop/orders/{oid}/seller-upi")
def seller_upi(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The buyer's link to pay the store itself: its UPI ID, the amount, the order number. Only for the buyer of an open order of that way."""
    from .models_shop import ShopOrder as O, ShopOrderPart as P, ShopStore as S
    o = db.get(O, oid)
    if not o or o.buyer_id != u.id or o.pay_way != "seller_upi": raise HTTPException(404, "Not found")
    p = db.scalars(select(P).where(P.order_id == o.id)).first()
    if not p or p.state in ("cancelled", "refused"): raise HTTPException(409, {"code": "not_open", "message": "This order can't be paid now"})
    st = db.get(S, p.store_id) if p else None; v = seller_vpa(db, st) if st else None
    if not v: raise HTTPException(409, {"code": "no_upi", "message": "The store has no UPI ID now: pay it at the door, or ask the store"})
    q = urlencode({"pa": v, "pn": (st.name or "")[:50], "am": f"{o.total / 100:.2f}", "cu": "INR", "tn": o.number[:35]})
    return {"intent": f"upi://pay?{q}", "qr": f"upi://pay?{q}", "amount": o.total, "store": st.name, "number": o.number,
            "note": "This money goes straight to the store. Refunds come from the store; LoopVib keeps the record and steps in if it doesn't."}

class UtrIn(BaseModel): utr: str = Field(min_length=12, max_length=12)

def sent(v: dict | None) -> list[str]:
    """Every number the payer gave for one payment, the newest first."""
    v = v or {}; return [x for x in (v.get("utr"), *(b.get("utr") for b in reversed(v.get("before") or []))) if x]

def found(v: dict, utr: str) -> dict:
    """The number the money came with stands on the payment; the others stay on its record."""
    if utr == v["utr"]: return v
    was = next(b for b in v["before"] if b["utr"] == utr)
    return {**v, "utr": utr, "at": was.get("at") or v.get("at"), "before": [*(b for b in v["before"] if b["utr"] != utr), {"utr": v["utr"], "at": v.get("at"), "note": v.get("note")}]}

@router.post("/me/orders/{oid}/utr")
def give_utr(oid: str, b: UtrIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_my_orders import own
    if not UTR.match(b.utr): raise HTTPException(422, "A UTR is 12 digits")
    o = own(db, u, oid)
    if o.provider != PROVIDER: raise HTTPException(404, "Not found")
    if o.status not in OPEN: raise HTTPException(409, {"code": "not_open", "message": "This payment can't take a UTR now"})
    r = kv_lock(db, NS, oid, {}); was = dict(r.value or {})
    if was.get("utr") and was.get("state") != "refused": raise HTTPException(409, {"code": "sent", "message": "A UTR was sent for this payment already; our team is checking it"})
    before = [*(was.get("before") or []), {"utr": was["utr"], "at": was.get("at"), "note": was.get("note")}] if was.get("utr") else []      # one wrong digit must not close the way: what was sent before stays on the record, for our team
    if b.utr in [x["utr"] for x in before]: raise HTTPException(409, {"code": "same", "message": f"We looked for this UTR and didn't find it. Check the 12 digits in your UPI app. If they are right, write to us with the number {oid} and a person looks again"})
    if len(before) >= UTRS: raise HTTPException(409, {"code": "many", "message": f"{UTRS} UTRs were sent for this payment. Write to us in Help and a person looks at it with you"})
    r.value = {"utr": b.utr, "uid": u.id, "amount": o.amount, "kind": o.kind, "state": "waiting", "at": M.now_ms(), "to": (__import__("app.pay_accounts", fromlist=["of"]).of(db, oid) or {}).get("upiId"), **({"before": before} if before else {})}
    audit(db, u.handle, "pay.utr", f"{oid}"); db.commit(); return {"ok": True, "state": "waiting"}

class ModesIn(BaseModel):
    modes: dict[str, str] = {}; upiId: str | None = Field(None, max_length=256); payee: str | None = Field(None, max_length=50)
    qr: str | None = Field(None, max_length=200); accountNo: str | None = Field(None, max_length=18); ifsc: str | None = Field(None, max_length=11); bank: str | None = Field(None, max_length=60)      # owner 22 Dec: typed by the admin, never in code
    reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/money/pay-modes")
def get_modes(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    from .money_pauses import NAMES
    m = _kv(db, "modes"); d = _kv(db, "direct")
    return {"kinds": [{"kind": k, "name": n, "mode": m.get(k, "gateway")} for k, n in NAMES.items()], "modes": MODES,
            "direct": {"upiId": d.get("upiId") or "", "payee": d.get("payee") or "", "qr": d.get("qr") or "", "bank": d.get("bank") or "",
                       "accountSet": bool(d.get("accountNo")), "accountEnd": (__import__("app.pay_config", fromlist=["x"]).account(d) or "")[-4:], "ifsc": d.get("ifsc") or "", "needs": None if d.get("upiId") else "Type the company UPI ID first"},
            "switches": {"direct": "payDirectUpi", "seller": "paySellerUpi"}}

@router.put("/admin/money/pay-modes")
def put_modes(b: ModesIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from .money_pauses import NAMES
    bad = [k for k, v in b.modes.items() if k not in NAMES or v not in MODES]
    if bad: raise HTTPException(422, f"Unknown kind or way: {', '.join(bad)[:200]}")
    if b.upiId is not None and b.upiId and not VPA.match(b.upiId): raise HTTPException(422, "That isn't a UPI ID (name@bank)")
    if b.qr and not re.fullmatch(r"/media/[\w./-]{1,180}\.(png|jpg|jpeg|webp)", b.qr): raise HTTPException(422, "Upload the QR picture in LoopVib first")
    if b.accountNo and not re.fullmatch(r"\d{9,18}", b.accountNo): raise HTTPException(422, "An account number is 9 to 18 digits")
    if b.ifsc and not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", b.ifsc.upper()): raise HTTPException(422, "That isn't an IFSC")
    from . import pay_config as PC
    if PC.on(db) and any(v is not None for v in (b.upiId, b.payee, b.qr, b.accountNo, b.ifsc, b.bank)): raise HTTPException(409, {"code": "guarded", "message": "Business payment details change through the approval form (pay config)"})
    m = {**_kv(db, "modes"), **b.modes}; kv_put(db, "money", "modes", m)      # only after every check above: a refused form changes nothing
    vals = (("upiId", b.upiId), ("payee", b.payee), ("qr", b.qr), ("accountNo", b.accountNo), ("ifsc", b.ifsc.upper() if b.ifsc else b.ifsc), ("bank", b.bank))
    if any(v is not None for _, v in vals):
        d = _kv(db, "direct"); d.update(PC.seal({k: v for k, v in vals if v is not None})); kv_put(db, "money", "direct", d)
    audit(db, a.handle, "pay.modes", f"{b.modes} upi={'set' if b.upiId else 'same'} account={'set' if b.accountNo else 'same'}: {b.reason}"[:300]); db.commit(); return get_modes(a, db)

class QrIn(BaseModel): image: str = Field(min_length=40, max_length=5_600_000)      # base64, up to 4 MB

@router.post("/admin/money/upi-qr/read")
def read_qr(b: QrIn, a: M.User = Depends(perm("finance"))):
    """The UPI ID and name inside a QR picture (Google Pay, PhonePe, Paytm, BHIM or the bank's). Read here with OpenCV, sent nowhere, kept nowhere."""
    import base64, binascii
    from urllib.parse import parse_qs, urlsplit
    import cv2, numpy as np
    from io import BytesIO
    from PIL import Image
    try: raw = base64.b64decode(b.image, validate=True)
    except (binascii.Error, ValueError): raise HTTPException(422, "That isn't a picture")
    if not raw.startswith((b"\x89PNG", b"\xff\xd8\xff", b"RIFF")): raise HTTPException(422, "Use a PNG, JPG or WebP picture")
    try: w, h = Image.open(BytesIO(raw)).size      # the size is read from the header before the picture is opened
    except Exception: raise HTTPException(422, "That picture can't be opened")
    if w * h > 40_000_000: raise HTTPException(422, "That picture is too large. Crop it to the QR code")
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
    if img is None: raise HTTPException(422, "That picture can't be opened")
    text = ""
    for k in (1.0, 0.5, 2.0):
        if k > 1 and max(img.shape) > 1600: continue
        try: text = cv2.QRCodeDetector().detectAndDecode(img if k == 1 else cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC))[0]
        except cv2.error: text = ""
        if text: break
    if not text: raise HTTPException(422, "No QR code found. Use a clear picture of the whole code, or type the UPI ID")
    q = parse_qs(urlsplit(text).query) if text.lower().startswith("upi://pay") else {}; v = (q.get("pa") or [""])[0].strip()
    if not VPA.match(v): raise HTTPException(422, "This QR code isn't a UPI payment code. Type the UPI ID instead")
    return {"upiId": v, "payee": re.sub(r"\s+", " ", (q.get("pn") or [""])[0]).strip()[:50]}

@router.get("/admin/money/upi-qr")
def draw_qr(upiId: str = Query(max_length=256), payee: str = Query("", max_length=50), a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    if not VPA.match(upiId): raise HTTPException(422, "That isn't a UPI ID (name@bank)")
    return {"picture": picture(f"upi://pay?{urlencode({'pa': upiId, 'pn': payee.strip() or seller(db), 'cu': 'INR'})}")}

def picture(link: str) -> str:
    import base64
    import cv2, numpy as np
    code = cv2.QRCodeEncoder.create().encode(link)
    if code.shape[0] < 21: raise HTTPException(500, "The QR code could not be made")
    big = cv2.resize(cv2.copyMakeBorder(code, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255), None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    return "data:image/png;base64," + base64.b64encode(cv2.imencode(".png", np.asarray(big))[1].tobytes()).decode()

_AT = cast(M.KV.value["at"].as_string(), BigInteger)      # the database sorts and filters before it cuts a list off

@router.get("/admin/money/utr-checks")
def checks(state: str = "waiting", a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db), limit: int = Query(500, ge=1, le=500)):      # limit last: other modules call this with (state, staff, db)
    """items: at most `limit` of them (the oldest first while still to do, else the newest first). total: how many there are in all, so a count never reads the whole list and a cut list says so."""
    if not isinstance(limit, int): limit = 500      # called as a plain function (rji_pay_help): the Query default is not a number
    w = [M.KV.ns == NS, M.KV.value["state"].as_string() == state]; q = select(M.KV).where(*w); c = select(func.count()).select_from(M.KV).where(*w)
    if state == "refused":      # what was paid or cancelled since is finished
        q = q.join(M.Order, M.Order.id == M.KV.key).where(M.Order.status.in_(OPEN)); c = c.join(M.Order, M.Order.id == M.KV.key).where(M.Order.status.in_(OPEN))
    out = [{"orderId": r.key, **(r.value or {})} for r in db.scalars(q.order_by(_AT if state in ("waiting", "refused") else _AT.desc()).limit(limit))]
    from .utr_statement import in_bank
    from .routes_txmon import payers
    bank, who = in_bank(db, out), payers(db, {x.get("uid") for x in out}); return {"items": [{**x, **who.get(x.get("uid"), {}), "inBank": bank.get(x["orderId"])} for x in out], "total": db.scalar(c) or 0}      # inBank: the UTR of theirs a bank statement has shown with this amount

class CheckIn(BaseModel):
    came: int | None = Field(None, gt=0, le=100_000_000)      # with ok false: this number is in the bank, but with another amount (paise)
    ok: bool; note: str = Field(min_length=3, max_length=300); utr: str | None = Field(None, pattern=r"^\d{12}$")

def _other(db: Session, r: M.KV, v: dict, b: CheckIn, a: M.User, oid: str) -> dict:
    """The number is in the bank with another amount. It pays nothing: the payment is cancelled, the money stands in the books as owed to the payer, and they are told to pay the right amount."""
    from . import pay_orders as PO, utr_statement as US
    from .routes_money import owe_back
    if b.ok or b.came == int(v.get("amount") or 0): raise HTTPException(422, {"code": "same_amount", "message": "This is the right amount. Press Paid"})
    if b.utr and b.utr not in sent(v): raise HTTPException(422, {"code": "not_sent", "message": "The payer didn't send this UTR"})
    v = found(v, b.utr or v["utr"])
    if db.scalar(select(M.KV.key).where(M.KV.ns == NS, M.KV.key != oid, M.KV.value["utr"].as_string() == v["utr"], M.KV.value["state"].as_string() == "paid").limit(1)): raise HTTPException(409, {"code": "utr_used", "message": "This UTR already paid another order"})
    if US.on(db, "utrStatementOnly") and not US.seen(db, v["utr"], b.came): raise HTTPException(409, {"code": "no_statement", "message": "The bank statement doesn't show this UTR and amount yet. Import the statement first"})
    o = PO.locked(db, oid)
    if not o or o.status not in (*OPEN, "voided") or not owe_back(db, o, b.came, f"another amount than the price of {o.amount / 100:.2f}: to give back"): raise HTTPException(409, {"code": "not_open", "message": "This payment is finished already"})
    o.status = "voided"; _let_go(db, o); v.update(state="paid", by=a.handle, note=f"another amount came: {b.note}"[:300], came=b.came, done=M.now_ms()); r.value = v
    db.add(M.Notice(user_id=v["uid"], kind="payment", title="You sent a different amount", body=f"₹{b.came / 100:,.2f} reached us, but the price is ₹{o.amount / 100:,.2f}. We are sending your money back. Please pay again with the exact amount.", route="PaymentResult", params={"orderId": oid}))
    audit(db, a.handle, "pay.utr_check", f"{oid} another amount {b.came}: {b.note}"[:300]); db.commit(); return {"ok": True, "state": "other_amount"}

@router.post("/admin/money/utr-checks/{oid}")
def check(oid: str, b: CheckIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from .routes_money import mark_paid
    r = kv_lock(db, NS, oid, {}); v = dict(r.value or {})
    if not v.get("utr"): raise HTTPException(404, "Not found")
    if v.get("state") != "waiting" and not (b.ok and v.get("state") == "refused"): raise HTTPException(409, {"code": "done", "message": f"Already {v.get('state')}"})
    if b.came is not None: return _other(db, r, v, b, a, oid)
    if b.ok:
        if b.utr and b.utr not in sent(v): raise HTTPException(422, {"code": "not_sent", "message": "The payer didn't send this UTR"})
        v = found(v, b.utr or v["utr"])
        if db.scalar(select(M.KV.key).where(M.KV.ns == NS, M.KV.key != oid, M.KV.value["utr"].as_string() == v["utr"], M.KV.value["state"].as_string() == "paid").limit(1)): raise HTTPException(409, {"code": "utr_used", "message": "This UTR already paid another order"})
        from . import utr_statement as US
        if US.on(db, "utrStatementOnly") and not US.seen(db, v["utr"], v.get("amount")): raise HTTPException(409, {"code": "no_statement", "message": "The bank statement doesn't show this UTR and amount yet. Import the statement first"})
        o = mark_paid(db, oid, PROVIDER, v.get("amount"))
        if o and o.status == "voided":      # saved before the answer: the money is in the books as owed to the payer (routes_money.late), and this UTR can't pay anything else
            v.update(state="paid", by=a.handle, note=f"came after the cancel: {b.note}"[:300], done=M.now_ms()); r.value = v; audit(db, a.handle, "pay.utr_check", f"{oid} came after the cancel: {b.note}"[:300]); db.commit()
            raise HTTPException(409, {"code": "cancelled", "message": "This payment was cancelled, so it can't be completed any more. The money is written down as owed to the payer: give it back on the Refunds page"})
        if not o or o.status != "paid": raise HTTPException(409, {"code": "not_paid", "message": "The order could not be marked paid"})
    else:
        db.add(M.Notice(user_id=v["uid"], kind="payment", title="We couldn't find your payment", body="Check the UTR in your UPI app and send it again on the payment page.", route="PaymentResult", params={"orderId": oid}))
    v.update(state="paid" if b.ok else "refused", by=a.handle, note=b.note, done=M.now_ms()); r.value = v
    audit(db, a.handle, "pay.utr_check", f"{oid} {'paid' if b.ok else 'refused'}: {b.note}"[:300]); db.commit(); return {"ok": True, "state": v["state"]}


# ---------------------------------------------------------------- cancel a payment that was started and not paid (any way)
def _let_go(db: Session, o: M.Order) -> None:
    """The payment was closed unpaid. A shop order that waited for it ends now, so its goods are free again at once and not only after the waiting time."""
    if o.kind != "shop_order": return
    from .models_shop import ShopOrder as SO
    from .shop_orders import failed
    if (x := db.get(SO, o.ref_id)) and x.pay_order_id == o.id: failed(db, x.id)

def close_old(db: Session, limit: int = 200) -> int:
    """A payment to our own UPI ID that nobody reported ends after the admin's hours (money_limits ownUpiHours), counted from its start, or from the day our team didn't find its UTR.
    "expired", not "voided": money that comes late is still matched with its UTR and completes the payment. Never one whose UTR waits for our team. A part of a payment ends with its whole (pay_parts)."""
    from . import pay_orders as PO
    from .money_limits import own_upi_ttl_ms
    last = M.now_ms() - own_upi_ttl_ms(db); n = 0
    ids = db.scalars(select(M.Order.id).where(M.Order.provider == PROVIDER, M.Order.status == "created", M.Order.kind != "part", M.Order.at < last).order_by(M.Order.at).limit(2000)).all()
    for oid in ids:
        if n >= limit: break
        try:
            r = db.get(M.KV, (NS, oid), with_for_update=True, populate_existing=True); v = (r.value if r else None) or {}      # the same lock as sending and checking a UTR
            o = PO.locked(db, oid) if v.get("state") != "waiting" and (v.get("done") or 0) < last else None
            if not o or o.status != "created": db.rollback(); continue
            o.status = "expired"; _let_go(db, o); PO._over(db, o); audit(db, "job:payorders", "order.expired", oid); db.commit(); n += 1
        except Exception: log.exception("own UPI payment %s could not be closed", oid); db.rollback()
    db.rollback(); return n

def void(db: Session, oid: str, who: str, why: str, u: M.User | None = None) -> dict:
    """An open order is asked about once more (the gateway, where it may be asked), then closed as "voided": nothing can pay it from here on.
    If money arrives for it anyway, mark_paid keeps it voided and raises an alert, so finance gives it back (routes_money.late)."""
    from . import pay_orders as PO
    o = db.get(M.Order, oid)
    if not o or (u is not None and o.user_id != u.id): raise HTTPException(404, "Payment not found")
    if o.provider == "parts": raise HTTPException(409, {"code": "parts", "message": "This is paid in parts. End it on its own page: then what was paid goes back"})
    if o.status in PO.UNRESOLVED: raise HTTPException(409, {"code": "unsure", "message": "We are still waiting to hear about this payment. Try again in a minute"})
    if o.status != "created": raise HTTPException(409, {"code": "not_open", "message": "Only a payment that isn't paid can be cancelled"})
    if o.provider != PROVIDER and PO.may_ask(db, o):
        o, _ = PO.check(db, oid, who)
        if o.status != "created": raise HTTPException(409, {"code": "not_open", "status": o.status, "message": "This payment went through meanwhile" if o.status == "paid" else "It can't be cancelled now"})
    o = PO.locked(db, oid)
    if o.status != "created": raise HTTPException(409, {"code": "not_open", "message": "It changed meanwhile"})
    o.status = "voided"; _let_go(db, o); audit(db, who, "order.void", f"{oid} {o.kind} {o.amount}: {why}"[:300]); db.commit(); return {"ok": True, "status": "voided"}

class VoidIn(BaseModel): why: str = Field("I changed my mind", min_length=3, max_length=200)

@router.post("/me/orders/{oid}/cancel")
def cancel_mine(oid: str, b: VoidIn = VoidIn(), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, oid)); o = db.get(M.Order, oid)
    if o and o.user_id == u.id and r and (r.value or {}).get("state") == "waiting": raise HTTPException(409, {"code": "checking", "message": "You sent us a UTR for this payment. Our team looks at it first"})      # money may have arrived: a cancelled order can't take it
    return void(db, oid, u.handle, b.why, u)

@router.post("/admin/money/orders/{oid}/void")
def cancel_staff(oid: str, b: VoidIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)): return void(db, oid, a.handle, b.why)


class ExtraIn(BaseModel):
    amount: int = Field(gt=0, le=100_000_000); utr: str = Field(pattern=r"^\d{12}$"); note: str = Field(min_length=3, max_length=300)

@router.post("/admin/money/orders/{oid}/extra")
def extra(oid: str, b: ExtraIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    """The payer sent money to our own UPI ID once more for the same payment. The payment itself stays as it is; the second money gets a cancelled payment of its own that is owed back
    (routes_money.owe_back), so the Refunds page, the books and the person's own list work as for every other one."""
    from . import pay_orders as PO, utr_statement as US
    from .routes_money import owe_back
    o = PO.locked(db, oid)
    if not o or o.provider != PROVIDER: raise HTTPException(404, "There is no payment to our own UPI ID with this number")
    if o.status not in ("paid", "refunded", "voided"): raise HTTPException(409, {"code": "not_paid", "message": "This payment isn't paid yet. Look at its UTR under Payments to your UPI ID first"})
    if db.scalar(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["utr"].as_string() == b.utr, M.KV.value["state"].as_string() == "paid").limit(1)): raise HTTPException(409, {"code": "utr_used", "message": "This UTR is written down already"})
    if US.on(db, "utrStatementOnly") and not US.seen(db, b.utr, b.amount): raise HTTPException(409, {"code": "no_statement", "message": "The bank statement doesn't show this UTR and amount yet. Import the statement first"})
    from .money_settled import may_begin
    may_begin(db, o.user_id, leaving_may=True)      # somebody who is leaving gets the money back too; never while the account is being erased
    now = M.now_ms(); x = M.Order(user_id=o.user_id, kind=o.kind, ref_id=o.ref_id, creator_id=None, amount=b.amount, currency=o.currency, provider=PROVIDER, note="", status="voided", test_mode=o.test_mode, at=now)
    db.add(x); db.flush(); owe_back(db, x, b.amount, f"came once more for {o.id}: to give back")
    db.add(M.KV(ns=NS, key=x.id, value={"utr": b.utr, "amount": b.amount, "uid": o.user_id, "state": "paid", "by": a.handle, "note": f"came once more for {o.id}: {b.note}"[:300], "at": now, "done": now}))
    db.add(M.Notice(user_id=o.user_id, kind="payment", title="You paid twice", body=f"₹{b.amount / 100:,.2f} came once more for the same payment. We are sending it back. You do not need to do anything.", route="PaymentResult", params={"orderId": x.id}))
    audit(db, a.handle, "pay.extra", f"{o.id} {b.amount} as {x.id}: {b.note}"[:300]); db.commit(); return {"ok": True, "orderId": x.id}


# ---------------------------------------------------------------- a problem with a UPI payment that went to us or to a store (no gateway, so no chargeback)
# The disputes desk (disputes.py) is for chargebacks a gateway sends. Here the payer says what went wrong; finance answers; nothing moves money:
# a payment found is marked through the UTR check, money a store owes back through its refund-by-hand record.
PROBLEM = "pay_problem"; WHAT = {"paid_not_seen": "I paid and it isn't shown", "no_refund": "The store hasn't given my money back", "wrong_amount": "I paid a different amount"}

class ProblemIn(BaseModel):
    orderId: str = Field(min_length=3, max_length=40); what: str; utr: str | None = Field(None, max_length=12); text: str = Field(min_length=5, max_length=500)
    photos: list[str] = Field(default_factory=list, max_length=4)      # evidence: LoopVib uploads only (/media/...)

def _which(db: Session, u: M.User, oid: str) -> tuple[str, int, str | None]:
    """(way, amount, store owner) of the payer's own company-UPI order or seller-UPI shop order."""
    from .models_shop import ShopOrder as O, ShopOrderPart as P, ShopStore as S
    o = db.get(M.Order, oid)
    if o and o.user_id == u.id and o.provider == PROVIDER: return "direct", o.amount, None
    so = db.get(O, oid)
    if so and so.buyer_id == u.id and so.pay_way == "seller_upi":
        p = db.scalars(select(P).where(P.order_id == so.id)).first(); st = db.get(S, p.store_id) if p else None; return "seller", so.total or 0, st.owner_id if st else None
    if o and o.user_id == u.id and _feat(db, u, "payHelpDesk"): return "gateway", o.amount, None      # payment help centre: any own payment
    raise HTTPException(404, "Payment not found")

def _feat(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

@router.post("/me/pay-problems")
def tell_problem(b: ProblemIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.what not in WHAT: raise HTTPException(422, "Choose what went wrong")
    if b.utr and not UTR.match(b.utr): raise HTTPException(422, "A UTR is 12 digits")
    if any(not re.fullmatch(r"/media/[\w./-]{1,180}", x) for x in b.photos): raise HTTPException(422, "Upload the pictures in LoopVib first")
    way, amount, owner = _which(db, u, b.orderId); r = kv_lock(db, PROBLEM, b.orderId, {})
    if (r.value or {}).get("state") == "open": raise HTTPException(409, {"code": "open", "message": "You told us already; we are looking at it"})
    r.value = {"uid": u.id, "way": way, "amount": amount, "what": b.what, "utr": b.utr, "text": b.text.strip(), "state": "open", "at": M.now_ms(), "store": owner, "photos": b.photos, "log": [{"what": "opened", "by": u.handle, "at": M.now_ms()}]}
    if owner: db.add(M.Notice(user_id=owner, kind="payment", title="A buyer says there is a problem with a UPI payment", body=WHAT[b.what], route="ShopStoreOrders"))
    audit(db, u.handle, "pay.problem", f"{b.orderId} {b.what}"); db.commit(); return {"ok": True, "state": "open"}

@router.get("/admin/money/pay-problems")
def problems(state: str = "open", a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    out = [{"orderId": r.key, **(r.value or {}), "whatName": WHAT.get((r.value or {}).get("what"), "")} for r in db.scalars(select(M.KV).where(M.KV.ns == PROBLEM, M.KV.value["state"].as_string() == state).order_by(_AT if state == "open" else _AT.desc()).limit(500))]
    return {"items": out}

class AnswerIn(BaseModel): state: str; note: str = Field(min_length=3, max_length=500)

@router.post("/admin/money/pay-problems/{oid}")
def answer_problem(oid: str, b: AnswerIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    if b.state not in ("solved", "turned_down"): raise HTTPException(422, "solved or turned_down")
    r = kv_lock(db, PROBLEM, oid, {}); v = dict(r.value or {})
    if v.get("state") != "open": raise HTTPException(404 if not v else 409, "Not open")
    v.update(state=b.state, by=a.handle, note=b.note, done=M.now_ms(), log=[*(v.get("log") or []), {"what": b.state, "by": a.handle, "note": b.note[:300], "at": M.now_ms()}]); r.value = v
    db.add(M.Notice(user_id=v["uid"], kind="payment", title="About your UPI payment", body=b.note[:300], **({"route": "ShopOrder", "params": {"id": oid}} if v.get("way") == "seller" else {"route": "PaymentResult", "params": {"orderId": oid}})))
    audit(db, a.handle, "pay.problem_answer", f"{oid} {b.state}: {b.note}"[:300]); db.commit(); return {"ok": True, "state": b.state}


class TakeIn(BaseModel): to: str | None = Field(None, max_length=40); escalate: bool = False; note: str = Field(min_length=3, max_length=300)

@router.post("/admin/money/pay-problems/{oid}/take")
def take_problem(oid: str, b: TakeIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    """Who works the case, and escalation to a senior (payment help centre ticket flow). Nothing here moves money."""
    r = kv_lock(db, PROBLEM, oid, {}); v = dict(r.value or {})
    if v.get("state") != "open": raise HTTPException(404 if not v else 409, "Not open")
    v["owner"] = b.to or a.handle
    if b.escalate: v["escalated"] = True
    v["log"] = [*(v.get("log") or []), {"what": "escalated" if b.escalate else "assigned", "to": v["owner"], "by": a.handle, "note": b.note, "at": M.now_ms()}]; r.value = v
    audit(db, a.handle, "pay.problem_take", f"{oid} -> {v['owner']}{' escalated' if b.escalate else ''}"); db.commit(); return {"ok": True, "owner": v["owner"], "escalated": bool(v.get("escalated"))}

@router.get("/me/pay-problems")
def my_problems(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only your own tickets, with the answers (never staff notes about others). Closed while every way to open one is off."""
    if not any(_feat(db, u, k) for k in ("payHelpDesk", "payDirectUpi", "paySellerUpi")): raise HTTPException(404, "Not found")
    rows = db.scalars(select(M.KV).where(M.KV.ns == PROBLEM, M.KV.value["uid"].as_string() == u.id).order_by(_AT.desc()).limit(100))
    return {"items": [{"orderId": r.key, "what": WHAT.get(r.value.get("what"), ""), "state": r.value.get("state"), "answer": r.value.get("note") if r.value.get("state") != "open" else None,
                              "at": r.value.get("at"), "steps": [{"what": x["what"], "at": x["at"]} for x in r.value.get("log") or []]} for r in rows]}
