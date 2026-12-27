"""Every switch of home services by itself: off and all the others on, it is closed; on, it works once; a person it isn't for is refused."""
import pytest
from datetime import datetime
from app import home_services as H, models_shop as S, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_home_services import A, C, PLACE, ask, at, go, home, me, page      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
NOBODY = {"Authorization": "Bearer nobody"}; NEED = {"kind": "cleaning", "minutes": 120, "pin": "636701"}; RATES = {"cleaning": {"hour": 20_000, "day": 90_000, "month": 800_000}}
NOTES = ("homeDays", "homeLeave", "homeNeeds", "homeSkills", "homeChecklist", "homeCard", "homeGifts", "homeCareLog", "homeTrust")

class Z:      # the customer (me), the helper (riya), somebody else (u2), and a visit that is going on
    def __init__(z, c, me, help_): z.c, z.me, z.help, z.other = c, me, help_, login(c, "u2@demo.vibeloop.app"); z.n = 0
    def visit(z, h=9, step="started", state="yes"):
        i = ask(z.c, z.me, at(h)).json()["id"]; assert go(z.c, z.help, i, "yes").status_code == 200
        with SessionLocal() as db: r = db.get(S.ShopBooking, i); H.put(r, step=step); r.state = state; db.commit()
        return i
    def side(z, kind):
        with SessionLocal() as db: db.get(S.ShopStore, C).kind = kind; db.commit()
        return z.c.get(f"/home/helpers/{C}", headers=z.me)
    def called_off(z): i = ask(z.c, z.me, at(13)).json()["id"]; go(z.c, z.help, i, "yes"); return go(z.c, z.help, i, "cancel", note="I am ill today")
    def far(z): assert page(z.c, z.help, sex="woman", far=60, rates=RATES).status_code == 200; return z.c.post(f"/home/helpers/{A}/price", headers=z.me, json={"kind": "cleaning", "minutes": 60, "at": [at(9)], "lat": 12.35, "lng": 78.16})
    def at_help(z, h, path, **b): return z.c.post(f"/home/helpers/{A}/{path}", headers=h, json=b)

today = lambda: datetime.now(B.IST).date().isoformat()      # noqa: E731
state = lambda want: lambda r: r.status_code == 200 and r.json()["state"] == want      # noqa: E731
is_ = lambda *codes: lambda r: r.status_code in codes      # noqa: E731
OK, GONE, NO = is_(200), is_(404), is_(404, 409)
# switch: (what is done, how it looks when it works, how it looks when it is closed, what the wrong person tries)
CASES = {
    "shopHome": (lambda z, i: z.c.get(f"/home/helpers/{A}", headers=z.me), OK, GONE, lambda z, i: page(z.c, z.other)),
    "shopHomeCook": (lambda z, i: z.side("home_cook"), OK, GONE, lambda z, i: page(z.c, z.me, C)),
    "shopHomeGuide": (lambda z, i: z.side("home_guide"), OK, GONE, lambda z, i: page(z.c, z.me, C)),
    "shopHomeOffers": (lambda z, i: ask(z.c, z.me, at(13), offer=30_000), OK, GONE, lambda z, i: go(z.c, z.other, i, "offer", amount=1_000)),
    "shopHomeDates": (lambda z, i: ask(z.c, z.me, [at(13), at(13, 1)]), OK, GONE, lambda z, i: z.c.get(f"/home/bookings/{i}", headers=z.other)),
    "shopHomeGate": (lambda z, i: ask(z.c, z.me, at(13), gate={"society": "Green Park", "tower": "B"}), OK, GONE, lambda z, i: z.c.get(f"/home/bookings/{i}/pass", headers=z.other)),
    "shopHomeTips": (lambda z, i: go(z.c, z.me, z.visit(13 + 3 * z.n, state="came"), "tip", amount=5_000), OK, NO, lambda z, i: go(z.c, z.help, i, "tip", amount=5_000)),
    "shopHomeMore": (lambda z, i: go(z.c, z.me, i, "more", minutes=30), OK, NO, lambda z, i: go(z.c, z.other, i, "moreYes")),
    "shopHomeWish": (lambda z, i: z.c.get("/home/helpers?kind=cleaning&pin=636701&wish=man", headers=z.me), lambda r: r.json()["wish"] is True, lambda r: r.json()["wish"] is False, lambda z, i: page(z.c, z.other, wish="woman")),
    "shopHomeNow": (lambda z, i: z.c.get("/home/now?kind=cleaning&pin=636701", headers=z.me), OK, GONE, lambda z, i: z.c.get("/home/now?kind=cleaning&pin=636701", headers=NOBODY)),
    "shopHomeAny": (lambda z, i: z.c.post("/home/any/price", headers=z.me, json={**NEED, "at": [at(13)]}), OK, GONE, lambda z, i: z.c.post("/home/any/price", headers=NOBODY, json={**NEED, "at": [at(13)]})),
    "shopHomeSwap": (lambda z, i: z.called_off(), state("cancelled"), state("cancelled"), lambda z, i: go(z.c, z.other, i, "swapStop")),
    "shopHomeFar": (lambda z, i: z.far(), OK, NO, lambda z, i: page(z.c, z.other, far=60)),
    "shopHomeCosts": (lambda z, i: go(z.c, z.help, i, "cost", what="travel", amount=5_000), OK, NO, lambda z, i: go(z.c, z.me, i, "cost", what="travel", amount=5_000)),
    "shopHomeErrands": (lambda z, i: ask(z.c, z.me, at(13), errand={"items": ["Milk"], "most": 10_000}), OK, GONE, lambda z, i: go(z.c, z.other, i, "budget", amount=20_000)),
    "shopHomePause": (lambda z, i: go(z.c, z.help, i, "pause"), OK, NO, lambda z, i: go(z.c, z.me, i, "pause")),
    "homeDays": (lambda z, i: z.at_help(z.me, "days", day=today(), came=True), OK, GONE, lambda z, i: z.at_help(z.other, "days", day=today(), came=True)),
    "homeLeave": (lambda z, i: z.at_help(z.help, "leave", day="2099-01-01"), OK, GONE, lambda z, i: z.at_help(z.other, "leave", day="2099-01-01")),
    "homeNeeds": (lambda z, i: z.at_help(z.help, "needs", items=["Rice"], booking=i), OK, GONE, lambda z, i: z.at_help(z.other, "needs", items=["Rice"], booking=i)),
    "homeSkills": (lambda z, i: z.c.put(f"/home/helpers/{A}/skills", headers=z.help, json={"skills": ["Ironing"]}), OK, GONE, lambda z, i: z.c.put(f"/home/helpers/{A}/skills", headers=z.me, json={"skills": ["Nothing"]})),
    "homeChecklist": (lambda z, i: z.c.put(f"/home/bookings/{i}/checklist", headers=z.me, json={"items": ["Dishes"]}), OK, GONE, lambda z, i: z.c.put(f"/home/bookings/{i}/checklist", headers=z.other, json={"items": ["Dishes"]})),
    "homeCard": (lambda z, i: z.c.get(f"/home/helpers/{A}/card", headers=z.me), lambda r: r.json()["name"] == "Meena", GONE, lambda z, i: z.c.get(f"/home/helpers/{A}/card", headers=NOBODY)),
    "homeTrust": (lambda z, i: z.c.get(f"/home/helpers/{A}/trust", headers=z.me), OK, GONE, lambda z, i: z.c.get(f"/home/helpers/{A}/trust", headers=NOBODY)),
    "homeGifts": (lambda z, i: z.at_help(z.me, "gifts", what="A saree", day=today()), OK, GONE, lambda z, i: z.at_help(z.other, "gifts", what="A saree", day=today())),
    "homeCareLog": (lambda z, i: z.c.post(f"/home/bookings/{i}/diary/new", headers=z.help, json={"text": "Ate well"}), OK, GONE, lambda z, i: z.c.post(f"/home/bookings/{i}/diary/new", headers=z.me, json={"text": "Not mine"})),
}

