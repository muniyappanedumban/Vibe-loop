"""A delivery person's own rules (driverRules OFF): a rest line, quiet hours in which no job is offered, the languages on the buyer's tracking page; and, OFF under it, "only women may book me" with the buyer's optional word."""
from datetime import datetime, timedelta
import pytest
from app import driver_rules as R, shop_drivers as S
from app.config_resolver import BASE
from tests.test_shop_drivers import driver, job, people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
P = "/me/driver/rules"
def hhmm(d): return d.strftime("%H:%M")

def test_off_then_the_rules(client, people, monkeypatch):
    (h, uid), (h2, _), *_ = people; driver(uid); assert BASE["features"][R.PART] is False
    assert client.get(P, headers=h).status_code == 404 and client.put(P, headers=h, json={"rest": 60}).status_code == 404
    monkeypatch.setitem(BASE["features"], R.PART, True)
    assert client.get(P, headers=h).json() == {"rest": None, "quiet": None, "speaks": [], "womenOnly": False, "languages": list(R.LANGS)} and client.get(P, headers=h2).status_code == 404      # not a delivery person
    for bad in ({"rest": 20}, {"rest": 181}, {"quiet": ["22", "06:00"]}, {"quiet": ["22:00", "22:00"]}, {"quiet": ["22:00"]}, {"speaks": ["Klingon"]}, {"speaks": list(R.LANGS)[:6]}): assert client.put(P, headers=h, json=bad).status_code == 422, bad
    assert client.put(P, headers=h, json={"rest": 60, "quiet": ["22:00", "06:00"], "speaks": ["Tamil", "English", "Tamil"]}).json() == {"rest": 60, "quiet": ["22:00", "06:00"], "speaks": ["Tamil", "English"], "womenOnly": False}
    assert client.put(P, headers=h, json={}).json() == {"rest": None, "quiet": None, "speaks": [], "womenOnly": False}      # all cleared

def test_quiet_hours_offer_nothing_and_the_buyer_reads_the_languages(client, people, monkeypatch):
    (h, uid), (h2, u2), (hb, buyer), _ = people; driver(uid); monkeypatch.setitem(BASE["features"], R.PART, True)
    client.post("/me/driver/online", headers=h, json={"on": True}); j = job(buyer_id=buyer)
    free = lambda: [x["id"] for x in client.post("/me/driver/jobs", headers=h, json={}).json()["free"]]
    assert free() == [j]
    now = datetime.now(S.IST); a, z = hhmm(now - timedelta(hours=1)), hhmm(now + timedelta(hours=1)); said = ["Tamil", "English"]
    client.put(P, headers=h, json={"quiet": [a, z], "speaks": said}); assert free() == []      # inside the window
    client.put(P, headers=h, json={"quiet": [z, a], "speaks": said}); assert free() == [j]      # the window crosses midnight and misses now
    client.put(P, headers=h, json={"quiet": [a, z], "speaks": said}); monkeypatch.setitem(BASE["features"], R.PART, False); assert free() == [j]      # switch off: the hours do not count
    monkeypatch.setitem(BASE["features"], R.PART, True); client.put(P, headers=h, json={"speaks": said})
    assert client.post(f"/shop-jobs/{j}/take", headers=h).status_code == 200
    assert client.get("/shop-jobs/of/sop_1", headers=hb).json()["driver"]["speaks"] == said
    monkeypatch.setitem(BASE["features"], R.PART, False); assert client.get("/shop-jobs/of/sop_1", headers=hb).json()["driver"]["speaks"] is None

def test_only_women_may_book_me(client, people, monkeypatch):
    """OFF under driverRules. The person switches it on; only orders of buyers who said in their profile that they are a woman come to them; nobody has to say anything; switch off, every order comes."""
    (h, uid), (h2, u2), (hb, buyer), _ = people; driver(uid); monkeypatch.setitem(BASE["features"], R.PART, True); assert BASE["features"][R.WOMEN] is False
    assert client.get("/me/declared", headers=hb).status_code == 404 and client.put(P, headers=h, json={"womenOnly": True}).json()["womenOnly"] is False      # the part is off: the wish is not kept
    monkeypatch.setitem(BASE["features"], R.WOMEN, True)
    assert client.get("/me/declared", headers=hb).json() == {"declared": None} and client.put("/me/declared", headers=hb, json={"declared": "elf"}).status_code == 422
    client.post("/me/driver/online", headers=h, json={"on": True}); j = job(buyer_id=buyer)
    free = lambda: [x["id"] for x in client.post("/me/driver/jobs", headers=h, json={}).json()["free"]]
    assert free() == [j] and client.put(P, headers=h, json={"womenOnly": True}).json()["womenOnly"] is True and free() == []      # the buyer said nothing
    assert client.put("/me/declared", headers=hb, json={"declared": "woman"}).json() == {"declared": "woman"} and free() == [j]
    assert client.put("/me/declared", headers=hb, json={"declared": None}).json() == {"declared": None} and free() == [] and "declared" not in str(client.get("/me", headers=hb).json().get("profile", {}))
    monkeypatch.setitem(BASE["features"], R.WOMEN, False); assert free() == [j]      # switch off: the rule does not count
