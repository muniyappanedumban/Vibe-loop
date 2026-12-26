"""RAJI (features.rji + engine switches, OFF): the gate, the person's controls, entitlements, the separate plan, admin desk, chat tools."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

ENGINES = ("rjiChat", "rjiVoice", "rjiAutomation", "rjiMessaging", "rjiMemory", "rjiScheduling", "rjiStudio", "rjiAds", "rjiPhone", "rjiExternalModels", "rjiSupport")


@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(*keys):
        for k in ("rji", *ENGINES, *keys): monkeypatch.setitem(BASE["features"], k, True)
    return _on

@pytest.fixture()
def no_model(monkeypatch):
    from app import rji_models
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: None); monkeypatch.setattr(rji_models, "external_reply", lambda db, u, cfg, msgs: None)


def test_off_by_default_everywhere(client, riya):
    assert client.get("/rji/status", headers=riya).json()["on"] is False
    for path in ("/rji/settings", "/rji/plans", "/rji/memory", "/rji/reminders", "/rji/conversations"): assert client.get(path, headers=riya).status_code == 404, path
    assert client.post("/rji/chat", headers=riya, json={"text": "hi"}).status_code == 404
    assert client.put("/rji/settings", headers=riya, json={"approval": "auto"}).status_code == 404


def test_master_on_but_engine_off_keeps_chat_closed(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "rji", True)
    st = client.get("/rji/status", headers=riya).json()
    assert st["on"] is True and st["tier"] == "free" and st["engines"]["rjiChat"] is False and st["features"]["chat"]["engineOn"] is False
    assert client.post("/rji/chat", headers=riya, json={"text": "hi"}).status_code == 404


def test_free_lifetime_chat_reminders_memory_and_the_labels(client, riya, on, no_model):
    on()
    r = client.post("/rji/chat", headers=riya, json={"text": "remind me to call Ravi at 3 pm"}).json()
    assert r["tier"] == "free" and r["reply"]["intent"] == "remind" and r["reply"]["automated"] and "RAJI" in r["reply"]["label"]
    cid = r["conversationId"]
    assert client.get("/rji/reminders", headers=riya).json()["items"][0]["text"] == "call Ravi"
    r = client.post("/rji/chat", headers=riya, json={"text": "remember shop closes on Sunday", "conversationId": cid}).json()["reply"]
    assert r["intent"] == "remember" and client.get("/rji/memory", headers=riya).json()["items"][0]["text"] == "shop closes on Sunday"
    r = client.post("/rji/chat", headers=riya, json={"text": "what are my reminders?", "conversationId": cid}).json()["reply"]
    assert r["intent"] == "reminders" and "call Ravi" in r["text"]
    r = client.post("/rji/chat", headers=riya, json={"text": "tell me a joke", "conversationId": cid}).json()["reply"]
    assert r["intent"] == "nomodel" and r["source"] == "rules"             # no model reachable: says so, never invents
    r = client.post("/rji/chat", headers=riya, json={"text": "my password is hunter22", "conversationId": cid}).json()["reply"]
    assert "hid what you typed" in r["text"]
    c = client.get(f"/rji/conversations/{cid}", headers=riya).json()
    assert len(c["messages"]) == 10 and "hunter22" not in str(c)
    assert client.get("/rji/conversations", headers=riya).json()["items"][0]["id"] == cid
    assert client.get("/rji/conversations/" + cid, headers=login(client, "u1@demo.vibeloop.app")).status_code == 404     # somebody else's
    ex = client.get("/rji/export", headers=riya).json()
    assert ex["memory"] and ex["reminders"] and ex["conversations"][0]["id"] == cid and ex["usageToday"]["chat"] == 5
    gone = client.delete("/rji/memory", headers=riya); assert gone.json()["items"] == []; gone = client.delete("/rji/conversations", headers=riya); assert gone.status_code == 200
    assert client.get("/rji/conversations", headers=riya).json()["items"] == []


def test_the_persons_own_switches_pause_and_stop_all(client, riya, on, no_model):
    on("rjiSocial")
    s = client.put("/rji/settings", headers=riya, json={"switches": {"chat": False}, "approval": "auto", "lang": "ta-IN"}).json()
    assert s["switches"]["chat"] is False and s["approval"] == "auto" and s["lang"] == "ta-IN"
    r = client.post("/rji/chat", headers=riya, json={"text": "hi"})
    assert r.status_code == 403 and "off in your RAJI settings" in r.json()["detail"]
    assert r.headers["X-Raji-Switch"] == "chat"                                                         # the app offers this one switch in one tap, then goes on
    assert client.put("/rji/settings", headers=riya, json={"switches": {"nothing": True}}).status_code == 422
    client.put("/rji/settings", headers=riya, json={"switches": {"chat": True}})
    client.put("/rji/settings", headers=riya, json={"switches": {"background": True}})
    client.post("/rji/pause", headers=riya, json={"on": True})
    assert client.post("/rji/chat", headers=riya, json={"text": "hello"}).status_code == 200          # chat is low risk: a pause doesn't stop it
    from app.rji_ai import gate
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        with pytest.raises(Exception) as e: gate(db, u, "comments")                                   # two switches of the person stop comments: both are named, one yes is enough
        assert e.value.status_code == 403 and e.value.headers["X-Raji-Switch"] == "autoComments,social"
        with pytest.raises(Exception) as e: gate(db, u, "automations")                                # medium risk: paused
        assert "paused" in str(e.value.detail) and "RAJI settings" in str(e.value.detail)              # says where to start them again
        assert "X-Raji-Switch" not in (e.value.headers or {})                                         # a pause is not a switch: nothing to offer
    r = client.post("/rji/stop", headers=riya).json()
    assert r["stopped"] and r["paused"]
    s = client.get("/rji/settings", headers=riya).json()
    assert s["paused"] and s["switches"]["autoPost"] is False and s["switches"]["chat"] is True       # chat stays so the person can ask what happened
    acts = client.get("/rji/activity", headers=riya).json()["items"]
    assert any(a["action"] == "rji.stop_all" for a in acts)


def test_the_ai_emergency_stop_and_the_persons_ai_switch_stop_rji(client, riya, admin, on, no_model):
    on()
    client.put("/me/ai", headers=riya, json={"on": False})
    r = client.post("/rji/chat", headers=riya, json={"text": "hi"})
    assert r.status_code == 403 and r.headers["X-Raji-Switch"] == "all"                                # the person's one switch for all of it
    client.put("/me/ai", headers=riya, json={"on": True})
    with SessionLocal() as db:
        db.merge(M.KV(ns="kill", key="ai_generation", value={"on": True})); db.commit()
    try:
        r = client.post("/rji/chat", headers=riya, json={"text": "hi"})
        assert r.status_code == 503 and "X-Raji-Switch" not in r.headers                              # the admin's stop: the person can't turn that on
    finally:
        with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "kill", M.KV.key == "ai_generation").delete(); db.commit()
    assert client.post("/rji/chat", headers=riya, json={"text": "hi"}).status_code == 200


def test_an_answer_names_only_switches_the_person_has():
    """The app turns on what the answer names (X-Raji-Switch): a name the settings page doesn't have would be a button that does nothing."""
    import pathlib, re
    from app.rji_ai import GUARD, USER_SWITCHES
    named = {n for f in (pathlib.Path(__file__).parents[1] / "app").glob("*.py") for n in re.findall(r'switch_off\("([^"]+)"', f.read_text(encoding="utf-8"))}
    assert {"all", "chat", "microphone", "pictures", "sites"} <= named and named - {"all"} <= set(USER_SWITCHES) and set(GUARD) <= set(USER_SWITCHES)


