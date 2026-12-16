"""The figures of our own apps that live outside LoopVib (module 42, owner, 17 Dec 2026; features.brandFigures, OFF). Staff type them or load a file; nothing is read
from those apps, their servers or their data, and nothing here changes them.

  GET  /admin/brand-figures?brand=&months=12      one app: each month, with who wrote each number and when
  PUT  /admin/brand-figures {brand, month, values, reason}      several numbers of one month; null takes one out
  POST /admin/brand-figures/load {brand, csv, reason, check}    a file: month, then the names below as columns; check=true only says what it would write
  GET, PUT /admin/brand-figures/people {brand, handles, reason}  who may see and write one app's figures (PUT: the owner only)
Needs Finance, write, and for everybody but the owner their name on the list of that app: a manager of one app doesn't see the other.
Money is in paise. sums() is for the profit and loss of all brands (vibeloop5). Storage is KV: brand_figures <brand>:<month> {name: {n, by, at}}, brand_figures_people <brand> {ids}."""
import csv, io
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .employees import OURS, brands
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .security import audit
from .v2common import find_by_handle

KEY, NS, PEOPLE = "brandFigures", "brand_figures", "brand_figures_people"
BASE["features"].setdefault(KEY, False); META.setdefault(KEY, ("money", "vibeloop9", "normal", []))
MONEY = {"sales": "Sales", "commission": "Commission we keep", "fees": "Other fees we keep", "refunds": "Refunds", "payouts": "Paid out to partners", "costs": "Costs", "tax": "Tax"}
COUNTS = {"orders": "Orders or rides", "cancelled": "Cancelled", "customers": "Active customers", "partners": "Active partners", "stores": "Active stores"}
NAMES = {**MONEY, **COUNTS}; MOST = 10**14; MONTH = r"^20\d\d-(0[1-9]|1[0-2])$"
router = APIRouter(prefix="/admin/brand-figures", tags=["money"]); F = perm("finance.write")

def ours() -> dict[str, str]: return {k: v for k, v in brands().items() if k != OURS}
def _may(db: Session, a: M.User, brand: str) -> bool:
    r = db.get(M.KV, (PEOPLE, brand)); return a.role == "owner" or a.id in ((r.value if r else {}).get("ids") or [])
def need(db: Session, a: M.User, brand: str) -> None:
    from .realtime import feature
    if feature(db, a, "brandFigures") is not True: raise HTTPException(404, "Not available")
    if brand not in ours() or not _may(db, a, brand): raise HTTPException(404, "Not found")
def _write(db: Session, a: M.User, brand: str, month: str, values: dict[str, int | None]) -> list[str]:
    """Only what changes gets a new name and time."""
    r = kv_lock(db, NS, f"{brand}:{month}"); v = dict(r.value or {}); changed = []
    for k, n in values.items():
        if (v.get(k) or {}).get("n") == n: continue
        changed.append(k)
        if n is None: v.pop(k, None)
        else: v[k] = {"n": n, "by": a.handle, "at": M.now_ms()}
    r.value = v; return changed
def _check(values: dict) -> None:
    for k, n in values.items():
        if k not in NAMES: raise HTTPException(400, f"Unknown name: {k[:40]}")
        if n is not None and not 0 <= n <= MOST: raise HTTPException(400, f"{NAMES[k]}: check the number")
def _month(m: str) -> None:
    import re
    from .employees import today
    if not re.match(MONTH, m) or m > today()[:7]: raise HTTPException(400, f"Check the month: {m[:20]}")
def sums(db: Session, start: str, end: str) -> dict[str, dict[str, int]]:
    """{brand: {name: sum}} from month start to month end, both counted. What nobody wrote is missing, never 0."""
    out: dict[str, dict[str, int]] = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS)):
        b, m = r.key.rsplit(":", 1)
        if start <= m <= end:
            for k, x in (r.value or {}).items(): o = out.setdefault(b, {}); o[k] = o.get(k, 0) + x["n"]
    return out

