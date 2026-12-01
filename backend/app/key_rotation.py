"""R97: the owner's re-encrypt job for a master-key rotation. Walks every text/JSON column of every table and re-encrypts each stored
"enc:" value under the current MASTER_KEY (values inside JSON are found anywhere in the structure). Idempotent, batched, audited.
  POST /admin/security/reencrypt (owner only) → {rotated, unreadable, tables}"""
import json
from fastapi import APIRouter, Depends
from sqlalchemy import JSON, String, Text, select, update
from sqlalchemy.orm import Session
from . import models as M
from .crypto_store import PREFIX, rotate
from .db import Base, get_db
from .routes_roles import owner_only
from .security import audit

router = APIRouter(tags=["security"])


def _walk(v, stats):
    if isinstance(v, str) and v.startswith(PREFIX):
        r = rotate(v)
        if r is None: stats["unreadable"] += 1; return v
        stats["rotated"] += 1; return r
    if isinstance(v, dict): return {k: _walk(x, stats) for k, x in v.items()}
    if isinstance(v, list): return [_walk(x, stats) for x in v]
    return v


def reencrypt_all(db: Session) -> dict:
    stats = {"rotated": 0, "unreadable": 0, "tables": 0}
    for t in Base.metadata.sorted_tables:
        pk = list(t.primary_key.columns); cols = [c for c in t.c if isinstance(c.type, (String, Text, JSON)) and not c.primary_key]
        if not pk or not cols: continue
        touched = False
        for c in cols:
            is_json = isinstance(c.type, JSON)
            q = select(*pk, c).where(c.isnot(None))
            if not is_json: q = q.where(c.like(PREFIX + "%"))
            for row in db.execute(q).all():
                val = row[-1]
                if is_json and PREFIX not in json.dumps(val): continue
                new = _walk(val, stats)
                if new != val:
                    db.execute(update(t).where(*[k == row[i] for i, k in enumerate(pk)]).values({c.name: new})); touched = True
        if touched: stats["tables"] += 1
    return stats


@router.post("/admin/security/reencrypt")
def reencrypt(a: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    s = reencrypt_all(db)
    audit(db, a.handle, "security.reencrypt", f"rotated {s['rotated']}, unreadable {s['unreadable']}, tables {s['tables']}"); db.commit()
    return s
