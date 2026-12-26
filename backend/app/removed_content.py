"""What staff take down can be given back. While a removal runs, every row it deletes or changes is kept as it was, for 180 days (IT Rules 2021, Rule 3(1)(g)).
An appeal that succeeds puts the rows back. What was deleted, or changed by somebody else, in the meantime stays as it is.
  kv taken_down / <person>                         the list they can appeal: {"items": [{id, at, kind, label, by, keys}]}
  kv taken_rows / <day + case>:<n>:<people>        one row each; with the people it names in the key, so it goes when one of them is erased"""
import json, secrets
from contextlib import contextmanager
from sqlalchemy import JSON, delete, event, inspect, null, select
from sqlalchemy.orm import Session
from . import models as M
from .db import Base

NS, ROWS, DAY, KEEP_DAYS = "taken_down", "taken_rows", 86_400_000, 180
SKIP = {"notices", "media_uses", "media_files", "users", "audit_log", M.Conv.__tablename__, M.ChatMsg.__tablename__}      # never anything of a private chat
MOST = 500


def _kids(conn, t, row, out: list, depth: int = 0):
    """What the database deletes along with it: answers, votes, views."""
    if depth > 3: return
    for t2 in Base.metadata.tables.values():
        for fk in t2.foreign_keys:
            if fk.column.table is not t or (fk.ondelete or "").upper() != "CASCADE" or t2.name in SKIP: continue
            for r in conn.execute(select(t2).where(fk.parent == row[fk.column.name]).limit(MOST)).mappings().all():
                if len(out) >= MOST: return
                out.append({"t": t2.name, "row": dict(r)}); _kids(conn, t2, r, out, depth + 1)

@contextmanager
def recording(db: Session):
    db.flush(); seen: list = []
    def look(s, ctx, instances):
        conn = s.connection()
        for o in [*s.deleted, *s.dirty]:
            m = inspect(o).mapper; t = m.local_table; gone = o in s.deleted
            if t.name in SKIP or not (gone or s.is_modified(o)): continue
            pk = {c.name: getattr(o, m.get_property_by_column(c).key) for c in t.primary_key}
            old = conn.execute(select(t).where(*[t.c[k] == v for k, v in pk.items()])).mappings().first()
            if old is None: continue
            if gone: seen.append({"t": t.name, "row": dict(old)}); _kids(conn, t, old, seen)
            else:
                new = {c.name: getattr(o, m.get_property_by_column(c).key) for c in t.c if m.columns.contains_column(c)}
                if (ch := {k: [old[k], v] for k, v in new.items() if old[k] != v}): seen.append({"t": t.name, "pk": pk, "set": ch})
    event.listen(db, "before_flush", look)
    try: yield seen; db.flush()
    finally: event.remove(db, "before_flush", look)


def _people(r: dict, uid: str) -> list[str]:
    if "set" in r: return [uid]
    t = Base.metadata.tables[r["t"]]
    return list(dict.fromkeys(r["row"][fk.parent.name] for fk in t.foreign_keys if fk.column.table.name == "users" and r["row"].get(fk.parent.name))) or [uid]

def save(db: Session, uid: str | None, label: str, kind: str, by: str, seen: list, quiet: bool = False) -> bool:
    """True: its author can appeal. quiet: kept, but not on their list. Caller commits."""
    if not uid or not seen: return False
    now = M.now_ms(); case = f"{now // DAY}{secrets.token_hex(5)}"; keys = []
    for n, r in enumerate(seen):
        who = _people(r, uid)
        if not n and uid not in who: who.insert(0, uid)
        key = f"{case}:{n}:" + ":".join(who)
        try: json.dumps(r)
        except TypeError: key = ""
        if not key or len(key) > 80:
            if not n: return False
            continue
        db.add(M.KV(ns=ROWS, key=key, value=r)); keys.append(key)
    if quiet: return False
    from .kvutil import kv_lock
    h = kv_lock(db, NS, uid, {"items": []})
    h.value = {"items": [*(h.value or {}).get("items", []), {"id": case, "at": now, "kind": kind, "label": label[:300], "by": by, "keys": keys}][-100:]}
    return True

def items(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, (NS, uid)); return _kept(r.value if r else None)
def _kept(value) -> list[dict]:
    since = M.now_ms() - KEEP_DAYS * DAY; return [x for x in (value or {}).get("items") or [] if x["at"] > since]
def items_of(db: Session, ids) -> dict[str, list[dict]]:
    """items() for many people, one question; people with nothing taken down are left out."""
    from .db import among
    return {k: _kept(v) for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, among(M.KV.key, ids)))}
