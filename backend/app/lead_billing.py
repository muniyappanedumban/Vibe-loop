"""Lead forms, business side (vlq #347; owner 28 Nov: "Ads Manager very basic → full lead generation").

  * Pay per VALID lead: when a new (non-duplicate) response arrives, the form owner's advertiser wallet is charged the
    admin price, once (idempotent per response). OFF by default; the price is the price-book SKU
    leads.valid_lead_response when that module is on the server, else the admin-set pricePaise (₹1–₹9, the approved
    service-fee range). No balance → the form stops accepting responses (never overspends, never bills later).
    A disputed lead that staff mark invalid is refunded to the wallet (reversal, never an edit).
  * Instant notice to the owner in BOTH Glow and Hush (two notices + push), no answers in the notice text.
  * Exports: .xlsx (no extra dependency: SpreadsheetML zip) and .pdf (reportlab, already used by LifeReel) next to CSV.
  * Consented join: a form may name ONE Hush group or Town the owner runs; a signed-in adult who ticks the separate
    join box is added, up to the admin cap (default 1000, set separately for groups and Towns). Bans and suspension win.
  * Limits (admin): forms per owner, responses per form. Retention purge runs in the background loop "leadforms";
    after a form closes, a response is kept at most leadFormsDays (retention policy, default 90), and never longer than its person was told.
  * Lead pricing (owner approved, vl6-leadprice; all inside billing, OFF/free by default):
      leadsFree (default true: nothing is ever charged), chargeWhen "after" (default: per valid lead, as above) |
      "before" (going live takes a deposit of targetCount x price from the wallet; a short wallet keeps the form from
      going live; each valid lead draws from the deposit; closing returns the unused part as a reversal entry, never an
      edit) | "both" (deposit first, then per-lead wallet charges once it is used up). Deposit: KV leadDeposit/<form id>.
      Go-live points: create (status active) and staff approval of a held form; close points: owner close and Speak Up removal.
  * Applicant fee: applyFeeOn (default false), applyFeePaise (default 0). Lead-form responses only; NEVER a job
    application (rule #303, candidates never pay): the hiring module never calls it and a form with template "hiring" is exempt.
    The public GET shows the fee before anyone answers. Paying: POST /f/{code}/fee makes an ordinary order (kind apply_fee, paise,
    paid to the form owner; GST and ledger as any sale; the money switch, gateways and test mode as every order). POST /f/{code}
    refuses with 402 until that order is paid (server-verified webhook only). The fee goes back through the refund path when the
    owner turns the application down (no_interest/invalid) or closes the form before taking it up.
Settings: KV leads/settings, staff with finance (billing) or config (limits) permission, reason required, audited.
"""
import io, json, time, zipfile
from xml.sax.saxutils import escape
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user
from pydantic import BaseModel, Field

router = APIRouter(tags=["lead-billing"])
FIN = perm("finance")
CFG = perm("config")
WHEN = ("after", "before", "both")
DEP = "leadDeposit"
DEFAULTS = {"billing": {"enabled": False, "pricePaise": None, "leadsFree": True, "chargeWhen": "after", "applyFeeOn": False, "applyFeePaise": 0}, "joinCaps": {"group": 1000, "town": 1000},
            "maxFormsPerOwner": 20, "maxResponsesPerForm": 10000, "notify": True}
PRICE_SKU = "leads.valid_lead_response"


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("leads", "settings")); v = (r.value if r else None) or {}
    return {**DEFAULTS, **v, "billing": {**DEFAULTS["billing"], **(v.get("billing") or {})}, "joinCaps": {**DEFAULTS["joinCaps"], **(v.get("joinCaps") or {})}}

def price(db: Session) -> int | None:
    """Price-book SKU first (one canonical price), else the admin-set value."""
    try:
        from . import price_book as PB
        it = db.get(PB.PriceItem, PRICE_SKU)
        if it is not None: return int(it.price) if it.active and it.price else None
    except (ImportError, AttributeError): pass
    p = settings(db)["billing"].get("pricePaise"); return int(p) if p else None

