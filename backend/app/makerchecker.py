"""Maker-checker (four-eyes) for sensitive money actions.

When enabled (KV money/makerchecker), these actions don't execute when a staff member asks for them; they create an
approval request that a *different* finance staff member must approve (then it executes with the approver recorded):
  adjustment      manual ledger credit/debit above adjustmentAbove (paise, absolute; a day's small ones for one person count together)
  refund          refund requests at or above refundAbove
  payout_paid     marking a payout paid at or above payoutAbove
  commission      any commission-rule change (create / end / launch defaults) when commissionRules is on
  credit_line     granting or raising an advertiser's post-paid credit line (ADS-4)
  tax             changing GST settings (GSTIN, rate, state) when taxSettings is on (LS-3)
  hold_end        ending a payment dispute's payout hold by hand (always, also while this is off; owner decision 44)
  fee             the platform fee (feePercent), switching platform fees on/off, and the publishing / payouts / AI-generation
                  switches (owner R29 + vibeloop1, 1 Dec) when feeSwitches is on
  policy          loosening a safety policy outside money: resuming promotions after the kill switch, switching on
                  non-skippable promotions, switching off media-rights enforcement or upload review (always, when enabled);
                  also extending a plan for free, loosening earning, KYC or fraud settings, closing a dispute the bank hasn't decided
  publish         what reaches many people at once: announcements, house ads, promos, brand drops, when publicPosts is on (OFF)
  grant           points and competition rewards given by hand: only with everyMoneyMove
With everyMoneyMove on, every refund, balance correction and grant waits for a second person, whatever the amount.
Requests expire after expiryHours. Nobody — owner included — approves their own request. Everything is audited.
Default is OFF so a fresh install with one owner keeps working; turn it on once a second finance staff account exists."""
import contextvars
from fastapi import HTTPException
from fastapi.responses import JSONResponse, Response
from sqlalchemy import String, Integer, BigInteger, JSON, func, or_, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base
from . import models as M
from .security import WHY, audit

DEFAULTS = {"enabled": False, "adjustmentAbove": 0, "refundAbove": 1_000_000, "payoutAbove": 0, "commissionRules": True, "taxSettings": True,
            "feeSwitches": True, "publicPosts": False, "appSettings": False, "everyMoneyMove": False, "expiryHours": 72}      # appSettings: settings changes wait for a second person (config_approval), also while "enabled" is off
ACTIONS = ("adjustment", "refund", "payout_paid", "commission", "credit_line", "tax", "fee", "policy", "hold_end", "publish", "settings", "grant")
FEE_SWITCHES = ("publishing", "payouts", "ai_generation")   # the three staging switches of the owner's 29 Nov answer (row 681)
_executing: contextvars.ContextVar[bool] = contextvars.ContextVar("mc_executing", default=False)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("apq"))
    action: Mapped[str] = mapped_column(String(16), index=True)
    target: Mapped[str] = mapped_column(String(80))          # endpoint key, e.g. "commission.create"
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)  # pending|executing|executed|rejected|failed|unclear|closed|expired
    requested_by: Mapped[str] = mapped_column(String(40)); requested_handle: Mapped[str] = mapped_column(String(120))
    decided_by: Mapped[str | None] = mapped_column(String(120), nullable=True); note: Mapped[str] = mapped_column(String(300), default="")
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True); decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


def settings(db: Session) -> dict:
    """What nobody can read asks for the second person: a switch counts as on, a limit as 0. A missing key is its default."""
    r = db.get(M.KV, ("money", "makerchecker")); v = r.value if r else {}
    if not isinstance(v, dict): v = {k: None for k in DEFAULTS}
    s = {**DEFAULTS, **v}
    for k, d in DEFAULTS.items():
        if isinstance(d, bool): s[k] = s[k] is not False
        elif k == "expiryHours": s[k] = s[k] if type(s[k]) is int and 1 <= s[k] <= 720 else d   # 0 would end every request at once
        elif type(s[k]) is not int or s[k] < 0: s[k] = 0
    return s

