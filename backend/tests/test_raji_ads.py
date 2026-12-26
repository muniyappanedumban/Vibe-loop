"""RAJI for ads (raji_ads.py): lines for an ad from one sentence, and "why was my ad refused". Never a real model: its answer is typed here."""
import sys, types
import pytest
from app import models as M, models_ads as A, raji_ads as R
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_adworks import on as ads_on, business, campaign, post as make_post
from tests.test_rji_content import on  # noqa: F401  (a fixture)

pytestmark = pytest.mark.usefixtures("dated")      # who advertises is an adult; the seed's people have no date
TEA = {"about": "Masala chai at my tea shop in Salem, 10 rupees a cup", "group": "offers"}

@pytest.fixture()
def open_(client, riya, on, monkeypatch):  # noqa: F811
    on(); monkeypatch.setitem(BASE["features"], R.SWITCH, True); monkeypatch.setitem(BASE["features"], "adsManager", True)
    client.put("/rji/settings", headers=riya, json={"switches": {"ads": True}})

@pytest.fixture()
def model(monkeypatch):
    from app import rji_models
    seen = {}
    def says(text):
        def gen(db, u, tier, messages, prefer="auto", feature=None): seen["ask"] = messages; return {"text": text, "model": "ours", "source": "server"} if text else None
        monkeypatch.setattr(rji_models, "generate", gen); return seen
    return says

@pytest.fixture()
def admin_list(monkeypatch):
    m = types.ModuleType("app.ads_taglines"); m.groups = lambda db: [{"id": "brand", "name": "Brand", "lines": ["Get Noticed. Grow Faster."]}, {"id": "offers", "name": "Offers", "lines": ["Explore More for Less.", "Guaranteed miracle cure"]}]
    monkeypatch.setitem(sys.modules, "app.ads_taglines", m); import app; monkeypatch.setattr(app, "ads_taglines", m, raising=False)


def test_off_by_default(client, riya):
    assert BASE["features"][R.SWITCH] is False and client.post("/ads/taglines/ideas", headers=riya, json=TEA).status_code == 404

def test_only_the_persons_facts_and_the_ad_check_count(client, riya, open_, model):
    seen = model("Here are six:\n1. Hot masala chai, 10 rupees a cup\n- “Your evening chai in Salem”\n3) Chai at 5 rupees only\n* Order at www.tea.com\nCall 98765 43210 now\n#chai lovers\nYour evening chai in Salem\n")
    r = client.post("/ads/taglines/ideas", headers=riya, json=TEA); assert r.status_code == 200, r.text; r = r.json()
    assert r["lines"] == ["Hot masala chai, 10 rupees a cup", "Your evening chai in Salem"] and r["source"] == "model"      # no made-up price, link, phone number, hashtag or repeat
    assert "Never invent" in seen["ask"][0]["text"] and seen["ask"][1]["text"].startswith("Masala chai")

def test_a_blocked_word_is_stopped_in_the_question_and_in_the_answer(client, riya, admin, open_, model):
    from app.routes_ad_creatives import safety_settings
    with SessionLocal() as db: bad = safety_settings(db)["blockedTerms"][0]
    model(f"The best chai\nTry our {bad} today"); r = client.post("/ads/taglines/ideas", headers=riya, json=TEA).json(); assert all(bad.lower() not in x.lower() for x in r["lines"])
    r = client.post("/ads/taglines/ideas", headers=riya, json={"about": f"I sell {bad} here"}); assert r.status_code == 400 and "can't say" in r.json()["detail"]

def test_a_claim_counts_only_when_the_person_made_it(client, riya, open_, model):
    model("Free delivery in Salem\nHot chai near you\nHOT CHAI NEAR YOU NOW"); ask = lambda about: client.post("/ads/taglines/ideas", headers=riya, json={"about": about}).json()["lines"]
    assert ask("Masala chai shop in Salem") == ["Hot chai near you"] and "Free delivery in Salem" in ask("Chai shop in Salem with free delivery")

def test_raji_never_writes_no_1_or_a_claim_nobody_can_prove(client, riya, open_, model):
    good = ["Hot chai for every evening", "Fresh tea near your home", "சூடான சாய், உங்க ஏரியாவுல", "गरम चाय, आपके पास"]
    bad = ["No. 1 tea shop in Salem", "Salem's number one chai", "#1 chai", "The best chai in town", "Cheapest tea near you", "Lowest prices every day", "Taste guaranteed", "100% pure milk", "Award-winning masala chai", "Trusted by all of Salem",
           "Sponsored by your favourite star", "Sabse accha chai", "सेलम की नंबर 1 चाय", "सबसे अच्छी चाय", "स्वाद की गारंटी", "சேலத்தின் நம்பர் 1 சாய்", "மிகச் சிறந்த சாய்", "అత్యుత్తమ చాయ్", "ಅತ್ಯುತ್ತಮ ಚಹಾ", "ഏറ്റവും മികച്ച ചായ", "শহরের সেরা চা"]
    for x in good: assert not R.CLAIMS.search(x), x
    for x in bad: assert R.CLAIMS.search(x), x
    model("\n".join([bad[0], good[0], *bad[1:5]])); r = client.post("/ads/taglines/ideas", headers=riya, json={"about": "The No. 1 and best masala chai shop in Salem, 100% guaranteed"}).json()
    assert r["lines"] == [good[0]] and r["source"] == "model"      # not even when the person said it: they can type it, and our team checks it