def test_daily_limit_and_admin_per_person_limit(client, riya, admin, on, no_model):
    on()
    assert client.put("/admin/rji/users/usr_riya", headers=admin, json={"limits": {"chat": 2}}).json()["limits"] == {"chat": 2}
    assert client.post("/rji/chat", headers=riya, json={"text": "a"}).status_code == 200
    assert client.post("/rji/chat", headers=riya, json={"text": "b"}).status_code == 200
    r = client.post("/rji/chat", headers=riya, json={"text": "c"})
    assert r.status_code == 429 and "limit" in r.json()["detail"]
    assert client.get("/rji/status", headers=riya).json()["features"]["chat"] == {"name": "AI chat", "risk": "low", "value": 2, "used": 2, "engineOn": True}
    assert client.put("/admin/rji/users/usr_riya", headers=admin, json={"off": ["chat"]}).status_code == 409        # lifetime-free core
    client.put("/admin/rji/users/usr_riya", headers=admin, json={"off": ["avatarVideo"], "suspended": True})
    assert client.post("/rji/chat", headers=riya, json={"text": "c"}).status_code == 403
    client.put("/admin/rji/users/usr_riya", headers=admin, json={"suspended": False})
    assert client.get("/admin/rji/users/usr_riya", headers=admin).json()["admin"]["off"] == ["avatarVideo"]
    assert client.get("/admin/rji/users/usr_riya", headers=riya).status_code == 403


