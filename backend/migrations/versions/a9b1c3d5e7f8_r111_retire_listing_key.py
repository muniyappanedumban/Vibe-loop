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


def _move(a: str, b: str, bind=None) -> None:
    bind = bind if bind is not None else op.get_bind()
    J = "CAST(:v AS JSON)" if bind.dialect.name == "postgresql" else ":v"      # SQLite (tests) stores JSON as text
    rows = bind.execute(sa.text("SELECT key, value FROM kv WHERE ns = 'app_family'")).fetchall()
    for key, value in rows:
        v = json.loads(value) if isinstance(value, str) else value
        new_key = key
        if key.startswith(f"taps:{a}:"): new_key = f"taps:{b}:" + key[len(f"taps:{a}:"):]
        changed = False
        def fix(d):
            nonlocal changed
            if isinstance(d, dict) and isinstance(d.get("apps"), dict) and a in d["apps"]:
                old_v = d["apps"].pop(a)
                if b not in d["apps"]: d["apps"][b] = old_v          # never overwrite an existing new id (vibeloop5)
                else: d["apps"].setdefault(b + "_old", old_v)        # ...and never lose the old entry either: kept beside it
                changed = True
            if isinstance(d, dict) and key.startswith("change:") and d.get("target") == a:
                d["target"] = b; changed = True                       # a pending change names the new id, so approving it can't revive the old one
            if isinstance(d, dict):
                for x in d.values(): fix(x)
        fix(v)
        if new_key != key:
            have = bind.execute(sa.text("SELECT value FROM kv WHERE ns = 'app_family' AND key = :k"), {"k": new_key}).first()
            if have:                                                  # a counter already under the new key: add, don't collide (vibeloop5)
                hv = json.loads(have[0]) if isinstance(have[0], str) else (have[0] or {})
                if isinstance(hv, dict) and isinstance(v, dict) and isinstance(hv.get("n"), int) and isinstance(v.get("n"), int): hv["n"] += v["n"]
                bind.execute(sa.text(f"UPDATE kv SET value = {J} WHERE ns = 'app_family' AND key = :k"), {"k": new_key, "v": json.dumps(hv)})
            else:
                bind.execute(sa.text(f"INSERT INTO kv (ns, key, value) VALUES ('app_family', :k, {J})"), {"k": new_key, "v": json.dumps(v)})
            bind.execute(sa.text("DELETE FROM kv WHERE ns = 'app_family' AND key = :k"), {"k": key})
        elif changed:
            bind.execute(sa.text(f"UPDATE kv SET value = {J} WHERE ns = 'app_family' AND key = :k"), {"k": key, "v": json.dumps(v)})


def upgrade() -> None: _move(OLD, NEW)
def downgrade() -> None: _move(NEW, OLD)
