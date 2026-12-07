"""Rows for every table of a database that isn't ours to import models for (an older version): read from the database itself. No test in here."""
import re
from sqlalchemy import MetaData, inspect, insert

PAST = 1_760_000_000_000      # a time in ms, long over
BIG = {"users": 5200, "posts": 5200, "convs": 5200, "chat_messages": 10400, "comments": 1000, "edges": 1000, "notices": 1000, "kv": 1000, "audit_log": 1000, "orders": 1000, "ledger_entries": 1000}
WORDS = {("posts", "tags"): ["#Salem", "@friend", "food"], ("convs", "members"): [], ("app_configs", "value"): {}}

def allowed(eng, table: str) -> dict[str, list[str]]:
    """{column: the words a CHECK lets it take}, read from the database: `col IN ('a', 'b')` and Postgres's `col = ANY (ARRAY['a', 'b'])`.
    So the filler stays inside every such check instead of the check being loosened for a test."""
    out = {}
    for ck in inspect(eng).get_check_constraints(table):
        sql = ck.get("sqltext") or ""
        m = re.search(r"\(*\"?(\w+)\"?\)*(?:::\w+(?: \w+)?)?\)*\s*(?:IN\s*\(|=\s*ANY\s*\(+ARRAY\[)(.*?)[\])]", sql, re.I | re.S)      # a quoted name too: "precision" is a reserved word
        if m: out[m.group(1)] = re.findall(r"'((?:[^']|'')*)'", m.group(2))
    return out

def _value(table: str, c, i: int, ok: dict | None = None, k: int = 0):
    if (table, c.name) in WORDS: return WORDS[table, c.name]
    if ok and ok.get(c.name): return ok[c.name][i % len(ok[c.name])]
    t = str(c.type).upper(); n = getattr(c.type, "length", None)
    if "JSON" in t: return {"n": i}
    if "BOOL" in t: return False
    if "BIGINT" in t: return PAST + i + 60_000 * k      # later columns a minute later each: checks like expires_at > started_at hold
    if "INT" in t: return i + 1
    if any(x in t for x in ("FLOAT", "DOUBLE", "NUMERIC", "REAL")): return i + 0.5
    if "BYTEA" in t: return b"x%d" % i
    if "TIMESTAMP" in t or "DATE" in t: import datetime; return datetime.datetime(2025, 1, 1) + datetime.timedelta(seconds=i)
    s = f"{i}{c.name}"; return s[:n] if n else s

def fill(eng) -> dict[str, int]:
    """Few rows in every table, many in the big ones. Returns {table: rows}."""
    md = MetaData(); md.reflect(eng); made: dict[str, list[dict]] = {}
    with eng.begin() as c:
        for t in md.sorted_tables:
            if t.name == "alembic_version": continue
            n, rows = BIG.get(t.name, 3), []
            fks = {fk.parent.name: fk for fk in t.foreign_keys}
            single = {x["column_names"][0] for x in inspect(eng).get_unique_constraints(t.name) if len(x["column_names"]) == 1}
            ok = allowed(eng, t.name)
            for i in range(n):
                r = {}
                for k, col in enumerate(t.columns):
                    if col.computed is not None or col.identity is not None: continue
                    if (fk := fks.get(col.name)) is None: r[col.name] = _value(t.name, col, i, ok, k); continue
                    up = made.get(fk.column.table.name) if fk.column.table is not t else None
                    if up: r[col.name] = up[i % len(up)].get(fk.column.name)
                    else: assert col.nullable, f"{t.name}.{col.name} needs a row of {fk.column.table.name}"; r[col.name] = None
                if any(r.get(u) is None and not t.c[u].nullable for u in single): continue
                rows.append(r)
            if rows: c.execute(insert(t), rows)
            made[t.name] = rows
    return {k: len(v) for k, v in made.items()}

def everything(eng, columns: dict[str, list[str]] | None = None) -> tuple[dict, dict]:
    """({table: columns}, {table.column: (rows, one number for all its values)}). With `columns`: only those, so a database that has grown can be compared."""
    ins = inspect(eng); have = {t: [c["name"] for c in ins.get_columns(t)] for t in ins.get_table_names() if t != "alembic_version"}; out = {}
    with eng.connect() as c:
        for t, cols in (columns or have).items():
            for col in cols:
                if col not in have.get(t, []): out[f"{t}.{col}"] = "gone"; continue
                out[f"{t}.{col}"] = tuple(c.exec_driver_sql(f'SELECT count(*), sum(hashtextextended(coalesce("{col}"::text, \'~none\'), 0)) FROM "{t}"').one())
    return have, out
