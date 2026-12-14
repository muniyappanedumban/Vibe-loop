#!/usr/bin/env python3
"""The product's name in text that is SAVED IN THE DATABASE: VibeLoop -> LoopVib (owner, 13 Dec 2026).

  DATABASE_URL=... python3 scripts/rename_brand_db.py                    dry run: lists what would change, changes nothing
  DATABASE_URL=... python3 scripts/rename_brand_db.py --apply            changes it and writes an undo file (brand_rename_undo_<time>.json)
  DATABASE_URL=... python3 scripts/rename_brand_db.py --undo FILE        puts back exactly what --apply changed (only where nobody edited since)

It touches ONLY our own system text, listed in WHERE below: admin-written pages, announcements, our own promos, plan names and the settings
layers. It never reads or changes what a person wrote (posts, chats, comments, names, bios, reviews, tickets). Web addresses, emails and
technical names inside a text are left as they are (scripts/rename_brand.py's rule). Staging at deploy; production only with the owner's OK.
"""
import importlib.util, json, os, pathlib, sys, time

HERE = pathlib.Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("rename_brand", HERE / "rename_brand.py"); RB = importlib.util.module_from_spec(_s); _s.loader.exec_module(RB)

# table, key columns, text or JSON columns, and an extra condition ("" = every row)
WHERE = [("pages", ("slug",), ("title", "summary", "body", "items"), ""),
         ("page_versions", ("id",), ("title", "summary", "body", "items"), ""),
         ("announcements", ("id",), ("title", "body"), ""),
         ("promos", ("id",), ("title", "body", "cta"), ""),
         ("plans", ("id",), ("name", "perks"), ""),
         ("kv", ("ns", "key"), ("value",), "ns IN ('config', 'settings')")]


def fix(v):
    """The value with the name changed in every piece of text inside it; keys of a JSON object are names for code and stay."""
    if isinstance(v, str): return RB.renamed(v)[0]
    if isinstance(v, list): return [fix(x) for x in v]
    if isinstance(v, dict): return {k: fix(x) for k, x in v.items()}
    return v


def plan(conn, text):
    """Every change as {table, key, column, old, new}. Tables or columns this database doesn't have are skipped."""
    from sqlalchemy import inspect
    insp = inspect(conn); have = set(insp.get_table_names()); out = []
    for table, keys, cols, cond in WHERE:
        if table not in have: continue
        there = {c["name"] for c in insp.get_columns(table)}; cols = [c for c in cols if c in there]
        if not cols or not set(keys) <= there: continue
        q = f'SELECT {", ".join(keys + tuple(cols))} FROM {table}' + (f" WHERE {cond}" if cond else "")
        for row in conn.execute(text(q)).mappings():
            for c in cols:
                old = row[c]; raw = isinstance(old, str) and c in ("items", "perks", "value")
                try: val = json.loads(old) if raw else old
                except ValueError: continue
                new = fix(val)
                if new != val: out.append({"table": table, "key": {k: row[k] for k in keys}, "column": c, "old": val, "new": new})
    return out


def write(conn, text, changes, frm, to):
    """Sets each value to `to`, but only where it still holds `frm`: a text somebody edited meanwhile is left alone. Returns how many were set."""
    n = 0
    for ch in changes:
        cur = conn.execute(text(f'SELECT {ch["column"]} FROM {ch["table"]} WHERE ' + " AND ".join(f"{k} = :k_{k}" for k in ch["key"])), {f"k_{k}": v for k, v in ch["key"].items()}).scalar()
        was_text = isinstance(cur, str) and not isinstance(ch[frm], str)
        if (json.loads(cur) if was_text else cur) != ch[frm]: continue
        val = ch[to] if isinstance(ch[to], str) else json.dumps(ch[to], ensure_ascii=False)
        cast = "" if isinstance(ch[to], str) or was_text or conn.dialect.name != "postgresql" else "::json"
        conn.execute(text(f'UPDATE {ch["table"]} SET {ch["column"]} = CAST(:v AS {"JSON" if cast else "TEXT"}) WHERE ' + " AND ".join(f"{k} = :k_{k}" for k in ch["key"])) if cast else
                     text(f'UPDATE {ch["table"]} SET {ch["column"]} = :v WHERE ' + " AND ".join(f"{k} = :k_{k}" for k in ch["key"])), {"v": val, **{f"k_{k}": v for k, v in ch["key"].items()}})
        n += 1
    return n


def main(argv) -> int:
    from sqlalchemy import create_engine, text
    url = os.environ.get("DATABASE_URL")
    if not url: print("Set DATABASE_URL."); return 2
    eng = create_engine(url)
    if "--undo" in argv:
        changes = json.loads(pathlib.Path(argv[argv.index("--undo") + 1]).read_text(encoding="utf-8"))
        with eng.begin() as conn: n = write(conn, text, changes, "new", "old")
        print(f"Put back {n} of {len(changes)} value(s); the rest were edited since and are left as they are."); return 0
    with eng.begin() as conn:
        changes = plan(conn, text)
        for ch in changes: print(f'{ch["table"]} {ch["key"]} {ch["column"]}')
        if "--apply" not in argv: print(f"Dry run: {len(changes)} value(s) would change. Nothing was changed."); return 0
        f = pathlib.Path(f"brand_rename_undo_{int(time.time())}.json"); f.write_text(json.dumps(changes, ensure_ascii=False, indent=1), encoding="utf-8")   # written before anything changes
        n = write(conn, text, changes, "old", "new")
    print(f"Changed {n} value(s). Undo file: {f.resolve()}"); return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
