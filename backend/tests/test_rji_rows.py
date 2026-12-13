"""R192 audit rows 11, 16, 17: team seats, Learning, admin Insights. All OFF by default; counts only; a seat needs the member's own yes."""
import datetime as dt
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(off=()):
        for k in ("rji", "rjiTeam", "rjiInsights", *ENGINES): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on

def _tier(uid, tier):
    with SessionLocal() as db: db.merge(M.KV(ns="rji", key=f"admin:{uid}", value={"tier": tier})); db.commit()

def _login(client, email):
    from tests.conftest import login
    return login(client, email)


def test_team_off_by_default(client, riya):
    assert BASE["features"]["rjiTeam"] is False and BASE["features"]["rjiInsights"] is False
    assert client.get("/rji/team", headers=riya).status_code == 404

def test_team_seat_needs_acceptance_and_lifts_tier(client, riya, on):
    on(); kabir = _login(client, "u2@demo.vibeloop.app")
    assert client.post("/rji/team/invite", json={"handle": "kabir.frames"}, headers=riya).status_code == 403      # free plan: no seats
    _tier("usr_riya", "business")
    t = client.get("/rji/team", headers=riya).json(); assert t["seats"] == 5 and t["used"] == 0
    assert client.post("/rji/team/invite", json={"handle": "@kabir.frames"}, headers=riya).status_code == 200
    assert client.post("/rji/team/invite", json={"handle": "kabir.frames"}, headers=riya).status_code == 409
    assert client.post("/rji/team/invite", json={"handle": "riya.makes"}, headers=riya).status_code == 404        # not yourself
    assert client.get("/rji/status", headers=kabir).json()["tier"] == "free"                                     # invited is not seated
    k = client.get("/rji/team", headers=kabir).json(); assert [i["id"] for i in k["invites"]] == ["usr_riya"] and k["memberOf"] is None
    assert client.post("/rji/team/accept", json={"ownerId": "u3"}, headers=kabir).status_code == 404
    assert client.post("/rji/team/accept", json={"ownerId": "usr_riya"}, headers=kabir).json()["tier"] == "business"
    st = client.get("/rji/status", headers=kabir).json(); assert st["tier"] == "business", (st["on"], st.get("plan"), client.get("/rji/team", headers=kabir).json())
    k = client.get("/rji/team", headers=kabir).json(); assert k["memberOf"]["active"] is True and k["seats"] == 0   # a seat does not give seats
    assert client.post("/rji/team/invite", json={"handle": "meera.learns"}, headers=kabir).status_code == 403
    _tier("usr_riya", "pro")                                                                                     # the owner's plan loses its seats
    assert client.get("/rji/status", headers=kabir).json()["tier"] == "free"
    _tier("usr_riya", "business"); assert client.get("/rji/status", headers=kabir).json()["tier"] == "business"
    on(off=("rjiTeam",)); assert client.get("/rji/status", headers=kabir).json()["tier"] == "free"                # switch off: no seat
    assert client.post("/rji/team/leave", headers=kabir).status_code == 200                                      # leaving always works
    on(); assert client.get("/rji/team", headers=riya).json()["used"] == 0

def test_team_seat_limit_and_remove(client, riya, on):
    on(); _tier("usr_riya", "business")
    with SessionLocal() as db: db.merge(M.KV(ns="rji", key="entitlements", value={"team": {"business": 1}})); db.commit()
    assert client.post("/rji/team/invite", json={"handle": "kabir.frames"}, headers=riya).status_code == 200
    assert client.post("/rji/team/invite", json={"handle": "meera.learns"}, headers=riya).status_code == 409
    gone = client.delete("/rji/team/members/u2", headers=riya); assert gone.status_code == 200
    gone = client.delete("/rji/team/members/u2", headers=riya); assert gone.status_code == 404
    kabir = _login(client, "u2@demo.vibeloop.app")
    assert client.get("/rji/team", headers=kabir).json()["invites"] == []
    assert client.post("/rji/team/accept", json={"ownerId": "usr_riya"}, headers=kabir).status_code == 404


