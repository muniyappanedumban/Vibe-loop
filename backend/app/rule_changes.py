"""One way to change prices and rules (booking27 A9). features.ruleChanges, OFF. It saves nothing itself: on the day it calls the same save each page uses, with its own checks.
  draft     staff type new values and why; nobody else is touched
  preview   what is now, what it will be, how many people have it
  asked     always a second person who may approve prices
  planned   approved with a day: it counts from that day, 00:00 in India, by the money clock (routes_subs.subs_loop)
  done · back   the values from before become a new draft, with the same steps
  stopped   a value was changed by somebody else meanwhile, or the save said no: nothing is written over, whoever asked is told
The price book (prices of services) and the ways a store fee is changed have their own drafts already and stay as they are.
  GET /admin/rule-changes · POST · PUT /{id} · DELETE /{id} (a draft, or a planned one before its day) · POST /{id}/ask · POST /{id}/back
KV rulechange <id> {kind, values, before, reason, day, at, state, by, byId, ok, okId, note, of}"""
import datetime as dt
import logging
from typing import Literal
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter(prefix="/admin/rule-changes", tags=["money"]); log = logging.getLogger("rule_changes"); FIN, READ = perm("finance"), perm("finance.read")
SWITCH, NS, IST = "ruleChanges", "rulechange", ZoneInfo("Asia/Kolkata"); BASE["features"].setdefault(SWITCH, False); META.setdefault(SWITCH, ("money", "vibeloop5", "money", []))
LEN = (("month", "a month"), ("quarter", "3 months"), ("year", "a year"))

# ---------------------------------------------------------------- what can be changed: read(db) -> [{key, label, unit, value, people}], save(db, {key: value}, staff, reason)
def _f(key, label, unit, value, people=None): return {"key": key, "label": label, "unit": unit, "value": value, "people": people}

def _plans(db):
    from .routes_money import admin_plan_json
    S = M.Subscription; n = dict(db.execute(select(S.plan_id, func.count()).where(S.status.in_(("active", "past_due"))).group_by(S.plan_id)).all()); per = {**dict(LEN), "week": "a week", "once": "once"}; out = []
    for p in db.scalars(select(M.Plan).order_by(M.Plan.sort, M.Plan.at).execution_options(populate_existing=True)):
        j = admin_plan_json(p, db); w = f"{p.name}, {per.get(p.period, p.period)}"
        out += [_f(f"{p.id}.price", w, "paise", (j["prices"] or {}).get("IN"), n.get(p.id, 0)), _f(f"{p.id}.active", f"{w}: on sale", "yes", bool(p.active), n.get(p.id, 0))]
        if "--" not in p.id: out.append(_f(f"{p.id}.trialDays", f"{w}: free trial", "days", j["trialDays"], n.get(p.id, 0)))
    return out

def _save_plans(db, v, a, why):
    from .routes_money import PlanIn, admin_plan_json, lock_plans, put_plans
    lock_plans(db); rows = {p.id: {k: x for k, x in admin_plan_json(p, db).items() if k in PlanIn.model_fields} for p in db.scalars(select(M.Plan).order_by(M.Plan.sort, M.Plan.at).execution_options(populate_existing=True))}
    for key, x in v.items():
        pid, f = key.rsplit(".", 1); r = rows[pid]
        if f == "price": r["prices"] = {**{c: n for c, n in (r["prices"] or {}).items() if c != "IN"}, **({"IN": x} if x else {})}
        else: r[f] = x
        if r["active"] and not r["prices"].get("IN"): raise HTTPException(422, f"{r['name']}: a plan on sale needs a price")
    return put_plans([PlanIn(**r) for r in rows.values()], a, db)

def _raji(db):
    from .rji_plans import TIERS, plans
    p = plans(db); return [x for t in TIERS if not p[t].get("custom") for x in (*(_f(f"{t}.{k}", f"{p[t]['name']}, {w}", "paise", p[t][k]) for k, w in LEN), _f(f"{t}.trialDays", f"{p[t]['name']}: free trial", "days", p[t]["trialDays"]), _f(f"{t}.on", f"{p[t]['name']}: offered", "yes", p[t]["on"]))]