def needed(db: Session, action: str, amount: int = 0) -> bool:
    s = settings(db)
    if action == "settings": return s["appSettings"] and not _executing.get()
    if _executing.get(): return False
    if action in ("refund", "adjustment", "grant") and s["everyMoneyMove"]: return True      # every one, whatever the amount, also while "enabled" is off
    if not s["enabled"]: return False
    if action == "adjustment": return abs(amount) > s["adjustmentAbove"]
    if action == "refund": return amount >= s["refundAbove"]
    if action == "payout_paid": return amount >= s["payoutAbove"]
    if action == "commission": return bool(s["commissionRules"])
    if action == "credit_line": return amount > 0
    if action == "tax": return bool(s["taxSettings"])
    if action == "fee": return bool(s["feeSwitches"])
    if action == "publish": return bool(s["publicPosts"])
    if action == "policy": return True  # no per-policy opt-out: with maker-checker on, loosening a safety policy always needs a second person
    return False

def gate(db: Session, who: M.User, action: str, target: str, payload: dict, amount: int = 0, summary: str = "", always: bool = False, earlier: int = 0) -> JSONResponse | None:
    """Call at the top of a sensitive endpoint. Returns a 202 response (request created) or None (go ahead)."""
    if target == "makerchecker.settings" or always:   # always: a second person even when maker-checker is off (owner decision per endpoint)
        if _executing.get(): return None
    elif not needed(db, action, abs(amount) + earlier if earlier else amount): return None      # earlier: what the last day already moved (split requests)
    why = WHY.get(); summary = f"{summary[:200]} · Why: {why}" if why and why not in summary else summary      # UX 45: whoever says yes reads why it was asked for
    r = ApprovalRequest(action=action, target=target, payload=payload, amount=amount, summary=summary[:300], requested_by=who.id, requested_handle=who.handle)
    db.add(r); db.flush(); audit(db, who.handle, f"approval.request", f"{r.id} {target} {summary}"); db.commit()
    return JSONResponse(status_code=202, content={"approvalRequired": True, "request": req_json(r),
                                                  "message": "Sent for approval — a different finance staff member must approve it."})

def asker(db: Session, p: dict, need: str) -> M.User:
    """Content goes out in the name of who asked for it, with their own pictures: they must still be allowed to."""
    from .perms import user_perms
    u = db.get(M.User, p.get("by") or "")
    if not u or u.suspended or need not in user_perms(db, u): raise HTTPException(409, "Whoever asked for this may no longer do it. Nothing was published")
    return u

def stop_off(db: Session, who: M.User, target: str, payload: dict, summary: str) -> JSONResponse | None:
    """Owner decision 50: putting an emergency stop ON is one person, at once. Taking it OFF is the owner, or two people, also while maker-checker is off."""
    return None if who.role == "owner" else gate(db, who, "policy", target, payload, 0, summary, always=True)

def req_json(r: ApprovalRequest) -> dict:
    return {"id": r.id, "action": r.action, "target": r.target, "payload": r.payload, "amount": r.amount, "summary": r.summary, "status": r.status,
            "requestedBy": r.requested_handle, "decidedBy": r.decided_by, "note": r.note, "result": r.result, "at": r.at, "decidedAt": r.decided_at,
            **({"look": LOOK.get(r.target, "Check what this would have changed."), "stuck": M.now_ms() - (r.decided_at or r.at) > STUCK_MS} if r.status in ("executing", "unclear") else {})}


