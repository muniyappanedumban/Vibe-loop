"""My Day: off means 404; each part has its own switch, age and access; calories are for known adults only; a paid order gives the plan once and a
refund ends it; recipes are shown only when published and checked by a named person other than the last editor; no route takes health data."""
import pytest
from app import models as M, my_day as MD
from app.db import SessionLocal
from tests.conftest import login


@pytest.fixture
def cfg(monkeypatch):
    from app import config
    from app.config_resolver import BASE
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def turn(**kw):
        for k, v in kw.items(): monkeypatch.setitem(BASE["features"], k, v)
        cache.clear()
    return turn

ALL = {"myDay": True, **{sw: True for sw, _ in MD.PARTS.values()}}
RECIPE = {"title": "Ven pongal", "diet": "veg", "region": "Tamil Nadu", "minutes": 25, "goals": ["balanced"], "servings": 2,
          "ingredients": [{"name": "Raw rice", "qty": 1, "unit": "cup"}, {"name": "Moong dal", "qty": 0.5, "unit": "cup"}, {"name": "Pepper", "unit": "to taste"}],
          "steps": ["Roast the dal lightly.", "Cook rice and dal soft.", "Temper pepper and cumin in ghee and mix in."],
          "energyLow": 280, "energyHigh": 360, "energySource": "Worked out from ingredients, USDA FoodData Central"}


def test_all_switches_are_off_registered_and_have_a_plain_line(client):
    from app.config_resolver import BASE
    from app import feature_registry as FR
    from app.feature_center import switch_lines
    for sw in ("myDay", *(s for s, _ in MD.PARTS.values())):
        assert BASE["features"][sw] is False and sw in FR.META and switch_lines()[sw]["line"], sw
    assert FR.META["myDayCalories"][3] == ["myDay", "myDayFood"] and FR.META["myDayRaji"][3] == ["myDay", "rji"]
    riya = login(client, "riya@vibeloop.app")
    assert client.get("/me/myday", headers=riya).status_code == 404
    assert client.get("/myday/recipes", headers=riya).status_code == 404
    assert client.post("/myday/use/calories", headers=riya).status_code == 404
    assert client.get("/public/myday/recipes/ven-pongal").status_code == 404
    assert MD.ADS is False


def test_parts_follow_their_switch_age_and_access(client, cfg, dated, admin):
    riya = login(client, "riya@vibeloop.app")
    cfg(myDay=True, myDayMove=True, myDayFood=True)
    j = client.get("/me/myday", headers=riya).json()
    assert j["ads"] is False and j["healthData"] == "on this phone only" and j["adult"] is True
    assert j["parts"]["move"]["allowed"] and j["parts"]["yoga"] == {**j["parts"]["yoga"], "on": False, "allowed": False, "why": "off"}
    assert j["parts"]["calories"]["on"] is False                               # its own switch is off
    cfg(**ALL)
    assert client.get("/me/myday", headers=riya).json()["parts"]["calories"]["allowed"]
    with SessionLocal() as db:                                                 # no date of birth: not a known adult, so no calories; 13+ parts need the date too
        u = db.get(M.User, "usr_riya"); u.profile = {k: v for k, v in u.profile.items() if k != "birthDate"}; db.commit()
    j = client.get("/me/myday", headers=riya).json()
    assert j["adult"] is False and j["parts"]["calories"]["why"] == "age" and j["parts"]["move"]["why"] == "age"
    assert client.post("/myday/use/calories", headers=riya).status_code == 403
    assert client.get("/admin/myday", headers=admin).json()["parts"]["move"]["minAge"] == 18          # 18 to start, as sign-up is today
    assert client.put("/admin/myday/parts", headers=admin, json={"parts": {"move": {"minAge": 13}}, "reason": "younger people too"}).status_code == 200
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**u.profile, "birthDate": "2011-01-01"}; db.commit()      # 15: move yes, calories never
    j = client.get("/me/myday", headers=riya).json()
    assert j["parts"]["move"]["allowed"] and j["parts"]["calories"]["why"] == "age"
    r = client.put("/admin/myday/parts", headers=admin, json={"parts": {"calories": {"minAge": 13}}, "reason": "try to lower it"})
    assert r.status_code in (400, 422)
    assert client.put("/admin/myday/parts", headers=admin, json={"parts": {"move": {"minAge": 16}}, "reason": "older only"}).status_code == 200
    assert client.get("/me/myday", headers=riya).json()["parts"]["move"]["why"] == "age"