@router.get("")
def look(brand: str | None = None, months: int = Query(12, ge=1, le=60), a: M.User = Depends(F), db: Session = Depends(get_db)):
    mine = {k: v for k, v in ours().items() if _may(db, a, k)}
    if brand is None:
        from .realtime import feature
        if feature(db, a, "brandFigures") is not True: raise HTTPException(404, "Not available")
        return {"brands": mine, "money": MONEY, "counts": COUNTS}
    need(db, a, brand); rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(brand + ":", autoescape=True)).order_by(M.KV.key.desc()).limit(months))
    return {"brand": brand, "name": mine[brand], "money": MONEY, "counts": COUNTS, "words": "Typed by staff. LoopVib doesn't read these numbers from the app.", "items": [{"month": r.key.rsplit(":", 1)[1], "values": r.value} for r in rows if r.value]}

class FiguresIn(BaseModel): brand: str = Field(max_length=40); month: str = Field(pattern=MONTH); values: dict[str, int | None] = Field(min_length=1, max_length=20); reason: str = Field(min_length=3, max_length=300)
@router.put("")
def put(b: FiguresIn, a: M.User = Depends(F), db: Session = Depends(get_db)):
    need(db, a, b.brand); _month(b.month); _check(b.values); c = _write(db, a, b.brand, b.month, b.values)
    audit(db, a.handle, "brand.figures", f"{b.brand} {b.month} {','.join(c)}: {b.reason.strip()}"); db.commit(); return {"changed": c, "values": db.get(M.KV, (NS, f"{b.brand}:{b.month}")).value}

class LoadIn(BaseModel): brand: str = Field(max_length=40); csv: str = Field(min_length=5, max_length=100_000); reason: str = Field(min_length=3, max_length=300); check: bool = True
@router.post("/load")
def load(b: LoadIn, a: M.User = Depends(F), db: Session = Depends(get_db)):
    """All of the file or nothing. Whole numbers only, money in paise: "1,200.50" is refused, not guessed."""
    need(db, a, b.brand); rows = list(csv.DictReader(io.StringIO(b.csv.lstrip("﻿")))); seen = {}
    if not rows or len(rows) > 120: raise HTTPException(400, "One to 120 months, with the names in the first line")
    for i, r in enumerate(rows, 2):
        m = (r.pop("month", None) or "").strip(); _month(m)
        if None in r or m in seen: raise HTTPException(400, f"Line {i}: " + ("more numbers than names" if None in r else "this month is there twice"))
        try: v = {k.strip(): int(x) for k, x in r.items() if (x or "").strip()}
        except ValueError: raise HTTPException(400, f"Line {i}: whole numbers only, money in paise")
        _check(v); seen[m] = v
    out = {m: (list(v) if b.check else _write(db, a, b.brand, m, v)) for m, v in sorted(seen.items())}
    if not b.check: audit(db, a.handle, "brand.figures_file", f"{b.brand} {len(out)} months: {b.reason.strip()}"); db.commit()
    return {"written": not b.check, "months": out}

@router.get("/people")
def people(brand: str, a: M.User = Depends(F), db: Session = Depends(get_db)):
    need(db, a, brand); r = db.get(M.KV, (PEOPLE, brand)); return {"handles": sorted(db.scalars(select(M.User.handle).where(M.User.id.in_((r.value if r else {}).get("ids") or []))))}
class PeopleIn(BaseModel): brand: str = Field(max_length=40); handles: list[str] = Field(max_length=50); reason: str = Field(min_length=3, max_length=300)
@router.put("/people")
def put_people(b: PeopleIn, a: M.User = Depends(F), db: Session = Depends(get_db)):
    from .perms import is_staff
    need(db, a, b.brand)
    if a.role != "owner": raise HTTPException(403, "Only the owner names people here")
    ids = []
    for h in b.handles:
        u = find_by_handle(db, h)
        if not u or not is_staff(u): raise HTTPException(400, f"{h[:60]} isn't on the staff")
        ids.append(u.id)
    kv_put(db, PEOPLE, b.brand, {"ids": sorted(set(ids))}); audit(db, a.handle, "brand.figures_people", f"{b.brand} {len(ids)}: {b.reason.strip()}"); db.commit(); return {"ok": True}
