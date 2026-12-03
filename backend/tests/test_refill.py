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