def test_learning_lessons_follow_switches_and_own_counts(client, riya, admin, on):
    on(off=("rjiLearning",)); assert client.get("/rji/learning", headers=riya).status_code == 404
    on(off=("rjiPhone",))
    r = client.get("/rji/learning", headers=riya).json(); ids = [x["id"] for x in r["lessons"]]
    assert "chat" in ids and "stop" in ids and "phone" not in ids and r["doneCount"] == 0
    assert client.post("/rji/learning/nope/done", headers=riya).status_code == 404
    assert client.post("/rji/learning/chat/done", headers=riya).status_code == 200
    with SessionLocal() as db:
        db.merge(M.KV(ns="rji", key=f"use:usr_riya:{dt.datetime.now(dt.timezone.utc).date().isoformat()}", value={"chat": 4, "shield": 1})); db.commit()
    r = client.get("/rji/learning", headers=riya).json()
    assert r["doneCount"] == 1 and r["aboutYou"]["usedThisWeek"][0] == {"feature": "chat", "name": r["aboutYou"]["usedThisWeek"][0]["name"], "times": 4}
    s = client.get("/rji/settings", headers=riya).json(); sw = dict((s.get("settings") or s)["switches"]); sw["memory"] = False
    assert client.put("/rji/settings", json={"switches": sw}, headers=riya).status_code == 200
    assert client.get("/rji/learning", headers=riya).json()["aboutYou"] is None                                   # memory off: nothing about you
    gone = client.delete("/rji/learning", headers=riya); assert gone.status_code == 200
    assert client.get("/rji/learning", headers=riya).json()["doneCount"] == 0
    assert client.put("/admin/rji/learning", json={"items": [{"id": "a", "title": "T", "body": "B", "route": "Nowhere"}]}, headers=admin).status_code == 422
    assert client.put("/admin/rji/learning", json={"items": [{"id": "a", "title": "T", "body": "B", "route": "RjiAi", "needs": "noSuchSwitch"}]}, headers=admin).status_code == 422
    assert client.put("/admin/rji/learning", json={"items": [{"id": "a", "title": "T", "body": "B", "route": "RjiAi"}]}, headers=admin).status_code == 200
    assert [x["id"] for x in client.get("/rji/learning", headers=riya).json()["lessons"]] == ["a"]
    assert client.get("/admin/rji/learning", headers=riya).status_code in (401, 403)


def test_insights_counts_dropoff_and_small_groups(client, riya, admin, on, monkeypatch):
    on(off=("rjiInsights",)); assert client.get("/admin/rji/insights", headers=admin).status_code == 404
    on(); assert client.get("/admin/rji/insights", headers=riya).status_code in (401, 403)
    today = dt.datetime.now(dt.timezone.utc).date()
    with SessionLocal() as db:
        for i in range(6): db.merge(M.KV(ns="rji", key=f"use:p{i}:{(today - dt.timedelta(days=8)).isoformat()}", value={"shield": 2}))   # six people before
        db.merge(M.KV(ns="rji", key=f"use:p0:{today.isoformat()}", value={"shield": 1, "chat": 3}))                                   # one of them now
        db.commit()
    r = client.get("/admin/rji/insights?days=7", headers=admin).json()
    sh = next(f for f in r["features"] if f["feature"] == "shield")
    assert (sh["people"], sh["peopleBefore"], sh["droppedOff"], sh["dropOffPct"]) == (1, 6, 5, 83)
    assert r["segments"]["active"] == 1 and r["segments"]["lapsed"] == 5 and r["segments"]["byTier"] == []         # under 5: no tier split
    assert any(x["rule"] == "drop-off" for x in r["improve"]) and r["source"] == "rules" and "written" not in r
    assert all(x["key"] == "other" or x["count"] >= 5 for x in r["content"]["byLanguage"] + r["content"]["byState"])
    from app import rji_models
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: None)
    w = client.get("/admin/rji/insights?write=1", headers=admin).json()["written"]; assert w["source"] == "none" and w["text"] is None
    seen = {}
    monkeypatch.setattr(rji_models, "generate", lambda db, u, tier, msgs, prefer="auto": seen.update(m=msgs) or {"text": "Do X.", "model": "stub"})
    w = client.get("/admin/rji/insights?write=1", headers=admin).json()["written"]; assert w == {"text": "Do X.", "model": "stub", "source": "model"}
    assert "p0" not in seen["m"][1]["text"] and "usr_" not in seen["m"][1]["text"]                                   # the model sees totals only