def test_priced_part_counts_uses_and_the_plan_opens_everything(client, cfg, dated, admin):
    riya = login(client, "riya@vibeloop.app"); cfg(**ALL)
    assert client.put("/admin/myday/parts", headers=riya, json={"parts": {}, "reason": "not staff"}).status_code == 403
    assert client.put("/admin/myday/parts", headers=admin, json={"parts": {"planner": {"access": "paid", "freeUses": 2}, "yoga": {"access": "plan"}}, "reason": "first prices"}).status_code == 200
    assert client.put("/admin/myday/prices", headers=admin, json={"plan": {"on": True}, "reason": "no price yet"}).status_code == 400
    r = client.put("/admin/myday/prices", headers=admin, json={"parts": {"planner": {"price": 900}}, "plan": {"on": True, "month": 9900, "year": 99000, "discountPct": 10, "trialDays": 7}, "reason": "test prices"})
    assert r.status_code == 200 and r.json()["plan"]["month"] == 9900 and r.json()["parts"]["planner"]["price"] == 900
    assert MD.plan_price(r.json()["plan"], "year") == 89100 and MD.plan_price(r.json()["plan"], "month") == 9900
    j = client.get("/me/myday", headers=riya).json()
    assert j["parts"]["planner"]["usesLeft"] == 2 and j["parts"]["yoga"] == {**j["parts"]["yoga"], "allowed": False, "why": "plan"}
    assert client.post("/myday/use/yoga", headers=riya).status_code == 402
    assert client.post("/myday/use/planner", headers=riya).json()["usesLeft"] == 1
    assert client.post("/myday/use/planner", headers=riya).json()["usesLeft"] == 0
    r = client.post("/myday/use/planner", headers=riya); assert r.status_code == 402 and r.json()["detail"]["price"] == 900
    assert client.get("/me/myday", headers=riya).json()["parts"]["planner"]["why"] == "uses"
    assert client.post("/myday/use/move", headers=riya).json() == {"allowed": True, "usesLeft": None}      # a free part is never counted
    with SessionLocal() as db:
        from sqlalchemy import select
        rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == MD.USE))]
    assert rows == [{"planner": 2}]                                             # a count, nothing else
    with SessionLocal() as db:
        from sqlalchemy import select
        a = db.scalar(select(M.User).where(M.User.email == "admin@vibeloop.app")); a.profile = {**(a.profile or {}), "birthDate": "1990-01-01"}; db.commit()
    j = client.get("/me/myday", headers=admin).json()                           # staff are never asked to pay (their age still counts)
    assert j["plan"]["mine"]["source"] == "staff" and j["parts"]["yoga"]["allowed"] and j["parts"]["planner"]["usesLeft"] is None
    assert client.post("/myday/trial", headers=riya).json()["mine"]["source"] == "trial"
    assert client.post("/myday/trial", headers=riya).status_code == 409
    j = client.get("/me/myday", headers=riya).json()
    assert j["parts"]["yoga"]["allowed"] and j["parts"]["planner"]["allowed"] and j["plan"]["trialUsed"]