def test_entitlements_by_tier_and_the_locked_free_core(client, riya, admin, on):
    on()
    e = client.get("/admin/rji/entitlements", headers=admin).json()
    assert e["values"]["chat"] == {"free": 100, "plus": 500, "pro": 2000, "business": 10000, "enterprise": 100000} and e["catalogue"]["chat"]["lockedFree"]
    assert client.put("/admin/rji/entitlements", headers=admin, json={"chat": {"free": "off"}}).status_code == 409
    assert client.put("/admin/rji/entitlements", headers=admin, json={"chat": {"free": 7.5}}).status_code == 422
    v = client.put("/admin/rji/entitlements", headers=admin, json={"chat": {"free": 40}, "voiceClone": {"free": "basic"}}).json()
    assert v["chat"]["free"] == 40 and v["voiceClone"]["free"] == "basic"
    st = client.get("/rji/status", headers=riya).json()["features"]
    assert st["chat"]["value"] == 40 and st["voiceClone"]["value"] == "basic" and st["adSpend"]["value"] == "off"
    client.put("/rji/settings", headers=riya, json={"switches": {"ads": True}})
    from app.rji_ai import gate
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        with pytest.raises(Exception) as e: gate(db, u, "adSpend", confirm=True)
        assert "not in your RAJI plan" in str(e.value.detail)


