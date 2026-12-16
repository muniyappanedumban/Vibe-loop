"""RAJI fills "Make and send": only what the sentence says; what is missing is asked; a model may not add a number."""
from datetime import date
from app import rji_make as R, rji_models

T = date(2026, 12, 16)
def test_days_are_the_calendars():
    w = R.when("12 to 15 january, morning and evening, twice a day", T); assert (w["from"], w["until"], w["perDay"]) == ("2027-01-12", "2027-01-15", 2) and w["hours"] == [("07:00", "10:00"), ("17:00", "20:00")]
    w = R.when("from 28 december until 3 january", T); assert (w["from"], w["until"]) == ("2026-12-28", "2027-01-03"); assert R.when("tomorrow for 3 days", T)["until"] == "2026-12-19" and R.when("every friday", T)["days"] == ["fri"]
    assert R.when("a nice banner", T) == {"from": None, "until": None, "hours": [], "every": None, "days": [], "perDay": None} and R.when("31 february", T)["from"] is None

def test_one_sentence(client, admin, riya):
    b = {"text": "Pongal offer banner for buyers in Tamil Nadu, 12 to 15 January, 10% off"}; assert client.post("/admin/rji/make", headers=riya, json=b).status_code in (401, 403)
    r = client.post("/admin/rji/make", headers=admin, json=b); assert r.status_code == 200, r.text; d = r.json()
    assert (d["what"], d["forWhom"], d["opens"], d["where"]["scope"], d["where"]["names"], d["asks"]) == ("banner", "buyers", "offers", "state", ["Tamil Nadu"], []) and d["ideas"][0]["title"] == "Pongal offer: 10% off" and len(d["ideas"]) == 3 and "15 January" in d["ideas"][0]["words"]
    d = client.post("/admin/rji/make", headers=admin, json={"text": "Tell them about rain safety"}).json(); assert len(d["asks"]) == 4 and d["what"] is None

def test_a_model_may_not_invent(monkeypatch):
    base = R.patterns("Pongal offer", "10% off", None); say = lambda t: monkeypatch.setattr(rji_models, "generate", lambda *a, **k: {"text": t})  # noqa: E731
    say('[{"title": "Sweet Pongal", "words": "10% off for you"}, {"title": "50% off", "words": "Hurry"}, {"title": "Pongal", "words": "Best in India"}]'); r = R._nicer(None, None, "Pongal 10% off", base)
    assert r[0]["title"] == "Sweet Pongal" and r[1:] == base[1:]; say("no json"); assert R._nicer(None, None, "x", base) == base
    for x in R.patterns("", None, "2027-01-15"): assert not set(R.re.findall(r"\d+", x["title"] + x["words"])) - {"15"}
