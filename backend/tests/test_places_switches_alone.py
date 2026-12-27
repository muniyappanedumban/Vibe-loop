"""Each switch of the places group by itself: with every other one ON and this one OFF it is closed, with only this one ON it works, and a business that
didn't claim the place (or somebody who isn't staff) is refused. test_places_next turns them all on together; placeClaimSms: test_all_business.py."""
import pytest
from app import models as M, models_ads as A
from app.activity import today
from app.all_business import CLAIM
from app.db import SessionLocal
from app.places_next import KEYS
from app.travel import TravelPlace
from tests.conftest import login
from tests.test_trust_safety import cfg
P = "/places/pa_1"


def _place():
    """A place in Chennai that riya's checked business claimed."""
    with SessionLocal() as db:
        db.add(A.Advertiser(id="pa_a", owner_id="usr_riya", business_name="B", email="b@e.com", category="food", status="verified"))
        db.add(TravelPlace(id="pa_1", area="Chennai", name="Tea shop", kind="food", cell="1:1", lat=13.0, lng=80.2))
        db.merge(M.KV(ns="org", key="pa_a", value={"verification": {"status": "verified"}, "legal": {}}))
        db.merge(M.KV(ns=CLAIM, key="pa_1:usr_riya", value={"place": "pa_1", "org": "pa_a", "state": "yes"})); db.commit()


def _put(path, body): return "PUT", f"{P}/{path}", body


SOON = M.now_ms() + 3 * 86_400_000; DAY = today(SOON)
WRITE = {      # the owner writes, everybody with the switch reads
    "placeHolidays": (_put("holidays", {"days": [DAY]}), f"{P}/holidays", lambda r: r["next"] == [DAY]),
    "placeAccess": (_put("access", {"ramp": True}), f"{P}/access", lambda r: r["ramp"] is True and r["lift"] is False),
    "placeMenu": (_put("menu", {"items": [{"name": "Tea", "price": 1500}]}), f"{P}/menu", lambda r: r["items"] == [{"name": "Tea", "price": 1500}]),
    "placeOffers": (_put("offer", {"text": "Two for one", "until": SOON}), "/places/offers?district=Chennai", lambda r: [i["text"] for i in r["items"]] == ["Two for one"]),
}
READ = {      # everybody signed in: what they write first, what they read then
    "placeBusy": (("POST", f"{P}/here", None), f"{P}/busy", lambda r: r["now"] == "unknown"),      # one tap says nothing yet
    "placeQA": (("POST", f"{P}/questions", {"text": "Is it open on Sunday?"}), f"{P}/questions", lambda r: r["items"][0]["q"] == "Is it open on Sunday?"),
    "placeTips": (("POST", f"{P}/tips", {"text": "Try the ginger tea"}), f"{P}/tips", lambda r: len(r["items"]) == 1),
    "placeBadges": (None, f"{P}/badges", lambda r: (r["claimed"], r["visited"]) == (True, False)),
    "townPages": (None, "/town-pages/Chennai", lambda r: r["byKind"]["food"] == 1),
}
STAFF = {"placeBadges": ("POST", "/admin/places/pa_1/visited"), "placeTips": ("GET", "/admin/places/said")}      # what only staff may do


def test_every_switch_of_the_group_is_in_the_table(): assert {*WRITE, *READ, "placeClaimSms"} == set(KEYS)


@pytest.mark.parametrize("key", sorted({**WRITE, **READ}))
def test_a_places_switch_by_itself(client, admin, riya, key):
    _place(); write, read, good = {**WRITE, **READ}[key]; other = login(client, "u4@demo.vibeloop.app")
    say = lambda h: client.request(write[0], write[1], headers=h, json=write[2]).status_code      # noqa: E731
    cfg(client, admin, {"features": {k: k != key for k in KEYS}}); assert client.get(read, headers=riya).status_code == 404 and (not write or say(riya) == 404)
    cfg(client, admin, {"features": {k: k == key for k in KEYS}}); assert not write or say(riya) == 200
    for h in (riya, other): r = client.get(read, headers=h); assert r.status_code == 200 and good(r.json()), r.text
    if key in WRITE: assert say(other) == 403 and good(client.get(read, headers=other).json())      # refused, and nothing changed
    assert client.get(read).status_code == 401
    if key in STAFF: assert client.request(*STAFF[key], headers=riya).status_code == 403
    if key == "placeQA":
        q = client.get(read, headers=riya).json()["items"][0]["id"]; a = lambda h: client.post(f"{P}/questions/{q}/answer", headers=h, json={"text": "Yes, till noon"}).status_code      # noqa: E731
        assert a(other) == 403 and a(riya) == 200
