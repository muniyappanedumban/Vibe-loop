"""For a database that ran the next version's migrations before the released ones were put in front of them (joining the two lines, Dec 2026).
Alembic counts everything below its recorded version as done, so it would never make the released tables. This makes what is missing and keeps what is there.
Needs DATABASE_URL in the environment. Shows what it would do and changes nothing, unless --yes is given. Make a backup first, then: alembic upgrade head.
  python scripts/join_repair.py [--yes]"""
import os, sys
from pathlib import Path
import sqlalchemy as sa
from alembic import op
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory

RELEASED = "a5b7d9f1c3e4 c7d9f1b3e5a6 d8e0a2c4f6b7 e3b5c7d9f1a2 b6c8e0a2d4f5 47ba23e2a4e9 07525f6eaabd b7d9f1a3c5e8".split()


def repair(url: str, apply: bool) -> str:
    here = Path(__file__).resolve().parent.parent
    cfg = Config(str(here / "alembic.ini")); cfg.set_main_option("script_location", str(here / "migrations")); script = ScriptDirectory.from_config(cfg)
    after = {r.revision for r in script.iterate_revisions("heads", RELEASED[-1])}      # what comes after the released ones
    with sa.create_engine(url).connect() as c, c.begin() as tx:
        ctx = MigrationContext.configure(c); now = ctx.get_current_revision(); look = lambda: sa.inspect(c)
        if now not in after: return f"Nothing to repair: the database is at {now}. Use alembic upgrade head."
        if look().has_table("hiring_jobs"): return "Nothing to repair: the released tables are there."
        columns = lambda t: {x["name"] for x in look().get_columns(t)}; indexes = lambda t: {x["name"] for x in look().get_indexes(t)}
        table, column, index = op.create_table, op.add_column, op.create_index; made = []
        def once(there, make, name): return None if there else (made.append(name), make())[1]
        with Operations.context(ctx):
            if look().has_table("meetings") and "org_id" not in columns("meetings"):
                column("meetings", sa.Column("org_id", sa.String(40), nullable=True)); made.append("meetings.org_id")
            for t, col in (("meetings", "host_id"), ("meeting_participants", "user_id")):      # the next version's own tables had ON DELETE CASCADE here
                for fk in look().get_foreign_keys(t) if look().has_table(t) else []:
                    if fk["constrained_columns"] == [col] and fk["options"].get("ondelete"):
                        op.drop_constraint(fk["name"], t, type_="foreignkey"); op.create_foreign_key(fk["name"], t, "users", [col], ["id"]); made.append(fk["name"])
            op.create_table = lambda n, *a, **k: once(look().has_table(n), lambda: table(n, *a, **k), n)
            op.add_column = lambda t, col, **k: once(col.name in columns(t), lambda: column(t, col, **k), f"{t}.{col.name}")
            op.create_index = lambda n, t, cols, **k: once(n in indexes(t), lambda: index(n, t, cols, **k), n)
            try:
                for r in RELEASED: script.get_revision(r).module.upgrade()
            finally: op.create_table, op.add_column, op.create_index = table, column, index
        if not apply: tx.rollback()
        return ("Made: " if apply else "Would make (nothing was changed): ") + ", ".join(made)


if __name__ == "__main__":
    if not os.environ.get("DATABASE_URL"): sys.exit("Set DATABASE_URL")
    print(repair(os.environ["DATABASE_URL"], "--yes" in sys.argv))
