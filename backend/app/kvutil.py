"""Race-safe writes to the kv table. `db.get(...)` then `db.add(...)` loses when two requests create the same (ns, key) at the
same moment (kv_pkey UniqueViolation → 500). kv_put is one INSERT … ON CONFLICT DO UPDATE, so the last writer wins cleanly;
kv_lock returns the row locked FOR UPDATE, creating it first if needed, for read-modify-write updates."""
from sqlalchemy import inspect, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from . import models as M


def kv_put(db: Session, ns: str, key: str, value: dict) -> None:
    db.execute(insert(M.KV).values(ns=ns, key=key, value=value).on_conflict_do_update(index_elements=[M.KV.ns, M.KV.key], set_={"value": value}))
    for obj in list(db.identity_map.values()):   # a copy already loaded in this session must not overwrite the upsert on flush
        if isinstance(obj, M.KV) and obj.ns == ns and obj.key == key: db.expire(obj)


def kv_lock(db: Session, ns: str, key: str, default: dict | list | None = None) -> M.KV:
    """The (ns, key) row locked for update, inserted with `default` if missing (never raises on a concurrent insert). Locked a second time in one request it keeps what was
    changed in between: that is written first, or the fresh read below would throw it away without a word (sessions here don't flush by themselves)."""
    if (seen := db.identity_map.get(db.identity_key(M.KV, (ns, key)))) is not None and inspect(seen).modified: db.flush()
    db.execute(insert(M.KV).values(ns=ns, key=key, value={} if default is None else default).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]))
    return db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.key == key).with_for_update().execution_options(populate_existing=True)).one()


def kv_ms(field: str):
    """A millisecond time inside KV.value, for SQL. Never as_integer(): that is 32 bits on Postgres and fails on every real time (SQLite hides it)."""
    from sqlalchemy import BigInteger, cast
    from . import models as M
    return cast(M.KV.value[field].as_string(), BigInteger)


def insert_once(db: Session, model, **values) -> bool:
    """Adds the row unless one with the same unique columns is there: True when this call made it. Two requests at once: neither fails (an ORM add would answer 500 to one)."""
    from sqlalchemy.dialects import postgresql, sqlite
    ins = (postgresql if db.bind.dialect.name == "postgresql" else sqlite).insert
    return db.execute(ins(model).values(**values).on_conflict_do_nothing().returning(*model.__table__.primary_key.columns)).first() is not None


def kv_by(ns: str, field: str, value: str) -> tuple:
    """The rows of `ns` whose value names this person or thing. Constants, not bound parameters: only then does Postgres always use the partial index (models.KV_BY)."""
    from sqlalchemy import String, literal_column
    if (ns, field) not in M.KV_BY: raise KeyError(f"{ns}.{field} has no index")
    return M.KV.ns == literal_column(f"'{ns}'"), literal_column(M.kv_text(field), String) == value


def kv_ms_col(ns: str, field: str) -> tuple:
    """(only this ns, its time) for comparing and sorting with the index (models.KV_MS)."""
    from sqlalchemy import BigInteger, literal_column
    if (ns, field) not in M.KV_MS: raise KeyError(f"{ns}.{field} has no index")
    return M.KV.ns == literal_column(f"'{ns}'"), literal_column(M.kv_ms(field), BigInteger)
