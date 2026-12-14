"""Small-shop ads step E (contract ADS_TARGETING_14DEC part 7): RAJI fills the easy form from the person's words, explains each choice,
checks it by the form's own rules, and never saves or sends anything. OFF = gone."""
import pytest
from app import models as M, models_ads as A
from app.db import SessionLocal
from app.cache import cache
from tests.test_adworks import on as ads_on, business
from tests.test_rji_content import on, no_model  # noqa: F401
from tests.test_shop_ads import sw, CIRCLE  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

def ready(client, admin, riya, on, sw, *more, radius=True):
    on(); ads_on(client, admin, radius={"enabled": radius, "minKm": 1, "maxKm": 20}); sw("adsEasy", "adsRajiFill", *more)
    client.put("/rji/settings", headers=riya, json={"switches": {"ads": True}})
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "birthDate": "1995-01-01", "teen": False, "country": "IN"}; db.commit()
    business(client, admin, riya)
def fill(client, h, idea, **kw): return client.post("/rji/ads/draft", headers=h, json={"goal": "sales", "idea": idea, "fill": True, **kw})
def count():
    with SessionLocal() as db: return db.query(A.Campaign).count()

def test_fills_from_words_asks_for_the_map_and_saves_nothing(client, riya, admin, on, no_model, sw):
    ready(client, admin, riya, on, sw); n = count()
    r = fill(client, riya, "I have a tea shop in Dharmapuri, 500 rupees"); assert r.status_code == 200, r.text
    r = r.json(); assert r["sent"] is False and r["submit"] is None and r["missing"] == ["place"]
    assert r["form"]["budget"] == 50000 and r["form"]["days"] == 7 and r["form"]["line"] == "Tea shop in Dharmapuri"
    why = {w["field"]: w["text"] for w in r["why"]}; assert "Dharmapuri" in why["place"] and "map" in why["place"] and "₹500" in why["budget"]
    assert count() == n                                                                                    # nothing was created

def test_with_a_place_it_is_ready_and_the_person_sends_it_themselves(client, riya, admin, on, no_model, sw):
    ready(client, admin, riya, on, sw); n = count()
    r = fill(client, riya, "Fresh tea and snacks, Rs 800 for 10 days", place=CIRCLE).json()
    assert r["missing"] == [] and r["form"]["days"] == 10 and r["form"]["budget"] == 80000 and count() == n
    s = r["submit"]; assert s["path"] == "/business/ads/easy" and s["body"]["place"]["km"] == 3
    made = client.post(s["path"], headers=riya, json=s["body"]); assert made.status_code == 200, made.text   # the form's own route accepts it
    assert count() == n + 1

def test_evenings_and_hold_follow_their_own_switches(client, riya, admin, on, no_model, sw):
    ready(client, admin, riya, on, sw)
    r = fill(client, riya, "Tea shop 500 rupees, run it only in the evenings, hold it till Friday", place=CIRCLE).json()
    assert "slots" not in r["form"] and r["hold"] is None                                                   # both parts are off: said so, not done
    assert {"slots", "hold"} <= {w["field"] for w in r["why"]}
    from tests.test_shop_slots import seed, EVE, NIGHT; seed([]); sw("adsSlots", "adsHold")      # staff took every time away
    assert "no such time" in {w["field"]: w["text"] for w in fill(client, riya, "Tea shop 500 rupees in the evenings", place=CIRCLE).json()["why"]}["slots"]
    seed([EVE, NIGHT]); cache.clear()
    r = fill(client, riya, "Tea shop 500 rupees, run it only in the evenings, hold it till Friday", place=CIRCLE, campaignId="cmp_x").json()
    assert r["form"]["slots"] == ["evening"] and r["hold"]["until"] > M.now_ms() and r["hold"]["submit"]["path"] == "/business/campaigns/cmp_x/hold"
    assert fill(client, riya, "Tea shop 500 rupees", place=CIRCLE, slots=["midnight-xyz"]).status_code == 400

def test_same_rules_as_the_form_and_off_is_gone(client, riya, admin, on, no_model, sw):
    ready(client, admin, riya, on, sw)
    assert fill(client, riya, "Tea shop 500 rupees", place={"lat": 999, "lng": 80, "km": 3}).status_code in (400, 422)
    r = fill(client, riya, "Tea shop 5 rupees", place=CIRCLE).json(); assert r["missing"] == ["budget", "line"] and r["submit"] is None
    ads_on(client, admin, radius={"enabled": False, "minKm": 1, "maxKm": 20}); cache.clear()
    assert fill(client, riya, "Tea shop 500 rupees", place=CIRCLE).status_code == 400                       # the map is off for everyone: the same answer as the form
    sw("adsRajiFill", value=False)
    assert fill(client, riya, "Tea shop 500 rupees", place=CIRCLE).status_code == 404
    assert client.post("/rji/ads/draft", headers=riya, json={"goal": "sales", "idea": "Tea shop sale"}).status_code == 422   # the old draft still needs a budget

def test_no_button_for_raji_while_raji_itself_is_off(client, riya, admin, on, no_model, sw):
    ready(client, admin, riya, on, sw); got = lambda: client.get("/business/ads/options", headers=riya).json()["on"]["raji"]
    assert got() is True; mine = lambda v: client.put("/rji/settings", headers=riya, json={"switches": {"ads": v}}); mine(False); assert got() is False; mine(True); assert got() is True
    sw("rjiAds", value=False); assert got() is False

def test_the_line_has_no_left_over_time_words(client, riya, admin, on, no_model, sw):
    ready(client, admin, riya, on, sw)
    assert fill(client, riya, "I have a tea shop in Dharmapuri, 800 rupees for 5 days, only in the evening").json()["form"]["line"] == "Tea shop in Dharmapuri"