def test_a_paid_order_gives_the_plan_once_and_a_refund_ends_it(client, cfg, dated):
    from app.routes_money import mark_paid
    cfg(**ALL)
    with SessionLocal() as db:
        o = M.Order(user_id="usr_riya", kind="myday", ref_id="plan:month", amount=9900, currency="INR", provider="sandbox", status="created", note="")
        p = M.Order(user_id="usr_riya", kind="myday", ref_id="part:planner", amount=900, currency="INR", provider="sandbox", status="created", note="")
        db.add_all([o, p]); db.commit(); oid, pid = o.id, p.id
        mark_paid(db, oid, "sandbox"); db.commit(); mark_paid(db, oid, "sandbox"); db.commit()      # the message twice: one period
        mark_paid(db, pid, "sandbox"); db.commit()
        u = db.get(M.User, "usr_riya"); m = MD.plan_of(db, u); now = M.now_ms()
        assert m["source"] == "paid" and 29 * MD.DAY < m["until"] - now <= 30 * MD.DAY
        assert 0 < MD.pass_until(db, "usr_riya", "planner") - now <= MD.DAY
        assert MD.on_money_back(db, db.get(M.Order, oid)) == 1; db.commit()
        assert MD.plan_of(db, u) is None
        assert MD.on_paid(db, db.get(M.Order, oid)) is False; db.commit()         # a late message after the refund gives nothing back
        assert MD.plan_of(db, u) is None and MD.pass_until(db, "usr_riya", "planner") > now


def test_buying_needs_an_adult_a_price_and_open_payments(client, cfg, dated, admin):
    riya = login(client, "riya@vibeloop.app"); cfg(**ALL)
    assert client.post("/myday/subscribe", headers=riya, json={"what": "plan"}).status_code == 404          # not offered
    client.put("/admin/myday/prices", headers=admin, json={"plan": {"on": True, "month": 9900}, "reason": "test price"})
    assert client.post("/myday/subscribe", headers=riya, json={"what": "plan", "period": "year"}).status_code == 409   # no yearly price
    assert client.post("/myday/subscribe", headers=riya, json={"what": "part", "part": "move"}).status_code == 404     # a free part is not sold
    r = client.post("/myday/subscribe", headers=riya, json={"what": "plan"})
    assert r.status_code in (200, 403, 409), r.text                              # a link, or payments closed / no provider set: never a plan without paying
    with SessionLocal() as db: assert MD.plan_of(db, db.get(M.User, "usr_riya")) is None
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**u.profile, "birthDate": "2011-01-01"}; db.commit()
    assert client.post("/myday/subscribe", headers=riya, json={"what": "plan"}).status_code == 403


