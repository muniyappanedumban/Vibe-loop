"""The doors of the switches for privacy, age and safety (27 Dec): each is closed by its own switch alone, with everything around it on; open for the person; refused for a child or a stranger.
What each part does in full stands in test_ideas26, test_more_parts, test_glow_creator, test_leads_next, test_handy, test_staff_google and test_qr_pair."""
import pytest
from app import cross_post as CP, handy as H, handy_keys as K, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_ideas26 import friends, people  # noqa: F401

F = BASE["features"]
# switch: the pages behind it
DOORS = {
    "askTown": ["/town/ask"], "nearNow": ["/near/now"], "cartHere": ["/me/cart", "/carts/near"], "areaCuts": ["/town/cuts"], "bloodHelp": ["/me/blood", "/blood"],
    "elderCare": ["/me/elder/care", "/family/elders"], "storyBook": ["/me/story", "/story/usr_riya"], "crossPost": ["/me/cross"], "crossInbox": ["/me/cross/inbox"],
    "firstMsgKey": ["/me/message-key"], "storyFinder": ["/me/story-hidden"], "contactNotes": ["/me/contacts/u1/note"],
}
ADULT = {"askTown", "cartHere", "bloodHelp", "crossPost"}      # parts only for people of 18 and over
PLATFORMS = {"crossTelegram": "telegram", "crossInstagram": "instagram", "crossFacebook": "facebook", "crossThreads": "threads", "crossYoutube": "youtube"}
SF = {"sfSmartText": "smartText", "sfTime": "time", "sfLocation": "location", "sfMood": "mood", "sfWeather": "weather", "sfDate": "date", "sfFestival": "festival"}

@pytest.fixture
def all_on(monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in (*DOORS, *PLATFORMS, *SF, "elderMode", "storyViewers", "smartFilters", "handy", *K.KEY.values()): monkeypatch.setitem(F, k, True)
    return lambda k, v: monkeypatch.setitem(F, k, v)


@pytest.mark.parametrize("key", sorted(DOORS))
def test_its_own_switch_opens_and_closes_it(client, people, all_on, key):  # noqa: F811
    riya, child = people["usr_riya"], people["u5"]
    for p in DOORS[key]:
        assert client.get(p, headers=riya).status_code == 200, p
        assert client.get(p).status_code == 401, p
        if key in ADULT and p != "/carts/near": assert client.get(p, headers=child).status_code == 403, p      # known to be 15
    all_on(key, False)
    for p in DOORS[key]: assert client.get(p, headers=riya).status_code == 404, p


def test_a_story_book_is_closed_when_either_of_the_two_loses_the_switch(client, people, all_on, monkeypatch):  # noqa: F811
    from app import feature_center as FC
    friends("u4", "usr_riya"); assert client.put("/me/story", headers=people["u4"], json={"on": True, "family": ["usr_riya"]}).status_code == 200
    assert client.get("/story/u4", headers=people["usr_riya"]).status_code == 200 and client.get("/story/u4", headers=people["u1"]).status_code == 404      # only whom they picked
    may = FC.may; monkeypatch.setattr(FC, "may", lambda db, u, k, *a, **kw: False if k == "storyBook" and u and u.id == "u4" else may(db, u, k, *a, **kw))
    assert client.get("/story/u4", headers=people["usr_riya"]).status_code == 404


@pytest.mark.parametrize("key", sorted(PLATFORMS))
def test_a_linked_app_is_offered_only_with_its_own_switch(client, people, all_on, key):  # noqa: F811
    seen = lambda: {x["id"] for x in client.get("/me/cross", headers=people["usr_riya"]).json()["apps"]}      # noqa: E731
    assert set(CP.KEY.values()) == set(PLATFORMS) and seen() == set(PLATFORMS.values()); all_on(key, False); assert seen() == set(PLATFORMS.values()) - {PLATFORMS[key]}
    assert client.get(f"/me/cross/{PLATFORMS[key]}/start", headers=people["usr_riya"]).status_code == 404


def test_a_kind_of_smart_filter_is_offered_only_with_its_own_switch(client, riya, all_on, monkeypatch):
    from app import user_app
    was = user_app.setting; monkeypatch.setattr(user_app, "setting", lambda db, k, u=None, *a, **kw: True if ".smartFilters." in k else was(db, k, u, *a, **kw))
    got = lambda: client.get("/smart-filters", headers=riya).json()      # noqa: E731
    for k, t in SF.items(): assert t in got()["types"], k; all_on(k, False); assert t not in got()["types"], k; all_on(k, True)
    assert got()["switches"]["sfAutoLocation"] is False; all_on("sfAutoLocation", True); assert got()["switches"]["sfAutoLocation"] is True      # the place is filled in on the phone: here only the switch
    all_on("smartFilters", False); assert got()["types"] == [] == got()["templates"]


@pytest.mark.parametrize("part", sorted(K.KEY))
def test_each_part_of_handy_answers_has_its_own_switch(client, all_on, part):
    """handyFeed, handyVideo, handyMake, handyChat, handyCall, handyGroup, handyRaji, handyDay, handyFamily, handyShop, handyMove, handyTrip, handyWork, handyPlay, handyCreator, handyBiz, handyAds, handyPay,
    handySafe, handySet, handyWeb, handyAdmin, handyFast, handyHome"""
    def on():
        with SessionLocal() as db: return {k for k, v in H.parts(db, db.get(M.User, "usr_riya")).items() if v}
    assert on() == set(K.KEY); all_on(K.KEY[part], False); assert on() == set(K.KEY) - {part}; all_on("handy", False); assert on() == set()


def test_the_consent_of_a_lead_is_for_the_owner_of_the_form(client, admin, riya, dated, all_on):
    from tests.test_lead_forms import person, setup
    f, code = setup(client, admin, riya); all_on("leadForms", True); all_on("leadConsent", True)
    client.post(f"/f/{code['web']}", json={"values": {"name": "Asha", "phone": "9876543210", "guests": "40"}, "consent": True, "marketingOptIn": False}, headers=person("door_a"))
    rid = client.get(f"/lead-forms/{f['id']}/responses", headers=riya).json()[0]["id"]; url = f"/lead-forms/{f['id']}/responses/{rid}/consent"
    r = client.get(url, headers=riya); assert r.status_code == 200 and r.json()["canMessage"] is False and len(r.json()["events"]) == 1      # answering is no yes to messages
    assert client.get(url, headers=person("door_b")).status_code in (403, 404) and client.get(url).status_code == 401
    all_on("leadConsent", False); assert client.get(url, headers=riya).status_code == 404