def _save_raji(db, v, a, why):
    from .rji_plans import PlanIn, put_plans
    b: dict = {}
    for key, x in v.items(): t, f = key.split(".", 1); b.setdefault(t, {})[f] = x
    return put_plans({t: PlanIn(**x) for t, x in b.items()}, a, db)

def _myday(db):
    from .my_day import PARTS, config
    c = config(db); p = c["plan"]
    return [*(_f(f"plan.{k}", f"My Day plan, {w}", "paise", p[k]) for k, w in LEN), _f("plan.on", "My Day plan: offered", "yes", p["on"]), *(_f(f"part.{k}", f"My Day, {k}: one day", "paise", int(c["parts"][k]["price"] or 0)) for k in PARTS)]

def _save_myday(db, v, a, why):
    from .my_day import PlanIn, PriceIn, PricesIn, put_prices
    plan = {k[5:]: x for k, x in v.items() if k.startswith("plan.")}
    return put_prices(PricesIn(parts={k[5:]: PriceIn(price=x) for k, x in v.items() if k.startswith("part.")}, plan=PlanIn(**plan) if plan else None, reason=why), a, db)

def _fees(db):
    from .routes_money import get_settings
    s = get_settings(None, db); return [_f("feePercent", "Platform fee", "percent", s["feePercent"]), _f("minPayout", "Smallest payout", "paise", s["minPayout"]), _f("holdDays", "Days money is held before a payout", "days", s["holdDays"])]

def _save_fees(db, v, a, why):
    from .routes_money import put_settings
    return put_settings({**v, "reason": why}, a, db)

KINDS = {"plans": ("Plans", _plans, _save_plans), "raji": ("RAJI plans", _raji, _save_raji), "myday": ("My Day", _myday, _save_myday), "fees": ("Fee and payouts", _fees, _save_fees)}
MOST = {"paise": 100_000_000, "days": 90, "percent": 50}

def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "ruleChanges") is True

def _now(db: Session, kind: str) -> dict[str, dict]: return {f["key"]: f for f in KINDS[kind][1](db)}

def _clean(db: Session, kind: str, values: dict) -> tuple[dict, dict]:
    """Only known lines, of the right sort, that really change something."""
    now = _now(db, kind); out = {}
    for k, x in values.items():
        f = now.get(k)
        if not f: raise HTTPException(404, "This line isn't there any more. Open the page again")
        good = type(x) is bool if f["unit"] == "yes" else x is None and f["unit"] == "paise" and f["value"] is None or type(x) in ((int, float) if f["unit"] == "percent" else (int,)) and 0 <= x <= MOST[f["unit"]]
        if not good: raise HTTPException(422, f"{f['label']}: this can't be used")
        if x != f["value"]: out[k] = x
    if not out: raise HTTPException(422, "Nothing is changed")
    return out, {k: now[k]["value"] for k in out}

def _start(day: dt.date | None) -> int | None: return int(dt.datetime.combine(day, dt.time(), IST).timestamp() * 1000) if day else None

def _state(db: Session, rid: str, v: dict) -> tuple[str, str | None]:
    """Asked, but the second person said no or nobody answered in time: it is a draft again, with their words."""
    if v["state"] != "asked": return v["state"], v.get("note")
    from .makerchecker import ApprovalRequest as Q
    q = db.scalar(select(Q).where(Q.target == "rules.change", Q.payload["id"].as_string() == rid).order_by(Q.at.desc()).limit(1).execution_options(populate_existing=True))
    return ("draft", (q.note or (q.result or {}).get("error") or "Nobody answered in time") if q else None) if not q or q.status in ("rejected", "expired", "failed", "closed") else ("asked", None)

def _row(db: Session, rid: str, *states: str) -> M.KV:
    r = db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.key == rid).with_for_update().execution_options(populate_existing=True))
    if not r: raise HTTPException(404, "Not found")
    if (st := _state(db, rid, r.value)[0]) not in states: raise HTTPException(409, f"This change is {st}")
    return r