# What staff look at when a request stayed "executing" (the server stopped in between): nothing here is ever carried out again by itself.
LOOK = {"tax.handed": "Finance > Tax handed in: is a line with this challan number in the list? Then it was written down.",
        "acct.life": "People > Account states: is each account now in the state asked for, with this reason?", "finance.debit_note": "Finance > Debit notes: is a note with this invoice and amount in the list? Its number is given once.", "ent.company": "Enterprise companies: are this company's limits the ones asked for?", "ent.price": "Enterprise prices: is this price there, changed or gone, as asked?", "maker.rules": "Design maker and Story maker: are the free ones and the price the ones asked for?", "tax.rules": "Tax rules: do the SAC codes, TDS/TCS rates and promo-credit choice match what the CA gave (caReference)?", "campaign.budget": "Campaign budget: is the raise the amount asked for, and does the business have the money for it?", "coupons.ad_add": "Ad credit code: is the amount and the number of uses the ones asked for?", "connect.emergency": "Connect: is the emergency stop off?", "feature.hold_release": "Feature switches: is the hold gone?",
        "store_access": "Store: can the buyer still open the item? Then nothing was taken back.", "earn.tierLimits": "Creator earning: are the membership price limits the ones asked for?",
        "credits.grant": "Points: is the grant there? Its id makes a second one impossible.", "r78.grant": "Competition rewards: is this reward given?", "subs.extend": "Subscriptions: does the plan end later, as asked?", "earn.settings": "Creator earning: are the settings the ones asked for?", "kyc.settings": "Payout details: is the check off?",
        "risk.settings": "Fraud flags: are the limits the ones asked for?", "disputes.resolve": "Disputes: is it closed as asked?", "announce.send": "Announcements: was it sent? Never send it twice.",
        "announce.gated": "Promotion Centre: is the announcement there?", "announce.rules": "Promotion Centre: are the announcement's rules the ones asked for?", "house.ads": "Boosts: are the ads the ones asked for?",
        "promos.add": "Promos: is it there?", "promos.edit": "Promos: is it changed?", "drops.add": "Brand drops: is it there?", "drops.edit": "Brand drops: is it changed?",
        "payout.send": "Payouts: is it processing or paid? Then the provider's dashboard. Never send it again from here before that.",
        "payout.paid": "Payouts: is it paid with this reference?", "payout.failed": "Payouts: is it failed and the amount back in the balance?",
        "refund.fail_unclear": "Refund Desk: is this refund failed? If not, what does the gateway list for it?", "ledger.unhold": "Disputes: is the creator still held?", "refund.create": "Refund Desk: is there a refund for this order and amount?",
        "ledger.adjustment": "Ledger: is the adjustment there? Its key makes a second one impossible.", "wallet.adjust": "Wallet: is the credit, debit or correction there? Its key makes a second one impossible.", "ads.credit": "The advertiser's credit line.", "gst.settings": "GST settings.", "pay.methods": "Payment methods: are they as this request asked?",
        "commission.create": "Commission rules: is the rule there?", "commission.end": "Commission rules: has it ended?", "commission.defaults": "Commission rules.",
        "promotions.settings": "Promotion settings.", "promotions.unkill": "Promotion settings.", "kill.off": "Kill switches: is it off?", "reach.resume": "Vibe Reach: is it running again?", "rights.settings": "Rights settings.", "makerchecker.settings": "Approval settings.",
        "ads.policy": "Ads Pricing: is 'Ads Manager uses the price book' ON?", "kill.switch": "Kill switches: is the fee switch running again?", "adreview.settings": "Ads Desk: is the limit for two approvals the one asked for?",
        "ads.gift": "Free ads and ad rules > Gifts: is this gift in the list? Then don't give a second one.",
        "money.settings": "Money settings: is the platform fee the one asked for?", "plans.meta": "Plans: are the plan's details changed?", "ads.refund": "Ads page: is the refund in the campaign's wallet history? Its key makes a second one impossible.", "coupons.add": "Coupon codes: is the code there?",
        "plans.set": "Plans: is the plan's price the one asked for?", "prices.publish": "Price book: is the new version live?",
        "prices.range": "Price book: is the line's range the one asked for?", "prices.rollback": "Price book: is the earlier version live again?",
        "prices.rule_add": "Price book: is the rule there?", "prices.rule_delete": "Price book: is the rule gone?",
        "trust.retention": "Trust rules: are the keep times the ones asked for?",
        "credits.adjust": "Service credits: is the adjustment in the person's credit history? Its key makes a second one impossible.",
        "join.settings": "Joining fee: are the rules the ones asked for?", "pay.cash": "Payments, cash: is the highest amount the one asked for?", "pay.see": "Payments: is this kind shown or hidden as asked?", "pay.times": "Payments: are the waiting times the ones asked for?",
        "creator_rewards.plan": "Creator rewards: are the levels, milestones and seasons the ones asked for?",
        "trust.needed": "Certificates by profession: is it Needed?",
        "config.layer": "App settings: are the values the ones asked for?",
        "vibemap.open": "Google Maps as the second map: is it on, with the limits asked for?",
        "raji.prepared": "RAJI's helpers: only the decision is written down. Nothing was changed by it.",
        "location.rules": "Location rules: is the rule for this feature the one asked for, and is it a narrowing (off) rule?",
        "location.emergency": "Emergency switch: is it the switch-off (or the lift) that was asked for?"}
STUCK_MS = 5 * 60_000

# target → executor(db, payload, approver) ; registered by the modules that own the endpoints
EXECUTORS: dict = {}

def register(target: str):
    def deco(fn): EXECUTORS[target] = fn; return fn
    return deco

def expire_old(db: Session):
    cut = M.now_ms() - settings(db)["expiryHours"] * 3_600_000
    from sqlalchemy import update   # one statement that looks at what is stored: it can't write over a decision made meanwhile
    db.flush(); db.execute(update(ApprovalRequest).where(ApprovalRequest.status == "pending", ApprovalRequest.at < cut).values(status="expired").execution_options(synchronize_session=False))

