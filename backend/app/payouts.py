"""Creator KYC + provider payouts (RazorpayX / Cashfree Payouts, test mode on staging).

KYC: the creator submits legal name, PAN and a bank account (account + IFSC) or a UPI id. Sensitive values are stored
encrypted (crypto_store) and only ever shown masked. Finance staff verify or reject. When KV money/kyc.required is on
(default), a creator can't request a payout until KYC is verified, and a payout can't be sent to an unverified account.

Sending: an approved payout is sent through the chosen provider (idempotent on our payout id). It becomes `processing`;
the provider's signed webhook (or a status sync) settles it: paid → ledger + journal + notice; failed/reversed → the money
returns to the creator's available balance. Sending counts as "payout_paid" for maker-checker."""
import json, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request, Header
from pydantic import BaseModel, Field
from sqlalchemy import String, BigInteger, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from . import crypto_store as C
from .notice_words import lang_of, say
from .security import current_user, audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
KYC_DEFAULTS = {"required": True}
PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
VPA_RE = re.compile(r"^[\w.\-]{2,256}@[a-zA-Z]{2,64}$")


class CreatorKyc(Base):
    __tablename__ = "creator_kyc"
    creator_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    legal_name: Mapped[str] = mapped_column(String(120))
    pan_enc: Mapped[str] = mapped_column(String(300))
    bank_enc: Mapped[str | None] = mapped_column(String(500), nullable=True)   # encrypted JSON {account, ifsc}
    vpa_enc: Mapped[str | None] = mapped_column(String(400), nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending|verified|rejected
    note: Mapped[str] = mapped_column(String(300), default=""); reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); reviewed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class PayoutTransfer(Base):
    __tablename__ = "payout_transfers"
    payout_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    provider: Mapped[str] = mapped_column(String(16)); ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="processing")  # processing|paid|failed
    error: Mapped[str] = mapped_column(String(300), default=""); sent_by: Mapped[str] = mapped_column(String(120))
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); settled_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


def kyc_settings(db: Session) -> dict:
    r = db.get(M.KV, ("money", "kyc")); v = r.value if r else {}
    s = {**KYC_DEFAULTS, **(v if isinstance(v, dict) else {"required": True})}; return {**s, "required": s["required"] is not False}   # only a stored false lets a payout go without KYC

def kyc_ok(db: Session, creator_id: str) -> bool:
    if not kyc_settings(db)["required"]: return True
    k = db.get(CreatorKyc, creator_id); return bool(k and k.status == "verified")

def kyc_json(k: CreatorKyc | None) -> dict:
    if not k: return {"status": "none"}
    bank = json.loads(C.decrypt(k.bank_enc) or "{}") if k.bank_enc else None
    return {"status": k.status, "legalName": k.legal_name, "pan": C.mask(C.decrypt(k.pan_enc)),
            "bank": {"account": C.mask(bank.get("account")), "ifsc": bank.get("ifsc")} if bank else None,
            "vpa": C.mask(C.decrypt(k.vpa_enc)) if k.vpa_enc else None, "note": k.note, "at": k.at, "reviewedAt": k.reviewed_at}


# ---------------- creator ----------------
class KycIn(BaseModel):
    legalName: str = Field(min_length=3, max_length=120)
    pan: str = Field(min_length=10, max_length=10)
    bankAccount: str | None = Field(default=None, min_length=6, max_length=20, pattern=r"^\d+$")
    ifsc: str | None = Field(default=None, max_length=11)
    vpa: str | None = Field(default=None, max_length=320)

