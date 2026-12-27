"""R169 6.5 (vibeloop5 bg): a tamper-EVIDENT audit log. features.auditChain, OFF.

audit_log is already append-only in the database (a trigger refuses UPDATE, DELETE and TRUNCATE; test_audit_lock). That stops changes through
the app, but somebody with full database access could drop the trigger, edit or remove a row and put it back. This makes that visible:
from time to time the rows written since the last anchor are hashed, in id order, together with the previous anchor's hash, keyed with a
server key (hmac_keys subkey "audit.chain") that isn't in the database. The anchors are kept in KV ("auditChain", "anchors").
GET /admin/audit/chain recomputes every anchor and names the first range that no longer matches: a changed, removed or inserted row in it.
Rows after the last anchor are shown as "not yet anchored". A copy of the database alone can't make the anchors agree again, because the key
isn't in it. No row is ever changed by this; switching it off stops new anchors and keeps the old ones.

  GET  /admin/audit/chain            (audit.read) → {on, anchors, rowsAnchored, notYetAnchored, broken: null | {fromId, toId, at}}
  POST /admin/audit/chain/anchor     (audit.read + owner or security role) anchors now, for a check before an export"""
import hmac, hashlib, json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm

BASE["features"].setdefault("auditChain", False); META["auditChain"] = ("core", "vibeloop5", "normal", [])
router = APIRouter(tags=["audit"])
NS, KEY, BATCH = "auditChain", "anchors", 5000
SETTLE_MS, RECENT = 120_000, 20      # rows are anchored once 2 minutes old; a normal look checks the last 20 anchors
READ = perm("audit.read")


def _key() -> bytes:
    from .hmac_keys import subkey
    return subkey("audit.chain")


def _digest(prev: str, rows) -> str:
    h = hmac.new(_key(), prev.encode(), hashlib.sha256)
    for r in rows: h.update(f"\x1e{r.id}\x1f{r.at}\x1f{r.actor}\x1f{r.action}\x1f{r.detail or ''}".encode() + (b"\x1f" + json.dumps(r.more, sort_keys=True).encode() if r.more else b""))      # more: only lines that have it, so older anchors stay as they are
    return h.hexdigest()


def _rows(db: Session, after: int, upto: int | None = None, limit: int | None = BATCH):
    q = select(M.Audit).where(M.Audit.id > after)
    if upto is not None: q = q.where(M.Audit.id <= upto)
    q = q.order_by(M.Audit.id)
    return db.scalars(q.limit(limit) if limit else q).all()


def on(db: Session) -> bool:
    from .realtime import feature
    return bool(feature(db, None, "auditChain"))


def anchor(db: Session, now: int | None = None) -> dict | None:
    """One anchor over up to BATCH rows written since the last one. Under the KV row's lock, so two servers never anchor the same range.
    Ids are handed out at INSERT but commit in any order (vibeloop4 FIX 1): only rows older than SETTLE_MS are taken, so a slower
    transaction with a lower id has committed by then, and the exact ids are kept with the anchor so verify() compares the set, not a count."""
    from .kvutil import kv_lock
    now = M.now_ms() if now is None else now
    row = kv_lock(db, NS, KEY, {"items": []}); items = list((row.value or {}).get("items") or [])
    last = items[-1] if items else {"toId": 0, "hash": ""}
    rows = []
    for r in _rows(db, int(last["toId"])):      # in id order, up to the first row that isn't settled yet (it and later ones wait for the next round)
        if r.at >= now - SETTLE_MS: break
        rows.append(r)
    if not rows: db.rollback(); return None
    gaps, prev_id = [], rows[0].id      # the ids in the range NOT anchored, as [from, to] runs (usually none): compact, unlike a list of every id (vibeloop4)
    for r in rows[1:]:
        if r.id > prev_id + 1: gaps.append([prev_id + 1, r.id - 1])
        prev_id = r.id
    a = {"fromId": rows[0].id, "toId": rows[-1].id, "n": len(rows), "gaps": gaps, "hash": _digest(last["hash"], rows), "at": now}
    row.value = {"items": [*items, a]}; db.commit()
    import logging; logging.getLogger("vibeloop.audit_chain").info("audit anchor %s-%s %s", a["fromId"], a["toId"], a["hash"])   # LOW b: the newest hash leaves the database too (log shipping), so a deleted tail shows
    return a


def anchor_if_on(db: Session) -> None:
    """For an existing background loop (no loop of its own): a few batches at most per round."""
    if not on(db): return
    for _ in range(5):
        if not anchor(db): break


def verify(db: Session, full: bool = False) -> dict:
    """The last RECENT anchors by default (LOW a: no full rehash on every look), all of them with full=True. A range is broken when an
    anchored row changed or is gone. A row that committed late inside an anchored range (lower id, slower transaction) is not an anchored row:
    it is counted as lateRows and shown, never called tampering."""
    items = list(((db.get(M.KV, (NS, KEY)) or M.KV(value={})).value or {}).get("items") or [])
    start = 0 if full else max(0, len(items) - RECENT)
    prev, broken, late = (items[start - 1]["hash"] if start else ""), None, 0
    for a in items[start:]:
        have = {r.id: r for r in _rows(db, int(a["fromId"]) - 1, int(a["toId"]), None)}
        gap = lambda i, g=a.get("gaps") or []: any(lo <= i <= hi for lo, hi in g)      # noqa: E731
        rows = [r for i, r in sorted(have.items()) if not gap(i)]
        late += sum(1 for i in have if gap(i))
        if len(rows) != a["n"] or not rows or rows[0].id != a["fromId"] or not hmac.compare_digest(_digest(prev, rows), a["hash"]):
            broken = {"fromId": a["fromId"], "toId": a["toId"], "at": a["at"]}; break
        prev = a["hash"]
    upto = items[-1]["toId"] if items else 0
    later = db.scalar(select(func.count()).select_from(M.Audit).where(M.Audit.id > upto)) or 0
    return {"on": on(db), "anchors": len(items), "checked": len(items) - start, "full": full or start == 0, "rowsAnchored": sum(int(a["n"]) for a in items),
            "notYetAnchored": later, "lateRows": late, "latestHash": items[-1]["hash"] if items else None, "broken": broken}


@router.get("/admin/audit/chain")
def chain_status(full: bool = False, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    return verify(db, full)


@router.post("/admin/audit/chain/anchor")
def chain_anchor(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    if a.role not in ("owner", "super_admin", "security_admin"): raise HTTPException(403, "Only the owner or security staff anchor the audit log")
    if not on(db): raise HTTPException(409, "The audit chain is switched off")
    from .security import audit
    made = anchor(db); audit(db, a.handle, "audit.chain_anchor", f"{made['fromId']}-{made['toId']}" if made else "nothing new"); db.commit()
    return verify(db)
