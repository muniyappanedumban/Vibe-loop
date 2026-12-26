"""Owner 12 Dec (#35): languages and creator payout shares per place (Indian state or union territory). Both OFF by default.

  features.placeLanguages  the languages of a person's state come first in the language list (nothing is hidden or switched)
  features.placePayouts    a creator share for sales by creators of a state, in basis points

A state with nothing set here follows the all-India rule: "no places set" means all India. The place is the profile state (else the
PIN's state), never GPS (geo_india.where_of). A share set here is used after a creator's or a campaign's own commission rule and
before the product and global rules (ledger.split).

  GET /languages/suggested                    → {on, state, first: [codes]}
  GET/PUT /admin/places/languages             {state, languages, reason}     (config)
  GET/PUT /admin/places/payout-shares         {state, creatorShareBps | null, reason}   (finance)"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .india_types import INState
from .kvutil import kv_lock
from .perms import perm
from .realtime import feature
from .security import audit, current_user

router = APIRouter()
CFG = perm("config")      # one name a line: test_staff_access reads each guard by its own assignment
CFG_READ = perm("config.read")
FIN = perm("finance")
# The official and widely used languages of each state, of the codes the app has (config_resolver.ALL_LANGS). Admin can change any row.
DEFAULT_LANGS = {"AP": ["te", "ur"], "AR": ["en", "hi"], "AS": ["as", "bn", "brx"], "BR": ["hi", "mai", "ur"], "CG": ["hi"], "GA": ["kok", "mr"], "GJ": ["gu", "hi"],
                 "HR": ["hi", "pa"], "HP": ["hi"], "JH": ["hi", "sat", "bn"], "KA": ["kn"], "KL": ["ml"], "MP": ["hi"], "MH": ["mr", "hi"], "MN": ["mni"], "ML": ["en"],
                 "MZ": ["en"], "NL": ["en"], "OD": ["or"], "PB": ["pa", "hi"], "RJ": ["hi"], "SK": ["ne", "en"], "TN": ["ta"], "TG": ["te", "ur"], "TR": ["bn"],
                 "UP": ["hi", "ur"], "UK": ["hi", "sa"], "WB": ["bn", "ne"], "DL": ["hi", "pa", "ur"], "JK": ["ks", "doi", "ur", "hi"], "LA": ["hi", "ur"], "CH": ["hi", "pa"],
                 "PY": ["ta"], "AN": ["hi", "bn"], "LD": ["ml"], "DH": ["gu", "hi"]}


def _langs_on(db: Session) -> bool: return feature(db, None, "placeLanguages")
def _pay_on(db: Session) -> bool: return feature(db, None, "placePayouts")

def _row(db: Session, key: str) -> dict:
    r = db.get(M.KV, ("places", key)); return dict((r.value if r else None) or {})


# ---------- languages ----------
def langs_for(db: Session, state: str) -> list[str]:
    from .config_resolver import ALL_LANGS
    own = _row(db, "languages").get(state)
    return [c for c in (own["languages"] if own else DEFAULT_LANGS.get(state, [])) if c in ALL_LANGS]

@router.get("/languages/suggested")
def suggested(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .geo_india import where_of
    if not _langs_on(db): return {"on": False, "state": "", "first": []}
    st = where_of(db, u).get("state") or ""
    return {"on": True, "state": st, "first": langs_for(db, st) if st else []}       # no state known: the all-India order

class LangIn(BaseModel):
    state: INState; languages: list[str] = Field(max_length=8); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/places/languages")
def get_languages(a: M.User = Depends(CFG_READ), db: Session = Depends(get_db)):
    from .config_resolver import ALL_LANGS
    own = _row(db, "languages")
    return {"on": _langs_on(db), "known": list(ALL_LANGS), "states": [{"state": s, "languages": langs_for(db, s), "changed": s in own, **({k: own[s].get(k) for k in ("by", "at", "reason")} if s in own else {})}
                                                         for s in sorted(set(DEFAULT_LANGS) | set(own))]}

@router.put("/admin/places/languages")
def put_languages(b: LangIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    from .config_resolver import ALL_LANGS
    if bad := [c for c in b.languages if c not in ALL_LANGS]: raise HTTPException(400, f"Unknown language: {bad[0]}")
    r = kv_lock(db, "places", "languages"); v = dict(r.value or {})
    v[b.state] = {"languages": list(dict.fromkeys(b.languages)), "by": a.handle, "at": M.now_ms(), "reason": b.reason.strip()}
    r.value = v; audit(db, a.handle, "places.languages", f"{b.state}: {', '.join(b.languages) or 'none'}: {b.reason.strip()}"[:300]); db.commit()
    return get_languages(a, db)


# ---------- creator payout shares ----------
def share_for(db: Session, creator_id: str | None) -> tuple[int, str] | None:
    """(creator share in bps, state) for this creator's state, or None: all India's rule stands."""
    if not creator_id or not _pay_on(db): return None
    rows = _row(db, "payoutShares")
    if not rows: return None
    u = db.get(M.User, creator_id)
    if not u: return None
    from .geo_india import where_of
    st = where_of(db, u).get("state") or ""; x = rows.get(st)
    return (int(x["creatorShareBps"]), st) if x else None

class ShareIn(BaseModel):
    state: INState; creatorShareBps: int | None = Field(None, ge=0, le=10000); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/places/payout-shares")
def get_shares(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    rows = _row(db, "payoutShares")
    return {"on": _pay_on(db), "states": [{"state": s, **rows[s]} for s in sorted(rows)]}

@router.put("/admin/places/payout-shares")
def put_share(b: ShareIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = kv_lock(db, "places", "payoutShares"); v = dict(r.value or {})
    if b.creatorShareBps is None: v.pop(b.state, None)
    else: v[b.state] = {"creatorShareBps": b.creatorShareBps, "by": a.handle, "at": M.now_ms(), "reason": b.reason.strip()}
    r.value = v; audit(db, a.handle, "places.payoutShare", f"{b.state}: {'all India rule' if b.creatorShareBps is None else b.creatorShareBps}: {b.reason.strip()}"[:300]); db.commit()
    return get_shares(a, db)