def test_recipes_are_hidden_until_checked_by_somebody_else(client, cfg, dated, admin):
    riya = login(client, "riya@vibeloop.app"); cfg(**ALL)
    assert client.put("/admin/myday/recipes/ven-pongal", headers=riya, json=RECIPE).status_code == 403
    assert client.put("/admin/myday/recipes/Bad Name", headers=admin, json=RECIPE).status_code == 400
    r = client.put("/admin/myday/recipes/sugar-cure", headers=admin, json={**RECIPE, "title": "Kashayam that cures diabetes"}); assert r.status_code == 400 and "health claim" in r.text
    assert client.put("/admin/myday/recipes/ven-pongal", headers=admin, json={**RECIPE, "energyHigh": None}).status_code == 400
    assert client.put("/admin/myday/recipes/ven-pongal", headers=admin, json={**RECIPE, "energySource": ""}).status_code == 400
    assert client.put("/admin/myday/recipes/ven-pongal", headers=admin, json=RECIPE).status_code == 200
    assert client.get("/myday/recipes", headers=riya).json()["items"] == []
    assert client.post("/admin/myday/recipes/ven-pongal/publish", headers=admin, json={"on": True}).status_code == 409      # not checked
    assert client.post("/admin/myday/recipes/ven-pongal/check", headers=admin, json={"name": "A. Checker", "role": "nutritionist"}).status_code == 409   # the editor can't record their own check
    with SessionLocal() as db:
        r = db.get(M.KV, (MD.RECIPE, "ven-pongal")); r.value = {**r.value, "editedBy": "someone_else"}; db.commit()
    assert client.post("/admin/myday/recipes/ven-pongal/check", headers=admin, json={"name": "A. Checker", "role": "nutritionist"}).status_code == 200
    assert client.get("/myday/recipes", headers=riya).json()["items"] == []                                                  # checked, not yet published
    assert client.post("/admin/myday/recipes/ven-pongal/publish", headers=admin, json={"on": True}).status_code == 200
    j = client.get("/myday/recipes?diet=veg&maxMinutes=30", headers=riya).json()
    assert [x["slug"] for x in j["items"]] == ["ven-pongal"] and j["items"][0]["energy"]["estimate"] is True and "ingredients" not in j["items"][0]
    assert client.get("/myday/recipes?diet=egg", headers=riya).json()["items"] == []
    import base64, io
    from PIL import Image
    buf = io.BytesIO(); Image.new("RGB", (420, 900), "white").save(buf, "PNG"); png = base64.b64encode(buf.getvalue()).decode()
    d = client.post("/myday/recipes/ven-pongal/pdf", headers=riya, json={"png": png}); assert d.status_code == 200 and base64.b64decode(d.json()["pdf"]).startswith(b"%PDF")      # the card as a PDF, with the Design maker off
    assert client.post("/myday/recipes/no-such/pdf", headers=riya, json={"png": png}).status_code == 404 and client.post("/myday/recipes/ven-pongal/pdf", headers=riya, json={"png": "x" * 200}).status_code == 422
    one = client.get("/myday/recipes/ven-pongal?servings=4", headers=riya).json()
    assert one["servings"] == 4 and [i["qty"] for i in one["ingredients"]] == [2, 1, None] and one["checkedBy"] == {"name": "A. Checker", "role": "nutritionist"}
    assert one["energy"] == {"low": 280, "high": 360, "per": "serving", "estimate": True, "source": RECIPE["energySource"]}
    pub = client.get("/public/myday/recipes/ven-pongal"); assert pub.status_code == 200 and pub.json()["energy"] is None    # the share link never shows energy
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**u.profile, "birthDate": "2011-01-01"}; db.commit()
    assert client.get("/myday/recipes/ven-pongal", headers=riya).json()["energy"] is None                                   # under 18: the recipe, no calories
    gone = client.delete("/admin/myday/recipes/ven-pongal", headers=admin)
    assert gone.status_code == 409                               # take it off first
    assert client.put("/admin/myday/recipes/ven-pongal", headers=admin, json={**RECIPE, "minutes": 30}).status_code == 200  # an edit removes the check
    assert client.get("/myday/recipes/ven-pongal", headers=riya).status_code == 404
    assert client.post("/admin/myday/recipes/ven-pongal/publish", headers=admin, json={"on": False}).status_code == 200
    gone = client.delete("/admin/myday/recipes/ven-pongal", headers=admin)
    assert gone.status_code == 200
    assert client.get("/admin/myday", headers=admin).json()["recipes"] == {"all": 0, "shown": 0, "waiting": 0}


def test_no_route_takes_health_data():
    """The contract: the app sends a part's name to count a use, and nothing about steps, food, sleep, mood or medicine."""
    fields = set(MD.SubscribeIn.model_fields)                                    # the only body a person's app sends
    assert not fields & {"steps", "distance", "route", "meals", "water", "weight", "sleep", "mood", "vibe", "medicine", "heartRate", "calories"}, fields
    person = [r.path for r in MD.router.routes if "POST" in r.methods and not r.path.startswith("/admin")]
    # the recipe card: one picture of a published recipe, sent only when the person taps Save PDF (the screen says so); nothing is kept
    assert set(MD.CardIn.model_fields) == {"png"}
    assert sorted(person) == ["/myday/recipes/{slug}/pdf", "/myday/subscribe", "/myday/trial", "/myday/use/{part}"]


def test_every_part_needs_my_day_its_own_switch_and_what_it_stands_on(client, cfg, dated):
    """Each My Day switch really opens and closes its own part, and closes nothing beside the parts that stand on it."""
    riya = login(client, "riya@vibeloop.app"); shown = lambda: {p for p, v in client.get("/me/myday", headers=riya).json()["parts"].items() if v["on"]}
    cfg(**ALL, rji=True); assert shown() == set(MD.PARTS)
    for sw in {s for s, _ in MD.PARTS.values()}:
        cfg(**{sw: False}); assert shown() == {p for p, (own, needs) in MD.PARTS.items() if sw not in (own, *needs)}, sw
        cfg(**{sw: True})
    cfg(myDay=False); assert client.get("/me/myday", headers=riya).status_code == 404
