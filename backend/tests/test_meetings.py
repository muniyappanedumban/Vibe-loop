"""HGV2-21 official meetings: who may host, interviews from applications (candidates never pay), responses → confirmed,
reschedule resets answers, attendance window, minutes, private interviewer feedback, recording consent, reminders, 1-year retention."""
from app import models as M, models_hiring as H
from app.db import SessionLocal
from app.routes_meetings import remind_meetings, prune_meetings, KEEP_MS
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business, hiring and meetings are for adults (Mac line); the seed's people have no date of birth
@pytest.fixture(autouse=True)
def _ads_manager(monkeypatch):
    """verified_employer() opens a business account (POST /business/account), which the Ads Manager switch gates (R67, Mac line)."""
    from app.config_resolver import BASE; monkeypatch.setitem(BASE["features"], "adsManager", True)
from tests.test_hiring import verified_employer, live_job, candidate

HOUR = 3_600_000
def me(c, h): return c.get("/me", headers=h).json()
def later(h=24): return M.now_ms() + h * HOUR

def set_start(mid, ms):
    with SessionLocal() as db: db.get(H.Meeting, mid).starts_at = ms; db.commit()


def test_hosting_rules(client, riya):
    u1 = login(client, "u1@demo.vibeloop.app")
    body = {"kind": "business", "title": "Vendor sync", "startsAt": later(), "mode": "video", "place": "https://meet.example/x", "invite": [me(client, u1)["handle"]]}
    assert client.post("/meetings", headers=riya, json=body).status_code == 403                       # general account
    client.put("/me/account-mode", headers=riya, json={"mode": "professional"})
    assert client.post("/meetings", headers=riya, json={**body, "feeInr": 500}).status_code == 409    # paid needs checkout
    assert client.post("/meetings", headers=riya, json={**body, "kind": "recruitment", "feeInr": 500}).status_code == 400
    assert client.post("/meetings", headers=riya, json={**body, "startsAt": M.now_ms()}).status_code == 400
    m = client.post("/meetings", headers=riya, json={**body, "recording": True}).json()
    assert m["code"].startswith("VLM-") and m["status"] == "scheduled" and m["recordingAllowed"] is False
    r = client.post(f"/meetings/{m['id']}/respond", headers=u1, json={"response": "accept", "recordingConsent": True}).json()
    assert r["status"] == "confirmed" and r["recordingAllowed"] is True
    assert client.get(f"/meetings/{m['id']}", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404   # not a participant
    v = client.post(f"/meetings/{m['id']}/reschedule", headers=riya, json={"startsAt": later(48)}).json()
    assert v["status"] == "scheduled" and all(p["response"] == "pending" for p in v["participants"] if p["role"] != "host")
    with SessionLocal() as db:
        db.get(H.Meeting, m["id"]).status = "confirmed"; db.get(H.Meeting, m["id"]).starts_at = M.now_ms() + 30 * 60_000; db.commit()
        assert remind_meetings(db) == 1 and remind_meetings(db) == 0

def test_interview_flow(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    u1 = candidate(client)
    a = client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True}).json()
    body = {"kind": "interview", "title": "Android interview", "startsAt": later(), "mode": "video", "place": "https://meet.example/i", "applicationId": a["id"]}
    assert client.post("/meetings", headers=riya, json=body).status_code == 409                        # shortlist first
    client.post(f"/hiring/applications/{a['id']}/status", headers=riya, json={"status": "shortlisted"})
    m = client.post("/meetings", headers=riya, json=body).json()
    assert any(p["role"] == "candidate" and p["userId"] == me(client, u1)["id"] for p in m["participants"])
    assert client.get("/hiring/me/applications", headers=u1).json()["items"][0]["status"] == "interview"
    cand_view = client.get(f"/meetings/{m['id']}", headers=u1).json(); assert cand_view["applicationId"] is None
    assert client.post(f"/meetings/{m['id']}/join", headers=u1).status_code == 409                    # too early
    set_start(m["id"], M.now_ms() - 60_000)
    assert client.post(f"/meetings/{m['id']}/join", headers=u1).json()["participants"]
    uid = me(client, u1)["id"]
    client.post(f"/meetings/{m['id']}/feedback", headers=riya, json={"userId": uid, "rating": 4, "notes": "strong Kotlin", "recommend": "hire"})
    assert "feedback" not in str(client.get(f"/meetings/{m['id']}", headers=u1).json()["participants"])   # never shown to the candidate
    assert any(p.get("feedback") for p in client.get(f"/meetings/{m['id']}", headers=riya).json()["participants"])
    client.post(f"/meetings/{m['id']}/minutes", headers=riya, json={"minutes": "Discussed projects", "actionItems": [{"text": "Send offer", "due": "2026-12-05"}]})
    assert client.post(f"/meetings/{m['id']}/minutes", headers=u1, json={"minutes": "x"}).status_code == 404
    assert client.post(f"/meetings/{m['id']}/complete", headers=riya).json()["status"] == "completed"
    set_start(m["id"], M.now_ms() - KEEP_MS - HOUR)
    with SessionLocal() as db:
        assert prune_meetings(db) >= 1
        x = db.get(H.Meeting, m["id"]); assert x.minutes == "" and x.action_items == [] and db.get(H.MeetingParticipant, (m["id"], uid)).feedback is None