def item(db: Session, uid: str, case: str) -> dict | None: return next((x for x in items(db, uid) if x["id"] == case), None)


def _class(name: str): return next(m.class_ for m in Base.registry.mappers if m.local_table is not None and m.local_table.name == name)

SHUT = "Mood taken down"
def close_file(db: Session, s: M.Status):
    """Its picture or film opens for nobody from now on, and is kept as long as the Mood."""
    from .moods import _file, _shared
    if (mf := _file(db, s)) and not _shared(db, mf, s): mf.scan_status, mf.scan_note = "blocked", SHUT

def _file_of(db: Session, r: dict) -> M.MediaFile | None:
    from .moods import _file
    mf = _file(db, M.Status(media=r["row"].get("media"))) if r.get("t") == "statuses" and "row" in r else None
    return mf if mf and mf.scan_note == SHUT else None

def _val(c, v): return null() if v is None and isinstance(c.type, JSON) else v      # an empty JSON column stays empty, not the word null

def _changed_back(x, r: dict, away: int) -> bool:
    m = inspect(x).mapper; t = m.local_table; done = False
    for k, (old, new) in r["set"].items():
        at = m.get_property_by_column(t.c[k]).key; cur = getattr(x, at)
        if r["t"] == "kv" and cur != new and isinstance(cur, dict) and isinstance(old, dict):      # a list that went on without it (services of a profile): only what was taken goes back in
            had, left = {i.get("id") for i in cur.get("items") or []}, {i.get("id") for i in new.get("items") or []}
            back = [i for i in old.get("items") or [] if i.get("id") not in had | left]
            if back: setattr(x, at, {**cur, "items": [*(cur.get("items") or []), *back]}); done = True
        elif cur == new:
            if k == "expires_at" and r["t"] == "sparks": old = (old or x.at + DAY) + away      # it gets the time it still had
            setattr(x, at, _val(t.c[k], old)); done = True
    return done

def undo(db: Session, uid: str, case: str) -> bool:
    """The whole way back. False: nothing was left to put back. Caller commits."""
    it = item(db, uid, case); away = M.now_ms() - it["at"] if it else 0; done = False
    for key in (it or {}).get("keys", []):
        if not (kv := db.get(M.KV, (ROWS, key))): continue
        r = kv.value; C = _class(r["t"]); m = inspect(C); t = m.local_table
        if "set" in r:
            x = db.get(C, tuple(r["pk"][c.name] for c in t.primary_key))
            if x is not None: done |= _changed_back(x, r, away)
            continue
        row = dict(r["row"])
        if any((p := db.get(M.User, w)) is None or (p.settings or {}).get("deletedAt") for w in key.split(":")[2:]): continue
        if db.get(C, tuple(row[c.name] for c in t.primary_key)) is not None: continue
        if r["t"] == "statuses" and row["at"] > it["at"] - 3 * DAY: row["at"] += away      # one that ended long ago and was kept goes back to its own day
        try:
            with db.begin_nested(): db.add(C(**{m.get_property_by_column(t.c[k]).key: _val(t.c[k], v) for k, v in row.items() if k in t.c})); db.flush()
            done = True
            if (mf := _file_of(db, r)): mf.scan_status, mf.scan_note = "clean", None
        except Exception:      # noqa: BLE001      what it belonged to is gone
            continue
    if it:
        from .kvutil import kv_lock
        h = kv_lock(db, NS, uid, {"items": []}); h.value = {"items": [x for x in h.value["items"] if x["id"] != case]}
    return done

def sweep(db: Session) -> int:
    """Once a day: what is older than 180 days. Caller commits."""
    from .kvutil import kv_lock
    n = 0
    while (old := list(db.scalars(select(M.KV.key).where(M.KV.ns == ROWS, M.KV.key < str(M.now_ms() // DAY - KEEP_DAYS)).order_by(M.KV.key).limit(2000)))):
        for uid in sorted({p for k in old for p in k.split(":")[2:]}):      # always in the same order: two at once can't wait for each other
            if db.get(M.KV, (NS, uid)): h = kv_lock(db, NS, uid, {"items": []}); h.value = {"items": items(db, uid)}
        for k in old:
            r = db.get(M.KV, (ROWS, k))
            if r and (mf := _file_of(db, r.value)):
                from .moods import _erase
                _erase(db, mf, r.value["row"]["media"]["url"])
        db.execute(delete(M.KV).where(M.KV.ns == ROWS, M.KV.key.in_(old))); n += len(old)
    return n
