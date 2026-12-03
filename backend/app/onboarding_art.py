"""EM-04-028 Onboarding illustrations: admins pick an illustration (uploaded image or https URL) and alt text for each
Get started step; the app shows it above the step. No migration: KV appcfg/onboardingArt = {step: {url, alt}}.
  GET /onboarding/art                       signed-in; only steps with art
  GET/PUT /admin/onboarding/art {step: {url, alt}|null}   content perm, audited. Alt text is required (accessibility)."""
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .kvutil import kv_put
from .routes_onboarding import STEPS

router = APIRouter()
STAFF = perm("content")


def art(db: Session) -> dict:
    r = db.get(M.KV, ("appcfg", "onboardingArt")); return dict(r.value or {}) if r else {}


@router.get("/onboarding/art")
def get_art(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return art(db)


@router.get("/admin/onboarding/art")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return {"steps": STEPS, "art": art(db)}


@router.put("/admin/onboarding/art")
def admin_put(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cur = art(db)
    for step, v in b.items():
        if step not in STEPS: raise HTTPException(400, f"Unknown step {step}")
        if v is None: cur.pop(step, None); continue
        url = str((v or {}).get("url") or ""); alt = str((v or {}).get("alt") or "").strip()
        if not (url.startswith("https://") or (url.startswith("/media/") and "/" not in url[7:])) or len(url) > 300: raise HTTPException(400, f"{step}: url must be an uploaded /media/… file or https://")
        if not 3 <= len(alt) <= 200: raise HTTPException(400, f"{step}: alt text (3–200 characters) is required")
        if url.startswith("/media/") and not db.get(M.MediaFile, url[7:].split(".")[0]): raise HTTPException(400, f"{step}: upload the image first")
        from .media_publish import goes_live
        goes_live(db, url, a.id, f"{step}: the picture")      # shown before sign-in as soon as it is saved
        cur[step] = {"url": url, "alt": alt}
    kv_put(db, "appcfg", "onboardingArt", cur); audit(db, a.handle, "onboarding.art", ",".join(sorted(b))); db.commit(); return {"steps": STEPS, "art": cur}
