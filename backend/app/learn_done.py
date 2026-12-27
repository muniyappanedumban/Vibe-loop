"""Finished marks for the creator guides, and a certificate for a whole section (vibeloop5, 27 Dec; features.guideDone OFF, needs creatorGrowth).
A person marks a guide they can read now as finished. When every guide of a section is finished, that section's certificate is given: a number anybody can check
(GET /certificates/{no}, internships.py; it says the section and the day, never the name), the words of a card in our own design, and a PDF paper from the one
look we have (call_summary.draw_pdf). No outside service, nothing posted or sent by itself; sharing is the person's own tap in the app.
  POST   /learn/guides/{slug}/done?module          mark finished (the guide must be readable now, the same check as reading it)
  DELETE /learn/guides/{slug}/done?module          take the mark away (a certificate given before stays: it was earned)
  GET    /learn/done?module                        {done: {slug: at}, sections: [{key, name, total, done, certificate?, givenAt?}]}
  GET    /learn/sections/{key}/certificate?module  {certificate, section, name, guides, givenAt, says, pdf (base64)}
KV ("learndone", <uid>) {slugs: {slug: at}, certs: {section: {no, at}}}: in the person's export, gone with them (erase_extra.BY_PERSON)."""
import base64, time
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .learn_centre import CATS, GUIDE_SECTIONS, _guides, guide_section_on, one_guide
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["learn"]); PART, NS, KIND = "guideDone", "learndone", "GDE"
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("glow", "vibeloop5", "normal", ["creatorGrowth"]))
NAMES = {c["id"]: c["name"] for c in CATS}
SAYS = "This person read every guide of this section on LoopVib and marked each as finished. LoopVib wrote the guides; it is not a school and this is not a qualification."
MOD = Query(..., pattern="^(hush|glow)$")


def _need(db: Session, u: M.User) -> None:
    from .realtime import feature
    if feature(db, u, "guideDone") is not True or feature(db, u, "creatorGrowth") is not True: raise HTTPException(404, "Not available")      # literal names: the switch scan reads each (test_switches_closed)

def _row(db: Session, u: M.User) -> M.KV:
    r = kv_lock(db, NS, u.id, {}); r.value = {"slugs": dict((r.value or {}).get("slugs") or {}), "certs": dict((r.value or {}).get("certs") or {})}; return r

def _sections(db: Session, u: M.User, module: str, v: dict) -> list[dict]:
    out = []
    for key in GUIDE_SECTIONS:
        if not guide_section_on(db, u, module, key): continue
        gs = _guides(db, module, key); n = sum(1 for g in gs if g.slug in v["slugs"]); c = v["certs"].get(key)
        out.append({"key": key, "name": NAMES.get(key, key), "total": len(gs), "done": n, **({"certificate": c["no"], "givenAt": c["at"]} if c else {})})
    return out

def _earned(db: Session, u: M.User, module: str, v: dict, key: str) -> None:
    """Every guide of the section finished, and no certificate yet: the number is given now, in the same transaction as the mark."""
    gs = _guides(db, module, key)
    if key in v["certs"] or not gs or any(g.slug not in v["slugs"] for g in gs): return
    from .internships import _certificate
    v["certs"][key] = {"no": _certificate(db, u.id, key, KIND, NAMES.get(key, key)), "at": M.now_ms()}


@router.post("/learn/guides/{slug}/done")
def done(slug: str, module: str = MOD, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    _need(db, u); g = one_guide(slug, module, None, u, db)      # readable now, or its 404 / 403
    r = _row(db, u); v = dict(r.value); v["slugs"] = {**v["slugs"], g["slug"]: v["slugs"].get(g["slug"]) or M.now_ms()}
    _earned(db, u, module, v, g["section"]); r.value = v; db.commit()
    return {"done": v["slugs"], "sections": _sections(db, u, module, v)}

@router.delete("/learn/guides/{slug}/done")
def undo(slug: str, module: str = MOD, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    _need(db, u); r = _row(db, u); v = dict(r.value); v["slugs"] = {k: a for k, a in v["slugs"].items() if k != slug[:80]}; r.value = v; db.commit()
    return {"done": v["slugs"], "sections": _sections(db, u, module, v)}

@router.get("/learn/done")
def mine(module: str = MOD, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); r = db.get(M.KV, (NS, u.id)); v = {"slugs": dict((r.value or {}).get("slugs") or {}), "certs": dict((r.value or {}).get("certs") or {})} if r else {"slugs": {}, "certs": {}}
    return {"done": v["slugs"], "sections": _sections(db, u, module, v)}

@router.get("/learn/sections/{key}/certificate")
def certificate(key: str, module: str = MOD, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .call_summary import draw_pdf
    _need(db, u); r = db.get(M.KV, (NS, u.id)); c = (((r.value or {}).get("certs") or {}).get(key) if r else None)
    if not c or key not in GUIDE_SECTIONS: raise HTTPException(404, "Not found")
    name, day, titles = NAMES.get(key, key), time.strftime("%d %B %Y", time.gmtime(c["at"] / 1000 + 19800)), [g.title for g in _guides(db, module, key)]
    who = u.name or u.handle or ""
    raw = draw_pdf("Guide certificate", [("title", "LoopVib guides"), ("head", who), ("text", f"finished every guide of {name}."), ("text", f"On {day}"), ("text", f"Number {c['no']}"), *[("small", f"· {t}") for t in titles[:12]], ("small", SAYS), ("small", "Anybody can check the number on LoopVib.")])
    return {"certificate": c["no"], "section": key, "name": name, "who": who, "guides": titles, "givenAt": c["at"], "says": SAYS, "pdf": base64.b64encode(raw).decode()}


def erase(db: Session, uid: str) -> None:
    """The numbers of this person go too (intcert rows name them): BY_PERSON takes the marks, this takes the numbers."""
    from sqlalchemy import delete
    from .internships import CERT
    db.execute(delete(M.KV).where(M.KV.ns == CERT, M.KV.key.startswith(f"VL-{KIND}-"), M.KV.value["uid"].as_string() == uid))
