"""R111 (owner, 2 Dec): no "dendo" name anywhere. The app-family listing key "dendo" (stored in KV app_family: the live config, pending
changes and tap counters) becomes "retired1"; its listing stays OFF. Nothing is deleted: values move to the new key. Downgrade moves them back.

Revision ID: a9b1c3d5e7f8
Revises: f7a9c1e3d5b6
"""
import json
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a9b1c3d5e7f8'
down_revision: Union[str, Sequence[str], None] = 'f7a9c1e3d5b6'
branch_labels = None
depends_on = None
OLD, NEW = "dendo", "retired1"


def _move(a: str, b: str) -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT key, value FROM kv WHERE ns = 'app_family'")).fetchall()
    for key, value in rows:
        v = json.loads(value) if isinstance(value, str) else value
        new_key = key
        if key.startswith(f"taps:{a}:"): new_key = f"taps:{b}:" + key[len(f"taps:{a}:"):]
        changed = False
        def fix(d):
            nonlocal changed
            if isinstance(d, dict) and isinstance(d.get("apps"), dict) and a in d["apps"]:
                d["apps"][b] = d["apps"].pop(a); changed = True
            if isinstance(d, dict):
                for x in d.values(): fix(x)
        fix(v)
        if new_key != key:
            bind.execute(sa.text("INSERT INTO kv (ns, key, value) VALUES ('app_family', :k, CAST(:v AS JSON))"), {"k": new_key, "v": json.dumps(v)})
            bind.execute(sa.text("DELETE FROM kv WHERE ns = 'app_family' AND key = :k"), {"k": key})
        elif changed:
            bind.execute(sa.text("UPDATE kv SET value = CAST(:v AS JSON) WHERE ns = 'app_family' AND key = :k"), {"k": key, "v": json.dumps(v)})


def upgrade() -> None: _move(OLD, NEW)
def downgrade() -> None: _move(NEW, OLD)
