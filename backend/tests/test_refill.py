from sqlalchemy import text
from app import models as M
from app.db import SessionLocal


def test_what_older_code_did_not_keep_is_filled_again(client):
    from app.pii import bidx
    from app.refill import run
    run()
    with SessionLocal() as db:
        pid, uid, cid = (db.execute(text(q)).scalar() for q in ("select id from posts order by id limit 1", "select id from users where email <> '' order by id limit 1", "select conv_id from chat_messages order by conv_id limit 1"))
        # what code without these columns would do: it writes the old columns only
        db.execute(text("update posts set tags = '[\"#Monsoon\"]' where id = :i"), {"i": pid}); db.execute(text("update users set email = 'moved@example.com' where id = :i"), {"i": uid})
        db.execute(text("update convs set last_at = 1 where id = :i"), {"i": cid}); db.commit()
    assert run() == {"chats": 1, "posts": 1, "people": 1}
    with SessionLocal() as db:
        assert db.execute(text("select array_agg(tag) from post_tags where post_id = :i"), {"i": pid}).scalar() == ["monsoon"]
        assert db.get(M.User, uid).email_bidx == bidx("email", "moved@example.com") and db.execute(text("select last_at = (select max(at) from chat_messages where conv_id = convs.id) from convs where id = :i"), {"i": cid}).scalar()
    assert run() == {"chats": 0, "posts": 0, "people": 0}


def test_a_number_that_moved_and_a_planned_message(client, monkeypatch):
    from app import refill
    from app.pii import bidx
    monkeypatch.setattr(refill, "BATCH", 1); refill.run()
    with SessionLocal() as db:
        a, z = db.execute(text("select id from users order by id limit 1")).scalar(), db.execute(text("select id from users order by id desc limit 1")).scalar()
        db.execute(text("update users set phone = null, phone_bidx = null where id = :a"), {"a": a}); db.execute(text("update users set phone = '+910000000001', phone_bidx = :b where id = :z"), {"z": z, "b": bidx("phone", "+910000000001")}); db.commit()
        db.execute(text("update users set phone = '+910000000002' where id = :z"), {"z": z}); db.execute(text("update users set phone = '+910000000001' where id = :a"), {"a": a})      # by the old code: the number moved to somebody who comes first
        m = db.execute(text("select id, conv_id from chat_messages order by at desc limit 1")).one(); far = M.now_ms() + 10_000_000_000_000
        db.execute(text("update chat_messages set at = :f where id = :i"), {"f": far, "i": m.id}); db.execute(text("update convs set last_at = :f where id = :i"), {"f": far, "i": m.conv_id}); db.commit()
    refill.run()
    with SessionLocal() as db:
        assert db.get(M.User, a).phone_bidx == bidx("phone", "+910000000001") and db.get(M.User, z).phone_bidx == bidx("phone", "+910000000002")
        assert (db.execute(text("select last_at from convs where id = :i"), {"i": m.conv_id}).scalar() or 0) <= M.now_ms()
