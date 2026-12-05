"""Bookings, free items with a limit and partnerships, from the first request to the end, for both people."""
from concurrent.futures import ThreadPoolExecutor
from app import models as M, models_hiring as H
from app.db import SessionLocal
from app.routes_meetings import remind_meetings
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")

HOUR = 3_600_000
def fan(c, n): return login(c, f"u{n}@demo.vibeloop.app")

@pytest.fixture
def ask(client, riya):
    with SessionLocal() as db: db.add(M.KV(ns="pro_verify", key="usr_riya", value={"status": "verified"})); db.commit()
    sid = client.put("/me/services", headers=riya, json=[{"title": "Resume review", "durationMin": 30, "pricePaise": 0}]).json()["items"][0]["id"]
    h = client.get("/me", headers=riya).json()["handle"]
    return lambda who, at: client.post(f"/users/{h}/services/{sid}/book", headers=who, json={"startsAt": at})

def answer(c, who, mid, response, **kw): return c.post(f"/meetings/{mid}/respond", headers=who, json={"response": response, **kw})


def test_one_hour_goes_to_one_person(client, riya, ask):
    at = M.now_ms() + 24 * HOUR; a, b = fan(client, 1), fan(client, 2)
    one, two = ask(a, at).json()["meetingId"], ask(b, at + 10 * 60_000).json()["meetingId"]
    assert ask(a, at).json()["meetingId"] == one                                      # a double tap is one request
    with ThreadPoolExecutor(2) as ex: got = sorted(r.status_code for r in ex.map(lambda m: answer(client, riya, m, "accept"), (one, two)))
    assert got == [200, 409]
    assert ask(fan(client, 3), at).status_code == 409                                 # taken: said at once


def test_another_time_leads_to_a_confirmed_meeting(client, riya, ask):
    at = M.now_ms() + 24 * HOUR; a = fan(client, 1)
    for move in ("respond", "reschedule"):
        at += 24 * HOUR; mid = ask(a, at).json()["meetingId"]
        r = answer(client, riya, mid, "propose", proposeAt=at + HOUR) if move == "respond" else client.post(f"/meetings/{mid}/reschedule", headers=riya, json={"startsAt": at + HOUR})
        assert r.json()["startsAt"] == at + HOUR and r.json()["status"] == "scheduled"
        assert answer(client, a, mid, "accept").json()["status"] == "confirmed"


def test_no_request_stays_open_for_ever(client, riya, ask):
    at = M.now_ms() + 24 * HOUR; a = fan(client, 1)
    assert answer(client, riya, ask(a, at).json()["meetingId"], "decline").json()["status"] == "cancelled"
    assert answer(client, a, ask(a, at + 2 * HOUR).json()["meetingId"], "decline").json()["status"] == "cancelled"      # taken back
    late = ask(a, at + 4 * HOUR).json()["meetingId"]
    with SessionLocal() as db: db.get(H.Meeting, late).starts_at = M.now_ms() - 60_000; db.commit()
    with SessionLocal() as db: remind_meetings(db); assert db.get(H.Meeting, late).status == "scheduled"      # the provider may still come
    held = ask(a, at + 6 * HOUR).json()["meetingId"]
    with SessionLocal() as db:
        for m in (late, held): db.get(H.Meeting, m).starts_at = M.now_ms() - HOUR
        p = db.get(H.MeetingParticipant, (held, "u1")); p.attended = True; db.commit()
    with SessionLocal() as db: remind_meetings(db)
    with SessionLocal() as db:
        assert db.get(H.Meeting, late).status == "cancelled" and db.get(H.Meeting, held).status == "scheduled"      # one that took place stays
        assert [n.title for n in db.query(M.Notice).filter_by(user_id="u1", kind="meeting")].count("Not answered: Resume review") == 1
        remind_meetings(db); assert db.query(M.Notice).filter_by(user_id="u1", title="Not answered: Resume review").count() == 1


def test_free_items_with_a_limit(client, admin, riya):
    client.put("/admin/money/settings", json={"money": True, "store": True}, headers=admin)
    with SessionLocal() as db: p = M.Product(creator_id="usr_riya", title="Zine", price=0, media_url="/media/x.pdf", kind="digital", stock=1); db.add(p); db.commit(); pid = p.id
    take = lambda who: client.post("/store/orders", headers=who, json={"productId": pid}).status_code
    with ThreadPoolExecutor(2) as ex: got = sorted(ex.map(take, (fan(client, 4), fan(client, 5))))
    assert got == [200, 409]                                                          # one item, one person
    with SessionLocal() as db:
        assert db.query(M.StoreClaim).filter_by(product_id=pid).count() == 1 and db.get(M.Product, pid).stock == 0
        db.get(M.Product, pid).stock = None; db.commit()
    blocked = fan(client, 6); assert client.post("/edges/block/u6", headers=riya, json={"on": True}).status_code == 200
    assert take(blocked) == 404


