"""§13 Languages: en-IN + the 22 Eighth Schedule languages, with an honest coverage register.
A language is never shown as "reviewed" unless a named native reviewer signed off a 100%-covered string set
(KV ns "lang_review"). Machine or partial translations stay "draft". Enabling a language reuses PUT /admin/languages."""
import time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm
from . import config_resolver as R

router = APIRouter()
READ, WRITE = perm("config.read"), perm("config.write")

# code, English name, native name, script. en-IN is the base language (code "en").
REGISTER = [
    ("en", "English (India)", "English", "Latin"),
    ("as", "Assamese", "অসমীয়া", "Bengali-Assamese"), ("bn", "Bengali", "বাংলা", "Bengali-Assamese"),
    ("brx", "Bodo", "बड़ो", "Devanagari"), ("doi", "Dogri", "डोगरी", "Devanagari"),
    ("gu", "Gujarati", "ગુજરાતી", "Gujarati"), ("hi", "Hindi", "हिन्दी", "Devanagari"),
    ("kn", "Kannada", "ಕನ್ನಡ", "Kannada"), ("ks", "Kashmiri", "कॉशुर", "Perso-Arabic / Devanagari"),
    ("kok", "Konkani", "कोंकणी", "Devanagari"), ("mai", "Maithili", "मैथिली", "Devanagari"),
    ("ml", "Malayalam", "മലയാളം", "Malayalam"), ("mni", "Manipuri (Meitei)", "ꯃꯤꯇꯩꯂꯣꯟ", "Meitei Mayek / Bengali"),
    ("mr", "Marathi", "मराठी", "Devanagari"), ("ne", "Nepali", "नेपाली", "Devanagari"),
    ("or", "Odia", "ଓଡ଼ିଆ", "Odia"), ("pa", "Punjabi", "ਪੰਜਾਬੀ", "Gurmukhi"),
    ("sa", "Sanskrit", "संस्कृतम्", "Devanagari"), ("sat", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ", "Ol Chiki"),
    ("sd", "Sindhi", "سنڌي", "Perso-Arabic / Devanagari"), ("ta", "Tamil", "தமிழ்", "Tamil"),
    ("te", "Telugu", "తెలుగు", "Telugu"), ("ur", "Urdu", "اردو", "Perso-Arabic"),
]
CODES = {c for c, *_ in REGISTER}
RTL = {"ur", "sd", "ks"}

def ref_keys() -> set[str]:
    from .config_seed import KEYS
    return set(R.EN_STRINGS) | set(KEYS)

def _row(db: Session, code: str, name: str, native: str, script: str, langs: dict, layers: dict, ref: set[str]) -> dict:
    strings = ((layers.get(f"lang:{code}") or {}).get("languages") or {}).get("strings") or {}
    done = len(ref) if code == "en" else len([k for k in ref if (strings.get(k) or "").strip()])
    pct = round(100 * done / len(ref)) if ref else 0
    rev = R.kv(db, "lang_review", code)
    reviewed = bool(rev) and pct == 100 and rev.get("keys") == len(ref)  # a review goes stale when keys are added
    status = "base" if code == "en" else "reviewed" if reviewed else "none" if done == 0 else "draft"
    return {"code": code, "name": name, "native": native, "script": script, "rtl": code in RTL,
            "enabled": code in langs.get("available", []), "default": langs.get("default") == code,
            "translated": done, "total": len(ref), "coverage": pct, "status": status,
            "review": rev if reviewed else None, "staleReview": bool(rev) and not reviewed}

@router.get("/admin/languages/coverage")
def coverage(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    langs, layers, ref = R.languages(db), R.layers(db), ref_keys()
    rows = [_row(db, *r, langs, layers, ref) for r in REGISTER]
    return {"rows": rows, "note": "Status 'reviewed' needs a named native reviewer and 100% coverage. Machine or partial text is 'draft'.",
            "unlisted": sorted(set(langs.get("available", [])) - CODES)}

@router.put("/admin/languages/{code}/review")
def mark_reviewed(code: str, body: dict = Body(...), a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if code not in CODES or code == "en": raise HTTPException(404, "Not an Eighth Schedule language")
    reviewer = str(body.get("reviewer") or "").strip()
    if not 2 <= len(reviewer) <= 80: raise HTTPException(400, "Name the native reviewer (2–80 characters)")
    if body.get("native") is not True: raise HTTPException(400, "Confirm the reviewer is a native speaker")
    ref = ref_keys()
    row = _row(db, code, "", "", "", R.languages(db), R.layers(db), ref)
    if row["coverage"] != 100: raise HTTPException(400, f"Only {row['translated']}/{row['total']} strings translated — finish them before review")
    v = {"reviewer": reviewer, "by": a.handle, "at": int(time.time() * 1000), "keys": len(ref), "note": str(body.get("note") or "")[:300]}
    db.merge(M.KV(ns="lang_review", key=code, value=v)); audit(db, a.handle, "lang.review", f"{code} by {reviewer}"); db.commit(); return v

@router.delete("/admin/languages/{code}/review")
def revoke_review(code: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if code not in CODES: raise HTTPException(404, "Unknown language")
    row = db.get(M.KV, ("lang_review", code))
    if row: db.delete(row); audit(db, a.handle, "lang.review.revoke", code); db.commit()
    return {"ok": True}

def register_md() -> str:
    lines = ["# LANGUAGE_COVERAGE", "", "en-IN plus the 22 languages of the Eighth Schedule. Generated from `backend/app/lang_coverage.py`.",
             "Live coverage and review status: admin → Lingo (`GET /admin/languages/coverage`). Nothing here is native-reviewed.", "",
             "| Code | Language | Native | Script | RTL | Seeded strings | Status |", "|---|---|---|---|---|---|---|"]
    from .config_seed import LAYERS
    ref = ref_keys()
    for c, n, nat, s in REGISTER:
        st = ((LAYERS.get(f"lang:{c}") or {}).get("languages") or {}).get("strings") or {}
        done = len(ref) if c == "en" else len([k for k in ref if st.get(k)])
        lines.append(f"| {c} | {n} | {nat} | {s} | {'yes' if c in RTL else ''} | {done}/{len(ref)} | {'base' if c == 'en' else 'draft' if done else 'none'} |")
    return "\n".join(lines) + "\n"
