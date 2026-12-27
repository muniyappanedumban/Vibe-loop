"""A 12-week content plan for a business (owner, 27 Dec 2026, from the inbound guide: teach, prove, invite). features.contentPlan, OFF; Feature Center
adds per person and per state.
Three posts a week: weeks 1-4 teach (no selling), weeks 5-8 prove (customers, the work, before and after), weeks 9-12 invite (what there is, festivals,
friends, the chat). The ideas are shown in the owner's language (content_plan_words.py); every title and text can change.
  GET  /me/content-plan                          the plan, and which week it is now
  PUT  /me/content-plan/{week}/{slot}            {title?, text?, state?: planned | drafted | posted | skipped}
  POST /me/content-plan/{week}/{slot}/draft {lang}  RAJI writes the words when RAJI is on (our own computers, with only the business's own public facts; a text with a
                                                 number that isn't among them is dropped), else the plain template; the answer says which. The owner edits it and posts it in Glow as always
  POST /me/content-plan/{week}/{slot}/remind {at}  a reminder to post it, as an ordinary RAJI task (rji_auto.plan_reminder), when rjiScheduling is on
  DELETE /me/content-plan                        start again from the first week
Nothing is posted by itself. KV ("contentPlan", <owner>) {start, weeks: [{n, phase, slots: [{id, format, idea, title (only the owner's own), text, state, by, at}]}], at}. In the person's own copy, and gone with them."""
import copy, logging
from datetime import datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .content_plan_words import IDEAS, NAME, PHASE, READY, TODAY
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

log = logging.getLogger("vibeloop.content_plan")
router = APIRouter(tags=["content-plan"])
PART, NS, DAY, WEEKS, SLOTS = "contentPlan", "contentPlan", 86_400_000, 12, 3
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("leads", "vibeloop-shop", "normal", []))
FORMATS = ("video", "photo", "photos")
STATE = Literal["planned", "drafted", "posted", "skipped"]; Lang = Literal["en", "ta", "ml"]


def _may(db: Session, u: M.User, key: str) -> bool:
    from .feature_center import may
    return may(db, u, key)

def _name(db: Session, u: M.User) -> str:
    from . import models_shop as S, shop_base as B
    s = db.scalar(select(S.ShopStore.name).where(S.ShopStore.owner_id == u.id, S.ShopStore.state == "open").order_by(S.ShopStore.at, S.ShopStore.id).limit(1)) if B.on(db, u) else None
    return s or u.name or u.handle or "LoopVib"
def lang_of(u: M.User) -> str: x = str((u.settings or {}).get("lang") or "en").lower(); return x if x in IDEAS else "en"

def _monday(at: int) -> int:
    d = datetime.fromtimestamp(at / 1000, timezone(timedelta(hours=5, minutes=30))); return int((d - timedelta(days=d.weekday())).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)

def fresh_plan(now: int) -> dict:
    out = []
    for n in range(1, WEEKS + 1):
        phase = "teach" if n <= 4 else "prove" if n <= 8 else "invite"; base = ((n - 1) % 4) * SLOTS
        out.append({"n": n, "phase": phase, "slots": [{"id": f"w{n}s{k + 1}", "format": FORMATS[k], "idea": base + k, "title": None, "text": "", "state": "planned", "by": None, "at": now} for k in range(SLOTS)]})
    return {"start": _monday(now), "weeks": out, "at": now}

def _row(db: Session, u: M.User):
    row = kv_lock(db, NS, u.id, {})
    if not (row.value or {}).get("weeks"): row.value = fresh_plan(M.now_ms())
    return row

def title_of(x: dict, phase: str, lang: str, name: str) -> str: return x.get("title") or IDEAS[lang][phase][x["idea"]].replace("{name}", name)

def _slot(plan: dict, week: int, slot: int) -> dict:
    if not 1 <= week <= WEEKS or not 1 <= slot <= SLOTS: raise HTTPException(404, "No such post in the plan")
    return plan["weeks"][week - 1]["slots"][slot - 1]

