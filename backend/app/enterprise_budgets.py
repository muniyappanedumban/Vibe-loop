"""LoopVib for Enterprise, part 2: budgets (entBudgets) and the second person (approvals). A budget belongs to the whole company, a brand, a zone or a branch, with a total, a daily
and a monthly limit in paise (India days; None = no limit of that kind). Several budgets can cover one campaign: the tightest one decides.

Money: every ad charge goes through routes_advertisers.wallet_add, which calls charge() here in the same transaction. Each budget moves with ONE conditional UPDATE (limit and day/month
reset together), always in the same order (level, then id), so parallel requests never pass a limit and never wait for each other in a circle. A budget that exists keeps holding even
when the switch is turned off later: a switch never lifts a limit. monthlySpend of the company (set by finance staff, 0 = nothing may be spent) holds above all of them.
A refund goes back to the total, and to the day and month it was charged on.

Second person: approvalAbove (staff) is counted over the person's last 24 hours together, so a big change can't be cut into small ones; 0 = every loosening needs somebody else.
Tightening a budget never waits. What is approved is exactly what was asked: if the budget changed meanwhile, the request is void."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .brands import Brand
from .db import get_db
from .enterprise import PARTS, Ctx, branch_where, company, empty, my_brands, on, rs
from .enterprise_models import EntApproval, EntBranch, EntBudget, EntCampaign, EntCampaignItem, EntCharge, EntCompany

router = APIRouter(); B = EntBudget
ORDER = {"company": 0, "brand": 1, "zone": 2, "branch": 3}; WINDOWS = ("total", "daily", "monthly"); H24 = 86_400_000; MAX = 100_000_000_000; FULL = "A budget limit is reached"

def dates(ms: int) -> tuple[str, str]:
    d = dt.datetime.fromtimestamp(ms / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))); return d.strftime("%Y-%m-%d"), d.strftime("%Y-%m")

# ---------------- money: called by routes_ad_billing.can_spend and routes_advertisers.wallet_add ----------------
def covering(db: Session, cid: str, campaign_id: str | None) -> list[EntBudget]:
    """The budgets one charge counts in, in the one order everybody takes them."""
    i = db.get(EntCampaignItem, campaign_id) if campaign_id else None; brand = i.brand_id if i else ""
    if campaign_id and not brand: c = db.get(A.Campaign, campaign_id); brand = str(((c.creative or {}) if c else {}).get("brandId") or "")
    w = [B.level == "company", *(and_(B.level == l, B.ref == r) for l, r in (("brand", brand), ("zone", i.zone if i else ""), ("branch", i.branch_id if i else "")) if r)]
    return sorted(db.scalars(select(B).where(B.company_id == cid, or_(*w)).execution_options(populate_existing=True)), key=lambda b: (ORDER[b.level], b.id))

def used(b: EntBudget, now: int) -> dict:
    d, m = dates(now); return {"total": b.spent, "daily": b.spent_day if b.day == d else 0, "monthly": b.spent_month if b.month == m else 0}

def left(b: EntBudget, now: int) -> int | None:
    u = used(b, now); xs = [max(0, getattr(b, w) - u[w]) for w in WINDOWS if getattr(b, w) is not None]; return min(xs) if xs else None

def room(db: Session, adv_id: str, amount: int, now: int, campaign_id: str | None = None) -> int:
    """How much of `amount` this company may spend now. Not a company: all of it."""
    co = db.get(EntCompany, adv_id)
    if not co: return amount
    if co.status != "on": return 0
    from .routes_ad_billing import month_spend
    xs = [amount, int((co.limits or {}).get("monthlySpend") or 0) - month_spend(db, adv_id, now), *(l for b in covering(db, adv_id, campaign_id) if (l := left(b, now)) is not None)]
    return max(0, min(xs))

def charge(db: Session, adv_id: str, idem: str, amount: int, campaign_id: str | None, now: int):
    """Counted in every budget that covers it, or refused whole (the caller's transaction is given up: nothing is charged)."""
    if not db.scalar(select(EntCompany.id).where(EntCompany.id == adv_id)): return
    db.flush(); d, m = dates(now); day = case((B.day == d, B.spent_day), else_=0) + amount; mon = case((B.month == m, B.spent_month), else_=0) + amount
    for b in covering(db, adv_id, campaign_id):
        old = db.get(EntCharge, (adv_id, idem, b.id))
        if old:
            if old.amount != amount: raise HTTPException(409, "This charge was already made with another amount")
            continue
        n = db.execute(B.__table__.update().where(B.id == b.id, or_(B.total.is_(None), B.spent + amount <= B.total), or_(B.daily.is_(None), day <= B.daily), or_(B.monthly.is_(None), mon <= B.monthly))
                       .values(spent=B.spent + amount, day=d, spent_day=day, month=m, spent_month=mon)).rowcount
        if not n: raise HTTPException(409, FULL)
        db.add(EntCharge(company_id=adv_id, idem=idem, budget_id=b.id, campaign_id=campaign_id, amount=amount, refunded=0, at=now)); db.flush(); db.refresh(b); _alert(db, b, amount, now)

def refund(db: Session, adv_id: str, amount: int, campaign_id: str | None, of: str | None):
    """Back into the budgets it was counted in: the charge `of` when known, else the campaign's newest charges first."""
    if not (of or campaign_id) or not db.scalar(select(EntCompany.id).where(EntCompany.id == adv_id)): return
    db.flush(); w = [EntCharge.company_id == adv_id, EntCharge.idem == of if of else EntCharge.campaign_id == campaign_id]
    bs = sorted(db.scalars(select(B).where(B.id.in_(select(EntCharge.budget_id).where(*w)))), key=lambda b: (ORDER[b.level], b.id))
    for b in bs:
        db.refresh(b, with_for_update=True); rest = amount
        for c in db.scalars(select(EntCharge).where(*w, EntCharge.budget_id == b.id, EntCharge.refunded < EntCharge.amount).order_by(EntCharge.at.desc(), EntCharge.idem).execution_options(populate_existing=True)):
            part = min(rest, c.amount - c.refunded)
            if part <= 0: break
            rest -= part; c.refunded += part; d, m = dates(c.at); b.spent = max(0, b.spent - part)
            if b.day == d: b.spent_day = max(0, b.spent_day - part)
            if b.month == m: b.spent_month = max(0, b.spent_month - part)
        db.flush()

def _alert(db: Session, b: EntBudget, amount: int, now: int):
    """One notice when a limit passes 80%, one when it is used up: to the owner and the admins."""
    co = db.get(EntCompany, b.company_id)
    if (co.settings or {}).get("alerts") is False: return
    u = used(b, now); hit = [(p, w) for w in WINDOWS if (cap := getattr(b, w)) for p in (100, 80) if (u[w] - amount) * 100 < p * cap <= u[w] * 100]
    if not hit: return
    from .routes_org import _org
    p, w = max(hit); adv = db.get(A.Advertiser, b.company_id); who = [adv.owner_id, *(k for k, v in _org(db, b.company_id)["members"].items() if v.get("role") == "admin")]
    name = title(db, b); kind = {"total": "budget", "daily": "budget for today", "monthly": "budget for this month"}[w]
    for uid in who: db.add(M.Notice(user_id=uid, kind="business", title=f"{name}: {p}% of the {kind} is used", body="Its ads stop at the limit." if p == 80 else "Its ads have stopped. Raise the budget to start them again.", route="Business"))

def title(db: Session, b: EntBudget) -> str:
    if b.level == "company": return "Whole company"
    if b.level == "zone": return b.ref
    r = db.get(Brand if b.level == "brand" else EntBranch, b.ref); return r.name if r else "Removed"

# ---------------- the second person ----------------
EXEC: dict = {}      # kind -> (do(x, data), inside(x, data) -> bool)

def ask(x: Ctx, kind: str, amount: int, data: dict, ref: str = "", force: bool = False) -> EntApproval | None:
    """None: done at once (and remembered for the 24-hour count). Otherwise the waiting request. Call it with the company locked."""
    now = M.now_ms(); recent = x.db.scalar(select(func.coalesce(func.sum(EntApproval.amount), 0)).where(EntApproval.company_id == x.id, EntApproval.user_id == x.u.id, EntApproval.status.in_(("waiting", "approved", "auto")), EntApproval.at > now - H24)) or 0
    wait = force or (amount > 0 and recent + amount > int((x.co.limits or {}).get("approvalAbove") or 0))
    r = EntApproval(company_id=x.id, kind=kind, ref=ref, amount=amount, data=data, status="waiting" if wait else "auto", user_id=x.u.id, at=now); x.db.add(r); x.db.flush()
    if wait: x.act(f"{kind}.asked", r.id, rs(amount) if amount else ""); return r
    EXEC[kind][0](x, data); return None

SWITCH = {"budget": "entBudgets", "campaign": "entCampaigns", "payment": "entPayments", "deal": "entDeals"}

def lock_company(db: Session, adv_id: str) -> EntCompany | None:
    """Taken before the campaign and the wallet, the same order as the company panel. Nothing for an ordinary business."""
    return db.scalar(select(EntCompany).where(EntCompany.id == adv_id).with_for_update().execution_options(populate_existing=True))

def agreed(db: Session, ref: str, campaign_id: str | None = None) -> int:
    """What somebody else approved for this campaign (its part of a company campaign), and what one person was already counted for."""
    n = int(db.scalar(select(func.coalesce(func.sum(EntApproval.amount), 0)).where(EntApproval.ref == ref, EntApproval.kind == "direct", EntApproval.status == "auto")) or 0)
    i = db.get(EntCampaignItem, campaign_id) if campaign_id else None; c = db.get(EntCampaign, i.ent_id) if i else None
    if not c: return n
    given = (c.plan or {}).get("_shares"); k = i.branch_id or i.brand_id; parts = db.scalar(select(func.count()).where(EntCampaignItem.ent_id == c.id)) or 1
    return n + (int(given.get(k) or 0) if given is not None else -(-c.budget // parts))

def alone(db: Session, u: M.User, adv_id: str, amount: int, ref: str, campaign_id: str | None = None, had: int = 0) -> None:
    """Outside the company panel (the ordinary campaign pages, boosts, lead deposits): money one person commits counts in the same 24 hours as the panel's requests.
    Over the company's limit it is refused, because only the panel can ask a second person. had: what is already in force."""
    co = lock_company(db, adv_id)
    if not co: return
    extra = amount - max(had, agreed(db, ref, campaign_id))
    if extra <= 0: return
    now = M.now_ms(); most = int((co.limits or {}).get("approvalAbove") or 0)
    recent = db.scalar(select(func.coalesce(func.sum(EntApproval.amount), 0)).where(EntApproval.company_id == adv_id, EntApproval.user_id == u.id, EntApproval.status.in_(("waiting", "approved", "auto")), EntApproval.at > now - H24)) or 0
    if recent + extra > most: raise HTTPException(403, f"Your company needs a second person for more than {rs(most)} a day. Send it from the Company page, where somebody else can approve it")
    db.add(EntApproval(company_id=adv_id, kind="direct", ref=ref, amount=extra, data={}, status="auto", user_id=u.id, at=now)); db.flush()

def branded(db: Session, adv_id: str, creative: dict | None, campaign_id: str | None = None) -> None:
    """A company's campaign names one of its brands, so that the brand's budget counts it; a part of a company campaign keeps the brand it was approved for."""
    if not db.scalar(select(EntCompany.id).where(EntCompany.id == adv_id)): return
    b = str((creative or {}).get("brandId") or "")
    if not b: raise HTTPException(400, "Choose the brand this campaign is for. Your company's budgets are kept per brand")
    i = db.get(EntCampaignItem, campaign_id) if campaign_id else None
    if i and i.brand_id != b: raise HTTPException(409, "This campaign was approved for another brand. Make a new campaign for this one")

def aj(x: Ctx, r: EntApproval, who: dict) -> dict:
    return {"id": r.id, "kind": r.kind, "ref": r.ref, "amount": r.amount, "data": r.data, "status": r.status, "by": who.get(r.user_id, ""), "mine": r.user_id == x.u.id, "decidedBy": who.get(r.decided_by, "") or None, "note": r.note, "at": r.at, "decidedAt": r.decided_at,
            "canDecide": r.status == "waiting" and r.user_id != x.u.id and "billing.write" in x.can and EXEC[r.kind][1](x, r.data)}

@router.get("/ent/approvals")
def approvals(status: str = Query("waiting", pattern="^(waiting|all)$"), x: Ctx = Depends(company())):
    q = select(EntApproval).where(EntApproval.company_id == x.id, EntApproval.status != "auto").order_by(EntApproval.at.desc()).limit(200)
    rows = [r for r in x.db.scalars(q if status == "all" else q.where(EntApproval.status == "waiting")) if r.user_id == x.u.id or ("billing.read" in x.can and EXEC[r.kind][1](x, r.data))]
    who = dict(x.db.execute(select(M.User.id, M.User.name).where(M.User.id.in_({r.user_id for r in rows} | {r.decided_by for r in rows}))).all()); return {"items": [aj(x, r, who) for r in rows]}

class DecideIn(BaseModel): approve: bool; note: str = Field(default="", max_length=300)

@router.post("/ent/approvals/{aid}/withdraw")
def withdraw(aid: str, x: Ctx = Depends(company())):
    x.lock(); r = x.db.scalar(select(EntApproval).where(EntApproval.id == aid, EntApproval.company_id == x.id, EntApproval.user_id == x.u.id).with_for_update())
    if not r: raise HTTPException(404, "Not found")
    if r.status != "waiting": raise HTTPException(409, f"This request is already {r.status}")
    r.status, r.decided_by, r.decided_at = "refused", x.u.id, M.now_ms(); r.note = "Taken back"; x.act(f"{r.kind}.withdrawn", r.id); x.db.commit(); return {"id": r.id, "status": r.status}

@router.post("/ent/approvals/{aid}")
def decide(aid: str, b: DecideIn, x: Ctx = Depends(company(need="billing.write"))):
    """Somebody else, whose part of the company covers it. What happens is what the request says, or nothing."""
    x.lock(); r = x.db.scalar(select(EntApproval).where(EntApproval.id == aid, EntApproval.company_id == x.id).with_for_update())
    if not r or r.status == "auto" or not EXEC[r.kind][1](x, r.data): raise HTTPException(404, "Not found")
    if r.user_id == x.u.id: raise HTTPException(403, "Somebody else has to approve your request")
    if r.status != "waiting": raise HTTPException(409, f"This request is already {r.status}")
    if not b.approve and len(b.note.strip()) < 3: raise HTTPException(400, "Say why not")
    r.decided_by, r.decided_at, r.note = x.u.id, M.now_ms(), b.note.strip(); r.status = "approved" if b.approve else "refused"
    if b.approve:
        if not on(x.db, x.u, SWITCH[r.kind]) or not (x.co.features or {}).get(PARTS[SWITCH[r.kind]]): raise HTTPException(409, "This part is switched off now. You can refuse the request, or wait until it is on again")
        if (why := EXEC[r.kind][0](x, r.data)): r.status, r.note = "void", why
    x.act(f"{r.kind}.{r.status}", r.id, f"{rs(r.amount) if r.amount else ''} {r.note}".strip()); x.db.add(M.Notice(user_id=r.user_id, kind="business", title={"approved": "Your request was approved", "refused": "Your request was refused", "void": "Your request no longer fits"}[r.status], body=r.note, route="Business"))
    x.db.commit(); return {"id": r.id, "status": r.status, "note": r.note}

# ---------------- budgets ----------------
def sees(x: Ctx, level: str, ref: str) -> bool:
    """Is this budget fully inside the person's part of the company?"""
    s = x.scope
    if not s: return True
    if empty(s) or level == "company": return False
    if level == "brand": return bool(s.brand_ids) and ref in s.brand_ids and not s.zones and not s.branch_ids
    if level == "zone": return bool(s.zones) and ref in s.zones and not s.brand_ids and not s.branch_ids
    return x.db.scalar(select(EntBranch.id).where(EntBranch.id == ref, *branch_where(x))) is not None

def known(x: Ctx, level: str, ref: str) -> bool:
    if level == "company": return ref == ""
    if level == "brand": return x.db.scalar(select(Brand.id).where(Brand.id == ref, Brand.advertiser_id == x.id)) is not None
    if level == "branch": return x.db.scalar(select(EntBranch.id).where(EntBranch.id == ref, EntBranch.company_id == x.id, EntBranch.status != "removed")) is not None
    return bool(ref) and (ref in ((x.co.settings or {}).get("zones") or []) or x.db.scalar(select(EntBranch.id).where(EntBranch.company_id == x.id, EntBranch.zone == ref).limit(1)) is not None)

def get(x: Ctx, level: str, ref: str) -> EntBudget | None: return x.db.scalar(select(B).where(B.company_id == x.id, B.level == level, B.ref == ref).execution_options(populate_existing=True))
def caps(b: EntBudget | None) -> dict: return {w: getattr(b, w) if b else None for w in WINDOWS}

def loosens(old: dict, new: dict) -> tuple[int, bool]:
    """(how much more could be spent, whether a limit goes away)."""
    return max([0, *(new[w] - old[w] for w in WINDOWS if old[w] is not None and new[w] is not None)]), any(old[w] is not None and new[w] is None for w in WINDOWS)

def _do(x: Ctx, data: dict) -> str | None:
    """Writes the budgets of a request. A text: nothing was written, because one of them isn't as it was when it was asked."""
    items = sorted(data["items"], key=lambda i: (ORDER[i["level"]], i["ref"]))
    if any(caps(get(x, i["level"], i["ref"])) != i["before"] or not known(x, i["level"], i["ref"]) for i in items): return "A budget changed after this was asked. Ask again"
    for i in items:
        b = get(x, i["level"], i["ref"])
        if not b: b = EntBudget(company_id=x.id, level=i["level"], ref=i["ref"]); x.db.add(b)
        for w in WINDOWS: setattr(b, w, i[w])
        x.db.flush(); x.act("budget.set", b.id, f"{title(x.db, b)}: in all {rs(i['total'])}, each month {rs(i['monthly'])}, each day {rs(i['daily'])}")
    return None

EXEC["budget"] = (_do, lambda x, d: all(sees(x, i["level"], i["ref"]) for i in d["items"]))

def bj(x: Ctx, b: EntBudget, now: int) -> dict:
    u = used(b, now); return {"id": b.id, "level": b.level, "ref": b.ref, "name": title(x.db, b), **caps(b), "spent": u["total"], "spentDay": u["daily"], "spentMonth": u["monthly"], "left": left(b, now)}

@router.get("/ent/budgets")
def budgets(x: Ctx = Depends(company("entBudgets", "billing.read"))):
    from .routes_ad_billing import month_spend
    now = M.now_ms(); rows = sorted((b for b in x.db.scalars(select(B).where(B.company_id == x.id)) if sees(x, b.level, b.ref)), key=lambda b: (ORDER[b.level], b.ref)); lim = x.co.limits or {}
    return {"items": [bj(x, b, now) for b in rows], "company": None if x.scope else {"monthlySpend": int(lim.get("monthlySpend") or 0), "spentMonth": month_spend(x.db, x.id, now)}, "approvalAbove": int(lim.get("approvalAbove") or 0),
            "brands": [{"id": b.id, "name": b.name} for b in my_brands(x)]}

class BudgetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: str = Field(pattern="^(company|brand|zone|branch)$"); ref: str = Field(default="", max_length=60)
    total: int | None = Field(None, ge=0, le=MAX); daily: int | None = Field(None, ge=0, le=MAX); monthly: int | None = Field(None, ge=0, le=MAX)
class BudgetsIn(BaseModel): items: list[BudgetIn] = Field(min_length=1, max_length=200)
class MoveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: str = Field(pattern="^(brand|zone|branch)$"); src: str = Field(min_length=1, max_length=60); dst: str = Field(min_length=1, max_length=60); window: str = Field(pattern="^(total|daily|monthly)$"); amount: int = Field(ge=1, le=MAX)

def _mine(x: Ctx, level: str, ref: str):
    if not known(x, level, ref) or not sees(x, level, ref): raise HTTPException(404, "Budget not found")

def _answer(x: Ctx, r: EntApproval | None) -> dict: x.db.commit(); return {"status": "waiting", "approvalId": r.id} if r else {"status": "saved"}

@router.put("/ent/budgets")
def put_budgets(b: BudgetsIn, x: Ctx = Depends(company("entBudgets", "billing.write"))):
    x.lock(); items, more, gone = [], 0, False
    if len({(i.level, i.ref) for i in b.items}) != len(b.items): raise HTTPException(400, "The same budget is there twice")
    for i in b.items:
        _mine(x, i.level, i.ref); old = caps(get(x, i.level, i.ref)); new = i.model_dump(include=set(WINDOWS)); a, g = loosens(old, new); more += a; gone |= g; items.append({"level": i.level, "ref": i.ref, **new, "before": old})
    return _answer(x, ask(x, "budget", more, {"items": items}, force=gone))

@router.post("/ent/budgets/move")
def move(b: MoveIn, x: Ctx = Depends(company("entBudgets", "billing.write"))):
    """From one brand, zone or branch to another: always for a second person."""
    x.lock(); _mine(x, b.level, b.src); _mine(x, b.level, b.dst); s, d = caps(get(x, b.level, b.src)), caps(get(x, b.level, b.dst))
    if b.src == b.dst: raise HTTPException(400, "Choose two different budgets")
    if s[b.window] is None or d[b.window] is None: raise HTTPException(409, "Both need a limit of this kind first")
    if s[b.window] < b.amount: raise HTTPException(409, "There isn't that much in this budget")
    if d[b.window] + b.amount > MAX: raise HTTPException(400, "That is more than a budget can hold")
    it = [{"level": b.level, "ref": b.src, **s, b.window: s[b.window] - b.amount, "before": s}, {"level": b.level, "ref": b.dst, **d, b.window: d[b.window] + b.amount, "before": d}]
    return _answer(x, ask(x, "budget", b.amount, {"items": it, "move": b.model_dump()}, force=True))

def summary(x: Ctx) -> dict:
    """For the first page: what waits, and which budgets are at 80% or more."""
    from .routes_ad_billing import month_spend
    now = M.now_ms(); al = []
    if "billing.read" in x.can:
        for b in x.db.scalars(select(B).where(B.company_id == x.id)):
            u = used(b, now); p = max([0, *(u[w] * 100 // getattr(b, w) if getattr(b, w) else 100 for w in WINDOWS if getattr(b, w) is not None)])
            if p >= 80 and sees(x, b.level, b.ref): al.append({"name": title(x.db, b), "level": b.level, "percent": min(p, 100)})
    return {"spendMonth": month_spend(x.db, x.id, now) if not x.scope and "billing.read" in x.can else None, "waiting": len(approvals("waiting", x)["items"]), "alerts": al[:20]}