def _json(db: Session, rid: str, v: dict, now: dict) -> dict:
    st, note = _state(db, rid, v); v = {**v, "state": st, "note": note}
    lines = [{"key": k, "label": (now.get(k) or {}).get("label", k), "unit": (now.get(k) or {}).get("unit", ""), "from": v["before"].get(k), "to": x, "people": (now.get(k) or {}).get("people")} for k, x in v["values"].items()]
    return {"id": rid, **{k: v.get(k) for k in ("kind", "reason", "day", "state", "by", "ok", "note", "of", "at", "doneAt")}, "name": KINDS[v["kind"]][0], "lines": lines, "moved": v["state"] in ("draft", "asked", "planned") and any((now.get(k) or {}).get("value") != b for k, b in v["before"].items())}

def table(db: Session) -> dict:
    kinds = {k: _now(db, k) for k in KINDS}; rs = db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(M.KV.value["at"].as_float().desc()).limit(60)).all()
    return {"on": on(db), "kinds": [{"kind": k, "name": KINDS[k][0], "fields": list(f.values())} for k, f in kinds.items()], "items": [_json(db, r.key, r.value, kinds[r.value["kind"]]) for r in rs if r.value.get("kind") in KINDS]}

@router.get("")
def look(a: M.User = Depends(READ), db: Session = Depends(get_db)): return table(db)

class ChangeIn(BaseModel):
    kind: Literal["plans", "raji", "myday", "fees"]; values: dict[str, bool | int | float | None] = Field(min_length=1, max_length=200); reason: str = Field(min_length=5, max_length=200); day: dt.date | None = None

def _write(db: Session, b: ChangeIn, a: M.User, rid: str | None = None, of: str | None = None) -> str:
    if b.day and _start(b.day) <= M.now_ms(): raise HTTPException(422, "Choose a day after today, or leave the day empty")
    values, before = _clean(db, b.kind, b.values); rid = rid or M.nid("rch")
    db.merge(M.KV(ns=NS, key=rid, value={"kind": b.kind, "values": values, "before": before, "reason": b.reason.strip(), "day": b.day.isoformat() if b.day else None, "state": "draft", "by": a.handle, "byId": a.id, "at": M.now_ms(), "of": of}))
    audit(db, a.handle, "rules.draft", f"{rid} {b.kind} {', '.join(values)}"[:300]); return rid