def billing_on(db: Session) -> bool:
    b = settings(db)["billing"]; return bool(b["enabled"] and not b["leadsFree"] and price(db))

def _p(db: Session, f) -> int | None:
    """This form's lead price: lead_price rules when leadPriceRules is on, else price(db)."""
    from . import lead_price; return lead_price.price_for(db, f)

def when(db: Session) -> str: return settings(db)["billing"]["chargeWhen"]

def apply_fee(db: Session, f) -> int:
    """Paise a respondent would pay to answer this form; 0 = none. Never for hiring (rule #303: candidates never pay)."""
    b = settings(db)["billing"]
    if not b["applyFeeOn"] or f.template == "hiring": return 0
    return int(b["applyFeePaise"] or 0)

FEE_KIND = "apply_fee"
FEE_REFUND = "application fee returned"
REJECTED = ("no_interest", "invalid")      # the owner turned the application down

def fee_order(db: Session, uid: str, fid: str, status: str = "paid") -> M.Order | None:
    return db.scalar(select(M.Order).where(M.Order.user_id == uid, M.Order.kind == FEE_KIND, M.Order.ref_id == fid, M.Order.status == status)
                     .order_by(M.Order.at.desc()).limit(1))

def require_fee_paid(db: Session, f, u: M.User | None = None) -> None:
    """Fee on: the answer goes through only with a paid (server-verified) fee order for this form. Never for hiring (#303)."""
    if not apply_fee(db, f): return
    if not u or not fee_order(db, u.id, f.id): raise HTTPException(402, "This form asks for a fee to apply. Pay it first, then send your answers.")

def my_fee(db: Session, uid: str, fid: str) -> dict:
    """The respondent's own fee state for the form screen: paid or not, and a refund's progress (requested → processed / failed)."""
    o = fee_order(db, uid, fid) or db.scalar(select(M.Order).where(M.Order.user_id == uid, M.Order.kind == FEE_KIND, M.Order.ref_id == fid,
                                                                     M.Order.status == "refunded").order_by(M.Order.at.desc()).limit(1))
    if not o: return {"paid": False, "refund": None}
    from . import models_recon as RR
    r = db.scalar(select(RR.Refund).where(RR.Refund.order_id == o.id, RR.Refund.reason.like(FEE_REFUND + "%")).limit(1))
    return {"paid": True, "orderId": o.id, "refund": {"status": r.status, "amount": r.amount} if r else None}

def refund_fee(db: Session, uid: str, fid: str, why: str) -> dict | None:
    """Asks the normal refund path to return a paid application fee (models_recon.Refund "requested"; finance returns it through the
    provider and marks it processed; the ledger reverses then). Once per order. Does not commit."""
    o = fee_order(db, uid, fid)
    if not o: return None
    from . import models_recon as RR
    from .pay_orders import locked
    from .routes_recon import LIVE, refunded_sum
    o = locked(db, o.id)
    if not o or o.status != "paid" or db.scalar(select(RR.Refund.id).where(RR.Refund.order_id == o.id, RR.Refund.reason.like(FEE_REFUND + "%"))): return None
    amount = o.amount - refunded_sum(db, o.id, LIVE)
    if amount <= 0: return None
    r = RR.Refund(order_id=o.id, amount=amount, reason=f"{FEE_REFUND}: {why}"[:200], requested_by="system:lead_billing"); db.add(r); db.flush(); from .pay_notices import tell; tell(db, o, "asked", key=f"{r.id}:asked")
    audit(db, "system:lead_billing", "refund.request", f"{r.id} order {o.id} amount {amount} {why}")
    db.add(M.Notice(user_id=uid, kind="account", title="Your application fee is being returned", body=f"₹{amount / 100:g} · {why}", route="MyReceipts"))
    return {"refundId": r.id, "amount": amount}


class FeeIn(BaseModel):
    provider: str | None = Field(default=None, max_length=20)


