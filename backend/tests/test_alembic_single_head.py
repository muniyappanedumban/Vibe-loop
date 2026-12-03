"""One Alembic line (D2): the migrations must always have exactly one head, every down_revision must exist,
and no revision id may be used twice. Two heads break `alembic upgrade head` at deploy. No database needed."""
import pathlib

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND = pathlib.Path(__file__).resolve().parents[1]


def _script():
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    return ScriptDirectory.from_config(cfg)


def test_exactly_one_head():
    heads = _script().get_heads()
    assert len(heads) == 1, f"migrations have {len(heads)} heads {heads}: re-point the newest onto the single head (vibeloop1)"


def test_every_parent_exists_and_ids_are_unique():
    script = _script()
    revs = list(script.walk_revisions())          # raises if a down_revision points at a missing id
    ids = [r.revision for r in revs]
    assert len(ids) == len(set(ids)), "a revision id is used twice"
    files = list((BACKEND / "migrations" / "versions").glob("*.py"))
    assert len(revs) == len([f for f in files if not f.name.startswith("__")]), "a migration file is not on the chain"


# After c7d9e1f3a5b8, in this order (vibeloop1). The ones that aren't merged yet may be missing.
ORDER = ["d8e0f2a4b6c9", "e9f1a3b5c7d0", "f0a2b4c6d8e1", "a1c3e5d7f9b2", "b2d4f6a8c0e3", "c4e6f8a0b2d5", "a7d3f1b9c5e2", "d5f7a9b1c3e6"]

def test_the_newest_ones_are_in_the_agreed_order():
    made = [r.revision for r in _script().walk_revisions()][::-1]
    here = [r for r in made if r in ORDER]
    assert here == [r for r in ORDER if r in made], f"re-point down_revision: {here}"