def test_separate_rji_plan_trial_paid_period_bundle_and_admin_grant(client, riya, admin, on):
    on()
    p = client.get("/rji/plans", headers=riya).json()
    assert p["mine"]["tier"] == "free" and p["renewsItself"] is False and [t["tier"] for t in p["tiers"]] == ["free", "plus", "pro", "business"]
    assert next(t for t in p["tiers"] if t["tier"] == "plus")["month"] == 19900
    # admin prices
    assert client.put("/admin/rji/plans", headers=admin, json={"free": {"blurb": "Basic chat"}}).status_code == 200      # Free is edited like the others (owner 13 Dec); pricing it is covered in test_rji_rows
    assert client.put("/admin/rji/plans", headers=admin, json={"plus": {"month": 14900, "trialDays": 3}}).json()["plus"]["month"] == 14900
    assert client.put("/admin/rji/plans", headers=riya, json={"plus": {"month": 1}}).status_code == 403
    # trial, once
    t = client.post("/rji/trial", headers=riya, json={"tier": "plus"}).json()
    assert t["tier"] == "plus" and t["paid"]["source"] == "trial"
    assert client.post("/rji/trial", headers=riya, json={"tier": "plus"}).status_code == 409
    assert client.get("/rji/status", headers=riya).json()["features"]["chat"]["value"] == 500
    # a paid order of kind "rji" through the one paid path
    from app.routes_money import mark_paid
    from app.rji_plans import current
    with SessionLocal() as db:
        o = M.Order(user_id="usr_riya", kind="rji", ref_id="pro:month", amount=49900, currency="INR", provider="sandbox", status="created", note="")
        db.add(o); db.commit(); oid = o.id
        mark_paid(db, oid, "sandbox"); db.commit()
        mark_paid(db, oid, "sandbox"); db.commit()                                                 # the webhook again: no second period
        u = db.get(M.User, "usr_riya"); s = current(db, "usr_riya")
        assert s.tier == "pro" and s.source == "paid" and s.ends_at - s.starts_at == 30 * 86_400_000
        assert db.query(M.Order).get(oid).status == "paid"
    assert client.get("/rji/status", headers=riya).json()["tier"] == "pro"
    assert client.post("/rji/cancel", headers=riya).json()["cancelled"] is True
    assert client.get("/rji/status", headers=riya).json()["tier"] == "pro"                           # paid time is kept until its end date; nothing renews by itself
    with SessionLocal() as db:
        from app.rji_plans import on_money_back
        assert on_money_back(db, db.get(M.Order, oid)) == 1; db.commit()                               # the money went back: the period ends
    assert client.get("/rji/status", headers=riya).json()["tier"] == "plus"                          # the trial still runs
    # a LoopVib plan may bundle a tier
    with SessionLocal() as db:
        from app.kvutil import kv_put
        kv_put(db, "plan_features", "plan_x", {"keys": ["rji:business"]})
        db.add(M.Subscription(user_id="usr_riya", plan_id="plan_x", status="active", renews_at=M.now_ms() + 86_400_000, order_id="o")); db.commit()
    assert client.get("/rji/status", headers=riya).json()["tier"] == "business"
    # an admin grant for a time, then clears
    client.put("/admin/rji/users/usr_riya", headers=admin, json={"tier": "enterprise", "until": M.now_ms() + 3600_000})
    assert client.get("/rji/status", headers=riya).json()["tier"] == "enterprise"
    client.put("/admin/rji/users/usr_riya", headers=admin, json={"clearTier": True})
    assert client.get("/rji/status", headers=riya).json()["tier"] == "business"
    ov = client.get("/admin/rji/overview", headers=admin).json()
    assert ov["on"] and ov["people"]["paidByTier"]["plus"] == 1 and "plans" in ov


def test_subscribe_asks_the_money_engine(client, riya, on):
    on()
    r = client.post("/rji/subscribe", headers=riya, json={"tier": "plus", "period": "month"})
    assert r.status_code in (409, 503, 404, 403) and r.status_code != 200      # no provider configured in tests: the money engine's own refusal, nothing written
    assert client.post("/rji/subscribe", headers=riya, json={"tier": "free"}).status_code == 409      # Free has no price by default: nothing to buy


def test_models_admin_and_health(client, admin, on, monkeypatch):
    on()
    c = client.get("/admin/rji/models", headers=admin).json()
    assert c["serverOn"] and c["externalOn"] is False and c["serverPerDay"]["free"] == 30
    c = client.put("/admin/rji/models", headers=admin, json={"serverModel": "qwen2.5:1.5b-instruct", "serverPerDay": {"free": 10}}).json()
    assert c["serverPerDay"]["free"] == 10 and c["serverPerDay"]["plus"] == 300 and c["externalOn"] is False
    assert client.put("/admin/rji/models", headers=admin, json={"externalOn": True}).status_code == 409      # the paid-AI lock is closed: a clear no, nothing saved
    assert client.put("/admin/rji/models", headers=admin, json={"serverUrl": "ftp://x"}).status_code == 422
    assert client.put("/admin/rji/models", headers=admin, json={"serverPerDay": {"gold": 1}}).status_code == 422
    import httpx
    class R:
        status_code = 200
        def json(self): return {"models": [{"name": "qwen2.5:1.5b-instruct"}]}
    monkeypatch.setattr(httpx, "get", lambda *a, **k: R())
    h = client.get("/admin/rji/models/health", headers=admin).json()
    assert h["reachable"] and h["hasModel"] and h["external"]["on"] is False


