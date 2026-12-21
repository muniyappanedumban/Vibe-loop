"""RAJI lead replies (owner 12 Dec: "leads ... RAJI also help and reply"). features.rjiLeads OFF.

When somebody answers a lead form (routes_leadforms: their own consent, naming the business and the purpose), RAJI may DRAFT the form
owner's first chat message to that person. The draft waits in the owner's RAJI inbox (rji_auto) and goes out only on the owner's tap,
through the ordinary chat door (open_dm + send_into: blocks, message requests, "friends only", leaving people, teen rules).

  * Only answers from a signed-in person, only for forms the owner runs, only answers that arrived AFTER the owner switched this on.
  * The answers themselves are never put in the draft or shown to a model: the draft uses the form's name, the owner's own line and the
    owner's public business facts (rji_auto.business_facts). No model: a plain template, and the item says so.
  * Both switches: admin (features.rjiLeads + the person's RAJI access) AND the owner's own switch. The owner's OFF wins.
  * Admin cap per person per day (drafts). Nothing is ever sent by itself here.
State: KV ns "rji" key leads:{uid} {on, text, since, done[], day, n} (the uid in the key: erased with the person); leadscfg {perDay}.
  GET/PUT /rji/leads   ·   admin GET/PUT /admin/rji/leads {perDay}"""
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .security import audit, current_user

log = logging.getLogger("rji.leads"); router = APIRouter(); NS = "rji"
BASE["features"].setdefault("rjiLeads", False)
META["rjiLeads"] = ("rji", "vibeloop10", "medium", ["rji"])      # owner 13 Dec: features.rji is the main switch
DEAD = ("disputed", "invalid", "closed")      # a lead the person disputed or staff closed is never written to

def cfg(db: Session) -> dict:
    r = db.get(M.KV, (NS, "leadscfg")); return {"perDay": int(((r.value if r else {}) or {}).get("perDay") or 50)}

def me_of(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, f"leads:{uid}")); v = dict((r.value if r else {}) or {})
    return {"on": bool(v.get("on")), "text": str(v.get("text") or ""), "since": int(v.get("since") or 0), "done": list(v.get("done") or []), "day": v.get("day"), "n": int(v.get("n") or 0)}

def _on(db: Session, u: M.User):
    from .realtime import feature
    from .rji_ai import on_for
    if feature(db, u, "rjiLeads") is not True or not on_for(db, u): raise HTTPException(404, "Not available")

def draft_for(db: Session, owner: M.User, form, who: M.User, line: str) -> tuple[str, str]:
    """(text, "model" | "template"). The person's answers are not in it."""
    name = (who.name or "").split(" ")[0][:30] or "there"; me = owner.name or owner.handle
    plain = f"Hi {name}, thank you for your interest in {form.name}. This is {me}. {line.strip() or 'How can I help you?'}"
    try:
        from . import rji_models
        from .rji_auto import business_facts
        from .rji_plans import tier_of
        steer = {"from": "system", "text": f"Write one short, polite first chat message from {me} to {name}, who just filled in the form “{form.name}” ({form.purpose}). "
                 f"Say thanks, say who you are, ask how you can help. Use only these facts, never invent prices, times or promises: {business_facts(db, owner) or 'none'}. "
                 f"The sender's own line to include: {line.strip() or 'none'}. Under 60 words. No links."}
        ans = rji_models.generate(db, owner, tier_of(db, owner), [steer, {"from": "user", "text": "Write the message."}], "server")
        if ans and ans.get("text", "").strip(): return ans["text"].strip()[:600], "model"
    except Exception: log.exception("rji lead draft model failed")
    return plain, "template"

