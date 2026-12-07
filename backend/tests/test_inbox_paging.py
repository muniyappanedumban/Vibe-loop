"""R104 (vibeloop2): the inbox is ordered by the newest delivered message and paged in SQL (limit + before, X-Next-Cursor); pinned chats come
on the first page whatever their age; an old client without parameters still gets its chats (up to INBOX_MAX)."""
from app import models as M
from app.db import SessionLocal


def test_paged_newest_first_with_pinned(client, riya):
    with SessionLocal() as db:
        for i in range(5): db.add(M.Conv(id=f"cv_pg{i}", title=f"p{i}", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={}, at=1000 + i, last_at=10_000 + i))
        db.add(M.Conv(id="cv_pgpin", title="pin", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={"usr_riya": {"pinned": True}}, at=1, last_at=2))
        db.commit()
    r = client.get("/conv?limit=2", headers=riya); ids = [c["id"] for c in r.json()]
    assert "cv_pgpin" in ids and r.headers.get("X-Next-Cursor"), (ids, dict(r.headers))
    seen = set(ids); cur = r.headers["X-Next-Cursor"]
    for _ in range(50):
        r = client.get(f"/conv?limit=2&before={cur}", headers=riya); page = [c["id"] for c in r.json()]; seen |= set(page)
        if not r.headers.get("X-Next-Cursor"): break
        cur = r.headers["X-Next-Cursor"]
    assert {f"cv_pg{i}" for i in range(5)} <= seen
    assert client.get("/conv?limit=1000", headers=riya).status_code == 422
    assert "cv_pgpin" not in [c["id"] for c in client.get(f"/conv?limit=50&before={r.headers.get('X-Next-Cursor') or '99999999999.z'}", headers=riya).json()]   # pinned: first page only
    every = {c["id"] for c in client.get("/conv", headers=riya).json()}; assert {f"cv_pg{i}" for i in range(5)} | {"cv_pgpin"} <= every   # no params: the whole list, as today


def test_same_millisecond_chats_are_never_skipped(client, riya):
    with SessionLocal() as db:
        for i in range(4): db.add(M.Conv(id=f"cv_tie{i}", title="t", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={}, at=1, last_at=7_777_777_777_777))
        db.commit()
    seen, cur = [], None
    for _ in range(10):
        r = client.get("/conv?limit=1" + (f"&before={cur}" if cur else ""), headers=riya); seen += [c["id"] for c in r.json() if c["id"].startswith("cv_tie")]
        cur = r.headers.get("X-Next-Cursor")
        if not cur or len(set(seen)) == 4: break
    assert sorted(set(seen)) == [f"cv_tie{i}" for i in range(4)], seen


def test_a_new_message_moves_the_chat_up(client, riya):
    with SessionLocal() as db: db.add(M.Conv(id="cv_pgold", title="old", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={}, at=5, last_at=5)); db.commit()
    assert client.post("/conv/cv_pgold/messages", headers=riya, json={"text": "hello again"}).status_code == 200
    with SessionLocal() as db: assert db.get(M.Conv, "cv_pgold").last_at > 5
    assert client.get("/conv?limit=1", headers=riya).json()[0]["id"] in ("cv_pgold",) or any(c["id"] == "cv_pgold" for c in client.get("/conv?limit=3", headers=riya).json())


def test_backfill_puts_an_old_busy_chat_above_a_new_quiet_one():
    """The migration's backfill rule (newest message), run on two chats: a year-old chat with a message today sorts above last week's silent one."""
    import importlib.util, pathlib
    from sqlalchemy import text, bindparam
    with SessionLocal() as db:
        db.add(M.Conv(id="cv_bfold", title="old", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={}, at=1_000, last_at=None))
        db.add(M.Conv(id="cv_bfnew", title="new", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={}, at=5_000, last_at=None))
        db.flush(); db.add(M.ChatMsg(conv_id="cv_bfold", sender="usr_riya", kind="text", text="today", at=9_000)); db.commit()
        db.execute(text("UPDATE convs SET last_at = (SELECT max(m.at) FROM chat_messages m WHERE m.conv_id = convs.id) WHERE id IN :ids AND last_at IS NULL")
                   .bindparams(bindparam("ids", expanding=True)), {"ids": ["cv_bfold", "cv_bfnew"]}); db.commit()
        old, new = db.get(M.Conv, "cv_bfold"), db.get(M.Conv, "cv_bfnew")
        assert old.last_at == 9_000 and new.last_at is None and (old.last_at or old.at) > (new.last_at or new.at)


def test_a_hidden_chat_never_ends_the_paging(client, riya, monkeypatch):
    """A decoy session drops locked chats after the SQL page: the cursor still comes from the SQL rows, so the rest stays reachable."""
    from app import duress
    with SessionLocal() as db:
        db.add(M.Conv(id="cv_hz1", title="a", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={"usr_riya": {"locked": True}}, at=1, last_at=8_888_888_888_889))
        db.add(M.Conv(id="cv_hz2", title="b", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={}, at=1, last_at=8_888_888_888_888))
        db.commit()
    monkeypatch.setattr(duress, "decoy", lambda db: True)
    r = client.get("/conv?limit=1", headers=riya)
    assert "cv_hz1" not in [c["id"] for c in r.json()] and r.headers.get("X-Next-Cursor")          # hidden, yet the paging goes on
    assert "cv_hz2" in [c["id"] for c in client.get(f"/conv?limit=1&before={r.headers['X-Next-Cursor']}", headers=riya).json()]


def test_the_upgrade_leaves_out_planned_messages_that_nobody_got():
    """A waiting or never sent message has a future time: it must not put the chat at the top of the inbox for good (vibeloop8 found it)."""
    import importlib.util, pathlib
    from sqlalchemy import text, bindparam
    from app.chat_due import HOLD, NOT_SENT
    f = next(pathlib.Path("migrations/versions").glob("e6f8b0d2c4a5_*.py")); sp = importlib.util.spec_from_file_location("m_last_at", f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    now = M.now_ms(); ids = {"cv_up1": now + 60_000, "cv_up2": now + HOLD, "cv_up3": now + NOT_SENT}
    with SessionLocal() as db:
        for i in (*ids, "cv_up4"): db.add(M.Conv(id=i, title=i, group=True, members=["usr_riya"], created_by="usr_riya", state={}, at=1_000, last_at=None))
        db.flush()
        for i, at in ids.items():
            for a in (9_000, at): db.add(M.ChatMsg(conv_id=i, sender="usr_riya", kind="text", text="t", at=a, send_at=a if a == at else None))
        db.add(M.ChatMsg(conv_id="cv_up4", sender="usr_riya", kind="text", text="t", at=now + HOLD, send_at=now + HOLD)); db.commit()
        db.execute(text(m.FILL).bindparams(bindparam("ids", expanding=True)), {"ids": [*ids, "cv_up4"], "now": now}); db.commit()
        got = {i: db.get(M.Conv, i, populate_existing=True).last_at for i in (*ids, "cv_up4")}
        for i in got: db.query(M.ChatMsg).filter_by(conv_id=i).delete(); db.delete(db.get(M.Conv, i))
        db.commit()
    assert got == {"cv_up1": 9_000, "cv_up2": 9_000, "cv_up3": 9_000, "cv_up4": None}
