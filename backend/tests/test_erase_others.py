"""Erasing an account leaves other people's things in place, tells who was coming to a session, and the download has what has no foreign key."""
import pytest
from app import loop_posts as P, loop_sessions as L, models as M, routes_trust as T
from app.db import Base, SessionLocal
pytestmark = pytest.mark.usefixtures("dated")


def test_a_row_that_is_somebody_elses_is_never_deleted_with_the_person_it_names():
    """A column the database would only empty (SET NULL): in DETACH, the table is kept, or the whole row is about that person."""
    own = {("onetap_orders", "user_id"), ("store_waits", "user_id")}      # their own order, their own place in a waiting list: it goes
    cols = {(t, c): Base.metadata.tables[t].c[c] for t, c in T._user_fk_columns() if t not in T.PURGE_KEEP}
    ours = {("shop_bookings", "user_id"), ("shop_prints", "user_id"), ("shop_proofs", "by_id")}      # the database has no rule for these: shop_erase.py empties what the person wrote, the store's count stays
    assert ours <= set(T.DETACH) and all(cols[k].nullable for k in ours)
    assert {k for k, c in cols.items() if any(f.ondelete == "SET NULL" for f in c.foreign_keys)} - own == set(T.DETACH) - ours


def erase(uid):
    with SessionLocal() as db: T.purge_user(db, db.get(M.User, uid), "system"); db.commit()


def test_the_owner_keeps_the_post_and_the_creator_the_slot(client):
    from app.addons.routes_addons_b5 import OfficeSlot
    from app.routes_blueprint import Layout
    with SessionLocal() as db:
        p = P.LoopPost(module="loopMarket", side="glow", type="sell", kind="books", owner_id="usr_riya", title="Books", status="agreed", chosen_id="u1", expires_at=M.now_ms() + P.DAY); db.add(p); db.flush()
        db.add_all([P.LoopReply(post_id=p.id, user_id="u1", status="chosen"), P.LoopReply(post_id=p.id, user_id="u3", status="sent")])
        s = OfficeSlot(creator_id="usr_riya", starts_at=M.now_ms() + P.DAY, minutes=15, booked_by="u1", status="booked")
        y = Layout(screen="erase_probe", platform="glow", version=1, status="published", spec={}, created_by="u1"); db.add_all([s, y]); db.commit(); pid, sid, yid = p.id, s.id, y.id
    erase("u1")
    with SessionLocal() as db:
        p, s = db.get(P.LoopPost, pid), db.get(OfficeSlot, sid)
        assert (p.status, p.chosen_id) == ("open", None) and (s.status, s.booked_by) == ("open", None) and db.get(Layout, yid)
        assert {"The person you chose can't do it", "A booked slot is free again"} <= {n.title for n in db.query(M.Notice).filter_by(user_id="usr_riya")}
        assert db.get(P.LoopReply, (pid, "u3")) and not db.get(P.LoopReply, (pid, "u1"))


def session(db, host, at):
    s = L.LoopSession(module="skillSwap", side="glow", host_id=host, title="Guitar", about="", kind="", how="video", area="", place="", starts_at=at, minutes=60, seats=3, status="open"); db.add(s); db.flush()
    db.add(L.LoopSessionPerson(session_id=s.id, user_id="u3", status="accepted")); db.commit(); return s.id

def told(db): return db.query(M.Notice).filter_by(user_id="u3", title="A session was cancelled").count()


def test_the_hosts_task_stays_without_the_person(client):
    with SessionLocal() as db:
        i = L.LoopSessionItem(session_id=session(db, "usr_riya", M.now_ms() + L.DAY), user_id="u1", text="Bring the speaker"); db.add(i); db.commit(); iid = i.id
    erase("u1")
    with SessionLocal() as db: i = db.get(L.LoopSessionItem, iid); assert i and i.user_id is None and i.text == "Bring the speaker"


def test_who_was_coming_hears_that_the_host_is_gone(client):
    with SessionLocal() as db: session(db, "u1", M.now_ms() + 40 * L.DAY)
    erase("u1")
    with SessionLocal() as db: assert told(db) == 1 and not db.query(L.LoopSession).filter_by(host_id="u1").count()


def test_no_reminder_for_a_session_whose_host_is_leaving(client):
    with SessionLocal() as db:
        sid = session(db, "u1", M.now_ms() + 30 * L.MIN); u = db.get(M.User, "u1"); u.settings = {**(u.settings or {}), "deleteAt": M.now_ms() + 9 * L.DAY}; db.commit()
        L.tidy(db); assert db.get(L.LoopSession, sid).status == "cancelled" and told(db) == 1
        assert not db.query(M.Notice).filter_by(user_id="u3", title="Your session starts within an hour").count()


def test_the_download_has_rows_without_a_foreign_key(client):
    from app.emergency import EmergencyInfo
    from app.crypto_store import encrypt
    from app.wallet import WalletEntry
    with SessionLocal() as db:
        db.add(WalletEntry(user_id="u3", kind="credit", amount=5, reason="staff words", by="@boss", ref="", idem_key="k_erase", prev_balance=0, new_balance=5))
        db.add(EmergencyInfo(user_id="u3", data_enc=encrypt('{"bloodGroup": "O+"}'), consent_version="1", consented_at=1, updated_at=1)); db.commit()
        u = db.get(M.User, "u3"); own = T.build_export(db, u, None, by=u.handle); staff = T.build_export(db, db.get(M.User, "u3"), None, by="@boss", no_chats="left out")
    w = own["otherData"]["wallet_entries"][0]; assert w["amount"] == 5 and "reason" not in w and "by" not in w
    assert own["emergencyInfo"]["bloodGroup"] == "O+" and "emergencyInfo" not in own["incomplete"] and staff["emergencyInfo"] is None
    with SessionLocal() as db:
        db.get(EmergencyInfo, "u3").data_enc = "enc:unreadable"; db.commit(); u = db.get(M.User, "u3")
        assert "emergencyInfo" in T.build_export(db, u, None, by=u.handle)["incomplete"]      # said, not silently empty
