"""The days banks and state offices are closed, state by state, only from the states' own published lists (data/state_holidays.json: each with its name and address; S27.7, S27.10). Behind festivalLooks, no switch of its own.

A state's list shows to its people only after a named member of staff compared it with the paper; a list that is changed in the file asks again. A state without a list that could really be read is named to staff and nothing is shown there.
  GET | POST /admin/festivals/holidays    the lists with their sources, and the states still open | {state, ok}: "I compared it" or taken back
The person's own part comes with GET /me/festivals (closed)."""
import functools, hashlib, json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import festival_looks as F, models as M
from .db import get_db
from .geo_india import STATES
from .india_states import codes
from .perms import perm

router = APIRouter(tags=["festival-looks"]); NEXT = 12      # rows a person sees
READ, WRITE = perm("config.read"), perm("config.write")


@functools.lru_cache(1)
def lists() -> dict:
    d = json.loads((F.DATA / "state_holidays.json").read_text("utf-8")); by: dict = {}
    for r in d["rows"]: by.setdefault(r["state"], []).append({k: v for k, v in r.items() if k != "state"})
    return {**d, "by": {s: sorted(rows, key=lambda r: (r["date"], r.get("part", ""))) for s, rows in by.items()}}

def mark(state: str) -> str: return hashlib.sha256(json.dumps([lists()["by"][state], lists()["sources"][state]], sort_keys=True).encode()).hexdigest()[:16]
def sure(v: dict, state: str) -> dict | None:
    """The word of the one who compared this very list with its paper."""
    s = (v.get("hols") or {}).get(state); return s if s and state in lists()["by"] and s["mark"] == mark(state) else None

def closed(v: dict, state: str) -> dict | None:
    """The coming closed days of one state, from a list somebody compared; None: no such list, and then nothing is said."""
    s = next((c for c in codes(state) if sure(v, c)), "") if state and not v.get("stop") else ""
    if not s: return None
    rows, d, src = lists()["by"][s], F.today().isoformat(), lists()["sources"][s]
    return {"state": s, "rows": [r for r in rows if r["date"] >= d][:NEXT], "source": src["name"], "url": src["url"], "banks": any(r["bank"] for r in rows)} if rows[-1]["date"] >= d else None


@router.get("/admin/festivals/holidays")
def admin_lists(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    v, l = F.pack(db), lists(); names = {c: n for c, n, *_ in STATES}
    return {"read": l["read"], "rbi": l["rbi"], "open": l["open"], "lists": [{"state": s, "name": names.get(s, s), "source": l["sources"][s], "rows": rows, "by": (k := sure(v, s) or {}).get("by", ""), "at": k.get("at", 0)} for s, rows in sorted(l["by"].items())],
            "none": sorted(n for c, n in names.items() if not set(codes(c)) & set(l["by"]))}

class Compared(BaseModel): state: str = Field(max_length=2); ok: bool = True

@router.post("/admin/festivals/holidays")
def compared(b: Compared, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if b.state not in lists()["by"]: raise HTTPException(422, "There is no official list of this state here")
    def change(v): v.setdefault("hols", {}).pop(b.state, None); b.ok and v["hols"].__setitem__(b.state, {"by": a.handle, "at": M.now_ms(), "mark": mark(b.state)})
    F._save(db, a, f"closed days of {b.state} {'compared with the official list' if b.ok else 'taken back'}", change); return admin_lists(a, db)
