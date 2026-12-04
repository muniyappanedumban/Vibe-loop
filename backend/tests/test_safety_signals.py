"""features.safetySignals: flags for staff about adults who write first to many under-18s, and about waves of reports from new accounts."""
import pytest
from app import models as M, safety_signals as S
from app.db import SessionLocal
from tests.conftest import login
from tests.test_trust_safety import cfg
from app.perms import STAFF_ROLES

DAY = 86_400_000

def flags():
    with SessionLocal() as db: return [(f.status, f.detail) for f in db.query(M.SpamFlag).filter_by(kind=S.KIND)]

@pytest.fixture
def people(client, admin):
    """One adult and three minors without any earlier chats, friendships or flags."""
    cfg(client, admin, {"features": {"safetySignals": True}, "safety": {"minorContacts": 2}})
    with SessionLocal() as db:
        ids = [x.id for x in db.query(M.User).filter(~M.User.role.in_(STAFF_ROLES), M.User.suspended == False).order_by(M.User.id).limit(4)]  # noqa: E712   # seeded people are "creator"; no account has the role "user"
        assert len(ids) == 4
        for i, x in enumerate(ids): y = db.get(M.User, x); y.profile = {**(y.profile or {}), "birthDate": "1990-01-01" if not i else None, "teen": bool(i)}
        db.query(M.Friend).filter(M.Friend.user_id.in_(ids)).delete(); db.query(M.Friend).filter(M.Friend.friend_id.in_(ids)).delete()
        db.commit()
    return ids

def write(adult, kid, last=None, keep=True):
    with SessionLocal() as db:
        c = M.Conv(members=[adult, kid], last_at=last); db.add(c); db.flush()
        S.first_message(db, db.get(M.User, adult), c); S.first_message(db, db.get(M.User, adult), c)     # planned, then sent: one
        db.commit() if keep else db.rollback()

def test_one_flag_at_the_limit_without_names(client, admin, people):
    a, k1, k2, k3 = people
    write(a, k1); assert [s for s, _ in flags()] == ["counting"]
    assert not [f for s in ("open", "all", "counting") for f in client.get(f"/admin/spam?status={s}", headers=admin).json()["flags"] if f["kind"] == S.KIND]
    write(a, k2); (s, d), = flags(); assert s == "open" and "2 people under 18" in d and k1 not in d and k2 not in d
    assert [f["kind"] for f in client.get("/admin/spam", headers=admin).json()["flags"]].count(S.KIND) == 1
    write(a, k3); assert len(flags()) == 1
    with SessionLocal() as db: assert not (db.get(M.User, a).settings or {}).get("restrictedUntil")

def test_what_does_not_count(client, admin, people):
    a, k1, k2, k3 = people
    write(k1, k2); write(a, k1, last=1); write(a, k1, keep=False); assert flags() == []
    with SessionLocal() as db: db.add(M.Friend(user_id=a, friend_id=k3)); db.commit()
    write(a, k3); assert flags() == []
    cfg(client, admin, {"features": {"safetySignals": False}}); write(a, k1); write(a, k2); assert flags() == []

def test_old_contacts_run_out(client, people):
    a, k1, k2, _ = people; write(a, k1)
    with SessionLocal() as db:
        f = db.query(M.SpamFlag).filter_by(kind=S.KIND).one(); h, c = f.detail.split("."); f.detail = f"{int(h) - 8 * 24}.{c}"; db.commit()
    write(a, k2); assert [s for s, _ in flags()] == ["counting"]

def test_a_real_first_message_counts(client, people):
    a, k1, _, _ = people
    with SessionLocal() as db: mail = db.get(M.User, a).email; c = M.Conv(members=[a, k1], state={a: {}, k1: {}}); db.add(c); db.commit(); cid = c.id
    with SessionLocal() as db: k = db.get(M.User, k1); k.profile = {**(k.profile or {}), "who_can_message": "everyone"}; db.commit()
    h = login(client, mail)
    for _ in range(2): r = client.post(f"/conv/{cid}/messages", json={"text": "hello"}, headers=h); assert r.status_code == 200, r.text
    (s, d), = flags(); assert s == "counting" and len(d.split()) == 1

def test_a_message_refused_as_spam_does_not_count(client, people, monkeypatch):
    """The same-text check commits its own flag and then refuses."""
    from fastapi import HTTPException
    from app import routes_trust as T
    a, k1, k2, _ = people; was = T.ua; monkeypatch.setattr(T, "ua", lambda db, k: 1 if k in ("spam.bulkSameText", "spam.autoRestrict") else 0 if k == "spam.newAccountHours" else was(db, k))
    with SessionLocal() as db:
        c = M.Conv(members=[a, k1]); db.add(c); db.commit()
        with pytest.raises(HTTPException): T.check_message(db, db.get(M.User, a), c, "the same words to everybody")
        db.rollback()
    assert flags() == []

@pytest.mark.parametrize("on", [True, False])
def test_new_accounts_alone_do_not_hide_a_post(client, admin, riya, people, on):
    cfg(client, admin, {"features": {"safetySignals": on}, "limits": {"autoHideReports": 2}})
    pid = client.post("/posts", json={"kind": "thought", "text": "x"}, headers=riya).json()["id"]
    with SessionLocal() as db:
        mails = []
        for i, x in enumerate(people): y = db.get(M.User, x); y.created_at = M.now_ms() - (0 if i < 3 else 30 * DAY); mails.append(y.email)
        db.commit()
    for m in mails[:3]: assert client.post("/reports", json={"target": pid, "reason": "spam"}, headers=login(client, m)).status_code == 200
    with SessionLocal() as db:
        assert db.get(M.Post, pid).hidden == (not on)
        assert db.query(M.Incident).filter_by(kind=S.WAVE).count() == int(on)      # one, not one for each report
        if on: db.get(M.User, people[0]).created_at = M.now_ms() - 30 * DAY; db.commit()
    if on:
        client.post("/reports", json={"target": pid, "reason": "spam"}, headers=login(client, mails[3]))
        with SessionLocal() as db: assert db.get(M.Post, pid).hidden

def test_reports_about_children_count_from_everybody(client, admin, riya, people):
    cfg(client, admin, {"features": {"safetySignals": True}, "limits": {"autoHideReports": 2}})
    pid = client.post("/posts", json={"kind": "thought", "text": "x"}, headers=riya).json()["id"]
    with SessionLocal() as db:
        mails = []
        for x in people[:2]: y = db.get(M.User, x); y.created_at = M.now_ms(); mails.append(y.email)
        db.commit()
    for m in mails: assert client.post("/reports", json={"target": pid, "reason": "Child safety"}, headers=login(client, m)).status_code == 200
    with SessionLocal() as db: assert db.get(M.Post, pid).hidden

def test_counting_is_not_in_the_persons_data(client, people):
    from app.routes_trust import export_other_tables
    write(people[0], people[1]); out = lambda: str(export_other_tables(SessionLocal(), people[0])[0].get("spam_flags", []))      # noqa: E731
    assert flags()[0][0] == "counting" and S.KIND not in out()
