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


def test_delivered_work_can_be_finished_after_the_brief_was_removed(client, admin, riya):
    from tests.test_adworks import on, business
    from tests.test_marketplace import brief
    on(client, admin); business(client, admin, riya); client.put("/admin/money/settings", json={"money": False}, headers=admin)
    b = brief(client, riya, slots=2); client.post(f"/briefs/{b['id']}/open", headers=riya); c, d = fan(client, 4), fan(client, 5)
    x, y = [client.post(f"/briefs/{b['id']}/apply", headers=w, json={"pitch": "I review chai every week for my followers"}).json()["id"] for w in (c, d)]
    for i in (x, y): client.post(f"/applications/{i}/accept", headers=riya, json={})
    post = client.post("/posts", headers=c, json={"kind": "thought", "text": "Loving this chai #ad"}).json()["id"]
    assert client.post(f"/applications/{x}/deliver", headers=c, json={"postId": post}).status_code == 200
    assert client.post(f"/applications/{y}/withdraw", headers=d).json()["status"] == "withdrawn"
    assert client.post(f"/admin/briefs/{b['id']}/remove", headers=admin, json={"reason": "misleading offer"}).status_code == 200
    assert client.post(f"/applications/{x}/verify", headers=riya, json={}).json()["status"] == "verified"
    with SessionLocal() as db:
        assert db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.title.startswith("Pulled out")).count() == 1
        assert "Nothing has been paid" in db.query(M.Notice).filter(M.Notice.user_id == "u4", M.Notice.title.startswith("Work verified")).one().body


def test_a_coach_adds_a_slot_while_another_is_booked(client, riya):
    from app import routes_creator_money as C
    at = M.now_ms() + 48 * HOUR
    s = client.post("/me/coaching/slots", json={"startAt": at, "minutes": 30, "price": 50000}, headers=riya).json()
    db = SessionLocal(); r = db.get(M.KV, (C.NS, "slots:usr_riya"), with_for_update=True)      # the booking has the list
    with ThreadPoolExecutor(1) as ex:
        f = ex.submit(client.post, "/me/coaching/slots", json={"startAt": at + HOUR, "minutes": 30, "price": 50000}, headers=riya)
        import time; time.sleep(1); r.value = [{**s, "orderId": "ord_x", "by": "u1"}]; db.commit(); db.close(); assert f.result().status_code == 200
    with SessionLocal() as db: assert [x.get("orderId") for x in db.get(M.KV, (C.NS, "slots:usr_riya")).value] == ["ord_x", None]