def run_leads(db: Session) -> int:
    """From the rji loop: drafts for new lead answers of everybody who switched this on. Drafts only."""
    from .ai_stop import stopped
    from .realtime import feature
    from .rji_ai import on_for
    from .rji_auto import _queue
    from .routes_leadforms import LeadForm, LeadResponse
    if stopped(db): return 0
    cap = cfg(db)["perDay"]; made = 0; today = M.now_ms() // 86_400_000
    for key in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.like("leads:%")))):
        uid = key.split(":", 1)[1]
        try:
            m = me_of(db, uid); owner = db.get(M.User, uid)
            if not m["on"] or not owner or owner.suspended or feature(db, owner, "rjiLeads") is not True or not on_for(db, owner): continue
            n = m["n"] if m["day"] == today else 0
            forms = {f.id: f for f in db.scalars(select(LeadForm).where(LeadForm.owner_id == uid))}
            if not forms or n >= cap: continue
            new = [r for r in db.scalars(select(LeadResponse).where(LeadResponse.form_id.in_(forms), LeadResponse.user_id.is_not(None), LeadResponse.at >= m["since"],
                                                                     LeadResponse.status == "new").order_by(LeadResponse.at).limit(50)) if r.id not in m["done"]]
            for r in new[:cap - n]:
                who = db.get(M.User, r.user_id)
                if not who or who.id == uid: m["done"].append(r.id); continue
                text, src = draft_for(db, owner, forms[r.form_id], who, m["text"])
                _queue(db, owner, {"kind": "lead", "to": who.id, "respId": r.id, "formId": r.form_id, "from": who.handle, "heard": f"New lead on “{forms[r.form_id].name}”", "draft": text, "source": src, "mode": "approve"})
                from .rji_auto import _matching, rules_of, run_note
                if (rule := _matching(rules_of(db, uid), "lead", "", M.now_ms())) and rule.get("then") in ("remind", "notify"): run_note(db, owner, rule, r.form_id, who.handle)
                m["done"].append(r.id); n += 1; made += 1
            kv_put(db, NS, key, {"on": True, "text": m["text"], "since": m["since"], "done": m["done"][-500:], "day": today, "n": n}); db.commit()
        except Exception: db.rollback(); log.exception("rji leads %s", key)
    return made

def send_lead(db: Session, u: M.User, it: dict):
    """The owner's tap in the RAJI inbox. Checked again now: the answer may have been disputed, closed or deleted since the draft."""
    from .routes_chat import MsgIn, open_dm, send_into
    from .routes_leadforms import LeadForm, LeadResponse
    _on(db, u)
    if not me_of(db, u.id)["on"]: raise HTTPException(403, "Switch on lead replies in RAJI first")
    r = db.get(LeadResponse, it.get("respId")); f = db.get(LeadForm, r.form_id) if r else None; t = db.get(M.User, r.user_id) if r and r.user_id else None
    if not r or not f or f.owner_id != u.id or not t or t.id != it.get("to"): raise HTTPException(404, "This lead is no longer there")
    if r.status in DEAD: raise HTTPException(409, "This lead was disputed or closed; RAJI will not write to them")
    with db.begin_nested():
        conv = open_dm(db, u, t); send_into(db, conv, MsgIn(text=it["draft"]), u, ref={"type": "lead", "id": r.id}, defer=True)
    audit(db, u.handle, "rji.leads.send", f"{r.id} form={f.id}"); return conv.id

class MeIn(BaseModel): on: bool = False; text: str = Field(default="", max_length=300)

def _mine(db: Session, u: M.User) -> dict:
    m = me_of(db, u.id); c = cfg(db)
    return {"me": {"on": m["on"], "text": m["text"]}, "draftsToday": m["n"] if m["day"] == M.now_ms() // 86_400_000 else 0, "perDay": c["perDay"],
            "note": "RAJI drafts your first message to a new lead. It waits in your RAJI inbox; nothing is sent until you tap Send."}

@router.get("/rji/leads")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); out = _mine(db, u)
    try:   # read only, from vibeloop5's lead prices (owner 21 Dec): what leads cost this person in 30 days; no names or answers
        from .lead_price import spend_summary; sp = spend_summary(db, u.id, days=30)
        out = {**out, "spend": {**sp, "say": f"Last {sp['days']} days: {sp['leads']} leads, ₹{sp['spentPaise'] / 100:,.2f} spent, ₹{sp['refundedPaise'] / 100:,.2f} given back."}}
    except Exception: out = {**out, "spend": None}
    return out

@router.put("/rji/leads")
def put_mine(b: MeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); row = kv_lock(db, NS, f"leads:{u.id}", {}); v = dict(row.value or {})
    if b.on and not v.get("on"): v["since"] = M.now_ms()      # only answers from now on: never a burst to old leads
    v["on"], v["text"] = b.on, b.text.strip(); row.value = v
    audit(db, u.handle, "rji.leads.me", f"on={b.on}"); db.commit(); return _mine(db, u)

class CfgIn(BaseModel): perDay: int = Field(ge=1, le=500)

@router.get("/admin/rji/leads")
def admin_get(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    return {"settings": cfg(db), "on": __import__("app.realtime", fromlist=["feature"]).feature(db, a, "rjiLeads") is True,
            "people": len([1 for k in db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.like("leads:%"))) if me_of(db, k.split(":", 1)[1])["on"]])}

@router.put("/admin/rji/leads")
def admin_put(b: CfgIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    kv_put(db, NS, "leadscfg", {"perDay": b.perDay}); audit(db, a.handle, "rji.leads.settings", f"perDay={b.perDay}"); db.commit(); return admin_get(a, db)
