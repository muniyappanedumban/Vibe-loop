"""Features that bring strangers together or carry words between them: an under-18 and somebody who isn't one (an adult, or nobody knows) only as friends.
Meeting in person or by area: known adults only. The server says it, in lists too. Ending, declining and deleting stay open."""
import pytest
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app.addons import routes_addons_b3 as B3, routes_addons_b4 as B4, routes_addons_b5 as B5, routes_addons_b10 as B10, routes_addons_b11 as B11, routes_addons_b13 as B13

ADULT, TEEN, UNKNOWN, TEEN2 = "u1", "u2", "u3", "u4"

def put(*rows):
    with SessionLocal() as db:
        for r in rows: db.add(r); db.flush()
        db.commit()
def friends(a, b): put(M.Friend(user_id=a, friend_id=b), M.Friend(user_id=b, friend_id=a))

@pytest.fixture()
def as_(client):
    with SessionLocal() as db:
        db.query(M.Friend).filter(M.Friend.user_id.in_((ADULT, TEEN, UNKNOWN, TEEN2))).delete()
        for i, p in ((ADULT, {"birthDate": "1990-01-01"}), (TEEN, {"teen": True}), (UNKNOWN, {}), (TEEN2, {"teen": True})):
            x = db.get(M.User, i); x.profile = {**{k: v for k, v in (x.profile or {}).items() if k not in ("teen", "birthDate")}, **p}
        db.commit()
    h = {i: login(client, f"{i}@demo.vibeloop.app") for i in (ADULT, TEEN, UNKNOWN, TEEN2)}
    return lambda who, how, path, body=None: client.request(how, path, headers=h[who], **({"json": body} if body is not None else {}))

ACROSS = [(ADULT, TEEN), (TEEN, ADULT), (UNKNOWN, TEEN), (TEEN, UNKNOWN)]
SAME = [(ADULT, UNKNOWN), (TEEN, TEEN2)]
across = pytest.mark.parametrize("a,b", ACROSS)


def reach(as_, a, b):
    """What a gets for trying to reach b in each feature."""
    put(B3.SkillListing(id="skl", user_id=b, teach="art", learn="yoga"), B4.B4MentorProfile(id="mp", user_id=b, role="mentor", topic="art", bio=""),
        B13.B13LangProfile(user_id=a, speaks=["en"], learning=["hi"]), B13.B13LangProfile(user_id=b, speaks=["hi"], learning=["en"]),
        M.Edge(user_id=a, kind="follow", target=b), B5.OfficeSlot(id="os", creator_id=b, starts_at=M.now_ms() + 9_000_000, minutes=20, topic=""))
    lists = {"skill": "skl" in as_(a, "GET", "/addons/b3/skills").text, "mentor": "mp" in [m["id"] for m in as_(a, "GET", "/addons/b4/mentors").json()["mentors"]],
             "lang": bool(as_(a, "GET", "/addons/b13/lang/matches").json())}
    did = {"skill": as_(a, "POST", "/addons/b3/skills/skl/request", {"message": "hi"}), "ask": as_(a, "POST", f"/addons/b3/ask/{b}", {"text": "Where do you live?"}),
           "mentor": as_(a, "POST", "/addons/b4/mentors/request", {"profileId": "mp"}), "lang": as_(a, "POST", "/addons/b13/lang/requests", {"to": b}),
           "office": as_(a, "POST", "/addons/b5/office/os/book"), "thanks": as_(a, "POST", "/addons/b5/thanks", {"to": b, "text": "Thank you for all your help"})}
    return lists, {k: r.status_code for k, r in did.items()}


@across
def test_never_across_the_line(as_, a, b):
    lists, did = reach(as_, a, b)
    assert not any(lists.values()), lists
    for p in (f"/addons/b3/ask/box/{b}", f"/addons/b3/goals?user={b}"): assert as_(a, "GET", p).status_code == 404, p
    assert all(c in (403, 404) for c in did.values()), did

@pytest.mark.parametrize("a,b", SAME)
def test_the_rest_goes_on_as_before(as_, a, b):
    lists, did = reach(as_, a, b)
    assert all(lists.values()), lists
    assert all(c == 200 for c in did.values()), did

def test_friends_may(as_):
    friends(ADULT, TEEN); lists, did = reach(as_, ADULT, TEEN)
    assert all(lists.values()) and all(c == 200 for c in did.values()), (lists, did)


