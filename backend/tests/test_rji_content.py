"""R192 phase 4: compose, posting as the person, the video plan, the advertising assistant. No model, no money: rules and drafts only."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.rji_ai import ENGINES
from tests.test_adworks import on as ads_on, business, post as make_post


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(*keys, off=()):
        for k in ("rji", *ENGINES, *keys): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on

@pytest.fixture()
def no_model(monkeypatch):
    from app import rji_models, rji_voice
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: None); monkeypatch.setattr(rji_models, "external_reply", lambda db, u, cfg, msgs: None)
    monkeypatch.setattr(rji_voice, "_piper", lambda db, u, text, lang: None)


def test_compose_without_a_model_uses_only_the_persons_words(client, riya, on, no_model):
    on()
    r = client.post("/rji/compose", headers=riya, json={"kind": "hashtags", "idea": "Handmade blue cotton kurta, Jaipur block print, festive sale"}).json()
    assert r["source"] == "rules" and r["text"].startswith("#handmade") and "#kurta" in r["text"] and "#the" not in r["text"] and r["aiMade"] and "your own words" in r["note"] and "model" not in r["note"]
    r = client.post("/rji/compose", headers=riya, json={"kind": "caption", "idea": "नया कुर्ता कलेक्शन आ गया"}).json()
    assert r["lang"] == "hi" and r["text"] == "नया कुर्ता कलेक्शन आ गया."
    assert client.post("/rji/compose", headers=riya, json={"kind": "title", "idea": "a b"}).status_code == 422


def test_posting_asks_first_then_posts_as_the_person(client, riya, on, no_model):
    on()
    client.put("/rji/settings", headers=riya, json={"switches": {"autoPost": True, "social": True}})
    r = client.post("/rji/posts", headers=riya, json={"text": "Festive sale this weekend"}).json()
    assert r["status"] == "needsConfirm" and r["preview"]["text"] == "Festive sale this weekend"
    r = client.post("/rji/posts", headers=riya, json={"text": "Festive sale this weekend", "confirm": True}).json()
    assert r["status"] == "published" and r["post"]["text"] == "Festive sale this weekend" and r["post"].get("aiMade") in (True, None)
    client.put("/rji/settings", headers=riya, json={"approval": "auto"})
    r = client.post("/rji/posts", headers=riya, json={"text": "Auto post", "kind": "thought"}).json(); assert r["status"] == "published"
    client.put("/rji/settings", headers=riya, json={"switches": {"autoPost": False}})
    assert client.post("/rji/posts", headers=riya, json={"text": "x", "confirm": True}).status_code == 403
    client.post("/rji/pause", headers=riya, json={"on": True}); client.put("/rji/settings", headers=riya, json={"switches": {"autoPost": True}})
    assert client.post("/rji/posts", headers=riya, json={"text": "x", "confirm": True}).status_code == 403


def test_video_plan_has_script_storyboard_subtitles_and_voice(client, riya, on, no_model):
    on()
    r = client.post("/rji/video/plan", headers=riya, json={"idea": "How I block-print a kurta in my Jaipur workshop", "durationSec": 30}).json()
    assert r["script"]["source"] == "rules" and len(r["storyboard"]) == 6 and r["storyboard"][0]["at"] == 0 and r["storyboard"][-1]["say"]
    assert r["subtitlesSrt"].startswith("1\n00:00:00,000 --> 00:00:04,950") and "footage" in r["note"] and r["thumbnailTexts"] and r["voiceOver"]["engine"] == "device" and r["voiceOver"]["lang"] == "en-IN"
    client.put("/rji/settings", headers=riya, json={"switches": {"video": False}})
    assert client.post("/rji/video/plan", headers=riya, json={"idea": "a kurta video idea", "durationSec": 30}).status_code == 403


def test_ads_assistant_reads_real_numbers_drafts_but_never_submits(client, riya, admin, on, no_model):
    on(); ads_on(client, admin)
    client.put("/rji/settings", headers=riya, json={"switches": {"ads": True}})
    assert client.get("/rji/ads/overview", headers=riya).json()["business"] is None
    from app.db import SessionLocal
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "birthDate": "1995-01-01", "teen": False, "country": "IN"}; db.commit()
    business(client, admin, riya)
    r = client.post("/rji/ads/draft", headers=riya, json={"goal": "sales", "idea": "Festive kurta sale, free delivery in Jaipur", "budget": 100000, "days": 7}).json()
    assert r["campaign"]["status"] == "draft" and r["objective"] == "clicks" and r["campaign"]["creative"]["title"] and r["campaign"]["budget"] == 100000 and "never" in r["note"].lower() or "nothing is spent" in r["note"].lower()
    cid = r["campaign"]["id"]
    ov = client.get("/rji/ads/overview", headers=riya).json()
    c = ov["campaigns"][0]; assert c["id"] == cid and c["cpm"] is None and c["ctr"] is None and c["spentText"] == "₹0" and c["budgetText"] == "₹1,000" and c["recommendations"][0]["kind"] == "status"
    assert client.post(f"/rji/ads/{cid}/budget", headers=riya, json={"budget": 200000}).status_code == 403                      # Free: adSpend is off
    client.put(f"/admin/rji/users/{client.get('/me', headers=riya).json()['id']}", headers=admin, json={"tier": "pro", "until": M.now_ms() + 86_400_000})
    assert client.post(f"/rji/ads/{cid}/budget", headers=riya, json={"budget": 200000}).status_code == 409                      # high risk: confirm
    r = client.post(f"/rji/ads/{cid}/budget", headers=riya, json={"budget": 200000, "confirm": True}).json(); assert r["campaign"]["budget"] == 200000 and r["budgetText"] == "₹2,000"
    assert client.get(f"/business/campaigns", headers=riya).json()[0]["status"] == "draft"                                        # still a draft: RAJI never submitted it
    t = client.post("/rji/tasks", headers=riya, json={"action": "adsAlert", "when": "in 1 hours", "trigger": "daily"}).json(); assert t["action"] == "adsAlert"


def test_all_off_by_default(client, riya):
    assert client.post("/rji/compose", headers=riya, json={"kind": "caption", "idea": "hello there"}).status_code == 404
    assert client.get("/rji/ads/overview", headers=riya).status_code == 404 and client.post("/rji/video/plan", headers=riya, json={"idea": "a kurta video idea"}).status_code == 404


def test_rji_ads_enforces_business_role(client, admin, riya, on, no_model, dated):
    """The /rji/ads/* routes run outside /business/, so they check the business role themselves (vibeloop1 12 Dec):
    a creative_editor (campaigns.read, no write, not owner) sees the overview but cannot draft or change budget."""
    from tests.test_adworks import on as ads_on
    from tests.test_biz_roles import team, campaign
    on(); ads_on(client, admin)
    ed, _oid = team(client, admin, riya, "creative_editor")
    client.put("/rji/settings", headers=ed, json={"switches": {"ads": True}})
    eid = client.get("/me", headers=ed).json()["id"]
    client.put(f"/admin/rji/users/{eid}", headers=admin, json={"tier": "pro", "until": M.now_ms() + 86_400_000})
    c = campaign(client, riya).json(); assert "id" in c, c
    assert client.get("/rji/ads/overview", headers=ed).status_code == 200                                      # a reader role may see it
    assert client.post("/rji/ads/draft", headers=ed, json={"goal": "sales", "idea": "Diwali kurta sale", "budget": 100000, "days": 7}).status_code == 403   # no campaigns.write
    assert client.post(f"/rji/ads/{c['id']}/budget", headers=ed, json={"budget": 200000, "confirm": True}).status_code == 403   # budget is owner-only
