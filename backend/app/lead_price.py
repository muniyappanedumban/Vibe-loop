"""Lead pricing rules and lead revenue (owner 21 Dec "Enterprise lead management"; vl5). Switch leadPriceRules, OFF.

Extends lead_billing (one price per valid lead) without replacing it:
  * Rules (KV leads/price_rules): each {id, match: {template, category, groupId, state, ownerId}, pricePaise, discountBps,
    validFrom, validTo, active}. The most specific active rule inside its dates wins (ownerId > groupId > state >
    category > template); a tie goes to the newest. No rule, or the switch off: lead_billing.price(db), unchanged.
  * A lead's price is fixed when it is charged: the wallet entry (idem lead:<response>) keeps the paise taken, and
    lead_billing.billing_of and the report below read that entry, never today's rule. Editing a rule never changes old leads.
  * GST: lead spend is ad spend, taxed on the monthly ad invoice like all ad spend; never here, so never twice.
  * Revenue: GET /admin/leads/revenue by source (placement kind) and by form; csv/xlsx/pdf through lead_billing's
    export; no personal data (form ids and counts only); every export audited.
Prices are admin settings (finance.write), reason required, audited. Confirm with the CA.
"""
import csv, io, time
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("leadPriceRules", False); META.setdefault("leadPriceRules", ("glow", "vibeloop5", "normal", ["leadForms"]))
router = APIRouter(tags=["lead-billing"])
FIN = perm("finance")
MATCH = ("ownerId", "groupId", "state", "category", "template")    # most specific first
KEY = ("leads", "price_rules")


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "leadPriceRules") is True

def rules(db: Session) -> list[dict]:
    r = db.get(M.KV, KEY); return list(((r.value if r else None) or {}).get("rules") or [])

def _facts(f) -> dict:
    s = f.spec or {}; j = s.get("join") or {}
    return {"ownerId": f.owner_id, "groupId": j.get("id"), "state": s.get("state"), "category": s.get("category"), "template": f.template}

def _rank(r: dict) -> int:
    m = r.get("match") or {}; return sum(1 << (len(MATCH) - i) for i, k in enumerate(MATCH) if m.get(k))

def rule_for(db: Session, f, now: int | None = None) -> dict | None:
    if not on(db): return None
    now = now or M.now_ms(); fx = _facts(f); best = None
    for r in rules(db):
        m = r.get("match") or {}
        if not r.get("active", True) or (r.get("validFrom") or 0) > now or (r.get("validTo") and r["validTo"] <= now): continue
        if any(v and fx.get(k) != v for k, v in m.items()): continue
        if best is None or (_rank(r), r.get("at", 0)) > (_rank(best), best.get("at", 0)): best = r
    return best

def price_for(db: Session, f) -> int | None:
    """Paise for one valid lead of this form: the matching rule after its discount, else the one lead_billing price."""
    from . import lead_billing as LB
    r = rule_for(db, f)
    if not r: return LB.price(db)
    return int(r["pricePaise"]) * (10_000 - int(r.get("discountBps") or 0)) // 10_000 or None

def _int(v, lo, hi) -> bool: return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi

def _check(r: dict) -> dict:
    m = r.get("match") or {}
    if not isinstance(m, dict) or set(m) - set(MATCH) or any(v is not None and not (isinstance(v, str) and 0 < len(v) <= 80) for v in m.values()):
        raise HTTPException(422, "match has " + ", ".join(MATCH) + " only, each a short text")
    p, d = r.get("pricePaise"), r.get("discountBps", 0)
    if not _int(p, 100, 1_000_000): raise HTTPException(422, "pricePaise must be 100–1000000 paise")
    if not _int(d, 0, 9_000): raise HTTPException(422, "discountBps must be 0–9000")
    vf, vt = r.get("validFrom"), r.get("validTo")
    if any(v is not None and not _int(v, 0, 10**14) for v in (vf, vt)): raise HTTPException(422, "validFrom/validTo are times in ms")
    if vf and vt and vt <= vf: raise HTTPException(422, "validTo must be after validFrom")
    return {"match": {k: v for k, v in m.items() if v}, "pricePaise": p, "discountBps": d, "validFrom": vf, "validTo": vt, "active": r.get("active", True) is not False}

