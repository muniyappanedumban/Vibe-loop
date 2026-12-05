"""An upgrade that stops halfway can be started again. A migration with an autocommit_block has saved its first part when it's cut off, but not its
number: the next try meets its own columns and tables. Every such migration is stopped here just before its number is written (own database)."""
import os, pathlib, re, subprocess, sys
import psycopg, pytest
from sqlalchemy.engine import make_url
from tests.test_migrations_roundtrip import HERE, _alembic

VERSIONS = pathlib.Path(__file__).resolve().parents[1] / "migrations/versions"
CUT = """
import sys
from alembic.config import main
from alembic.runtime.migration import HeadMaintainer as H
was = H.update_to_step
def cut(self, step):
    if step.is_upgrade and step.revision.revision == sys.argv[1]: raise SystemExit(77)
    return was(self, step)
H.update_to_step = cut
main(argv=["upgrade", sys.argv[1]])
"""


def halfway():
    return [re.search(r"^revision[^=]*= *['\"](\w+)", s, re.M)[1] for f in sorted(VERSIONS.glob("*.py"))
            if "autocommit_block" in (s := f.read_text()).split("def downgrade")[0].split("def upgrade")[-1]]


def in_order(revs):
    """The cut migrations in upgrade order (base to head), so one database walks the chain once."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    chain = [r.revision for r in ScriptDirectory.from_config(Config(os.path.join(HERE, "alembic.ini"))).walk_revisions()][::-1]
    assert set(revs) <= set(chain); return [r for r in chain if r in set(revs)]


@pytest.mark.timeout(900)   # one subprocess upgrade per cut migration (each loads the app); a slow CI runner went past the global 120 s (PR #548)
def test_an_upgrade_cut_off_after_its_first_part_goes_on():
    """One database walks base to head. Each cut migration runs from the state just before it (every earlier migration done) and stops just
    before its number is written; the plain upgrade to it must then go on. The same check as one fresh database per migration, without
    upgrading the whole chain again for each."""
    revs = in_order(halfway()); assert len(revs) >= 6
    base = make_url(os.environ["DATABASE_URL"]); name = f"{base.database}_half"
    admin = base.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False); url = base.set(database=name).render_as_string(hide_password=False)
    def fresh(make=True):
        with psycopg.connect(admin, autocommit=True) as c:
            c.execute(f'drop database if exists "{name}" with (force)')
            if make: c.execute(f'create database "{name}"')
    try:
        fresh()
        for rev in revs:
            r = subprocess.run([sys.executable, "-c", CUT, rev], cwd=HERE, env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True, timeout=600)
            assert r.returncode == 77, f"{rev}: {r.stderr[-1500:]}"
            _alembic(url, "upgrade", rev)
        _alembic(url, "upgrade", "head")
    finally: fresh(False)
