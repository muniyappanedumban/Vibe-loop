"""One page of the app asks many helpers, and each helper reads the settings row (table kv) it needs. The session forgets a row as soon as nobody holds it, so
the same row was asked for again and again: 104 of the 107 questions behind Help were kv rows, 38 of the 222 behind a search. Here a request that only READS
(GET) remembers what a kv row said and answers the next helper from that, each time with a new object, so one helper never sees what another changed in its copy.

It never answers with an old value where that matters: a write to kv, a wait for somebody's lock, a commit, a rollback or AGE seconds end it, and a question with
options (with_for_update, populate_existing) always goes to the database. Requests that write, workers and loops do not use it at all."""
import json, re, time
from sqlalchemy import event, select
from sqlalchemy.orm import Session, make_transient_to_detached

AGE = 2.0
_LOCK = re.compile(r"\bFOR (NO KEY )?UPDATE\b|\bFOR (KEY )?SHARE\b|pg_advisory|pg_try_advisory|\bLOCK TABLE\b", re.I)
_KV = re.compile(r"\bkv\b")


def spoils(st: str) -> bool:
    """After this statement a kv row read before may not be the newest one any more."""
    return bool(_LOCK.search(st)) or (st.lstrip()[:6].upper() != "SELECT" and bool(_KV.search(st)))


class Db(Session):
    def get(self, entity, ident, **kw):
        once = self.info.get("kv_once")
        if once is None or kw or type(ident) is not tuple or getattr(entity, "__tablename__", None) != "kv": return super().get(entity, ident, **kw)
        now = time.monotonic()
        if now - once.get("at", now) > AGE: once.clear()
        said = once.get(ident)
        if said is not None and entity.__mapper__.identity_key_from_primary_key(ident) not in self.identity_map:
            if said == "": return None      # it was not there a moment ago
            r = entity(ns=ident[0], key=ident[1], value=json.loads(said)); make_transient_to_detached(r); self.add(r); return r
        r = super().get(entity, ident); once.setdefault("at", now)
        once[ident] = "" if r is None else json.dumps(r.value); return r


def ahead(db: Session, ns: str, keys) -> None:
    """A list whose every line needs a settings row of its own: ask for all of them in one question first; the lines then find theirs here. Changes nothing else, and
    does nothing where a request may not remember (see above): there each line asks as before."""
    once = db.info.get("kv_once"); want = [k for k in dict.fromkeys(keys) if once is not None and (ns, k) not in once]
    if len(want) < 2: return
    from .models import KV
    have = dict(db.execute(select(KV.key, KV.value).where(KV.ns == ns, KV.key.in_(want))).all()); once.setdefault("at", time.monotonic())
    for k in want: once[(ns, k)] = json.dumps(have[k]) if k in have else ""


@event.listens_for(Db, "after_commit")
def _done(session):
    if once := session.info.get("kv_once"): once.clear()

@event.listens_for(Db, "after_soft_rollback")      # a savepoint too: what was written inside it is gone again
def _undone(session, transaction): _done(session)


def once(db: Session, key, work):
    """A fact many helpers of one page ask for (which plan a person has, who they are for the rules: 44 and 24 times on one page): worked out one time while the page
    only reads. It stays inside this session, and any write, lock, commit, rollback or AGE seconds end it. Don't change what comes back: the next helper gets the same."""
    facts = db.info.get("facts"); now = time.monotonic()
    if facts is None: return work()
    if now - facts.get("at", now) > AGE: facts.clear()
    if key not in facts: said = work(); facts.setdefault("at", now); facts[key] = said      # after the work: what it writes itself ends the older facts first
    return facts[key]


def tell(db: Session, what: str, ids, found: dict) -> None:
    """The same fact of a whole list, asked in one question by the caller: once(db, (what, id), …) then finds it here (None where found has nothing)."""
    facts = db.info.get("facts")
    if facts is None: return
    facts.setdefault("at", time.monotonic())
    for i in ids: facts.setdefault((what, i), found.get(i))


def _forget(session, *_):
    if facts := session.info.get("facts"): facts.clear()

for _what in ("after_commit", "after_soft_rollback", "after_flush"): event.listen(Db, _what, _forget)

@event.listens_for(Db, "do_orm_execute")
def _wrote(state):
    if not state.is_select or getattr(state.statement, "_for_update_arg", None) is not None: _forget(state.session)


def watch(engine, place):
    @event.listens_for(engine, "before_cursor_execute")
    def spoil(conn, cursor, statement, params, context, many):
        if (mine := place.get()) and (once := mine.get("kv")) and spoils(statement): once.clear()
