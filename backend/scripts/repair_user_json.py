"""Find users whose settings/social hold a value of the wrong shape, and optionally store the cleaned value.

  python -m scripts.repair_user_json            counts only, per key. Prints no ids and no values. Changes nothing.
  python -m scripts.repair_user_json --apply    stores the cleaned value, one row at a time, locked, skipping rows that changed meanwhile

Not needed for safety: reads are already cleaned. It only tidies what is stored. Raw SQL on purpose: the ORM would hide the bad parts."""
import collections, json, sys
from sqlalchemy import text
from app.db import engine
from app.user_json import SHAPES, clean, problem


def wrong(kind: str, v) -> list[str]:
    if v is None: return []
    if not isinstance(v, dict): return ["(whole value)"]
    f = SHAPES[kind].fields
    return [k for k, x in v.items() if k in f and problem(kind, {k: x})]


def scan(conn):
    last = ""
    while True:
        rows = conn.execute(text("select id, settings, social from users where id > :i order by id limit 500"), {"i": last}).all()
        if not rows: return
        for uid, st, so in rows:
            for kind, v in (("settings", st), ("social", so)):
                if w := wrong(kind, v): yield uid, kind, w
        last = rows[-1][0]


def main(apply: bool) -> int:
    n, fixed = collections.Counter(), 0
    with engine.connect() as c: todo = list(scan(c))
    for uid, kind, w in todo:
        for k in w: n[f"{kind}.{k}"] += 1
        if not apply: continue
        with engine.begin() as c:
            v = c.execute(text(f"select {kind} from users where id = :i for update"), {"i": uid}).scalar_one_or_none()   # kind is one of two constants
            if wrong(kind, v): c.execute(text(f"update users set {kind} = cast(:v as json) where id = :i"), {"v": json.dumps(clean(kind, v)), "i": uid}); fixed += 1
    for k, x in sorted(n.items()): print(f"{k}: {x}")
    print(f"{len({u for u, _, _ in todo})} account(s); {'stored ' + str(fixed) if apply else 'nothing changed'}"); return 0


if __name__ == "__main__": sys.exit(main("--apply" in sys.argv))