# ---------- who sees whom (kept from our own meetings) ----------
def host_and(client, riya, *emails):
    client.put("/me/account-mode", headers=riya, json={"mode": "professional"}); return [login(client, f"{e}@demo.vibeloop.app") for e in emails]

def invite(client, riya, *who):
    return client.post("/meetings", headers=riya, json={"kind": "business", "title": "Vendor sync", "startsAt": later(), "mode": "video", "invite": [me(client, w)["handle"] for w in who]})

def edge(a, b):
    with SessionLocal() as db: db.add(M.Edge(user_id=a, target=b, kind="block")); db.commit()

def test_blocked_suspended_and_leaving_people(client, riya):
    a, b = host_and(client, riya, "u1", "u2"); r = invite(client, riya, a, b); assert r.status_code == 200, r.text
    url = f"/meetings/{r.json()['id']}"; ia, ib, ih = (me(client, x)["id"] for x in (a, b, riya))
    seen = lambda h: {p["userId"] for p in client.get(url, headers=h).json()["participants"]}
    assert seen(a) == seen(b) == seen(riya) == {ia, ib, ih}
    edge(ia, ib); assert seen(a) == {ia, ih} and seen(b) == {ib, ih} and seen(riya) == {ia, ib, ih}
    with SessionLocal() as db: db.get(M.User, ib).suspended = True; db.commit()
    assert seen(riya) == {ia, ih}
    edge(ia, ih)                                                                                       # the host is blocked: the meeting isn't there
    assert seen(riya) == {ih} and client.get(url, headers=a).status_code == 404 and client.get("/meetings", headers=a).json()["items"] == []
    assert client.post(url + "/respond", headers=a, json={"response": "accept"}).status_code == 404 and invite(client, riya, a).status_code == 400

def test_a_host_who_is_leaving(client, riya):
    a, = host_and(client, riya, "u1"); url = f"/meetings/{invite(client, riya, a).json()['id']}"; assert client.get(url, headers=a).status_code == 200
    with SessionLocal() as db: x = db.get(M.User, me(client, riya)["id"]); x.settings = {**(x.settings or {}), "deleteAt": later(240)}; db.commit()
    assert client.get(url, headers=a).status_code == 404 and client.get(url, headers=riya).status_code == 200

def test_nobody_may_message_and_one_who_declines(client, riya):
    a, b = host_and(client, riya, "u1", "u2"); url = f"/meetings/{invite(client, riya, a, b).json()['id']}/respond"
    assert client.post(url, headers=a, json={"response": "decline"}).json()["status"] == "scheduled"
    assert client.post(url, headers=b, json={"response": "accept"}).json()["status"] == "confirmed"    # who declined doesn't keep the others waiting
    with SessionLocal() as db: x = db.get(M.User, me(client, a)["id"]); x.profile = {**(x.profile or {}), "who_can_message": "nobody"}; db.commit()
    assert invite(client, riya, a).status_code == 400