def test_server_model_answers_and_the_quota(client, riya, admin, on, monkeypatch):
    on()
    from app import rji_models
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: "Vanakkam! " + msgs[-1]["text"][:10])
    client.put("/admin/rji/models", headers=admin, json={"serverPerDay": {"free": 1}})
    r = client.post("/rji/chat", headers=riya, json={"text": "Vanakkam RAJI"}).json()["reply"]
    assert r["source"] == "server" and r["model"].startswith("qwen") and r["text"].startswith("Vanakkam!")
    r = client.post("/rji/chat", headers=riya, json={"text": "innoru"}).json()["reply"]
    assert r["intent"] == "nomodel"                                                                 # the Free server quota for today is used


def test_switch_rows_exist_for_rji(client, admin):
    keys = {r["key"] for r in client.get("/admin/features/registry", headers=admin).json()}
    assert {"rji", *ENGINES} <= keys


def test_account_erasure_takes_rji_data_and_keeps_the_plan_record(client, riya, admin, on, no_model):
    on()
    from app import erase_extra
    from sqlalchemy import select
    from app.rji_plans import RjiSub
    cid = client.post("/rji/chat", headers=riya, json={"text": "remember shop closes on Sunday"}).json()["conversationId"]
    client.put("/rji/settings", headers=riya, json={"switches": {"voice": True}})
    uid = client.get("/me", headers=riya).json()["id"]
    assert client.post("/rji/trial", headers=riya, json={"tier": "plus"}).status_code == 200
    with SessionLocal() as db:
        assert db.get(M.KV, ("rji", f"conv:{cid}")) and db.get(M.KV, ("rji", f"settings:{uid}")) and db.get(M.KV, ("rji", f"memory:{uid}"))
        assert erase_extra.run(db, uid) == []
        db.commit()
        gone = [k for k in db.scalars(select(M.KV.key).where(M.KV.ns == "rji")) if uid in k.split(":") or k == f"conv:{cid}"]
        assert gone == []
        assert len(db.scalars(select(RjiSub).where(RjiSub.user_id == uid)).all()) == 1      # the plan period stays: a money record, like orders


def test_take_me_there_is_a_link_by_rule_and_sos_still_comes_first(client, riya, on, no_model):
    from app.rji_chat import take_me
    assert take_me("search for chai recipes")["params"] == {"q": "chai recipes"} and take_me("biryani dhundo")["params"] == {"q": "biryani"}
    assert take_me("open my trips")["route"] == "Trips" and take_me("ads manager kholo")["route"] == "Business" and take_me("take me to the trip planner")["route"] == "TripPlanner"
    assert take_me("open maps") is None and take_me("what is the weather") is None and take_me("find") is None      # not a screen of the app: left to the phone action or the model
    on(); r = client.post("/rji/chat", headers=riya, json={"text": "find chai shops"}).json()["reply"]
    assert r["intent"] == "navigate" and r["source"] == "rules" and r["actions"] == [{"label": "Search “chai shops”", "route": "Search", "params": {"q": "chai shops"}}]
    r = client.post("/rji/chat", headers=riya, json={"text": "show my earnings"}).json()["reply"]; assert r["actions"][0]["route"] == "Earnings"


def test_loopvib_names_open_the_same_pages_while_their_switch_is_on(client, riya, on, no_model):
    from app import plain_names
    from app.rji_chat import OWN_PAGE, take_me_own
    W = {i: x["name"] for i, x in plain_names.OWN.items()}; assert set(OWN_PAGE) <= set(W)
    assert [take_me_own(t, W)["route"] for t in ("open Talks", "open my 24", "show me my picks", "go to hellos", "take me to find", "open Watch!")] == ["Chats", "Home", "Profile", "Chats", "Explore", "Motion"]
    assert take_me_own("open cheer", W) is None and take_me_own("talks", W) is None and take_me_own("open baatein", {**W, "talks": "Baatein"})["label"] == "Open Baatein"
    on(); ask = lambda: client.post("/rji/chat", headers=riya, json={"text": "open talks"}).json()["reply"]      # noqa: E731
    assert not any(x.get("route") == "Chats" for x in ask()["actions"])      # ownNames OFF
    on("ownNames", "skyline"); assert ask()["actions"][0]["route"] == "Chats"