def test_asking_raji_needs_raji_for_ads(client, riya, open_, model, monkeypatch):
    model("Hot chai for every evening"); monkeypatch.setitem(BASE["features"], "rjiAds", False)
    assert client.post("/ads/taglines/ideas", headers=riya, json=TEA).status_code == 404
    from app.feature_registry import META; assert META[R.SWITCH][3] == ["adsManager"]      # the ready list (ads_taglines) works without RAJI

def test_without_a_model_the_admins_list_is_given_says_so_and_costs_nothing(client, riya, open_, model, admin_list, monkeypatch):
    from app import rji_ai; from app.rji_ai import usage
    monkeypatch.setattr(rji_ai, "value_for", lambda db, u, fid: ("plus", 5))      # uses are counted only where the admin set a number for the day
    model(None); r = client.post("/ads/taglines/ideas", headers=riya, json=TEA).json()
    assert r["source"] == "list" and "Explore More for Less." in r["lines"] and "can't write" in r["note"]
    assert client.post("/ads/taglines/ideas", headers=riya, json={"about": "my shop"}).json()["lines"][0] == "Get Noticed. Grow Faster."      # no group: some of each
    with SessionLocal() as db: assert not usage(db, "usr_riya").get("ads")
    model("Hot chai for every evening"); client.post("/ads/taglines/ideas", headers=riya, json=TEA)
    with SessionLocal() as db: assert usage(db, "usr_riya").get("ads") == 1

def test_the_day_limit_of_raji_ads_counts(client, riya, open_, model, monkeypatch):
    from app import rji_ai
    monkeypatch.setattr(rji_ai, "value_for", lambda db, u, fid: ("plus", 1)); model("Hot chai for every evening")
    assert client.post("/ads/taglines/ideas", headers=riya, json=TEA).json()["left"] == 0
    assert client.post("/ads/taglines/ideas", headers=riya, json=TEA).status_code == 429

def test_the_questions_are_told_apart():
    for q in ("make a free ad", "how can I advertise for free", "I want a free ad for my shop"): assert R.FREE.search(q) and not R.NO_ADS.search(q), q
    for q in ("how do I stop ads", "ad free plan", "remove ads for free"): assert R.NO_ADS.search(q), q
    for q in ("why was my ad refused", "my campaign is on hold", "why is my ad not approved"): assert R.WHY.search(q) and not R.SEE.search(q), q
    assert R.SEE.search("why am I seeing this ad") and not R.WHY.search("masala chai recipe")

def _ask(q):
    with SessionLocal() as db: return R.chat(db, db.get(M.User, "usr_riya"), q)

def test_a_free_ad_opens_the_page_only_where_it_is_on(client, open_, monkeypatch):
    assert _ask("make a free ad")["why"] == "ad_free_off"
    monkeypatch.setitem(BASE["features"], "adsFree", True); m = types.ModuleType("app.ads_free"); m.allowed = lambda db, u: {"free": {"ok": True, "why": None}}; monkeypatch.setitem(sys.modules, "app.ads_free", m); import app; monkeypatch.setattr(app, "ads_free", m, raising=False)
    r = _ask("make a free ad for my shop"); assert (r["open"], r["params"]) == ("BusinessCampaignNew", {"free": True})
    m = types.ModuleType("app.ads_free"); m.allowed = lambda db, u: {"free": {"ok": False, "why": "You have used this month's free ads."}}; monkeypatch.setitem(sys.modules, "app.ads_free", m)
    monkeypatch.setattr(app, "ads_free", m, raising=False); r = _ask("make a free ad"); assert r["why"] == "ad_free_no" and "this month's free ads" in r["say"] and "params" not in r
    monkeypatch.setitem(BASE["features"], "adsManager", False); assert _ask("make a free ad") is None

def test_why_an_ad_was_refused_is_the_reviewers_own_reason(client, riya, admin, open_):
    ads_on(client, admin); assert _ask("why was my ad refused")["why"] == "ad_none"
    business(client, admin, riya); assert _ask("why was my ad refused")["why"] == "ad_fine"
    cid = campaign(client, riya, make_post(client, riya))["id"]
    def put(status, note="", by=None):
        with SessionLocal() as db:
            c = db.get(A.Campaign, cid); c.status, c.review_note = status, note
            if by: db.merge(M.KV(ns="ad_hold", key=cid, value={"by": by, "from": "approved", "at": 1}))
            db.commit()
    put("rejected", "The picture shows another brand."); r = _ask("why was my ad refused")
    assert "The picture shows another brand." in r["say"] and r["open"] == "BusinessCampaign" and r["params"] == {"id": cid} and "Chai week" in r["say"]
    put("paused", "", "money"); assert "wallet" in _ask("why is my ad paused")["say"]
    put("paused", "Complaint from a customer", "staff"); r = _ask("why is my ad paused"); assert "by our team" in r["say"] and "Complaint" in r["say"]
    with SessionLocal() as db: before = db.get(A.Campaign, cid).status      # it only read
    assert before == "paused"

def test_raji_chat_uses_it(client, riya, admin, open_):
    r = client.post("/rji/chat", headers=riya, json={"text": "make a free ad"}).json()["reply"]; assert r["intent"] == "why" and "Free ads" in r["text"] and r["actions"][0]["route"] == "Business"