@router.get("/me/kyc")
def my_kyc(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {**kyc_json(db.get(CreatorKyc, u.id)), "required": kyc_settings(db)["required"]}

@router.put("/me/kyc")
def submit_kyc(b: KycIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import need_adult; need_adult(u, "Payouts are for adults")
    pan = b.pan.upper().strip()
    if not PAN_RE.match(pan): raise HTTPException(400, "Enter a valid PAN (e.g. ABCDE1234F)")
    if not (b.bankAccount or b.vpa): raise HTTPException(400, "Add a bank account or a UPI ID")
    if b.bankAccount and not (b.ifsc and IFSC_RE.match(b.ifsc.upper())): raise HTTPException(400, "Enter a valid IFSC (e.g. HDFC0001234)")
    if b.vpa and not VPA_RE.match(b.vpa.strip()): raise HTTPException(400, "Enter a valid UPI ID (e.g. name@bank)")
    k = db.get(CreatorKyc, u.id) or CreatorKyc(creator_id=u.id, legal_name="", pan_enc="")
    k.legal_name, k.pan_enc = b.legalName.strip(), C.encrypt(pan)
    k.bank_enc = C.encrypt(json.dumps({"account": b.bankAccount, "ifsc": b.ifsc.upper()})) if b.bankAccount else None
    k.vpa_enc = C.encrypt(b.vpa.strip()) if b.vpa else None
    k.status, k.note, k.reviewed_by, k.reviewed_at, k.at = "pending", "", None, None, M.now_ms()  # any change needs re-verification
    db.merge(k); audit(db, u.handle, "kyc.submit", "details updated (values not logged)"); db.commit()
    return kyc_json(db.get(CreatorKyc, u.id))


# ---------------- staff ----------------
@router.get("/admin/kyc")
def list_kyc(status: str | None = "pending", a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(CreatorKyc).order_by(CreatorKyc.at.desc()).limit(500)
    if status: q = q.where(CreatorKyc.status == status)
    rows = db.scalars(q).all(); users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([r.creator_id for r in rows] or [""])))}
    return [{**kyc_json(r), "creatorId": r.creator_id, "handle": users[r.creator_id].handle if r.creator_id in users else ""} for r in rows]

class KycDecideIn(BaseModel):
    status: Literal["verified", "rejected"]
    note: str = Field(default="", max_length=300)
    remark: str = Field(default="", max_length=500)      # for our team only