@across
def test_open_requests_can_be_declined_but_not_accepted(as_, a, b):
    put(B3.SkillListing(id="skl", user_id=b, teach="art", learn="yoga"), B3.SwapRequest(id="swp", listing_id="skl", from_id=a, to_id=b),
        B4.B4Mentorship(id="ms", mentor_id=b, mentee_id=a, topic="art", status="pending"), B4.B4Mentorship(id="on", mentor_id=b, mentee_id=a, topic="music", status="active"),
        B13.B13LangRequest(id="lr", from_id=a, to_id=b, status="pending"), B3.AskQuestion(id="q", owner_id=b, asker_id=a, text="why?"),
        B11.B11Shoutout(id="so", from_id=a, to_id=b, note="", status="pending", done_by=[]))
    act = [("/addons/b3/swaps/swp", "action"), ("/addons/b4/mentorships/ms", "action"), ("/addons/b11/shoutouts/so", "action")]
    for p, k in act: assert as_(b, "POST", p, {k: "accept"}).status_code == 404, p
    assert as_(b, "POST", "/addons/b13/lang/requests/lr/respond", {"accept": True}).status_code == 404
    assert as_(b, "POST", "/addons/b3/ask/q/q/answer", {"text": "because"}).status_code == 404
    assert as_(a, "POST", "/addons/b4/mentorships/on/notes", {"text": "hi"}).status_code == 403
    for p, k in act: assert as_(b, "POST", p, {k: "decline"}).status_code == 200, p
    assert as_(b, "POST", "/addons/b13/lang/requests/lr/respond", {"accept": False}).status_code == 200
    assert as_(b, "DELETE", "/addons/b3/ask/q/q").status_code == 200
    assert as_(a, "POST", "/addons/b4/mentorships/on", {"action": "end"}).json()["status"] == "ended"


def test_vibe_swap_pairs_under_18s_only_with_each_other(as_):
    ids = (ADULT, TEEN, UNKNOWN, TEEN2); put(*[B11.B11SwapOptIn(user_id=i, month="2031-01") for i in ids])
    with SessionLocal() as db:
        B11.run_pairing(db, "2031-01")
        got = {frozenset((p.a_id, p.b_id)) for p in db.query(B11.B11SwapPair).filter(B11.B11SwapPair.month == "2031-01")}
    assert got == {frozenset((ADULT, UNKNOWN)), frozenset((TEEN, TEEN2))}


@pytest.mark.parametrize("a", [TEEN, UNKNOWN])
def test_meeting_in_person_is_for_known_adults(as_, a):
    t = M.now_ms() + 9_000_000
    put(B4.B4Meetup(id="mt", host_id=ADULT, title="Walk", place="Pune", starts_at=t, capacity=5, note=""), B4.B4Meetup(id="mt2", host_id=a, title="Walk", place="Pune", starts_at=t, capacity=5, note=""),
        B13.B13Need(id="nd", user_id=ADULT, cause="animals", title="Dogs", place="Pune", starts_at=t, slots=3), B13.B13Need(id="nd2", user_id=a, cause="animals", title="Dogs", place="Pune", starts_at=t, slots=3),
        B13.B13Signup(id="su", need_id="nd", user_id=a), B10.B10NodArea(user_id=ADULT, area="Pune", area_key="pune"), B10.B10NodArea(user_id=a, area="Pune", area_key="pune"),
        B10.B10Nod(from_id=ADULT, to_id=a, area_key="pune"))
    made = {"title": "Evening walk", "place": "Pune", "startsAt": t, "capacity": 4}
    for r in (as_(a, "POST", "/addons/b4/meetups", made), as_(a, "POST", "/addons/b4/meetups/mt/rsvp"), as_(a, "POST", "/addons/b13/needs/nd/signup", {}),
              as_(a, "POST", "/addons/b13/needs", {"cause": "animals", "title": "Dogs to walk", "place": "Pune", "startsAt": t, "slots": 2}),
              as_(a, "PUT", "/addons/b10/nod/area", {"area": "Pune"}), as_(a, "POST", f"/addons/b10/nod/{ADULT}")):
        assert r.status_code == 403 and ("date of birth" in r.text) == (a == UNKNOWN), r.text      # who could be an adult is told where to add the date
    assert as_(a, "GET", "/addons/b4/meetups").json()["upcoming"] == [] and as_(a, "GET", "/addons/b13/needs").text.count('"nd"') == 0
    assert as_(a, "GET", "/addons/b4/meetups/mt").status_code == 404 and as_(a, "GET", "/addons/b4/meetups/mt2").status_code == 200      # own: yes
    assert as_(a, "GET", "/addons/b13/needs/nd").status_code == 200 and as_(ADULT, "GET", "/addons/b13/needs/nd2").status_code == 404      # signed up already: yes
    nod = as_(a, "GET", "/addons/b10/nod").json(); assert nod["neighbours"] == [] and nod["waiting"] == 0
    # and the adult isn't led to them
    assert [m["id"] for m in as_(ADULT, "GET", "/addons/b4/meetups").json()["upcoming"]] == ["mt"]
    assert [n["id"] for n in as_(ADULT, "GET", "/addons/b13/needs").json()["needs"]] == ["nd"]
    assert as_(ADULT, "GET", "/addons/b10/nod").json()["neighbours"] == []
    assert as_(ADULT, "POST", "/addons/b4/meetups/mt2/rsvp").status_code == 409 and as_(ADULT, "POST", "/addons/b13/needs/nd2/signup", {}).status_code == 409
    assert as_(ADULT, "POST", "/addons/b13/signups/su/decide", {"confirm": True}).status_code == 409
    assert as_(ADULT, "POST", "/addons/b13/signups/su/decide", {"confirm": False}).status_code == 200