def test_conversations_search_pin_rename_archive(client, riya, on, no_model):
    on()
    a = client.post("/rji/chat", headers=riya, json={"text": "remember the tailor is near the temple"}).json()["conversationId"]
    b = client.post("/rji/chat", headers=riya, json={"text": "remind me to pay rent at 9 am"}).json()["conversationId"]
    L = lambda **q: [x["id"] for x in client.get("/rji/conversations", headers=riya, params=q).json()["items"]]      # noqa: E731
    assert L(q="tailor") == [a] and a in L() and b in L()
    assert client.patch(f"/rji/conversations/{a}", headers=riya, json={"pinned": True, "title": "Tailor"}).json()["title"] == "Tailor"
    assert L()[0] == a
    client.patch(f"/rji/conversations/{b}", headers=riya, json={"archived": True})
    assert b not in L() and L(archived=True) == [b]
    assert client.patch(f"/rji/conversations/{a}", headers=login(client, "u1@demo.vibeloop.app"), json={"pinned": False}).status_code == 404     # not mine
    client.delete("/rji/conversations", headers=riya)


def test_the_admin_overview_shows_the_switches_as_they_are_now(client, admin):
    """It read the built-in defaults, so it said Off while RAJI was on for everyone."""
    b = (client.get("/admin/config/layers", headers=admin).json()["layers"].get("base")) or {}; was = dict(b.get("features") or {})
    try:
        assert client.put("/admin/config/base", headers=admin, json={**b, "features": {**was, "rji": True, "rjiChat": True}}).status_code == 200
        ov = client.get("/admin/rji/overview", headers=admin).json(); assert ov["on"] is True and ov["engines"]["rjiChat"] is True and ov["engines"]["rjiVoice"] is False
    finally: client.put("/admin/config/base", headers=admin, json={**b, "features": {**was, "rji": False, "rjiChat": False}})


def test_raji_on_the_web_needs_the_admin_and_the_person(client, riya, on):
    def web(d):      # wherever the app's config sits in this answer
        if isinstance(d, dict): return d["rajiWeb"] if isinstance(d.get("rajiWeb"), dict) else next((x for x in map(web, d.values()) if x), None)
    from app.config_resolver import BASE
    was = dict(BASE["features"])
    try:
        BASE["features"].update(rji=True, rajiWeb=False); assert web(client.get("/app-config", headers=riya).json()) == {"admin": False, "mine": False}
        BASE["features"].update(rajiWeb=True); assert web(client.get("/app-config", headers=riya).json()) == {"admin": True, "mine": True}
        assert client.put("/rji/settings", headers=riya, json={"switches": {"web": False}}).status_code == 200
        assert web(client.get("/app-config", headers=riya).json()) == {"admin": True, "mine": False}
        client.put("/rji/settings", headers=riya, json={"switches": {"web": True}})
    finally: BASE["features"].clear(); BASE["features"].update(was)