@router.post("/admin/kyc/{cid}")
def decide_kyc(cid: str, b: KycDecideIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    k = db.get(CreatorKyc, cid)
    if not k: raise HTTPException(404, "No KYC submitted")
    if b.status == "rejected" and len(b.note.strip()) < 3: raise HTTPException(400, "Tell the creator what to fix")
    from . import paper_log as PL
    if a.id == cid: raise HTTPException(403, "Somebody else must decide about your own details")
    if b.status == "verified": PL.may_finish(db, a)
    said = "yes" if b.status == "verified" else "no"
    for kind in ("pan", *(("bank",) if k.bank_enc else ()), *(("upi",) if k.vpa_enc else ())): PL.add(db, a, "payout", "paper", cid, said, ref=cid, kind=kind, needed=True, reason=b.note, remark=b.remark)
    PL.add(db, a, "payout", "final", cid, said, ref=cid, kind="payout details", reason=b.note, remark=b.remark)
    k.status, k.note, k.reviewed_by, k.reviewed_at = b.status, b.note.strip(), a.handle, M.now_ms()
    db.add(M.Notice(user_id=cid, kind="earning", title=f"Payout details {b.status}", body=b.note, route="Earnings"))
    audit(db, a.handle, f"kyc.{b.status}", f"{cid} {b.note}"); db.commit()
    return {**kyc_json(k), "creatorId": cid}

@router.get("/admin/kyc/settings")
def get_kyc_settings(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return kyc_settings(db)

@router.put("/admin/kyc/settings")
def put_kyc_settings(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s = kyc_settings(db)
    for k, v in b.items():
        if k != "required" or not isinstance(v, bool): raise HTTPException(400, "Only 'required' (true/false) can be set")
        s[k] = v
    if kyc_settings(db)["required"] and not s["required"]:
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "policy", "kyc.settings", b, 0, "Payouts without checked identity and bank details")): return g
    db.merge(M.KV(ns="money", key="kyc", value=s)); audit(db, a.handle, "kyc.settings", str(s)); db.commit(); return s

from . import makerchecker as _MC  # noqa: E402
_MC.register("kyc.settings")(lambda db, p, ap: put_kyc_settings(p, ap, db))


# ---------------- send + settle ----------------
def locked(db: Session, pid: str) -> M.Payout | None:
    """The payout row, re-read under its lock. Everything that changes a payout starts here (then transfer, ledger)."""
    from .locks import took
    db.flush(); took(db, "payout", pid); return db.get(M.Payout, pid, with_for_update=True, populate_existing=True)

def _alert(db: Session, p: M.Payout, why: str):
    if db.scalar(select(M.Audit.id).where(M.Audit.action == "payout.alert", M.Audit.detail == f"{p.id}: {why}"[:300]).limit(1)): return
    audit(db, "payments", "payout.alert", f"{p.id}: {why}"[:300])
    for u in db.scalars(select(M.User).where(M.User.role == "owner")):
        db.add(M.Notice(user_id=u.id, kind="system", title="A creator payout needs checking", body=f"Payout {p.id}: {why}"[:200], route="Admin"))
    db.flush()

def _hold(db: Session, p: M.Payout, why: str):
    """Until a person has looked. A hold that stands for another reason (a dispute, the risk engine, a person) gets ours in front, so whoever ends that one by itself doesn't free the creator."""
    from . import ledger as L
    L.creator_lock(db, p.creator_id); h = db.get(L.PayoutHold, p.creator_id, populate_existing=True); mine = f"payout {p.id}: {why}"
    if not h: L.set_hold(db, p.creator_id, True, mine, "payments")
    elif f"payout {p.id}:" not in h.reason: h.reason = f"{mine}; before: {h.reason}"[:200]; db.flush()

def settle(db: Session, payout_id: str, status: str, ref: str | None, by: str, reason: str = "", amount: int | None = None) -> M.Payout | None:
    """paid → ledger row paid + journal + payout.status paid; failed → ledger row reversed (money back) + payout.status failed.
    The books follow the provider: a transfer that bounces after "paid" comes back, one paid out after "failed" is booked, and finance is told."""
    from . import ledger as L, journal as J, payout_tax as PT
    p = locked(db, payout_id)
    if not p or p.status not in ("processing", "approved", "paid", "failed"):
        if p and by.startswith("webhook:") and status == "paid":      # R114 port (69deda1d1): a provider says paid for what was never sent: not booked, but somebody must look
            _alert(db, p, f"{by} reported it as paid, but it is {p.status} here and was never sent; nothing was booked")
        return p
    t = db.get(PayoutTransfer, payout_id, populate_existing=True); hook = by.startswith("webhook:")
    if hook and (not t or t.provider != by.split(":", 1)[1]):
        _alert(db, p, f"{by} reported {status}, but this payout was not sent there")
        if p.status == "approved": p.status = "processing"      # money may have left: it must not be sent again
        db.flush(); return p
    sent = p.amount_paise - PT.held(db, p.id)      # less the tax that was held back (payout_tax.py)
    if amount is not None and amount != sent:
        _alert(db, p, f"{by} reported {status} for {amount} paise, the payout is {sent}"); return p
    if p.status == status: return p
    if p.status == "approved" and t and t.status == "refused" and status == "failed": return p
    late = p.status in ("paid", "failed")
    if late:
        told = hook or (by.startswith("provider:") and (p.status, status) == ("failed", "paid"))   # the answer of the call itself: the money left after all
        if not told or (status == "paid" and db.scalar(select(J.JournalEntry.id).where(J.JournalEntry.idem == f"payout_return:{p.id}"))):
            if told: _alert(db, p, f"{by} now reports {status} for a payout that was {p.status} and has already come back once; nothing was booked")
            return p
        _alert(db, p, f"{by} reports {status}, but it was already {p.status}; the books now say {status}")
    if status == "paid":
        L.settle_payout(db, p.id, "paid", ref); p.status = "paid"
        if late:   # its amount was the creator's again, and may have gone out a second time
            L.creator_lock(db, p.creator_id); x = L.balances(db, p.creator_id, release=False)
            if x["available"] + x["held"] < 0:
                _alert(db, p, f"paid after all; the creator now has {-(x['available'] + x['held'])} paise too much paid or asked for, and is on hold")
                _hold(db, p, "paid after it was called failed, more went out than there was")
        n, tax = PT.words(db, p); db.add(M.Notice(user_id=p.creator_id, kind="earning", title=(w := say(db, "payout.sent", lang_of(db, p.creator_id), amount=n, reference=tax + (f" · ref {ref}" if ref else "")))[0], body=w[1], route="Earnings"))
    else:
        L.settle_payout(db, p.id, "reversed"); p.status = "failed"
        db.add(M.Notice(user_id=p.creator_id, kind="earning", title=(w := say(db, "payout.failed", lang_of(db, p.creator_id), amount=f"₹{p.amount:g}", reason=reason))[0], body=w[1], route="Earnings"))
    if t: t.status, t.settled_at, t.error = status, M.now_ms(), (reason if status != "paid" else "")[:300]
    if t and ref: t.ref = ref[:80]
    audit(db, by, f"payout.{p.status}", f"{p.id} ref {ref or '-'} {reason}"[:300])
    return p

def _mode(name: str, cfg: dict) -> str:
    """test | live. Anything that isn't clearly a test setup counts as live. Says nothing about the keys themselves."""
    if name == "razorpayx": return "test" if str(cfg.get("keyId") or "").startswith("rzp_test_") else "live"
    return "live" if cfg.get("mode") == "live" else "test"   # as cashfree_payouts.base() decides

def live_allowed(db: Session) -> bool:
    """Owner decision 48: off until the owner allows live payouts. Read from the database: the owner may have taken it back while we waited."""
    v = db.scalar(select(M.KV.value).where(M.KV.ns == "money", M.KV.key == "livePayouts")); return isinstance(v, dict) and v.get("on") is True

@router.get("/admin/payouts/send-screen")
def send_screen(pid: str | None = None, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """What the admin's send screen shows. `on` only shows or hides that screen: it does not stop POST /admin/payouts/{pid}/send."""
    from .routes_integrations import get_config
    from . import sandbox, disputes as D, ledger as L
    r = db.get(M.KV, ("money", "payoutSendScreen")); provs = []
    for n in ("razorpayx", "cashfreePayouts"):
        c = get_config(db, n); provs.append({"name": n, "configured": bool(c), "mode": _mode(n, c) if c else None})
    if sandbox.enabled(): provs.append({"name": "sandbox", "configured": True, "mode": "test"})
    out = {"on": bool(r and r.value.get("on")), "live": live_allowed(db), "providers": provs}
    if pid is None: return out
    p = db.get(M.Payout, pid)
    if not p: raise HTTPException(404, "Payout not found")
    u, h, k, t = db.get(M.User, p.creator_id), db.get(L.PayoutHold, p.creator_id), db.get(CreatorKyc, p.creator_id), db.get(PayoutTransfer, pid)
    from . import payout_tax as PT
    d = D.open_for(db, p.creator_id)
    return {**out, "payout": {"id": p.id, "amount": p.amount, **PT.rupees(p.amount_paise, PT.held(db, p.id)), "status": p.status, "creator": u.handle if u else p.creator_id, "kyc": k.status if k else "none",
                              "hold": {"reason": h.reason, "by": h.by, "at": h.at} if h else None, "dispute": {"id": d["id"], "amount": d["amount"], "at": d["at"]} if d else None, "waits": bool(h or D.holding(db, p.creator_id)),
                              "transfer": {"provider": t.provider, "ref": t.ref, "status": t.status, "error": t.error, "sentBy": t.sent_by, "at": t.at, "settledAt": t.settled_at} if t else None}}

class ScreenIn(BaseModel): on: bool

@router.put("/admin/payouts/send-screen")
def put_send_screen(b: ScreenIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Owner only, audited. Off until the owner allows live payouts. Hides or shows the screen, nothing else."""
    if a.role != "owner": raise HTTPException(403, "Only the owner can change this")
    db.merge(M.KV(ns="money", key="payoutSendScreen", value={"on": b.on})); audit(db, a.handle, "payout.send_screen", str(b.on)); db.commit(); return {"on": b.on}

@router.put("/admin/payouts/live")
def put_live(b: ScreenIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """The owner alone allows sending real money to creators; any finance person may take it back, at once."""
    if b.on and a.role != "owner": raise HTTPException(403, "Only the owner can allow live payouts")
    db.merge(M.KV(ns="money", key="livePayouts", value={"on": b.on})); audit(db, a.handle, "payout.live", str(b.on)); db.commit(); return {"live": b.on}

class SendIn(BaseModel): provider: Literal["razorpayx", "cashfreePayouts", "sandbox"]

@router.post("/admin/payouts/{pid}/send")
def send_payout(pid: str, b: SendIn, a: M.User = Depends(perm("payouts.approve")), db: Session = Depends(get_db)):
    from .first_release import payments_closed; payments_closed()
    from .routes_integrations import get_config
    from .providers import razorpayx, cashfree_payouts
    from .providers.common import ProviderError
    from . import makerchecker as MC
    from .providers.common import ProviderRefused
    p = locked(db, pid)
    if not p: raise HTTPException(404, "Payout not found")
    if p.status != "approved": raise HTTPException(409, f"Only approved payouts can be sent (status: {p.status})")
    from .v2common import payouts_stopped
    payouts_stopped(db)
    from .ledger import payable
    payable(db, p.creator_id)   # both: before anything is asked of a second person, claimed or sent; also when an approval is carried out
    k = db.get(CreatorKyc, p.creator_id)
    if not k or k.status != "verified": raise HTTPException(409, "The creator's payout details (KYC) aren't verified")
    from . import sandbox
    cfg = None if b.provider == "sandbox" else get_config(db, b.provider)
    if b.provider == "sandbox" and not sandbox.enabled(): raise HTTPException(409, "The sandbox is only available on staging/dev")
    if b.provider != "sandbox" and not cfg: raise HTTPException(409, f"{b.provider} isn't configured (Admin → Integrations) — use provider 'sandbox' on staging")
    if cfg and _mode(b.provider, cfg) == "live" and not live_allowed(db): raise HTTPException(409, "Live payouts are off until the owner allows them. Nothing was sent")
    from . import payout_tax as PT
    n, tax = PT.words(db, p)
    if (g := MC.gate(db, a, "payout_paid", "payout.send", {"pid": pid, "provider": b.provider}, p.amount_paise, f"send payout {pid} ({n}{tax}) via {b.provider}")): return g
    if b.provider == "sandbox":
        ref = sandbox.ref("UTR", p.id)
        db.merge(PayoutTransfer(payout_id=p.id, provider="sandbox", ref=ref, status="processing", sent_by=a.handle)); p.status = "processing"
        audit(db, a.handle, "payout.send", f"{p.id} via sandbox ref {ref}"); db.flush()
        settle(db, p.id, "paid", ref, "sandbox"); db.commit()
        return {"id": p.id, "status": p.status, "provider": "sandbox", "ref": ref, "sandbox": True}
    u = db.get(M.User, p.creator_id); paise = p.amount_paise - PT.held(db, p.id)      # what is left after tax; the rest is owed to the government (journal: tds_payable)
    args = dict(payout_id=p.id, amount=paise, name=k.legal_name, email=(__import__("app.v2common", fromlist=["x"]).real_email(u.email) or None) if u else None, bank=json.loads(C.decrypt(k.bank_enc)) if k.bank_enc else None,
                vpa=C.decrypt(k.vpa_enc) if k.vpa_enc else None, creator_id=p.creator_id)
    # Claimed and committed before the call: a second click, or the other provider, finds it "processing". One payout, one provider.
    db.merge(PayoutTransfer(payout_id=p.id, provider=b.provider, ref=None, status="processing", error="", settled_at=None, sent_by=a.handle, at=M.now_ms())); p.status = "processing"
    by = a.handle; audit(db, by, "payout.sending", f"{pid} via {b.provider}"); db.commit()
    try: res = (razorpayx if b.provider == "razorpayx" else cashfree_payouts).send(cfg, **args)
    except Exception as e:  # noqa: BLE001  anything but a definite refusal may have sent the money
        db.rollback(); p = locked(db, pid); t = db.get(PayoutTransfer, pid, populate_existing=True); refused = isinstance(e, ProviderRefused)
        clear = refused and p.status == "processing" and not t.ref and t.status == "processing"   # nothing else (a webhook, a reference) says otherwise
        if clear: p.status, t.status, t.error = "approved", "refused", str(e)[:300]
        audit(db, by, "payout.refused" if refused else "payout.unclear", f"{pid} {str(e) if isinstance(e, ProviderError) else type(e).__name__}"[:300])
        if not clear: _alert(db, p, f"{b.provider} gave no clear answer; the money may have been sent")
        db.commit()
        if clear:
            from .pay_orders import PayError
            raise PayError(502, str(e), "payout_refused")   # the code says it is OUR answer: a proxy's own 502 has none
        raise HTTPException(503, "The provider gave no clear answer, so the money may have been sent. It can't be sent again from here; its webhook settles it, and the provider's dashboard shows it")
    p = locked(db, pid); t = db.get(PayoutTransfer, pid, populate_existing=True)
    if res.get("ref") and not t.ref: t.ref = str(res["ref"])[:80]
    audit(db, by, "payout.send", f"{pid} via {b.provider} ref {res.get('ref')}"); db.flush()
    if (res["status"] != "processing" and p.status == "processing") or (p.status, res["status"]) == ("failed", "paid"): settle(db, pid, res["status"], res.get("ref"), f"provider:{b.provider}")
    elif (p.status, res["status"]) == ("failed", "processing"):   # its webhook gave the money back to the creator, the answer says it is on its way: nothing more is paid out to them until a person has looked
        _alert(db, p, f"{b.provider} said failed and then that it is on its way; the creator's payouts are on hold until it is checked")
        _hold(db, p, "the provider said failed and on its way")
    elif (p.status, res["status"]) == ("paid", "failed"): _alert(db, p, f"{b.provider}'s webhook said paid, its answer failed; the books say paid")
    db.commit()
    return {"id": pid, "status": p.status, "provider": b.provider, "ref": res.get("ref")}

@router.get("/admin/payouts/{pid}/transfer")
def transfer(pid: str, a: M.User = Depends(perm("payouts")), db: Session = Depends(get_db)):
    t = db.get(PayoutTransfer, pid)
    if not t: raise HTTPException(404, "Not sent through a provider")
    return {"payoutId": t.payout_id, "provider": t.provider, "ref": t.ref, "status": t.status, "error": t.error, "sentBy": t.sent_by, "at": t.at, "settledAt": t.settled_at}

def _first(db: Session, provider: str, eid: str) -> bool:
    from .routes_money import first_time
    return first_time(db, provider, eid)

@router.post("/webhooks/razorpayx")
async def wh_razorpayx(req: Request, x_razorpay_signature: str | None = Header(default=None), x_razorpay_event_id: str | None = Header(default=None)):
    from .routes_money import _in_thread   # waits on row locks: never on the event loop
    return await _in_thread(_wh_razorpayx, await req.body(), x_razorpay_signature)

def _wh_razorpayx(db: Session, body: bytes, x_razorpay_signature: str | None):
    import hashlib
    from .providers import razorpayx
    from .routes_integrations import get_config
    if not razorpayx.verify_webhook((get_config(db, "razorpayx") or {}).get("webhookSecret") or "", body, x_razorpay_signature): raise HTTPException(401, "Invalid signature")
    try: ev = json.loads(body)
    except ValueError: raise HTTPException(400, "Bad JSON")  # noqa: B904
    if not _first(db, "razorpayx", "sha256:" + hashlib.sha256(body).hexdigest()): return {"ok": True, "duplicate": True}
    e = razorpayx.payout_event(ev)
    p = settle(db, e["payoutId"], e["status"], e["ref"], "webhook:razorpayx", e["reason"], e.get("amount")) if e else None
    db.commit(); return {"ok": True, "payout": p.id if p else None, "status": p.status if p else None}

@router.post("/webhooks/cashfree-payouts")
async def wh_cashfree_payouts(req: Request, x_webhook_signature: str | None = Header(default=None), x_webhook_timestamp: str | None = Header(default=None)):
    from .routes_money import _in_thread   # waits on row locks: never on the event loop
    return await _in_thread(_wh_cashfree_payouts, await req.body(), x_webhook_signature, x_webhook_timestamp)

def _wh_cashfree_payouts(db: Session, body: bytes, x_webhook_signature: str | None, x_webhook_timestamp: str | None):
    import hashlib
    from .providers import cashfree_payouts
    from .routes_integrations import get_config
    from .routes_money import fresh_timestamp
    if not cashfree_payouts.verify_webhook((get_config(db, "cashfreePayouts") or {}).get("webhookSecret") or "", x_webhook_timestamp, body, x_webhook_signature): raise HTTPException(401, "Invalid signature")
    if not fresh_timestamp(x_webhook_timestamp): raise HTTPException(401, "Stale webhook timestamp")
    try: ev = json.loads(body)
    except ValueError: raise HTTPException(400, "Bad JSON")  # noqa: B904
    if not _first(db, "cfpayouts", "sha256:" + hashlib.sha256((x_webhook_timestamp or "").encode() + body).hexdigest()): return {"ok": True, "duplicate": True}
    e = cashfree_payouts.payout_event(ev)
    p = settle(db, e["payoutId"], e["status"], e["ref"], "webhook:cashfreePayouts", e["reason"], e.get("amount")) if e else None
    db.commit(); return {"ok": True, "payout": p.id if p else None, "status": p.status if p else None}


from . import makerchecker as _MC  # noqa: E402
_MC.register("payout.send")(lambda db, p, ap: send_payout(p["pid"], SendIn(provider=p["provider"]), ap, db))