@router.get("/admin/leads/price-rules")
def get_rules(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    return {"on": on(db), "rules": rules(db), "match": list(MATCH), "gstNote": "GST is added on the monthly ad invoice"}

@router.put("/admin/leads/price-rules")
def put_rules(b: dict = Body(...), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .perms import user_perms
    if a.role != "owner" and "finance.write" not in user_perms(db, a): raise HTTPException(403, "Requires permission: finance.write")
    why = str(b.get("reason") or "").strip()
    if len(why) < 3: raise HTTPException(422, "Give a reason")
    raw = b.get("rules")
    if not isinstance(raw, list) or len(raw) > 500: raise HTTPException(422, "rules must be a list (at most 500)")
    old = {r["id"]: r for r in rules(db)}; out = []
    for r in raw:
        if not isinstance(r, dict): raise HTTPException(422, "each rule is an object")
        c = _check(r); prev = old.get(r.get("id")); same = prev and all(prev.get(k) == c[k] for k in c)
        out.append({**c, "id": prev["id"] if prev else M.nid("lpr"), "at": prev["at"] if same else M.now_ms(), "by": prev["by"] if same else a.id})
    db.merge(M.KV(ns=KEY[0], key=KEY[1], value={"rules": out}))
    audit(db, a.id, "leads.price_rules", f"{len(out)} rules ({why[:120]})"); db.commit()
    return get_rules(a, db)

@router.get("/admin/leads/price-quote/{fid}")
def quote(fid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .routes_leadforms import LeadForm
    f = db.get(LeadForm, fid)
    if not f: raise HTTPException(404, "No such form")
    r = rule_for(db, f); return {"formId": fid, "rule": r and r["id"], "pricePaise": price_for(db, f)}


# ---------------------------------------------------------------- revenue by source
def revenue(db: Session, since: int, until: int) -> dict:
    """Paise taken for leads in [since, until) from the ad wallet (charges and refunds), by source and by form.
    Deposit draws are counted when the deposit's own go-live time falls in the window."""
    from . import models_ads as A, lead_billing as LB
    from .routes_leadforms import LeadResponse, LeadPlacement
    W = A.AdWalletEntry
    moves = [(e.idem.split(":", 1)[1], abs(e.amount), e.idem.startswith("leadrefund:")) for e in db.scalars(
        select(W).where(W.at >= since, W.at < until, or_(W.idem.like("lead:%"), W.idem.like("leadrefund:%"))))]
    for k in db.scalars(select(M.KV).where(M.KV.ns == LB.DEP)):
        v = k.value or {}
        if since <= int(v.get("at") or 0) < until: moves += [(rid, int(amt), False) for rid, amt in (v.get("draws") or {}).items()]
    rids = {m[0] for m in moves}
    resp = {r.id: r for r in db.scalars(select(LeadResponse).where(LeadResponse.id.in_(rids)))} if rids else {}
    pids = {r.placement_id for r in resp.values() if r.placement_id}
    pl = {p.id: p.kind for p in db.scalars(select(LeadPlacement).where(LeadPlacement.id.in_(pids)))} if pids else {}
    by_src: dict[str, dict] = {}; by_form: dict[str, dict] = {}
    for rid, amt, back in moves:
        r = resp.get(rid)
        if r is None: continue
        for d, k in ((by_src, pl.get(r.placement_id, "direct")), (by_form, r.form_id)):
            x = d.setdefault(k, {"leads": 0, "paise": 0, "refunded": 0})
            if back: x["refunded"] += amt; x["paise"] -= amt
            else: x["leads"] += 1; x["paise"] += amt
    return {"since": since, "until": until, "bySource": by_src, "byForm": by_form,
            "total": {k: sum(x[k] for x in by_src.values()) for k in ("leads", "paise", "refunded")}}

@router.get("/admin/leads/revenue")
def get_revenue(days: int = Query(30, ge=1, le=366), fmt: str = Query("json", pattern="^(json|csv|xlsx|pdf)$"),
                a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    now = M.now_ms(); r = revenue(db, now - days * 86_400_000, now)
    if fmt == "json": return r
    try:
        from . import lead_plus; lead_plus.count_export(db, a, "lead_revenue")    # vl4: daily export limit + log
    except (ImportError, AttributeError): pass
    from . import lead_billing as LB
    head = ["Source", "Leads", "Taken (₹)", "Refunded (₹)"]
    row = lambda k, v: [k, str(v["leads"]), f"{v['paise'] / 100:.2f}", f"{v['refunded'] / 100:.2f}"]
    rows = [row(k, v) for k, v in sorted(r["bySource"].items())] + [row("Form " + k, v) for k, v in sorted(r["byForm"].items())]
    audit(db, a.id, "leads.revenue_export", f"{fmt} {days}d {len(rows)} rows"); db.commit()
    if fmt == "csv":
        buf = io.StringIO(); csv.writer(buf).writerows([head] + [[("'" + c) if c[:1] in "=+-@" else c for c in x] for x in rows])
        data, ct = buf.getvalue().encode(), "text/csv"
    else:
        data, ct = LB.export_bytes(fmt, "Lead revenue", head, rows)
    return Response(data, media_type=ct, headers={"Content-Disposition": f'attachment; filename="lead-revenue-{time.strftime("%Y%m%d")}.{fmt}"'})


# ---------------------------------------------------------------- the buyer's own lead purchases
def purchases(db: Session, uid: str, limit: int = 100) -> list[dict]:
    """The business's own lead charges and refunds, newest first, read from its ad wallet (what was really taken)."""
    from . import models_ads as A
    from .routes_leadforms import LeadForm, LeadResponse
    aid = db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == uid))
    if not aid: return []
    W = A.AdWalletEntry
    es = list(db.scalars(select(W).where(W.advertiser_id == aid, or_(W.idem.like("lead:%"), W.idem.like("leadrefund:%"), W.idem.like("leaddep:%")))
                         .order_by(W.at.desc()).limit(limit)))
    rids = {e.idem.split(":", 1)[1] for e in es if not e.idem.startswith("leaddep:")}
    fid = {r.id: r.form_id for r in db.scalars(select(LeadResponse).where(LeadResponse.id.in_(rids)))} if rids else {}
    fids = set(fid.values()) | {e.idem.split(":", 1)[1] for e in es if e.idem.startswith("leaddep:")}
    names = {f.id: f.name for f in db.scalars(select(LeadForm).where(LeadForm.id.in_(fids)))} if fids else {}
    out = []
    for e in es:
        k, ref = e.idem.split(":", 1); f = ref if k == "leaddep" else fid.get(ref)
        out.append({"at": e.at, "kind": {"lead": "lead", "leadrefund": "refund", "leaddep": "deposit"}[k], "amount": e.amount,
                    "formId": f, "form": names.get(f, ""), "leadId": None if k == "leaddep" else ref})
    return out

def spend_summary(db: Session, uid: str, days: int = 30) -> dict:
    """Read-only, for RAJI (vl10): leads bought, paise spent and refunded in the last `days`. Never answers or names."""
    since = M.now_ms() - days * 86_400_000; xs = [x for x in purchases(db, uid, 1000) if x["at"] >= since]
    return {"days": days, "leads": sum(x["kind"] == "lead" for x in xs), "spentPaise": -sum(x["amount"] for x in xs if x["kind"] != "refund"),
            "refundedPaise": sum(x["amount"] for x in xs if x["kind"] == "refund")}

@router.get("/me/leads/purchases")
def my_purchases(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import lead_billing as LB
    if not on(db) and not LB.billing_on(db): raise HTTPException(404, "Not available")
    return {"items": purchases(db, u.id), "summary": spend_summary(db, u.id)}