@router.post("/f/{code}/fee")
def pay_fee(code: str, b: FeeIn = Body(default_factory=FeeIn), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The payment page for a form's applicant fee: an ordinary order (server-verified webhook, GST and ledger as any sale), paid to the
    form's owner. One open order at a time (create_order replays it); once paid, the answer may be sent."""
    from .routes_leadforms import _by_code, _on, _adult
    _on(db, u); x, f = _by_code(db, code); _adult(u)
    if u.id == f.owner_id: raise HTTPException(400, "You can't answer your own form")
    fee = apply_fee(db, f)
    if not fee: raise HTTPException(409, "This form has no fee")
    if fee_order(db, u.id, f.id): raise HTTPException(409, "You've already paid. Send your answers now.")
    from .pay_orders import OPEN
    from sqlalchemy import text as _t
    db.execute(_t("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"applyfee:{u.id}:{f.id}"})   # a double tap: one at a time
    if (open_ := db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == FEE_KIND, M.Order.ref_id == f.id, M.Order.status.in_(OPEN),
                                                 M.Order.amount == fee).order_by(M.Order.at.desc()).limit(1))) and open_.pay_url:
        return {"orderId": open_.id, "status": open_.status, "payUrl": open_.pay_url, "amount": open_.amount, "currency": open_.currency, "testMode": open_.test_mode, "reused": True}   # one open page, never two
    from .routes_money import create_order
    return create_order(db, u, kind=FEE_KIND, ref_id=f.id, creator_id=f.owner_id, amount=fee, currency="INR", provider=b.provider,
                        description=f"Application fee · {f.name}"[:120])


# ---------------------------------------------------------------- deposit (chargeWhen before / both)
def _dep(db: Session, fid: str, lock: bool = False) -> tuple[M.KV | None, dict | None]:
    r = db.get(M.KV, (DEP, fid), with_for_update=lock, populate_existing=lock)
    return r, (dict(r.value) if r else None)

def go_live(db: Session, f) -> int:
    """A form going live under before/both takes its deposit (idempotent). Short wallet → 409, the form stays off."""
    if not billing_on(db) or when(db) == "after" or _dep(db, f.id)[0]: return 0
    if not f.target_count: raise HTTPException(409, "Set how many leads you expect (target) so the deposit can be worked out")
    from .routes_advertisers import wallet_add, wallet
    from .enterprise_budgets import room
    from . import journal, models_ads as A
    amt = f.target_count * _p(db, f)
    from .enterprise_budgets import alone, lock_company
    if (aid := db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == f.owner_id))): lock_company(db, aid)      # before the wallet, as everywhere
    a = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == f.owner_id).with_for_update())
    if not a or a.status != "verified" or wallet(db, a.id) < amt or room(db, a.id, amt, M.now_ms()) < amt: raise HTTPException(409, f"Your ad wallet needs ₹{amt / 100:g} for this form's deposit before it can go live")
    alone(db, db.get(M.User, f.owner_id), a.id, amt, f.id)
    if wallet_add(db, a.id, "spend", -amt, idem=f"leaddep:{f.id}", note=f"lead deposit {f.id}"[:200]) is None: return 0
    journal.post(db, "lead_deposit", [("advertiser_wallet", a.id, amt), ("deferred_revenue", None, -amt)], idem=f"leaddep:{f.id}", ref=f.id, memo="lead deposit")
    db.add(M.KV(ns=DEP, key=f.id, value={"adv": a.id, "amount": amt, "used": 0, "draws": {}, "closed": False, "at": M.now_ms()})); db.flush()
    return amt

def _left(d: dict | None) -> int: return 0 if not d or d.get("closed") else d["amount"] - d["used"]