def test_memory_edit_kinds_secrets_and_used_in_the_answer(client, riya, u1, on, monkeypatch):
    on()
    from app import rji_models
    seen = []
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: seen.append(msgs) or "ok")
    it = client.post("/rji/memory", headers=riya, json={"text": "I like short answers", "kind": "writing"}).json(); assert it["kind"] == "writing"
    got = client.patch(f"/rji/memory/{it['id']}", headers=riya, json={"text": "I like very short answers", "kind": "preference"}).json()["items"][0]
    assert got["text"] == "I like very short answers" and got["kind"] == "preference"
    assert client.patch(f"/rji/memory/{it['id']}", headers=u1, json={"text": "changed by another person"}).status_code == 404
    for bad in ("my password is hunter22", "ATM PIN 4321", "card 4111 1111 1111 1111", "OTP 889900"):
        assert client.post("/rji/memory", headers=riya, json={"text": bad}).status_code == 422, bad
        assert client.patch(f"/rji/memory/{it['id']}", headers=riya, json={"text": bad}).status_code == 422, bad
    assert client.post("/rji/memory", headers=riya, json={"text": "My pin code is 600001"}).status_code == 200      # a place, not a secret
    r = client.post("/rji/chat", headers=riya, json={"text": "remember my password is hunter22"}).json()["reply"]; assert "did not keep" in r["text"]
    cid = client.post("/rji/chat", headers=riya, json={"text": "tell me about tea"}).json()["conversationId"]
    assert "very short answers" in seen[-1][0]["text"]
    assert client.patch(f"/rji/conversations/{cid}", headers=riya, json={"noMemory": True}).json()["noMemory"] is True
    client.post("/rji/chat", headers=riya, json={"text": "tell me about coffee", "conversationId": cid}); assert "very short" not in seen[-1][0]["text"]
    r = client.post("/rji/chat", headers=riya, json={"text": "remember I drink tea", "conversationId": cid}).json()["reply"]; assert "Memory is off" in r["text"]
    client.delete("/rji/memory", headers=riya); client.delete("/rji/conversations", headers=riya)


def test_temporary_chat_keeps_nothing_and_redo_replaces_the_last_pair(client, riya, on, monkeypatch):
    on()
    from app import rji_models
    seen = []
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: seen.append(msgs) or f"answer {len(seen)}")
    client.delete("/rji/conversations", headers=riya); client.delete("/rji/memory", headers=riya); client.post("/rji/memory", headers=riya, json={"text": "I live in Madurai"})
    r = client.post("/rji/chat", headers=riya, json={"text": "and in winter?", "temporary": True, "turns": [{"from": "user", "text": "tell me about mangoes"}, {"from": "rji", "text": "They are sweet"}]}).json()
    assert r["stored"] is False and r["conversationId"] is None and "mangoes" in str(seen[-1]) and "Madurai" not in str(seen[-1])
    r = client.post("/rji/chat", headers=riya, json={"text": "remember I am away", "temporary": True}).json()["reply"]; assert "Memory is off" in r["text"]
    assert client.get("/rji/conversations", headers=riya).json()["items"] == [] and len(client.get("/rji/memory", headers=riya).json()["items"]) == 1
    cid = client.post("/rji/chat", headers=riya, json={"text": "tell me about tea"}).json()["conversationId"]
    assert client.post("/rji/chat", headers=riya, json={"text": "hi there", "temporary": True, "conversationId": cid}).status_code == 422
    client.post("/rji/chat", headers=riya, json={"text": "tell me about coffee", "conversationId": cid, "redo": True})
    ms = client.get(f"/rji/conversations/{cid}", headers=riya).json()["messages"]; assert [m["text"] for m in ms if m["from"] == "user"] == ["tell me about coffee"] and len(ms) == 2
    client.delete("/rji/memory", headers=riya); client.delete("/rji/conversations", headers=riya)


def test_memory_is_forgotten_after_the_persons_own_limit_and_247_is_saved(client, riya, on):
    on()
    from app import models as M
    from app.db import SessionLocal
    from app.rji_chat import forget_old
    it = client.post("/rji/memory", headers=riya, json={"text": "old thing"}).json()
    s = client.put("/rji/settings", headers=riya, json={"memoryDays": 30, "voice247": True}).json(); assert s["memoryDays"] == 30 and s["voice247"] is True
    assert client.get("/rji/settings", headers=riya).json()["voice247"] is True
    with SessionLocal() as db:
        row = next(r for r in db.query(M.KV).filter(M.KV.ns == "rji", M.KV.key.like("memory:%")) if it["id"] in str(r.value))
        row.value = {"items": [{**x, "at": x["at"] - 31 * 86_400_000} for x in row.value["items"]]}; db.commit(); key = row.key
    assert client.get("/rji/memory", headers=riya).json()["items"] == []
    with SessionLocal() as db:
        assert forget_old(db) >= 1 and db.get(M.KV, ("rji", key)).value["items"] == []
    assert client.put("/rji/settings", headers=riya, json={"memoryDays": 7}).status_code == 422
    client.put("/rji/settings", headers=riya, json={"memoryDays": 0, "voice247": False})