def stuck(db: Session):
    return select(ApprovalRequest).where(ApprovalRequest.status == "executing", func.coalesce(ApprovalRequest.decided_at, ApprovalRequest.at) < M.now_ms() - STUCK_MS)

def alert_stuck(db: Session) -> int:
    """Owners are told once about each request that never finished or ended unclear. Called by the payment job every minute."""
    n = 0
    for r in db.scalars(select(ApprovalRequest).where(or_(ApprovalRequest.status == "unclear", ApprovalRequest.id.in_(stuck(db).with_only_columns(ApprovalRequest.id))))).all():
        if db.scalar(select(M.Audit.id).where(M.Audit.action == "approval.needs_check", M.Audit.detail == r.id).limit(1)): continue
        audit(db, "approvals", "approval.needs_check", r.id); n += 1
        for u in db.scalars(select(M.User).where(M.User.role == "owner")):
            db.add(M.Notice(user_id=u.id, kind="system", title="An approved action needs checking", body=f"{r.summary or r.target}: {'never finished' if r.status == 'executing' else 'no clear result'}. Admin, Approvals."[:200], route="Admin"))
    db.commit(); return n

def decide(db: Session, rid: str, approver: M.User, approve: bool, note: str) -> ApprovalRequest:
    expire_old(db)
    r = db.get(ApprovalRequest, rid, with_for_update=True, populate_existing=True)  # two approvers at once can't both execute
    if not r: raise HTTPException(404, "Request not found")
    if r.status != "pending": raise HTTPException(409, f"Request is {r.status}")
    if r.requested_by == approver.id: raise HTTPException(403, "You can't approve or reject your own request — another finance staff member must")
    if approve:   # approvalFlows (OFF): earlier steps the owner put in front of the final approval
        from . import approval_flows as AF
        if AF.wait_step(db, r, approver): return r
    r.decided_by, r.decided_at, r.note = approver.handle, M.now_ms(), note[:300]
    if not approve:
        r.status = "rejected"; audit(db, approver.handle, "approval.reject", f"{r.id} {r.target} {note}"); db.commit(); return r
    fn = EXECUTORS.get(r.target)
    if not fn: raise HTTPException(500, f"No executor for {r.target}")
    r.status = "executing"; db.commit()   # who decided is final BEFORE anything is carried out: the executor commits, and the row's lock ends there
    from .security import APPROVAL
    tok = _executing.set(True); tap = APPROVAL.set(rid)
    try:
        res = fn(db, r.payload, approver)
        if isinstance(res, Response):   # e.g. a 202: it asked for something instead of doing it
            db.rollback(); out = "unclear", {"error": "It answered with a page instead of a result. Check what was done.", "status": res.status_code}
        elif r.target == "payout.send" and isinstance(res, dict) and res.get("status") == "failed": out = "failed", res   # the provider said no at once
        else: out = "executed", res if isinstance(res, dict) else {"ok": True}
    except HTTPException as e:
        db.rollback(); refused = getattr(e, "code", "") in ("payout_refused", "payouts_stopped") and _payout(db, r) == "approved"   # our own clear no, and nothing (a webhook) says otherwise
        out = "unclear" if e.status_code >= 500 and not refused else "failed", {"error": e.detail, "status": e.status_code}
    except Exception:
        db.rollback(); _finish(db, rid, "unclear", {"error": "It broke off. Check what was done before asking again.", "status": 500}, "approval.broke_off"); raise
    finally:
        _executing.reset(tok); APPROVAL.reset(tap)
    return _finish(db, rid, *out)

def _payout(db: Session, r: ApprovalRequest) -> str | None:
    p = db.get(M.Payout, (r.payload or {}).get("pid") or "", populate_existing=True); return p.status if p else None

def _finish(db: Session, rid: str, status: str, result: dict, action: str = "") -> ApprovalRequest:
    """Writes the outcome under the row's lock. Somebody may have closed it meanwhile (it looked stuck): then it stays closed and the outcome is added."""
    db.flush(); r = db.get(ApprovalRequest, rid, with_for_update=True, populate_existing=True)
    if r.status == "executing": r.status, r.result = status, result
    else:
        r.result = {**(r.result or {}), "cameLater": status, "outcome": result}
        for u in db.scalars(select(M.User).where(M.User.role == "owner")):
            db.add(M.Notice(user_id=u.id, kind="system", title="An action finished after it was closed", body=f"{r.summary or r.target}: it ended {status} after a person had closed it. Money may have moved. Admin, Approvals, Closed."[:200], route="Admin"))
    audit(db, r.decided_by or "?", action or f"approval.{status}", f"{r.id} {r.target} requested by {r.requested_handle} {r.note}" + ("" if r.status == status else f" (stays {r.status})")); db.commit()
    return r


