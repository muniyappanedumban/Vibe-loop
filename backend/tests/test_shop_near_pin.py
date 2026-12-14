"""A circle or a drawn area also reaches the adults whose own PIN code is there (the phone's place is closed to the public), never a minor and never someone who said no."""
import pytest
from app import ad_people as PP, models as M
from app.db import SessionLocal
from app.geo_india import GeoPin
from tests.test_ad_hold import run, staff  # noqa: F401
from tests.test_ads_radius_audio_text import viewer  # noqa: F401
from tests.test_adworks import business, campaign, fake_provider, fund, on, post  # noqa: F401
from tests.test_shop_ads import change, sw  # noqa: F401
from tests.test_shop_people import person, shown
pytestmark = pytest.mark.usefixtures("dated")
CIRCLE = {"lat": 13.0827, "lng": 80.2707, "km": 3}
BOX = [[13.0, 80.2], [13.0, 80.3], [13.1, 80.3], [13.1, 80.2]]

@pytest.fixture(autouse=True)
def offices(client):
    PP._PINS.clear()
    with SessionLocal() as db:
        for p, la, lo in (("600001", 13.09, 80.28), ("600002", 13.07, 80.27), ("641001", 11.0, 76.96)): db.merge(GeoPin(pin=p, state_code="TN", district_id="tn-x", office=p, lat=la, lng=lo))
        db.commit()
    yield
    PP._PINS.clear()

def pins(t):
    with SessionLocal() as db: return set(PP.pins_of(db, t))

def test_which_pin_codes_a_place_holds():
    assert pins({"radius": CIRCLE}) == {"600001", "600002"} and pins({"areas": [{"points": BOX}]}) == {"600001", "600002"} and pins({}) == set()
    assert pins({"radius": {"lat": 11.03, "lng": 76.96, "km": 1}}) == {"641001"}      # no post office inside: the nearest one
    assert pins({"radius": {"lat": 11.5, "lng": 76.96, "km": 1}}) == set()             # 55 km away is not near
    assert pins({"radius": CIRCLE, "polygon": {"points": [[10.9, 76.9], [10.9, 77], [11.1, 77]]}}) == set()      # both must hold

def test_the_ad_reaches_the_pin_code_and_nobody_it_should_not(client, admin, riya, run):
    client.put("/admin/ads/policy", headers=admin, json={"radius": {"enabled": True, "minKm": 1, "maxKm": 20}})
    v = viewer(client, admin); uid = person(client, v, birthDate="1995-01-01", pin="600001", country="IN"); c = run(targeting={"radius": CIRCLE})["id"]
    ad = shown(client, v); assert ad and ad["campaignId"] == c and any("PIN code in your profile" in w for w in ad["why"])
    person(client, v, pin="641001"); assert shown(client, v) is None
    person(client, v, pin="600002"); assert shown(client, v)
    with SessionLocal() as db: db.merge(M.KV(ns="loc_consent", key=uid, value={"choice": "none"})); db.commit()
    assert shown(client, v) is None
    with SessionLocal() as db: db.delete(db.get(M.KV, ("loc_consent", uid))); db.commit()
    person(client, v, birthDate="2012-01-01"); assert shown(client, v) is None
    person(client, v, birthDate=None); assert shown(client, v) is None

def test_counted_once_and_a_place_without_pin_codes_is_said(client, admin, riya):
    v = viewer(client, admin); uid = person(client, v, birthDate="1995-01-01", pin="600001", country="IN")
    with SessionLocal() as db: n = PP.count(db, {"radius": CIRCLE}, 50)
    assert n == 1
    with SessionLocal() as db: db.merge(M.KV(ns="loc_consent", key=uid, value={"choice": "none"})); db.commit(); assert PP.count(db, {"radius": CIRCLE}, 50) == 0
    on(client, admin, radius={"enabled": True, "minKm": 1, "maxKm": 20}); business(client, admin, riya); now = M.now_ms()
    q = lambda r: client.post("/business/campaigns/quote", headers=riya, json={"budget": 100000, "startAt": now, "endAt": now + 86_400_000, "targeting": {"radius": r}}).json()["problems"]
    assert not any("PIN codes near" in p for p in q(CIRCLE)) and any("PIN codes near" in p for p in q({"lat": 25.0, "lng": 85.0, "km": 3}))