def refund_deposit(db: Session, f) -> int:
    """On close: the unused deposit goes back to the wallet as a new (reversal) entry, once."""
    r, d = _dep(db, f.id, lock=True)
    if not r or d.get("closed"): return 0
    from .routes_advertisers import wallet_add
    from . import journal
    back = _left(d)
    if back > 0 and wallet_add(db, d["adv"], "refund", back, idem=f"leaddepback:{f.id}", of=f"leaddep:{f.id}", note=f"unused lead deposit {f.id}"[:200]):
        journal.post(db, "lead_deposit_back", [("deferred_revenue", None, back), ("advertiser_wallet", d["adv"], -back)], idem=f"leaddepback:{f.id}", ref=f.id, memo="unused lead deposit")
    r.value = {**d, "closed": True, "refunded": back}; return back

def _advertiser(db: Session, owner_id: str):
    from . import models_ads as A
    return db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == owner_id))


# ---------------------------------------------------------------- hooks called from routes_leadforms
def check_new_form(db: Session, owner_id: str):
    from .routes_leadforms import LeadForm
    n = db.scalar(select(func.count()).select_from(LeadForm).where(LeadForm.owner_id == owner_id, LeadForm.status == "active")) or 0
    if n >= settings(db)["maxFormsPerOwner"]: raise HTTPException(409, f"You can have at most {settings(db)['maxFormsPerOwner']} open forms — close one first")

def precheck(db: Session, f) -> None:
    """Before storing a response: per-form cap, and (billing on) a wallet that can pay for it."""
    from .routes_leadforms import LeadResponse
    n = db.scalar(select(func.count()).select_from(LeadResponse).where(LeadResponse.form_id == f.id)) or 0
    if n >= settings(db)["maxResponsesPerForm"]: raise HTTPException(409, "This form isn't accepting responses right now")
    if billing_on(db) and when(db) != "after" and _left(_dep(db, f.id)[1]) >= _p(db, f): return   # the deposit pays
    if billing_on(db) and when(db) == "before": raise HTTPException(409, "This form isn't accepting responses right now")
    if billing_on(db):
        from .routes_advertisers import wallet
        a = _advertiser(db, f.owner_id)
        if not a or a.status != "verified" or wallet(db, a.id) < _p(db, f): raise HTTPException(409, "This form isn't accepting responses right now")

def charge(db: Session, f, resp) -> int:
    """One charge per valid response (idempotent). Returns paise charged (0 when billing is off)."""
    if not billing_on(db): return 0
    from .routes_advertisers import wallet_add, wallet
    from .enterprise_budgets import room
    from . import journal, models_ads as A
    amt = _p(db, f)
    if when(db) != "after":
        r, d = _dep(db, f.id, lock=True)
        if _left(d) >= amt:
            if resp.id in d["draws"]: return 0
            r.value = {**d, "used": d["used"] + amt, "draws": {**d["draws"], resp.id: amt}}
            journal.post(db, "lead_spend", [("deferred_revenue", None, amt), ("revenue_ads", None, -amt)], idem=f"lead:{resp.id}", ref=f.id, memo="valid lead (deposit)")
            return amt
        if when(db) == "before": raise HTTPException(409, "This form isn't accepting responses right now")
    # Lock the advertiser row so two leads at the same moment can't both pass the balance check (no overspend).
    a = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == f.owner_id).with_for_update())
    if not a or a.status != "verified" or wallet(db, a.id) < amt or room(db, a.id, amt, M.now_ms()) < amt:
        raise HTTPException(409, "This form isn't accepting responses right now")  # request rolls back: nothing stored
    if wallet_add(db, a.id, "spend", -amt, idem=f"lead:{resp.id}", note=f"lead {f.id}"[:200]) is None: return 0
    journal.post(db, "lead_spend", [("advertiser_wallet", a.id, amt), ("revenue_ads", None, -amt)], idem=f"lead:{resp.id}", ref=f.id, memo="valid lead")
    return amt