def test_delivered_work_can_be_finished_after_the_brief_was_removed(client, admin, riya, monkeypatch):
    from tests.test_adworks import on, business
    from tests.test_marketplace import brief
    on(client, admin); business(client, admin, riya); client.put("/admin/money/settings", json={"money": False}, headers=admin)
    b = brief(client, riya, slots=2); client.post(f"/briefs/{b['id']}/open", headers=riya); c, d = fan(client, 4), fan(client, 5)
    x, y = [client.post(f"/briefs/{b['id']}/apply", headers=w, json={"pitch": "I review chai every week for my followers"}).json()["id"] for w in (c, d)]
    for i in (x, y): client.post(f"/applications/{i}/accept", headers=riya, json={})
    post = client.post("/posts", headers=c, json={"kind": "thought", "text": "Loving this chai #ad"}).json()["id"]
    assert client.post(f"/applications/{x}/deliver", headers=c, json={"postId": post}).status_code == 200
    assert client.post(f"/applications/{y}/withdraw", headers=d).json()["status"] == "withdrawn"
    from app.config_resolver import BASE; monkeypatch.setitem(BASE["features"], "partnerships", False)               # off: nothing new, what was agreed goes on
    from app.cache import cache; cache.clear()
    assert client.get("/briefs", headers=d).status_code == 404 and client.get("/me/applications", headers=c).status_code == 200
    assert client.post(f"/admin/briefs/{b['id']}/remove", headers=admin, json={"reason": "misleading offer"}).status_code == 200
    assert client.post(f"/applications/{x}/verify", headers=riya, json={}).json()["status"] == "verified"
    with SessionLocal() as db:
        assert db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.title.startswith("Pulled out")).count() == 1
        assert "Nothing has been paid" in db.query(M.Notice).filter(M.Notice.user_id == "u4", M.Notice.title.startswith("Work verified")).one().body


@pytest.fixture
def sales(client, admin):
    from tests.test_creator_money import on
    on(client, admin)      # money first: creatorSales is a money switch and depends on it (feature_registry)


def test_a_coach_adds_a_slot_while_another_is_booked(client, sales, riya):
    from app import routes_creator_money as C
    at = M.now_ms() + 48 * HOUR
    made = client.post("/me/coaching/slots", json={"startAt": at, "minutes": 30, "price": 50000}, headers=riya); assert made.status_code == 200, made.text; s = made.json()
    db = SessionLocal()
    try:      # always closed: a failure here must not leave a transaction on kv for the next test's reset (joined-c2 part 7)
        r = db.get(M.KV, (C.NS, "slots:usr_riya"), with_for_update=True); assert r is not None, "the slot list wasn't saved where the booking reads it"      # the booking has the list
        with ThreadPoolExecutor(1) as ex:
            f = ex.submit(client.post, "/me/coaching/slots", json={"startAt": at + HOUR, "minutes": 30, "price": 50000}, headers=riya)
            try: import time; time.sleep(1); r.value = [{**s, "orderId": "ord_x", "by": "u1"}]; db.commit()
            except BaseException: db.rollback(); raise      # the lock goes before the executor waits for f, which waits on that lock (vibeloop6)
            assert f.result(timeout=30).status_code == 200
    finally: db.rollback(); db.close()
    with SessionLocal() as db: assert [x.get("orderId") for x in db.get(M.KV, (C.NS, "slots:usr_riya")).value] == ["ord_x", None]


def slot(client, riya, at): return client.post("/me/coaching/slots", json={"startAt": at, "minutes": 30, "price": 50000}, headers=riya).json()["id"]
def order(sid, uid, status="paid", **kw):
    with SessionLocal() as db:
        o = M.Order(user_id=uid, kind="coaching", ref_id=sid, creator_id="usr_riya", amount=50000, currency="INR", provider="razorpay", note="1:1 session", status=status, **kw); db.add(o); db.commit(); return o.id
def hold(sid, oid, uid):
    from app import routes_creator_money as C
    with SessionLocal() as db: r = C._slots(db, "usr_riya"); s = C._one(r, sid); C._save(r, sid, {**s, "orderId": oid, "by": uid, "heldAt": M.now_ms()}); db.commit()
def refunds(oid):
    with SessionLocal() as db: return db.query(M.Ticket).filter_by(category="refund", target_id=oid).count()

def test_a_coach_changes_and_removes_a_session(client, sales, riya):
    at = M.now_ms() + 48 * HOUR; sid, two = slot(client, riya, at), slot(client, riya, at + 2 * HOUR); url = f"/me/coaching/slots/{sid}"; a = fan(client, 1)
    assert client.patch(url, headers=riya, json={"startAt": at + 2 * HOUR}).status_code == 409                 # over another one
    assert client.patch(url, headers=riya, json={"price": 70000}).json()["price"] == 70000 and client.patch(url, headers=a, json={"price": 100}).status_code == 404
    oid = order(sid, "u1"); hold(sid, oid, "u1")
    assert client.patch(url, headers=riya, json={"price": 100}).status_code == 409                              # paid: only the time moves
    assert client.patch(url, headers=riya, json={"startAt": at + 5 * HOUR}).status_code == 200
    b = client.get("/me/coaching", headers=a).json(); assert [(x["id"], x["moved"], x["state"]) for x in b["booked"]] == [(sid, True, "booked")] and b["paymentsOpen"] is True      # the fixture turns money on now
    assert client.get("/me/coaching", headers=riya).json()["mine"][-1]["bookedBy"]["id"] == "u1"
    assert client.delete(url, headers=riya).json()["state"] == "booked" and refunds(oid) == 1
    assert client.delete(f"/me/coaching/slots/{two}", headers=riya).json()["state"] == "open" and client.get("/me/coaching", headers=riya).json()["mine"] == []
    with SessionLocal() as db: assert {"New time: 1:1 session", "Cancelled: 1:1 session"} <= {n.title for n in db.query(M.Notice).filter_by(user_id="u1", kind="coaching")}