def test_free_plan_is_the_admins_choice_and_staff_never_pay(client, riya, admin, on):
    """Owner 13 Dec (relayed by vibeloop8): no lifetime promise; the admin may price Free or switch it off. Default unchanged: on at ₹0."""
    on()
    p = client.get("/rji/plans", headers=riya).json(); free = next(t for t in p["tiers"] if t["tier"] == "free")
    assert free["name"] == "Free" and free["month"] == 0 and p["needsPlan"] is False and "ifetime" not in str(p) and "orever" not in str(p)
    assert client.get("/rji/memory", headers=riya).status_code == 200
    assert client.post("/rji/memory", json={"text": "shop closes sunday"}, headers=riya).status_code == 200
    assert client.put("/admin/rji/plans", json={"free": {"month": 4900}}, headers=admin).status_code == 200        # priced
    assert client.get("/rji/plans", headers=riya).json()["needsPlan"] is True
    r = client.post("/rji/memory", json={"text": "x"}, headers=riya); assert r.status_code == 402 and "plan" in r.json()["detail"]
    assert client.get("/rji/plans", headers=admin).json()["needsPlan"] is False                                    # staff are not asked to pay
    with SessionLocal() as db:
        from app.rji_plans import RjiSub
        db.add(RjiSub(user_id="usr_riya", tier="free", period="month", source="paid", starts_at=M.now_ms() - 1000, ends_at=M.now_ms() + 86_400_000)); db.commit()
    assert client.post("/rji/memory", json={"text": "y"}, headers=riya).status_code == 200                           # paid for the period
    assert client.put("/admin/rji/plans", json={"free": {"month": 0, "on": False}}, headers=admin).status_code == 200   # switched off
    assert client.post("/rji/memory", json={"text": "z"}, headers=riya).status_code == 200                           # the paid period is honoured
    tiers = [t["tier"] for t in client.get("/rji/plans", headers=admin).json()["tiers"]]; assert "free" not in tiers


def test_voice_note_action_list_keywords_when_no_model(client, riya, on, monkeypatch):
    """Curated 084: OFF by default; with no model the lines are picked by keywords and the answer says so; with a model, the model's list."""
    from app import rji_models
    on(); monkeypatch.setattr(rji_models, "generate", lambda *a, **k: None)
    body = {"kind": "actions", "source": "voiceNote", "text": "Hi Riya. Please send the invoice today. The weather is nice. Kal 10 pieces bhej do. Call the tailor at 5."}
    assert BASE["features"]["rjiVoiceActions"] is False and client.post("/rji/assist", json=body, headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "rjiVoiceActions", True); monkeypatch.setitem(BASE["features"], "rjiAssist", True)
    assert client.post("/rji/assist", json={**body, "kind": "summary"}, headers=riya).status_code == 404          # the button asks for actions only
    r = client.post("/rji/assist", json=body, headers=riya).json()
    assert r["available"] is False and r["items"] == ["Please send the invoice today", "Kal 10 pieces bhej do", "Call the tailor at 5"] and "keywords" in r["foundBy"] and r["text"] is None
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: {"text": "- Send the invoice\n- Call the tailor", "model": "stub"})
    r = client.post("/rji/assist", json=body, headers=riya).json(); assert r["items"] == ["Send the invoice", "Call the tailor"] and r["foundBy"] == "model"


def test_admin_picks_enables_and_disables_local_models(client, admin, on):
    """Owner 13 Dec: the model page picks, enables and disables local models. A disabled model never answers and cannot be picked."""
    from app import rji_models
    on()
    c = client.put("/admin/rji/models", headers=admin, json={"disabledModels": ["qwen2.5:7b", " qwen2.5:7b "]}).json(); assert c["disabledModels"] == ["qwen2.5:7b"]
    assert client.put("/admin/rji/models", headers=admin, json={"serverModel": "qwen2.5:7b"}).status_code == 409
    assert client.put("/admin/rji/models", headers=admin, json={"disabledModels": [], "serverModel": "qwen2.5:7b"}).json()["serverModel"] == "qwen2.5:7b"
    client.put("/admin/rji/models", headers=admin, json={"disabledModels": ["qwen2.5:7b"]})
    with SessionLocal() as db: cfg = rji_models.config(db)
    assert rji_models.server_reply(cfg, [{"from": "user", "text": "hi"}]) is None                                 # disabled: no call, no answer
    assert client.get("/admin/rji/models/health", headers=admin).json()["currentDisabled"] is True