def _out(db: Session, u: M.User, plan: dict) -> dict:
    lang, name = lang_of(u), _name(db, u); week = max(1, min(WEEKS, (M.now_ms() - plan["start"]) // (7 * DAY) + 1)); counts = {k: 0 for k in ("planned", "drafted", "posted", "skipped")}; weeks = []
    for w in plan["weeks"]:
        weeks.append({**w, "slots": [{**x, "title": title_of(x, w["phase"], lang, name)} for x in w["slots"]]})
        for x in w["slots"]: counts[x["state"]] += 1
    return {"start": plan["start"], "weeks": weeks, "week": int(week), "phases": PHASE[lang], "lang": lang, "over": M.now_ms() >= plan["start"] + WEEKS * 7 * DAY, "counts": counts, "reminders": _may(db, u, "rjiScheduling")}

def _need(db: Session, u: M.User) -> None:
    if not _may(db, u, PART): raise HTTPException(404, "Not available")


@router.get("/me/content-plan")
def plan(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); row = _row(db, u); out = _out(db, u, dict(row.value)); db.commit(); return out

class SlotIn(BaseModel): title: str | None = Field(None, max_length=120); text: str | None = Field(None, max_length=2200); state: STATE | None = None

@router.put("/me/content-plan/{week}/{slot}")
def change(week: int, slot: int, b: SlotIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    _need(db, u); row = _row(db, u); p = copy.deepcopy(row.value); x = _slot(p, week, slot)      # a copy: a JSON value changed in place is not saved
    if b.title is not None: x["title"] = b.title.strip() or None      # empty: the idea again
    if b.text is not None and b.text.strip() != x["text"]: x.update(text=b.text.strip(), by=x["by"] if x["by"] == "model" and b.text.strip() else None)      # RAJI's text that a person changed is still marked as RAJI's on the post; a plain template becomes their own
    if b.state is not None: x["state"] = b.state
    x["at"] = M.now_ms(); row.value = p; db.commit(); return _out(db, u, p)

def draft_text(db: Session, u: M.User, name: str, phase: str, fmt: str, title: str, lang: str) -> tuple[str, str]:
    """(text, "model" | "template"). Only the business's own public facts go to the model; a number, offer or promise that isn't among them drops its text."""
    plain = READY[lang][phase].replace("{t}", title.rstrip(".?!")).replace("{n}", name)
    try:
        from . import rji_models
        from .rji_ai import gate
        from .rji_auto import business_facts
        from .rji_biz import keeps_to_facts
        from .rji_extra import allowed, config
        facts = f"Business: {name}. Post: {title}. {business_facts(db, u) or ''}".strip()
        rule = (f"Write a short caption for a post with {dict(video='a short video', photo='one photo', photos='several photos')[fmt]}, in {NAME[lang]}, at most three short lines, the way a shopkeeper talks to a customer. Goal: {PHASE['en'][phase]}. Use only the facts given. "
                "Never add a price, number, time, offer, place, health claim or promise that is not written there. Only the text.")
        g = gate(db, u, "chat"); got = rji_models.generate(db, u, g["tier"], [{"from": "system", "text": rule}, {"from": "user", "text": facts}], prefer="server")
        t = ((got or {}).get("text") or "").strip().strip("\"“”")
        if 10 <= len(t) <= 600 and keeps_to_facts(t, facts) and allowed(t, config(db)["notAllowed"]): return t, "model"
    except HTTPException: pass      # RAJI is off, used up or stopped for this person: the plain template
    except Exception: log.exception("content plan draft model failed")
    return plain, "template"

class DraftIn(BaseModel): lang: Lang | None = None
@router.post("/me/content-plan/{week}/{slot}/draft")
def draft(week: int, slot: int, b: DraftIn | None = None, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _need(db, u); row = _row(db, u); p = copy.deepcopy(row.value); x = _slot(p, week, slot); phase = p["weeks"][week - 1]["phase"]; lang = (b.lang if b else None) or lang_of(u); name = _name(db, u); db.commit()      # RAJI takes seconds: the row isn't held meanwhile
    text, by = draft_text(db, u, name, phase, x["format"], title_of(x, phase, lang, name), lang); row = _row(db, u); p = copy.deepcopy(row.value); x = _slot(p, week, slot)
    x.update({"text": text, "by": by, "state": "drafted" if x["state"] == "planned" else x["state"], "at": M.now_ms()}); row.value = p; db.commit()
    return {"text": text, "by": by, "plan": _out(db, u, p)}

class RemindIn(BaseModel): at: int

@router.post("/me/content-plan/{week}/{slot}/remind")
def remind(week: int, slot: int, b: RemindIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    _need(db, u)
    if not _may(db, u, "rjiScheduling"): raise HTTPException(404, "Reminders need RAJI scheduling")
    if not M.now_ms() < b.at <= M.now_ms() + 120 * DAY: raise HTTPException(422, "Choose a time in the next 120 days")
    x = _slot(_row(db, u).value, week, slot); title = title_of(x, "teach" if week <= 4 else "prove" if week <= 8 else "invite", lang_of(u), _name(db, u))
    from .rji_auto import plan_reminder
    t = plan_reminder(db, u, {"id": f"cp-{u.id}-{x['id']}"[:80], "text": TODAY[lang_of(u)].replace("{t}", title), "dueAt": b.at})
    db.commit(); return {"planned": bool(t), "at": b.at}

@router.delete("/me/content-plan")
def again(u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    _need(db, u); row = kv_lock(db, NS, u.id, {}); row.value = fresh_plan(M.now_ms()); out = _out(db, u, dict(row.value)); db.commit(); return out