def test_who_booked_cancels_and_the_time_is_free_again(client, sales, riya):
    from app import routes_creator_money as C
    sid = slot(client, riya, M.now_ms() + 48 * HOUR); a, b = fan(client, 1), fan(client, 2); url = f"/creators/usr_riya/coaching/{sid}/cancel"
    oid = order(sid, "u1"); hold(sid, oid, "u1")
    assert client.post(url, headers=b).status_code == 404
    r = client.post(url, headers=a).json(); assert r["paid"] and not r["refundAsked"] and refunds(oid) == 0      # by the coach's rules: they ask themselves
    assert client.get("/creators/usr_riya/coaching", headers=b).json()[0]["state"] == "open"
    with SessionLocal() as db: C.on_coaching_paid(db, db.get(M.Order, oid)); db.commit()                            # given back, then the payment is told again
    assert refunds(oid) == 1 and client.get("/creators/usr_riya/coaching", headers=b).json()[0]["state"] == "open"


def test_a_payment_that_arrives_late_gets_the_session_or_the_money_back(client, sales, riya):
    from app import routes_creator_money as C
    sid = slot(client, riya, M.now_ms() + 48 * HOUR); first, second = order(sid, "u1"), order(sid, "u2")
    with SessionLocal() as db: C.on_coaching_paid(db, db.get(M.Order, first)); db.commit()
    with SessionLocal() as db: C.on_coaching_paid(db, db.get(M.Order, second)); db.commit()
    assert client.get("/me/coaching", headers=riya).json()["mine"][0]["bookedBy"]["id"] == "u1" and (refunds(first), refunds(second)) == (0, 1)


def test_reminders_are_told_once(client, sales, riya):
    from app import routes_creator_money as C
    from app.addons import routes_addons_b5 as B
    sid = slot(client, riya, M.now_ms() + 2 * HOUR); hold(sid, order(sid, "u1"), "u1")
    with SessionLocal() as db: r = C._slots(db, "usr_riya"); C._save(r, sid, {**C._one(r, sid), "startAt": M.now_ms() + HOUR // 2}); db.add(B.OfficeSlot(creator_id="usr_riya", starts_at=M.now_ms() + HOUR // 2, minutes=30, topic="", status="booked", booked_by="u1")); db.commit()
    for want in (1, 0):
        with SessionLocal() as db: assert (C.remind_sessions(db), B.remind_office(db)) == (want, want)


def test_a_late_payment_never_buys_another_time(client, sales, riya):
    from app import routes_creator_money as C
    at = M.now_ms() + 48 * HOUR; sid = slot(client, riya, at); oid = order(sid, "u1", at=M.now_ms() - HOUR)
    assert client.patch(f"/me/coaching/slots/{sid}", headers=riya, json={"startAt": at + HOUR}).status_code == 200
    with SessionLocal() as db: C.on_coaching_paid(db, db.get(M.Order, oid)); db.commit()
    assert refunds(oid) == 1 and client.get("/me/coaching", headers=riya).json()["mine"][0]["state"] == "open"
    old = order(sid, "u1", at=M.now_ms()); hold(sid, order(sid, "u2"), "u2")                             # moved while somebody else had it, who then cancels
    assert client.patch(f"/me/coaching/slots/{sid}", headers=riya, json={"startAt": at + 3 * HOUR}).status_code == 200
    with SessionLocal() as db:
        r = C._slots(db, "usr_riya"); C._save(r, sid, C._free(C._one(r, sid))); db.commit()
    with SessionLocal() as db: C.on_coaching_paid(db, db.get(M.Order, old)); db.commit()
    assert refunds(old) == 1 and client.get("/me/coaching", headers=riya).json()["mine"][0]["state"] == "open"


def test_an_account_isnt_erased_over_a_paid_session_and_a_buyers_name_goes(client, sales, riya):
    from app.erase_extra import _sessions
    from app.money_settled import unsettled
    sid = slot(client, riya, M.now_ms() + 48 * HOUR); hold(sid, order(sid, "u1"), "u1")
    with SessionLocal() as db: assert f"session:{sid}" in unsettled(db, "usr_riya") and f"session:{sid}" not in unsettled(db, "u1")
    with SessionLocal() as db: _sessions(db, "u1"); db.commit()
    with SessionLocal() as db: assert f"session:{sid}" not in unsettled(db, "usr_riya") and "u1" not in str(db.get(M.KV, ("creator", "slots:usr_riya")).value)