def test_wake_word_needs_the_admin_switch_and_the_persons_own_opt_in(client, riya, on, monkeypatch):
    """Audit row 13: OFF by default twice over (features.rjiWakeWord and the person's own setting); the microphone switch still rules."""
    on()
    assert BASE["features"]["rjiWakeWord"] is False
    w = client.get("/rji/phone/capabilities", headers=riya).json()["wake"]; assert w == {**w, "adminOn": False, "yours": False, "listening": False}
    assert client.put("/rji/settings", json={"wakeWord": True}, headers=riya).status_code == 200
    assert client.get("/rji/phone/capabilities", headers=riya).json()["wake"]["listening"] is False               # the admin's switch is still off
    monkeypatch.setitem(BASE["features"], "rjiWakeWord", True)
    assert client.get("/rji/phone/capabilities", headers=riya).json()["wake"]["listening"] is False               # the microphone switch is off until the person turns it on
    s = client.get("/rji/settings", headers=riya).json(); sw = dict((s.get("settings") or s)["switches"]); sw["microphone"] = True
    assert client.put("/rji/settings", json={"switches": sw}, headers=riya).status_code == 200
    assert client.get("/rji/phone/capabilities", headers=riya).json()["wake"]["listening"] is True
    assert client.put("/rji/settings", json={"wakeWord": False}, headers=riya).status_code == 200
    assert client.get("/rji/phone/capabilities", headers=riya).json()["wake"]["listening"] is False               # the person's own no


def test_no_lifetime_promise_in_any_rji_text_or_saved_plan(client, riya, admin, on):
    """Owner 13 Dec: no "Free Lifetime". None in what RAJI's code, screens or English strings say; an admin can't save one; one saved before the rule is not shown."""
    import json, pathlib, re
    from app import models as M
    from app.db import SessionLocal
    from app.rji_plans import NO_PROMISE, NS
    root = pathlib.Path(__file__).resolve().parents[2]; bad = []
    files = [*root.glob("backend/app/rji_*.py"), *root.glob("mobile/src/screens/Rji*.tsx"), root / "mobile/src/screens/rjiKit.tsx", *root.glob("admin/src/pages/Rji*.tsx")]
    assert len(files) > 20
    for f in files:
        for n, line in enumerate(f.read_text().split("\n"), 1):
            for q in re.findall(r"""(?:"[^"\n]*"|'[^'\n]*'|>[^<{\n]+<)""", line):      # what a person can read: strings and screen text, not code comments
                if NO_PROMISE.search(q) and "NO_PROMISE" not in line: bad.append(f"{f.name}:{n} {q[:60]}")
    for k, v in json.loads((root / "backend/app/i18n_packs/_app_strings.json").read_text()).items():
        if "Rji" in k and NO_PROMISE.search(str(v)): bad.append(f"{k} {v[:60]}")
    assert not bad, bad
    on()
    for body in ({"free": {"name": "Free Lifetime"}}, {"plus": {"blurb": "Yours forever"}}, {"free": {"name": "Life-time Free"}}):
        assert client.put("/admin/rji/plans", headers=admin, json=body).status_code == 400, body
    with SessionLocal() as db: db.merge(M.KV(ns=NS, key="plans", value={"free": {"name": "Free Lifetime", "blurb": "Free for life"}})); db.commit()
    free = next(t for t in client.get("/rji/plans", headers=riya).json()["tiers"] if t["tier"] == "free")
    assert free["name"] == "Free" and not NO_PROMISE.search(json.dumps(client.get("/rji/plans", headers=riya).json()))
    assert not NO_PROMISE.search(json.dumps(client.get("/admin/rji/plans", headers=admin).json()))