@router.post("")
def draft(b: ChangeIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    _write(db, b, a); db.commit(); return table(db)

@router.put("/{rid}")
def edit(rid: str, b: ChangeIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    r = _row(db, rid, "draft", "stopped"); _write(db, b, a, rid, r.value.get("of")); db.commit(); return table(db)

@router.delete("/{rid}")
def drop(rid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Everything stays as it is now, so one person is enough, also while the switch is off."""
    r = _row(db, rid, "draft", "asked", "planned", "stopped"); r.value = {**r.value, "state": "dropped", "doneAt": M.now_ms()}; audit(db, a.handle, "rules.drop", rid); db.commit(); return table(db)

@router.post("/{rid}/ask")
def ask(rid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    if not on(db): raise HTTPException(404, "Not found")
    r = _row(db, rid, "draft"); v = r.value; now = _now(db, v["kind"])
    if any((now.get(k) or {}).get("value") != b for k, b in v["before"].items()): raise HTTPException(409, "A value was changed since this draft was made. Open it, look at it and save it again")
    say = lambda x, u: "no price" if x is None else ("yes" if x else "no") if u == "yes" else f"₹{x / 100:g}" if u == "paise" else f"{x:g} {u}"      # noqa: E731
    what = "; ".join(f"{now[k]['label']}: {say(v['before'][k], now[k]['unit'])} to {say(x, now[k]['unit'])}" for k, x in v["values"].items())
    r.value = {**v, "state": "asked", "byId": a.id, "by": a.handle}
    return MC.gate(db, a, "policy", "rules.change", {"id": rid, "values": v["values"], "before": v["before"], "day": v["day"]}, 0, f"{'From ' + v['day'] if v['day'] else 'At once'}: {what}"[:300], always=True)      # gate commits both together

class BackIn(BaseModel): reason: str = Field(min_length=5, max_length=200); day: dt.date | None = None

@router.post("/{rid}/back")
def back(rid: str, b: BackIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    v = _row(db, rid, "done").value; _write(db, ChangeIn(kind=v["kind"], values=v["before"], reason=b.reason, day=b.day), a, of=rid); db.commit(); return table(db)

# ---------------------------------------------------------------- the day comes
def _stop(db: Session, rid: str, why: str) -> None:
    r = _row(db, rid, "asked", "planned"); r.value = {**r.value, "state": "stopped", "note": why[:300], "doneAt": M.now_ms()}; audit(db, "system", "rules.stopped", f"{rid} {why}"[:300])
    if db.get(M.User, r.value["byId"]): db.add(M.Notice(user_id=r.value["byId"], kind="system", title="A planned change didn't start", body=f"{KINDS[r.value['kind']][0]}: {why}"[:200], route="Admin"))
    db.commit()

def _run(db: Session, rid: str, who: M.User) -> dict:
    """Inside an approval (or on its day): the page's own save, with all its checks. A value somebody changed meanwhile stops it."""
    v = _row(db, rid, "asked", "planned").value; now = _now(db, v["kind"])
    if any((now.get(k) or {}).get("value") != b for k, b in v["before"].items()): raise HTTPException(409, "A value was changed by somebody else since. Nothing was written over")
    try: got = KINDS[v["kind"]][2](db, v["values"], who, f"{v['reason']} ({rid})")
    except ValidationError: raise HTTPException(422, "The page didn't take one of the values")
    if hasattr(got, "status_code"): raise HTTPException(409, "It asked for another approval. Nothing was changed")
    r = _row(db, rid, "asked", "planned"); r.value = {**r.value, "state": "done", "doneAt": M.now_ms()}; audit(db, who.handle, "rules.done", rid); db.commit(); return r.value

def tick(db: Session) -> int:
    """From the plans job. Approved changes are carried out also when the switch is off now: two people said yes to the day; dropping one works at any time."""
    from . import makerchecker as MC
    from .price_book import may_approve_prices
    n = 0; now = M.now_ms()
    for rid in db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["state"].as_string() == "planned").order_by(M.KV.key)).all():
        v = db.get(M.KV, (NS, rid)).value
        if _start(dt.date.fromisoformat(v["day"])) > now: continue
        who = db.get(M.User, v["okId"]); tok = MC._executing.set(True)
        try:
            if not who or who.suspended: raise HTTPException(409, "Whoever approved it isn't staff any more. Ask again")
            may_approve_prices(db, who); _run(db, rid, who); n += 1
        except HTTPException as e: db.rollback(); _stop(db, rid, str(e.detail))
        except Exception: db.rollback(); log.exception("change %s", rid); _stop(db, rid, "It broke off. Look at the values before asking again")
        finally: MC._executing.reset(tok)
    return n

def _register():
    from . import makerchecker as MC
    def do(db, p, ap):
        from .price_book import may_approve_prices
        may_approve_prices(db, ap); r = _row(db, p["id"], "asked"); v = r.value
        if any(v[k] != p[k] for k in ("values", "before", "day")): raise HTTPException(409, "This change was edited since it was asked for")
        at = _start(dt.date.fromisoformat(v["day"])) if v["day"] else None
        r.value = {**v, "ok": ap.handle, "okId": ap.id, **({"state": "planned"} if at and at > M.now_ms() else {})}
        if r.value["state"] == "planned": audit(db, ap.handle, "rules.planned", f"{p['id']} {v['day']}"); db.commit(); return {"state": "planned", "day": v["day"]}
        return {"state": _run(db, p["id"], ap)["state"]}
    MC.register("rules.change")(do); MC.LOOK.setdefault("rules.change", "Prices and rules: is the change done or planned, and are its values the ones asked for?")
_register()
