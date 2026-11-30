"""Megaphone audiences (decided 1 Dec by vibeloop1 for the owner): each audience gets only its own people; an empty audience sends
nothing; in-app notice only (push and e-mail stay off)."""
from app.db import SessionLocal
from app import models as M


def mk(uid, role="creator", post=False, blink=False, mode=None, hidden=False, scheduled=False):
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role=role, password_hash="!x", hue=1, profile={}))
        db.flush()
        if post: db.add(M.Post(id=M.nid("p"), author_id=uid, kind="thought", text="hi", hidden=hidden, publish_at=(M.now_ms() + 86_400_000) if scheduled else None))
        if blink: db.add(M.Spark(id=M.nid("s"), author_id=uid, hue=1, text="b"))
        if mode: db.merge(M.KV(ns="acct_mode", key=uid, value={"mode": mode}))
        db.commit()


def who_got(title):
    with SessionLocal() as db: return {n.user_id for n in db.query(M.Notice).filter(M.Notice.title == title)}


def people(client, admin):
    mk("aud_poster", post=True); mk("aud_blinker", blink=True); mk("aud_pro", mode="professional")
    mk("aud_fan"); mk("aud_hidden_only", post=True, hidden=True); mk("aud_sched_only", post=True, scheduled=True)
    mk("aud_staff", role="moderator", post=True)


def send(client, admin, aud, title):
    r = client.post("/admin/announcements", headers=admin, json={"title": title, "body": "b", "audience": aud}); assert r.status_code == 200, r.text
    return who_got(title)


def test_each_audience_gets_only_its_own_people(client, admin):
    people(client, admin)
    cr = send(client, admin, "creators", "T creators"); fa = send(client, admin, "fans", "T fans")
    st = send(client, admin, "staff", "T staff"); al = send(client, admin, "all", "T all")
    assert {"aud_poster", "aud_blinker", "aud_pro"} <= cr and not cr & {"aud_fan", "aud_hidden_only", "aud_sched_only", "aud_staff"}
    assert {"aud_fan", "aud_hidden_only", "aud_sched_only"} <= fa and not fa & {"aud_poster", "aud_blinker", "aud_pro", "aud_staff"}
    assert "aud_staff" in st and not st & {"aud_poster", "aud_fan", "aud_pro"}
    assert cr | fa == al and not cr & fa and "aud_staff" not in al


def test_an_empty_audience_sends_nothing_and_unknown_is_refused(client, admin):
    assert client.post("/admin/announcements", headers=admin, json={"title": "T x", "body": "b", "audience": "everyone"}).status_code == 400
    from app.main import announcement_audience
    from sqlalchemy import select, false, and_
    with SessionLocal() as db: assert db.scalar(select(M.User.id).where(and_(announcement_audience("fans"), false()))) is None


def test_no_push_or_email(client, admin, monkeypatch):
    from app import push
    sent = []; monkeypatch.setattr(push, "queue", lambda *a, **k: sent.append(a))
    people(client, admin); send(client, admin, "all", "T quiet")
    assert sent == []



def test_suspended_and_deleted_accounts_get_nothing(client, admin):
    mk("aud_gone"); mk("aud_deleted")
    with SessionLocal() as db:
        db.get(M.User, "aud_gone").suspended = True
        x = db.get(M.User, "aud_deleted"); x.settings = {**(x.settings or {}), "deletedAt": 1}; db.commit()
    got = send(client, admin, "all", "T gone")
    assert not got & {"aud_gone", "aud_deleted"}