@pytest.mark.parametrize("key", CASES)
def test_closed_when_off_works_when_on_and_not_for_the_wrong_person(client, riya, me, home, monkeypatch, key):      # noqa: F811
    from app.cache import cache
    def put(on): monkeypatch.setitem(BASE["features"], key, on); cache.clear()
    assert BASE["features"][key] is (key.startswith("shop"))      # the home fixture turns only its own on; the shipped default is off (test_off_is_off, test_all_off_by_default)
    for k in NOTES: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); z = Z(client, me, riya); i = z.visit(); do, works, closed, wrong = CASES[key]
    try:
        put(False); r = do(z, i); assert closed(r), (key, r.status_code, r.text[:300])
        if key == "shopHomeSwap": assert "search" not in r.json() or not r.json()["search"]
        put(True); z.n = 1; r = do(z, i); assert works(r), (key, r.status_code, r.text[:300])
        if key == "shopHomeSwap": assert client.get(f"/home/bookings/{r.json()['id']}", headers=me).json()["state"] == "search"      # the customer's visit goes on with somebody else
        r = wrong(z, i); assert r.status_code in (401, 403, 404, 409, 422), (key, r.status_code, r.text[:300])
    finally:
        with SessionLocal() as db: db.get(S.ShopStore, C).kind = "home_help"; db.commit()


def test_the_badge_of_a_trusted_helper_by_itself(client, me, home, monkeypatch):      # noqa: F811
    from app import next_shop as N
    from app.cache import cache
    monkeypatch.setattr(N, "record", lambda db, ids: {i: {"done": 60, "stars": 4.9, "reviews": 40, "hero": True} for i in ids}); see = lambda: client.get(f"/home/helpers/{A}/trust", headers=me)      # noqa: E731
    monkeypatch.setitem(BASE["features"], "homeTrust", True); monkeypatch.setitem(BASE["features"], "shopHero", False); cache.clear(); assert see().json()["hero"] is False
    monkeypatch.setitem(BASE["features"], "shopHero", True); cache.clear(); assert see().json()["hero"] is True
    monkeypatch.setitem(BASE["features"], "homeTrust", False); cache.clear(); assert see().status_code == 404
