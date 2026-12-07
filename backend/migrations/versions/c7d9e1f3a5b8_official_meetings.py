"""Official meetings make nothing here since the two lines were joined: b7d9f1a3c5e8 (released) makes both tables.
Turns the released Ads Desk review's data over to the one that stays (ad_review.py): on_hold and archived aren't a campaign's status any more.

Revision ID: c7d9e1f3a5b8
Revises: a5b7c9d1e3f6, c3e5a7b9d1f4 (joins our line and develop's, so a database that ran either one can go on; vibeloop8, ID from vibeloop1)
"""
import json
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c7d9e1f3a5b8'
down_revision: Union[str, Sequence[str], None] = ('a5b7c9d1e3f6', 'c3e5a7b9d1f4')
branch_labels = None
depends_on = None


def upgrade() -> None:
    db = op.get_bind(); q = lambda t, **k: db.execute(sa.text(t), k)      # noqa: E731
    def put(ns, key, v): q("INSERT INTO kv (ns, key, value) VALUES (:n, :k, CAST(:v AS json)) ON CONFLICT (ns, key) DO UPDATE SET value = EXCLUDED.value", n=ns, k=key, v=json.dumps(v))
    def kept(ns):
        return {k: v for k, v in q("SELECT key, value FROM kv WHERE ns = :n", n=ns) if isinstance(v, dict)}
    notes, holds, own = kept("adreview"), kept("ad_hold"), kept("adarch")
    for cid, status in q("SELECT id, status FROM ad_campaigns WHERE status IN ('on_hold', 'archived')").all():
        if status == "archived" and cid in own and not notes.get(cid, {}).get("archived"): continue      # the business put it in its own archive (ads_goals.py), and takes it out again
        n = notes.setdefault(cid, {})
        if status == "on_hold":      # paused by staff; afterwards it goes on from where it was
            was = (n.get("hold") or {}).get("prev"); n["hold"] = {"code": "other", **(n.get("hold") or {})}
            frm = (holds.get(cid) or {}).get("from", "approved") if was == "paused" else "approved" if was in ("approved", "active") else "pending"
            put("ad_hold", cid, {"by": "staff", "from": frm}); new = "paused"
        else:
            old = n.get("archived") or {}; new = old.get("prev") or "cancelled"; n["archived"] = {"code": "other", **old}
            if new not in ("draft", "rejected", "cancelled", "completed"): new = "cancelled"
        q("UPDATE ad_campaigns SET status = :s WHERE id = :i", s=new, i=cid)
    for cid, n in notes.items():
        if cid == "_settings": continue
        n = {k: v for k, v in n.items() if k not in ("approvals", "approvedBy", "what", "assignedAt")}      # two people approve again
        if str(n.get("assignee") or "").startswith("@"):      # a handle can be changed: kept by the person's id
            who = q("SELECT id FROM users WHERE handle = :h", h=n["assignee"]).scalar(); n.pop("assignee")
            if who: n["assignee"] = who
        put("adreview", cid, n)


def downgrade() -> None: pass