# ---------------- API ----------------
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from .db import get_db
from .perms import perm

router = APIRouter()
FIN = perm("finance")
STAFF_ANY = perm(None)   # approve/reject: the per-request permission is checked in _may_decide

@router.get("/admin/approvals/requests")
def list_requests(status: str | None = "pending", action: str | None = None, limit: int = Query(100, ge=1, le=500), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    expire_old(db); db.commit()
    q = select(ApprovalRequest).order_by(ApprovalRequest.at.desc()).limit(limit)
    if status: q = q.where(ApprovalRequest.status == status)
    if action: q = q.where(ApprovalRequest.action == action)
    return [{**req_json(r), "mine": r.requested_by == a.id} for r in db.scalars(q)]

@router.get("/admin/approvals/content")
def content_requests(a: M.User = Depends(STAFF_ANY), db: Session = Depends(get_db)):
    """What waits before it reaches many people, for those who may decide it and for who asked: they needn't have the finance permission."""
    from .perms import user_perms
    expire_old(db); db.commit(); mine = user_perms(db, a)
    rows = db.scalars(select(ApprovalRequest).where(ApprovalRequest.action == "publish", ApprovalRequest.status == "pending").order_by(ApprovalRequest.at.desc()).limit(100))
    return [{**req_json(r), "mine": r.requested_by == a.id} for r in rows if r.requested_by == a.id or approver_perm(r) in mine]

class DecideIn(BaseModel): note: str = Field(default="", max_length=300)

def approver_perm(r: "ApprovalRequest") -> str:
    """Who may decide a request: finance for money; resuming publishing or AI generation is an ops/safety call (vibeloop2)."""
    if r.target == "kill.switch" and (r.payload or {}).get("key") in ("publishing", "ai_generation"): return "ops.write"
    if r.target == "feature.hold_release": return "ops.write"
    if r.action == "publish": return "marketing.write" if r.target in ("house.ads", "promos.add", "promos.edit", "drops.add", "drops.edit") else "content.write"
    if r.target.startswith("income."):      # creators' income: the second person needs the same right
        from .routes_income import RIGHT; return RIGHT[r.target]
    if r.target == "config.layer" and not (r.payload or {}).get("money"): return "config.write"
    return "finance.write"

def _may_decide(db: Session, rid: str, a: M.User, request: Request):
    from .perms import user_perms, money_step_up
    r = db.get(ApprovalRequest, rid)
    if not r: raise HTTPException(404, "Request not found")
    need = approver_perm(r)
    if a.role != "owner" and need not in user_perms(db, a): raise HTTPException(403, f"Requires permission: {need}")
    if need.startswith(("finance.", "income_")): money_step_up(db, a, request)   # as FIN did: every staff money decision re-confirms identity

@router.post("/admin/approvals/requests/{rid}/approve")
def approve(rid: str, request: Request, b: DecideIn | None = None, a: M.User = Depends(STAFF_ANY), db: Session = Depends(get_db)):
    _may_decide(db, rid, a, request)
    from .settings_guard import need
    if approver_perm(db.get(ApprovalRequest, rid)) == "finance.write": need(db, a, "finance.approve", "Approving")      # a role can have it taken away
    return req_json(decide(db, rid, a, True, (b.note if b else "")))

@router.post("/admin/approvals/requests/{rid}/reject")
def reject(rid: str, b: DecideIn, request: Request, a: M.User = Depends(STAFF_ANY), db: Session = Depends(get_db)):
    if len(b.note.strip()) < 3: raise HTTPException(400, "Say why it's rejected")
    _may_decide(db, rid, a, request)
    return req_json(decide(db, rid, a, False, b.note))

@router.post("/admin/approvals/requests/{rid}/cancel")
def cancel(rid: str, a: M.User = Depends(STAFF_ANY), db: Session = Depends(get_db)):
    r = db.get(ApprovalRequest, rid, with_for_update=True, populate_existing=True)   # or a decision made meanwhile would be written over
    if not r or r.requested_by != a.id: raise HTTPException(404, "Request not found")
    if r.status != "pending": raise HTTPException(409, f"Request is {r.status}")
    r.status = "rejected"; r.note = "cancelled by requester"; r.decided_by, r.decided_at = a.handle, M.now_ms()
    audit(db, a.handle, "approval.cancel", r.id); db.commit(); return req_json(r)

class CloseIn(BaseModel): note: str = Field(min_length=10, max_length=300)

@router.post("/admin/approvals/requests/{rid}/close")
def close(rid: str, b: CloseIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """A person has looked at what one that never finished, or ended unclear, really did. Nothing is carried out; what it was stays readable."""
    r = db.get(ApprovalRequest, rid, with_for_update=True, populate_existing=True)
    if not r: raise HTTPException(404, "Request not found")
    if r.status == "executing" and M.now_ms() - (r.decided_at or r.at) <= STUCK_MS: raise HTTPException(409, "It may still be running. Try in five minutes")
    if r.status not in ("executing", "unclear"): raise HTTPException(409, f"Request is {r.status}")
    if r.requested_by == a.id and r.action != "policy": raise HTTPException(403, "You asked for this one, and it is about money: another finance staff member must close it")
    r.result = {**(r.result or {}), "was": r.status, "closedBy": a.handle, "closedNote": b.note.strip(), "closedAt": M.now_ms()}; r.status = "closed"
    audit(db, a.handle, "approval.close", f"{r.id} {r.target} was {r.result['was']}: {b.note.strip()}"[:400]); db.commit(); return req_json(r)

@router.get("/admin/approvals/attention")
def attention(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """How many need a person: never finished, or unclear."""
    q = lambda s: db.scalar(select(func.count()).select_from(s.subquery())) or 0  # noqa: E731
    return {"stuck": q(stuck(db)), "unclear": q(select(ApprovalRequest.id).where(ApprovalRequest.status == "unclear"))}

@router.get("/admin/approvals/settings")
def get_settings(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return settings(db)

def _somebody_else(db: Session, a: M.User):
    """With nobody else to approve, no setting could ever be changed again, this one neither."""
    from .perms import STAFF_ROLES, user_perms
    have = set()
    for u in db.scalars(select(M.User).where(M.User.role.in_(["owner", *STAFF_ROLES]), M.User.id != a.id, M.User.suspended.is_(False))): have |= {"config.write", "finance.write"} if u.role == "owner" else user_perms(db, u)
    if not {"config.write", "finance.write"} <= have: raise HTTPException(409, "First somebody else on the team needs the permission to approve settings, and somebody the one to approve money")

@router.put("/admin/approvals/settings")
def put_settings(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Changing these settings is itself protected: when maker-checker is on, turning it OFF or loosening it needs
    approval from a different finance staff member."""
    s = settings(db); new = dict(s)
    for k, v in b.items():
        if k in ("enabled", "commissionRules", "taxSettings", "feeSwitches", "publicPosts", "appSettings", "everyMoneyMove"):
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
        elif k in ("adjustmentAbove", "refundAbove", "payoutAbove"):
            if not isinstance(v, int) or not 0 <= v <= 1_000_000_000: raise HTTPException(400, f"{k} is in paise (0–₹1,00,00,000)")
        elif k == "expiryHours":
            if not isinstance(v, int) or not 1 <= v <= 720: raise HTTPException(400, "expiryHours must be 1–720")
        else: raise HTTPException(400, f"Unknown setting: {k}")
        new[k] = v
    loosening = s["enabled"] and (not new["enabled"] or (s["commissionRules"] and not new["commissionRules"])
                                   or (s["taxSettings"] and not new["taxSettings"])
                                   or (s["feeSwitches"] and not new["feeSwitches"]) or (s["publicPosts"] and not new["publicPosts"])
                                   or any(new[k] > s[k] for k in ("adjustmentAbove", "refundAbove", "payoutAbove")))
    loosening = loosening or (s["appSettings"] and not new["appSettings"])
    loosening = loosening or (s["everyMoneyMove"] and not new["everyMoneyMove"])
    if (new["appSettings"] and not s["appSettings"]) or (new["everyMoneyMove"] and not s["everyMoneyMove"]): _somebody_else(db, a)
    if loosening and not _executing.get():
        g = gate(db, a, "commission", "makerchecker.settings", b, 0, f"loosen maker-checker: {b}")
        if g: return g
    db.merge(M.KV(ns="money", key="makerchecker", value=new)); audit(db, a.handle, "approval.settings", str(b)); db.commit(); return new

@register("makerchecker.settings")
def _exec_settings(db, payload, approver): return put_settings(payload, approver, db)