def notify(db: Session, f, resp) -> None:
    if not settings(db)["notify"]: return
    for mod in ("social", "chat"):  # Glow and Hush inboxes; the notice never contains the respondent's answers
        db.add(M.Notice(user_id=f.owner_id, module=mod, kind="business", title="New lead", body=f.name[:120], route="BusinessLeads", params={"formId": f.id}))   # vibeloop2: the app registers BusinessLeads
    try:
        from . import push
        push.queue(f.owner_id, "business", "New lead", f.name[:80], {"route": "BusinessLeads", "params": {"formId": f.id}})
    except Exception: pass  # push is best-effort; the in-app notices are the record


def billing_of(db: Session, rids: list[str]) -> dict[str, dict]:
    """R67: per lead {billed, amount, reason}, read from the wallet itself (one query): what the advertiser actually paid and why, never a guess."""
    from . import models_ads as A
    if not rids: return {}
    keys = [f"lead:{r}" for r in rids] + [f"leadrefund:{r}" for r in rids]
    rows = {e.idem: e for e in db.scalars(select(A.AdWalletEntry).where(A.AdWalletEntry.idem.in_(keys)))}
    out = {}
    for r in rids:
        sp, rf = rows.get(f"lead:{r}"), rows.get(f"leadrefund:{r}")
        if sp and rf: out[r] = {"billed": False, "amount": 0, "reason": "refunded: staff found it invalid"}
        elif sp: out[r] = {"billed": True, "amount": -sp.amount, "reason": "valid lead"}
        else: out[r] = {"billed": False, "amount": 0, "reason": "not charged"}
    from .routes_leadforms import LeadResponse
    fids = set(db.scalars(select(LeadResponse.form_id).where(LeadResponse.id.in_([r for r in rids if out[r]["reason"] == "not charged"]))))
    for k in (db.scalars(select(M.KV).where(M.KV.ns == DEP, M.KV.key.in_(fids))) if fids else []):
        for r, amt in ((k.value or {}).get("draws") or {}).items():
            if r in out: out[r] = {"billed": True, "amount": amt, "reason": "valid lead (from the deposit)"}
    return out


# ---------------------------------------------------------------- consented join
def validate_join(db: Session, owner: M.User, join: dict | None) -> dict | None:
    if not join: return None
    kind, ref = join.get("kind"), str(join.get("refId") or "")[:40]
    if kind == "group":
        c = db.get(M.Conv, ref)
        from .routes_groups import role
        if not c or not c.group or role(c, owner.id) not in ("owner", "admin"): raise HTTPException(403, "You can only add people to a Hush group you run")
    elif kind == "town":
        t = db.get(M.Town, ref); m = db.get(M.TownMember, (ref, owner.id)) if t else None
        if not t or t.suspended or not m or m.role not in ("owner", "admin"): raise HTTPException(403, "You can only add people to a Town you run")
    else: raise HTTPException(422, "join.kind must be group or town")
    return {"kind": kind, "refId": ref}

def do_join(db: Session, f, u: M.User | None, want: bool, join: dict | None = None) -> str | None:
    """Returns 'joined' | 'already' | 'full' | 'blocked' | None (no join on this form / not asked). join: the group an invitation named, whatever the form leads to now."""
    j = join or (f.spec or {}).get("join")
    if not j or not want or not u: return None
    cap = int(settings(db)["joinCaps"][j["kind"]])
    if j["kind"] == "group":
        c = db.get(M.Conv, j["refId"])
        if not c or not c.group: return "blocked"
        if u.id in c.members: return "already"
        from .routes_groups import settings as gset, may_join
        from .v2common import blocked_between
        if not may_join(db, c, u.id): return "blocked"   # a room: only for members of its group
        g = gset(c)
        if any(x and blocked_between(db, x, u.id) for x in [g["owner"], *g["admins"]]): return "blocked"  # blocks either way win
        if len(c.members) >= cap: return "full"
        st = {k: dict(v) for k, v in (c.state or {}).items()}; st[u.id] = {"request": False, "viaLeadForm": f.id}
        c.state = st; c.members = [*c.members, u.id]; return "joined"
    t = db.get(M.Town, j["refId"])
    if not t or t.suspended or db.get(M.TownBan, (t.id, u.id)): return "blocked"
    if db.get(M.TownMember, (t.id, u.id)): return "already"
    if (db.scalar(select(func.count()).select_from(M.TownMember).where(M.TownMember.town_id == t.id)) or 0) >= cap: return "full"
    db.add(M.TownMember(town_id=t.id, user_id=u.id, role="member")); return "joined"