def test_a_meeting_that_took_place_stays(client, riya):
    a, = host_and(client, riya, "u1"); mid = invite(client, riya, a).json()["id"]; set_start(mid, M.now_ms() - 60_000); url = f"/meetings/{mid}"
    assert client.post(url + "/reschedule", headers=riya, json={"startsAt": later()}).status_code == client.post(url + "/cancel", headers=riya).status_code == 409
    assert client.post(url + "/complete", headers=riya).json()["status"] == "completed"

@pytest.mark.parametrize("over", ["withdrawn", "rejected"])
def test_an_application_that_is_over_cancels_the_next_interview(client, admin, riya, over):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya); c = candidate(client)
    a = client.post(f"/hiring/jobs/{j['id']}/apply", headers=c, json={"answers": ["3"], "consent": True}).json()
    status = lambda s: client.post(f"/hiring/applications/{a['id']}/status", headers=riya, json={"status": s}); status("shortlisted")      # noqa: E731
    body = {"kind": "interview", "title": "Android interview", "startsAt": later(), "mode": "video", "applicationId": a["id"]}
    held = client.post("/meetings", headers=riya, json=body).json()["id"]; set_start(held, M.now_ms() - 60_000)      # one open interview at a time: the next is set once this one took place
    next_ = client.post("/meetings", headers=riya, json=body).json()["id"]
    assert (status("rejected") if over == "rejected" else client.post(f"/hiring/applications/{a['id']}/withdraw", headers=c)).status_code == 200
    assert [client.get(f"/meetings/{x}", headers=riya).json()["status"] for x in (held, next_)] == ["scheduled", "cancelled"]

def test_what_is_refused(client, riya):
    a, = host_and(client, riya, "u1"); b = {"kind": "business", "title": "Vendor sync", "startsAt": later(), "mode": "video", "invite": []}
    assert client.post("/meetings", headers=riya, json={**b, "mode": "in_person"}).status_code == 400 == client.post("/meetings", headers=riya, json={**b, "kind": "interview"}).status_code
    url = f"/meetings/{invite(client, riya, a).json()['id']}"
    assert client.post(url + "/cancel", headers=a).status_code == 404                                  # a guest
    assert client.post(url + "/minutes", headers=riya, json={"minutes": "x"}).status_code == 409       # before the start
    assert client.post(url + "/feedback", headers=riya, json={"userId": me(client, a)["id"], "rating": 4, "recommend": "hire"}).status_code == 404      # not a candidate
    set_start(url.split("/")[-1], M.now_ms() - 60_000); client.post(url + "/complete", headers=riya); assert client.post(url + "/cancel", headers=riya).status_code == 409

def test_adults_only(client, riya):
    a, = host_and(client, riya, "u1"); r = invite(client, riya, a); assert r.status_code == 200
    def undate(h):
        with SessionLocal() as db: x = db.get(M.User, me(client, h)["id"]); x.profile = {k: v for k, v in x.profile.items() if k != "birthDate"}; db.commit()
    undate(a); assert invite(client, riya, a).status_code == 400                                        # a guest not known to be an adult
    assert [client.post(f"/meetings/{r.json()['id']}/respond", headers=a, json={"response": x}).status_code for x in ("accept", "decline")] == [403, 200]
    undate(riya); assert invite(client, riya).status_code == 403                                       # a host

def test_a_restricted_host(client, riya):
    a, = host_and(client, riya, "u1"); url = f"/meetings/{invite(client, riya, a).json()['id']}/reschedule"
    with SessionLocal() as db:
        x = db.get(M.User, me(client, riya)["id"]); x.settings = {**(x.settings or {}), "restrictedUntil": later()}; db.commit()
    assert invite(client, riya, a).status_code == client.post(url, headers=riya, json={"startsAt": later(48)}).status_code == 403