def test_talk_with_raji_needs_the_admin_and_the_persons_voice_switch(client, riya, on, no_model):
    on(); b = {"text": "remind me to call Ravi at 3 pm", "talk": True, "temporary": True}
    assert client.post("/rji/chat", headers=riya, json=b).status_code == 404      # its own switch is OFF
    on("rajiTalk"); r = client.post("/rji/chat", headers=riya, json=b); assert r.status_code == 200 and r.json()["stored"] is False
    client.put("/rji/settings", headers=riya, json={"switches": {"voice": False}}); assert client.post("/rji/chat", headers=riya, json=b).status_code == 403
    client.put("/rji/settings", headers=riya, json={"switches": {"voice": True}})


def test_chat_says_so_when_reminders_are_switched_off(client, riya, on, no_model, monkeypatch):
    """Found by the virtual testers, 16 Dec: with only the scheduling switch off, asking for a reminder answered the whole message with "Not available"."""
    on(); monkeypatch.setitem(BASE["features"], "rjiScheduling", False)
    r = client.post("/rji/chat", headers=riya, json={"text": "remind me to call Ravi at 3 pm"})
    assert r.status_code == 200 and "switched off" in r.json()["reply"]["text"], r.text

def test_the_chat_does_sums_and_says_what_it_can_do_without_a_model(client, riya, on, no_model):
    on(); say = lambda t: client.post("/rji/chat", json={"text": t}, headers=riya).json()["reply"]
    r = say("What is 18% GST on 2500?"); assert r["intent"] == "sum" and r["text"] == "18% on ₹2,500 is ₹450. With it, the total is ₹2,950."
    assert say("What can you do for me?")["intent"] == "about"
    r = say("my otp is 482913"); assert "482913" not in r["text"] and "I hid what you typed" in r["text"]


def test_a_persons_own_limit_wins_over_the_plan(client, riya, admin, on, no_model):
    """A number for one person was ignored when the plan had a word (no number a day). It also wins over the plan's number; only "off" in the plan stays off."""
    from app.db import SessionLocal
    from app.rji_ai import value_for
    from app import models as M
    on(); plan = lambda v: client.put("/admin/rji/entitlements", headers=admin, json={"chat": {"free": v}}).status_code  # noqa: E731
    def value(fid):
        with SessionLocal() as db: return value_for(db, db.get(M.User, "usr_riya"), fid)[1]
    assert client.put("/admin/rji/users/usr_riya", headers=admin, json={"limits": {"chat": 1, "autoSend": 3, "voiceClone": 5}}).status_code == 200
    assert plan("advanced") == 200 and value("chat") == 1
    assert client.post("/rji/chat", headers=riya, json={"text": "a"}).status_code == 200 and client.post("/rji/chat", headers=riya, json={"text": "b"}).status_code == 429
    client.put("/admin/rji/users/usr_riya", headers=admin, json={"limits": {"chat": 60}}); assert plan(40) == 200 and value("chat") == 60
    client.put("/admin/rji/entitlements", headers=admin, json={"voiceClone": {"free": "off"}}); client.put("/admin/rji/users/usr_riya", headers=admin, json={"limits": {"voiceClone": 5}}); assert value("voiceClone") == "off"


def test_a_limit_for_one_person_does_not_open_sending_everywhere(client, riya, admin, on):
    """The plan's "basic" for sending by itself means: only in the chats this person picked. A number a day changes how often, not where."""
    from app.db import SessionLocal
    from app.rji_auto import may_self_send
    from app import models as M
    on(); client.put("/admin/rji/entitlements", headers=admin, json={"autoSend": {"free": "basic"}}); client.put("/admin/rji/users/usr_riya", headers=admin, json={"limits": {"autoSend": 9}})
    with SessionLocal() as db: assert may_self_send(db, db.get(M.User, "usr_riya"), "auto", "not_picked") is False