# ---------------------------------------------------------------- retention
def retention_days(db: Session) -> int:
    from .routes_retention import days
    return days(db, "leadFormsDays")

def on_close(db: Session, f) -> None:
    _refund_open_fees(db, f)
    _on_close_retention(db, f)

def _refund_open_fees(db: Session, f) -> None:
    """Form closed: every paid fee whose application wasn't taken up (no answer sent, or still new/assigned) is returned."""
    from .routes_leadforms import LeadResponse
    for o in db.scalars(select(M.Order).where(M.Order.kind == FEE_KIND, M.Order.ref_id == f.id, M.Order.status == "paid")).all():
        r = db.scalar(select(LeadResponse).where(LeadResponse.form_id == f.id, LeadResponse.user_id == o.user_id).limit(1))
        if not r or r.status in ("new", "assigned", *REJECTED): refund_fee(db, o.user_id, f.id, "the form was closed")

def _on_close_retention(db: Session, f) -> None:
    """Only ever sooner: who answered was told how long it is kept (the receipt), and closing again and again must not add time.
    Also returns an unused lead deposit to the wallet."""
    refund_deposit(db, f)
    from .routes_leadforms import LeadResponse, DAY
    if n := retention_days(db):      # 0 = no period of its own: each answer keeps the one it was given with
        at = M.now_ms() + n * DAY
        db.execute(update(LeadResponse).where(LeadResponse.form_id == f.id, LeadResponse.purge_at > at).values(purge_at=at))

def leads_loop(stop):
    from .db import SessionLocal
    from .routes_leadforms import purge_expired
    from . import jobs
    while not stop.is_set():
        db = SessionLocal()
        try: jobs.each(db, purge_expired)
        finally: db.close()
        jobs.beat("leadforms", 3600)
        stop.wait(3600)


# ---------------------------------------------------------------- exports
def _xlsx(header: list[str], rows: list[list[str]], sheet_name: str = "Leads", numbers: bool = False) -> bytes:
    import re
    bad = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")  # XML-illegal control characters would corrupt the file
    def cell(v, r, c):
        col = ""; n = c + 1
        while n: n, m = divmod(n - 1, 26); col = chr(65 + m) + col
        if numbers and r > 1 and re.fullmatch(r"-?(0|[1-9]\d{0,11})(\.\d{1,4})?", str(v)): return f'<c r="{col}{r}"><v>{v}</v></c>'      # a real number, so Excel can add it up
        return f'<c r="{col}{r}" t="inlineStr"><is><t xml:space="preserve">{escape(bad.sub("", str(v)))}</t></is></c>'
    sheet = "".join(f'<row r="{i + 1}">' + "".join(cell(v, i + 1, j) for j, v in enumerate(row)) + "</row>" for i, row in enumerate([header, *rows]))
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="{escape(sheet_name)}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{sheet}</sheetData></worksheet>',
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items(): z.writestr(k, v)
    return buf.getvalue()

def _pdf(title: str, header: list[str], rows: list[list[str]]) -> bytes:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
    from reportlab.lib.styles import getSampleStyleSheet
    buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=landscape(A4), title=title)
    from .pdf_fonts import ready, markup, BASE
    st = getSampleStyleSheet(); body = st["BodyText"]; body.fontSize = 7; head = st["Heading3"]
    if ready(): body.fontName = BASE; head.fontName = BASE   # Noto: Tamil/Hindi/Telugu glyphs (R21-font)
    import re; bad = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")
    data = [[Paragraph(markup(h), body) for h in header]] + [[Paragraph(markup(bad.sub("", str(v))[:300]), body) for v in r] for r in rows]
    t = Table(data, repeatRows=1); t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6"))]))
    doc.build([Paragraph(markup(title), head), t]); return buf.getvalue()