def test_words_are_checked(client, riya):
    a, = host_and(client, riya, "u1"); b = {"kind": "business", "title": "Vendor sync", "startsAt": later(), "mode": "video", "place": "https://meet.example/x", "invite": [me(client, a)["handle"]]}
    put = lambda **k: client.post("/meetings", headers=riya, json={**b, **k}).status_code
    assert put(title="Double your money") == put(agenda="Prices. " * 200 + "Join t.me/x") == put(mode="in_person", place="Ask at wa.me/123") == 422 and put() == 200
    mid = invite(client, riya, a).json()["id"]; set_start(mid, M.now_ms() - 60_000)
    assert [client.post(f"/meetings/{mid}/minutes", headers=riya, json={"minutes": t}).status_code for t in ("Notes. " * 200 + "kill yourself", "Notes: https://meet.example/x")] == [422, 200]


# ---------- what the meeting pages need (features.meetingPages) ----------
def said(uid, part):
    with SessionLocal() as db: return [n.title + " | " + n.body for n in db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.kind == "meeting") if part in n.title]

def test_a_recording_is_agreed_to_alone_and_taken_back(client, riya):
    (a, b), host = host_and(client, riya, "u1", "u2"), me(client, riya)["id"]
    m = client.post("/meetings", headers=riya, json={"kind": "business", "title": "Vendor sync", "startsAt": later(), "mode": "video", "invite": [me(client, w)["handle"] for w in (a, b)], "recording": True}).json()
    answer = lambda h, **x: client.post(f"/meetings/{m['id']}/respond", headers=h, json=x)  # noqa: E731
    assert answer(a).status_code == 400
    assert answer(a, recordingConsent=True).json()["myResponse"] == "pending" and not answer(a, recordingConsent=True).json()["recordingAllowed"]
    r = answer(b, recordingConsent=True).json(); assert r["recordingAllowed"] and r["myRecordingConsent"] and all("recordingConsent" not in p for p in r["participants"])
    assert not answer(b, recordingConsent=False).json()["recordingAllowed"] and len(said(host, "doesn't agree to a recording any more")) == 1
    answer(a, response="accept"); answer(a, response="accept"); got = said(host, "accepted"); assert len(got) == 1 and "IST" in got[0]      # the same answer again tells nobody
    at = later(30); answer(b, response="propose", proposeAt=at); from app.routes_meetings import ist; assert ist(at) in said(host, "proposed")[0]      # the time they ask for, not the old one
    set_start(m["id"], M.now_ms() - HOUR); assert answer(b, recordingConsent=True).status_code == 409 and answer(b, response="accept").status_code == 409
    assert answer(a, recordingConsent=False).json()["myRecordingConsent"] is False      # over: an agreement can still be taken back

def test_a_booking_the_provider_declines_ends(client, riya):
    """Since 2bdc8000e every request comes to an end: the provider's no ends the booking. Another time is offered with "propose"
    (test_bookings_end.py: another time leads to a confirmed meeting)."""
    (a,) = host_and(client, riya, "u1"); m = invite(client, riya, a).json()["id"]
    with SessionLocal() as db: db.get(H.MeetingParticipant, (m, me(client, riya)["id"])).response = "pending"; db.commit()      # as a booking starts (routes_services.py)
    assert client.post(f"/meetings/{m}/respond", headers=riya, json={"response": "decline"}).json()["status"] == "cancelled"
    assert client.post(f"/meetings/{m}/reschedule", headers=riya, json={"startsAt": later(48)}).status_code == 409
    assert len(said(me(client, a)["id"], "Cancelled")) == 1      # who asked is told

