"""R164 members table (tab vibeloop9): every write of Conv.members is mirrored; the backfill copies and repairs in resumable batches;
features.membersTable moves reads to the table and OFF keeps the JSON list. Both paths give the same answers."""
from sqlalchemy import select
from app import models as M, conv_members_backfill as B
from app.db import SessionLocal
from app.models_conv_members import ConvMember
from tests.conftest import login
from tests.test_v5 import set_features


def rows(db, cid): return set(db.scalars(select(ConvMember.user_id).where(ConvMember.conv_id == cid)))


def test_every_change_of_the_json_list_is_mirrored_in_the_same_transaction(client):
    with SessionLocal() as db:
        db.add(M.Conv(id="cv_mt1", group=True, members=["usr_riya", "u1"])); db.commit(); assert rows(db, "cv_mt1") == {"usr_riya", "u1"}
        c = db.get(M.Conv, "cv_mt1"); c.members = ["usr_riya", "u2", "u3"]; db.commit(); assert rows(db, "cv_mt1") == {"usr_riya", "u2", "u3"}
        c.members = [*c.members, "u1"]; db.rollback(); assert rows(db, "cv_mt1") == {"usr_riya", "u2", "u3"}      # rolled back with it
        db.delete(db.get(M.Conv, "cv_mt1")); db.commit(); assert rows(db, "cv_mt1") == set()


def test_the_backfill_copies_repairs_and_resumes(client):
    with SessionLocal() as db:
        for i in range(5): db.add(M.Conv(id=f"cv_bf{i}", members=["usr_riya", f"u{i % 3 + 1}"]))
        db.commit()
        db.execute(ConvMember.__table__.delete().where(ConvMember.conv_id.in_(["cv_bf0", "cv_bf1"])))              # written before step 1
        db.add(ConvMember(conv_id="cv_bf2", user_id="ghost")); db.commit()                                        # drift
    first = B.run(batch=2, again=True, stop_after=2); assert first["finished"] is False
    with SessionLocal() as db: assert db.get(M.KV, ("convMembers", "backfill")).value["last"] == first["last"]
    rest = B.run(batch=2); assert rest["finished"] is True and first["chats"] + rest["chats"] >= 5
    with SessionLocal() as db:
        for i in range(5): assert rows(db, f"cv_bf{i}") == set(db.get(M.Conv, f"cv_bf{i}").members), i


def copy_all(): assert B.run(again=True)["finished"]


def test_reads_from_the_table_answer_like_the_json_list(client, riya, admin):
    with SessionLocal() as db: db.add(M.Conv(id="cv_mt2", group=True, title="T", members=["usr_riya", "u1"], created_by="usr_riya")); db.commit()
    copy_all(); u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    try:
        for on in (False, True):
            set_features(client, admin, membersTable=on)
            assert client.get("/conv/cv_mt2/messages", headers=u1).status_code == 200, on
            assert client.get("/conv/cv_mt2/messages", headers=u2).status_code == 404, on
        p = client.get("/conv/cv_mt2/members?limit=1", headers=riya).json(); assert p["items"] == ["u1"] and p["next"] == "u1"
        assert client.get("/conv/cv_mt2/members", headers=riya, params={"after": p["next"]}).json() == {"items": ["usr_riya"], "next": None}
        set_features(client, admin, membersTable=False)
        assert client.get("/conv/cv_mt2/members", headers=riya).status_code == 403
    finally:
        set_features(client, admin, membersTable=False)


def test_the_member_list_leaves_out_who_is_suspended(client, riya, admin):
    with SessionLocal() as db: db.add(M.Conv(id="cv_mt3", group=True, members=["usr_riya", "u1", "u2"])); db.get(M.User, "u2").suspended = True; db.commit()
    copy_all()
    try:
        set_features(client, admin, membersTable=True)
        assert client.get("/conv/cv_mt3/members", headers=riya).json()["items"] == ["u1", "usr_riya"]
    finally:
        set_features(client, admin, membersTable=False)
        with SessionLocal() as db: db.get(M.User, "u2").suspended = False; db.commit()


def test_after_erasure_the_table_says_exactly_what_the_chat_list_says(client):
    """R164 (vibeloop1): erasure keeps an anonymised users row and leaves the chat's member list as it is (the chat's own record, like any
    messenger: messages stay and show "Deleted account"). The members table must say exactly the same, no more and no less, so the backfill
    never puts back or takes away anything erasure decided."""
    from app.routes_trust import purge_user
    with SessionLocal() as db:
        db.add(M.User(id="cm_gone", email="cm_gone@t.example", handle="@cmgone", name="Gone", role="user", password_hash="!x"))
        db.add(M.Conv(id="cv_er", group=True, members=["usr_riya", "cm_gone"])); db.commit()
        purge_user(db, db.get(M.User, "cm_gone"), "test"); db.commit()
        assert rows(db, "cv_er") == set(db.get(M.Conv, "cv_er").members or [])


