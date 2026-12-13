"""Step 2 of the members table (models_conv_members): copy every chat's JSON member list into conv_members, BATCH chats at a time,
ordered by id and resumable: the last id done is kept in kv ("convMembers", "backfill"), so a stopped run goes on where it stopped.
Each chat is made exactly equal to its JSON list (extra rows removed), so running it again repairs any drift. One transaction per batch.

    cd backend && python -m app.conv_members_backfill [--batch 500] [--again]      (--again starts from the first chat)"""
import sys
from sqlalchemy import select
from .db import SessionLocal
from . import models as M
from .models_conv_members import ConvMember, sync_rows

BATCH = 500


def run(batch: int = BATCH, again: bool = False, stop_after: int | None = None) -> dict:
    done = fixed = 0
    with SessionLocal() as db:
        mark = db.get(M.KV, ("convMembers", "backfill")); last = "" if again or not mark else mark.value.get("last", "")
        kept = {"finishedAt": mark.value["finishedAt"]} if mark and mark.value.get("finishedAt") else {}      # a repair run: the table stays in use meanwhile
        while True:
            convs = db.execute(select(M.Conv.id, M.Conv.members).where(M.Conv.id > last).order_by(M.Conv.id).limit(batch)).all()
            if not convs: break
            ids = [c.id for c in convs]; have: dict[str, set] = {i: set() for i in ids}
            for cid, uid in db.execute(select(ConvMember.conv_id, ConvMember.user_id).where(ConvMember.conv_id.in_(ids))): have[cid].add(uid)
            for cid, members in convs:
                want = set(members or [])
                if want == have[cid]: continue
                # somebody may have joined or left since the batch was read: the chat's row is locked and both are read again, so a live change is never undone
                now = db.execute(select(M.Conv.members).where(M.Conv.id == cid).with_for_update()).first()
                if now is None: continue
                rows = set(db.scalars(select(ConvMember.user_id).where(ConvMember.conv_id == cid))); want = set(now[0] or [])
                if want != rows: sync_rows(db.connection(), cid, rows, want); fixed += 1
            last = ids[-1]; done += len(ids)
            db.merge(M.KV(ns="convMembers", key="backfill", value={"last": last, "at": M.now_ms(), **kept})); db.commit()
            if stop_after and done >= stop_after: return {"chats": done, "fixed": fixed, "last": last, "finished": False}
        db.merge(M.KV(ns="convMembers", key="backfill", value={"last": "", "at": M.now_ms(), "finishedAt": M.now_ms()})); db.commit()
    return {"chats": done, "fixed": fixed, "finished": True}


if __name__ == "__main__":
    a = sys.argv[1:]
    print(run(int(a[a.index("--batch") + 1]) if "--batch" in a else BATCH, "--again" in a))