def test_times_the_list_and_reminders(client, riya):
    a, b = host_and(client, riya, "u1", "u2"); ids = [me(client, w)["id"] for w in (a, b)]
    assert client.post("/meetings", headers=riya, json={"kind": "business", "title": "Far away", "startsAt": later(24 * 366), "mode": "video"}).status_code == 400
    m = invite(client, riya, a, b).json(); assert "IST" in said(ids[0], "Meeting invite")[0]
    client.post(f"/meetings/{m['id']}/respond", headers=a, json={"response": "accept"}); set_start(m["id"], M.now_ms() + HOUR // 2)
    with SessionLocal() as db: assert remind_meetings(db) == 1
    assert said(ids[0], "Starting within an hour") and not said(ids[1], "Starting within an hour")      # u2 hasn't answered, u1 is still reminded
    ids_in = lambda when: [x["id"] for x in client.get(f"/meetings?when={when}", headers=riya).json()["items"]]  # noqa: E731
    set_start(m["id"], M.now_ms() - 60_000); assert m["id"] in ids_in("upcoming") and m["id"] not in ids_in("past")      # running
    set_start(m["id"], M.now_ms() - HOUR); assert m["id"] in ids_in("past") and m["id"] not in ids_in("upcoming")
    assert client.get("/meetings", headers=riya).json()["canHost"] is True and client.get("/meetings", headers=a).json()["canHost"] is False
    with SessionLocal() as db: db.get(H.Meeting, m["id"]).pruned = True; db.commit()
    assert client.post(f"/meetings/{m['id']}/minutes", headers=riya, json={"minutes": "Late"}).status_code == 409

def test_one_open_interview_per_application(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya); u1 = candidate(client)
    a = client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True}).json()
    client.post(f"/hiring/applications/{a['id']}/status", headers=riya, json={"status": "shortlisted"})
    set_one = lambda: client.post("/meetings", headers=riya, json={"kind": "interview", "title": "Android interview", "startsAt": later(), "mode": "phone", "applicationId": a["id"]})  # noqa: E731
    m = set_one(); assert m.status_code == 200 and set_one().status_code == 409
    set_start(m.json()["id"], M.now_ms() - 60_000); assert set_one().status_code == 200      # the first one took place: a second round is fine

@pytest.mark.parametrize("on", [False, True])
def test_a_cancelled_meeting_opens_its_page_only_when_there_is_one(client, riya, monkeypatch, on):
    from app.config_resolver import BASE
    from app import config; from app.cache import cache; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()      # the switch is read through the cached config
    monkeypatch.setitem(BASE["features"], "meetingPages", on); (a,) = host_and(client, riya, "u1"); m = invite(client, riya, a).json(); uid = me(client, a)["id"]
    assert client.post(f"/meetings/{m['id']}/cancel", headers=riya).status_code == 200
    with SessionLocal() as db: n = db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.title.like("Cancelled%")).one()
    # on: MyMeetings with the meeting's id (the app shows that meeting's page; released apps know MyMeetings, not Meeting). off: no link
    assert (n.route, n.params) == (("MyMeetings", {"meetingId": m["id"]}) if on else (None, None))

def test_switched_off_stops_new_ones_only(client, riya, monkeypatch):
    from app.config_resolver import BASE
    u1 = login(client, "u1@demo.vibeloop.app"); client.put("/me/account-mode", headers=riya, json={"mode": "professional"})
    body = {"kind": "business", "title": "Vendor sync", "startsAt": later(), "mode": "video", "place": "https://meet.example/x", "invite": [me(client, u1)["handle"]]}
    m = client.post("/meetings", headers=riya, json=body).json(); assert client.get("/meetings", headers=riya).json()["canHost"] is True
    from app import routes_services as S
    monkeypatch.setattr(S, "_verified_provider", lambda db, t: True); monkeypatch.setattr(S, "_list", lambda db, uid: [{"id": "s1", "title": "Advice", "active": True}])
    theirs = f"/users/{me(client, riya)['handle']}/services"; assert len(client.get(theirs, headers=u1).json()["items"]) == 1
    monkeypatch.setitem(BASE["features"], "officialMeetings", False); from app.cache import cache; cache.clear()      # the settings are cached between requests
    assert client.get(theirs, headers=u1).json()["items"] == []
    r = client.post("/meetings", headers=riya, json=body); assert r.status_code == 403 and "switched off" in r.json()["detail"]
    assert "switched off" in client.post("/users/x/services/y/book", headers=u1, json={"startsAt": later()}).json()["detail"]
    d = client.get("/meetings", headers=riya).json(); assert d["canHost"] is False and m["id"] in [x["id"] for x in d["items"]]
    assert client.post(f"/meetings/{m['id']}/respond", headers=u1, json={"response": "accept"}).status_code == 200
    assert client.post(f"/meetings/{m['id']}/cancel", headers=riya).status_code == 200