def export_bytes(fmt: str, title: str, header: list[str], rows: list[list[str]]) -> tuple[bytes, str]:
    if fmt == "xlsx": return _xlsx(header, rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return _pdf(title, header, rows), "application/pdf"


# ---------------------------------------------------------------- admin
def _reason(b: dict) -> str:
    r = str(b.get("reason") or "").strip()
    if not 5 <= len(r) <= 300: raise HTTPException(422, "A reason (5–300 characters) is required")
    return r

@router.get("/admin/leads/settings")
def get_settings(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    return {**settings(db), "effectivePricePaise": price(db), "billingLive": billing_on(db)}

@router.put("/admin/leads/settings")
def put_settings(b: dict = Body(...), a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    reason = _reason(b); s = settings(db)
    if "billing" in b:
        from .perms import user_perms
        if a.role != "owner" and "finance.write" not in user_perms(db, a): raise HTTPException(403, "Requires permission: finance.write")
        bl = b["billing"] or {}
        if set(bl) - set(DEFAULTS["billing"]): raise HTTPException(422, "billing has " + ", ".join(DEFAULTS["billing"]) + " only")
        for k in ("leadsFree", "applyFeeOn"):
            if k in bl and not isinstance(bl[k], bool): raise HTTPException(422, f"billing.{k} must be true or false")
        if "chargeWhen" in bl and bl["chargeWhen"] not in WHEN: raise HTTPException(422, "billing.chargeWhen must be after, before or both")
        if "applyFeePaise" in bl and (not isinstance(bl["applyFeePaise"], int) or isinstance(bl["applyFeePaise"], bool) or not 0 <= bl["applyFeePaise"] <= 10_000_000):
            raise HTTPException(422, "billing.applyFeePaise must be a whole number of paise, 0 or more")
        if "pricePaise" in bl and bl["pricePaise"] is not None and (not isinstance(bl["pricePaise"], int) or isinstance(bl["pricePaise"], bool) or not 100 <= bl["pricePaise"] <= 900):
            raise HTTPException(422, "pricePaise is ₹1–₹9 (100–900 paise), the approved service-fee range")
        nb = {**s["billing"], **bl}
        if not isinstance(nb["enabled"], bool): raise HTTPException(422, "billing.enabled must be true or false")
        s["billing"] = nb
        if nb["enabled"] and not price(db) and not nb.get("pricePaise"): raise HTTPException(409, "Set the lead price (price book or pricePaise) before switching billing on")
    if "joinCaps" in b:
        jc = b["joinCaps"] or {}
        if set(jc) - {"group", "town"} or any(not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 100_000 for v in jc.values()): raise HTTPException(422, "joinCaps: group/town, 1–100000")
        s["joinCaps"] = {**s["joinCaps"], **jc}
    for k, lo, hi in (("maxFormsPerOwner", 1, 1000), ("maxResponsesPerForm", 1, 1_000_000)):
        if k in b:
            if not isinstance(b[k], int) or isinstance(b[k], bool) or not lo <= b[k] <= hi: raise HTTPException(422, f"{k} must be {lo}–{hi}")
            s[k] = b[k]
    if "notify" in b:
        if not isinstance(b["notify"], bool): raise HTTPException(422, "notify must be true or false")
        s["notify"] = b["notify"]
    if set(b) - {"billing", "joinCaps", "maxFormsPerOwner", "maxResponsesPerForm", "notify", "reason"}: raise HTTPException(422, "Unknown setting")
    db.merge(M.KV(ns="leads", key="settings", value=s)); audit(db, a.id, "leads.settings", f"{json.dumps({k: v for k, v in b.items() if k != 'reason'})[:200]} ({reason})"); db.commit()
    return get_settings(a, db)

def dispute_text(r) -> str:
    """Why the business disputed the lead. Older disputes only have it in the business's own note: its first line and nothing after it."""
    if r.dispute is not None: return r.dispute
    return (r.note or "").rpartition("[dispute] ")[2].split("\n")[0].strip()[:500] if "[dispute] " in (r.note or "") else ""

@router.get("/admin/leads/disputes")
def disputes(after: str | None = Query(None, max_length=80), limit: int = Query(50, ge=1, le=200), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Disputed leads, oldest first. Never the person's answers: staff decide from the reason and what was charged."""
    from .routes_leadforms import LeadForm, LeadResponse
    from .paging import oldest
    rows, nxt = oldest(db, select(LeadResponse).where(LeadResponse.status == "disputed", LeadResponse.purge_at > M.now_ms()), LeadResponse.at, LeadResponse.id, limit, after)
    forms = {f.id: (f.name, h) for f, h in db.execute(select(LeadForm, M.User.handle).join(M.User, M.User.id == LeadForm.owner_id).where(LeadForm.id.in_({r.form_id for r in rows})))} if rows else {}
    paid = billing_of(db, [r.id for r in rows])
    return {"items": [{"id": r.id, "form": forms.get(r.form_id, ("", None))[0], "owner": forms.get(r.form_id, ("", None))[1], "at": r.at, "why": dispute_text(r), **paid[r.id]} for r in rows], "next": nxt}

@router.post("/admin/leads/responses/{rid}/resolve")
def resolve_dispute(rid: str, b: dict = Body(...), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Staff decide a disputed lead: invalid → refunded to the wallet (reversal entry) and kept as invalid; valid → back to new."""
    from .routes_leadforms import LeadResponse, LeadForm
    reason = _reason(b); d = b.get("decision")
    if d not in ("invalid", "valid"): raise HTTPException(422, "decision must be invalid or valid")
    r = db.get(LeadResponse, rid, with_for_update=True)      # two staff deciding at once: the second finds it decided
    if not r or r.status != "disputed": raise HTTPException(404, "No disputed lead with that id")
    f = db.get(LeadForm, r.form_id); refunded = 0
    if d == "invalid":
        from . import models_ads as A
        from .routes_advertisers import wallet_add
        from . import journal
        spent = db.scalar(select(A.AdWalletEntry).where(A.AdWalletEntry.idem == f"lead:{r.id}"))
        if spent and wallet_add(db, spent.advertiser_id, "refund", -spent.amount, idem=f"leadrefund:{r.id}", of=spent.idem, note=f"invalid lead {f.id}"[:200]):
            journal.post(db, "lead_refund", [("advertiser_wallet", spent.advertiser_id, spent.amount), ("revenue_ads", None, -spent.amount)],
                         idem=f"leadrefund:{r.id}", ref=f.id, memo="invalid lead refund")
            refunded = -spent.amount
        elif not spent:      # paid from the deposit: back into the deposit, or to the wallet once the form has closed
            k, dd = _dep(db, f.id, lock=True)
            if dd and (amt := (dd.get("draws") or {}).get(r.id)):
                if not dd.get("closed"): k.value = {**dd, "used": dd["used"] - amt, "draws": {x: v for x, v in dd["draws"].items() if x != r.id}}; refunded = amt
                elif wallet_add(db, dd["adv"], "refund", amt, idem=f"leadrefund:{r.id}", of=f"leaddep:{f.id}", note=f"invalid lead {f.id}"[:200]):
                    journal.post(db, "lead_refund", [("revenue_ads", None, amt), ("advertiser_wallet", dd["adv"], -amt)], idem=f"leadrefund:{r.id}", ref=f.id, memo="invalid lead refund"); refunded = amt
        r.status = "invalid"
    else: r.status = "new"
    r.note = (r.note + f"\n[staff {d}] {reason}").strip()
    audit(db, a.id, "leads.dispute.resolve", f"{rid} {d} refund={refunded} ({reason})"[:300]); db.commit()
    return {"id": r.id, "status": r.status, "refundedPaise": refunded}