def test_until_the_copy_is_finished_reads_stay_on_the_json_list(client, riya, admin):
    """Switched on before the backfill: a chat written before the table existed has no rows, and must not disappear."""
    with SessionLocal() as db:
        db.add(M.Conv(id="cv_old", group=True, title="Old", members=["usr_riya", "u1"], created_by="usr_riya")); db.commit()
        db.execute(ConvMember.__table__.delete().where(ConvMember.conv_id == "cv_old"))
        if (k := db.get(M.KV, ("convMembers", "backfill"))): db.delete(k)
        db.commit()
    try:
        set_features(client, admin, membersTable=True)
        assert client.get("/conv/cv_old/messages", headers=riya).status_code == 200
        assert "cv_old" in [c["id"] for c in client.get("/conv", headers=riya).json()]
        copy_all()
        assert client.get("/conv/cv_old/messages", headers=riya).status_code == 200
        assert "cv_old" in [c["id"] for c in client.get("/conv", headers=riya).json()]
    finally: set_features(client, admin, membersTable=False)


def test_the_chat_list_is_the_same_both_ways_and_big_groups_come_in_pages(client, riya, admin, monkeypatch):
    monkeypatch.setattr("app.middleware.PRESENCE_EVERY_MS", 10**15)      # the reader's own last seen moves once a minute: not between two answers that are compared
    with SessionLocal() as db:
        ids = [f"mg{i:03d}" for i in range(60)]
        for i in ids: db.add(M.User(id=i, email=f"{i}@t.example", handle=f"@{i}", name=i, role="user", password_hash="!x"))
        db.add(M.Conv(id="cv_big", group=True, title="Big", members=["usr_riya", *ids], created_by="usr_riya")); db.commit()
    copy_all(); get = lambda q="": client.get("/conv" + q, headers=riya).json()
    try:
        set_features(client, admin, membersTable=False); off = get(); assert get("?memberLimit=5") == off      # switch off: as ever
        set_features(client, admin, membersTable=True); assert get() == off                                      # today's apps: the same answer, everybody in it
        assert client.get("/conv?limit=500", headers=riya).json() == off
        big = next(c for c in get("?memberLimit=5") if c["id"] == "cv_big"); assert len(big["members"]) == 5 and big["memberCount"] == 61
        seen, after = [], ""
        while after is not None:
            p = client.get("/conv/cv_big/members", headers=riya, params={"after": after, "limit": 25, "cards": 1}).json()
            assert [x["id"] for x in p["users"]] == p["items"]; seen += p["items"]; after = p["next"]
        assert sorted(seen) == sorted(["usr_riya", *ids])
        ask = lambda **q: client.get("/conv/cv_big/members", headers=riya, params={"cards": 1, **q}).json()["items"]      # noqa: E731
        assert ask(ids="mg003,mg050,usr_u1,nobody") == ["mg003", "mg050"]      # names of who wrote: only people in this chat
        assert ask(q="@MG00") == [f"mg{i:03d}" for i in range(10)] and ask(q="%") == [] and ask(q="mg_0") == []      # words, not patterns
        whole = client.get("/conv/cv_big/group", headers=riya).json(); part = client.get("/conv/cv_big/group?memberLimit=5", headers=riya).json()
        assert len(whole["members"]) == 60 and len(whole["roles"]) == 61 and "memberCount" not in whole
        assert len(part["members"]) == 5 and part["memberCount"] == 61 and part["roles"]["usr_riya"] == "owner" and len(part["roles"]) == 6
        set_features(client, admin, membersTable=False)
        assert client.get("/conv/cv_big/group?memberLimit=5", headers=riya).json() == whole      # switch off: as ever
    finally: set_features(client, admin, membersTable=False)


def test_a_join_during_the_copy_is_kept(client, monkeypatch):
    with SessionLocal() as db:
        db.add(M.Conv(id="cv_race", group=True, members=["usr_riya"])); db.commit()
        db.execute(ConvMember.__table__.delete().where(ConvMember.conv_id == "cv_race")); db.commit()
    real, once = B.ConvMember, []
    class Spy:      # right after the batch of chats is read, somebody joins in another session
        def __getattr__(self, k):
            if not once:
                once.append(1)
                with SessionLocal() as d2: c = d2.get(M.Conv, "cv_race"); c.members = [*c.members, "u1"]; d2.commit()
            return getattr(real, k)
    monkeypatch.setattr(B, "ConvMember", Spy()); B.run(again=True); monkeypatch.undo()
    with SessionLocal() as db: assert rows(db, "cv_race") == {"usr_riya", "u1"}
