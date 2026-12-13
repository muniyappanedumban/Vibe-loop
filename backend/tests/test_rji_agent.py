"""R192 super agent: one entry, routed inside. Person-only topics always get a real ticket; account questions read only the
asker's own account; a playbook goes out word for word; the reply says honestly whether the team is in its hours. OFF by default;
the person's own switches win over the admin's."""
import pytest
from app.config_resolver import BASE
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config, rji_models
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: None); monkeypatch.setattr(rji_models, "external_reply", lambda db, u, cfg, msgs: None)
    def _on(off=()):
        for k in ("rji", *ENGINES, "rjiSuperAgent"): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on

def _ask(client, h, text, **kw): return client.post("/rji/agent", headers=h, json={"text": text, **kw})


def test_off_by_default_and_without_its_switch(client, riya, on):
    assert _ask(client, riya, "help me please").status_code == 404
    on(off=("rjiSuperAgent",)); assert _ask(client, riya, "help me please").status_code == 404
    on(off=("rjiSupport",)); assert _ask(client, riya, "help me please").status_code == 404


def test_person_only_topic_gets_a_real_ticket_and_an_honest_team_line(client, riya, admin, on):
    on(); cfg = client.get("/admin/rji/agent", headers=admin).json(); assert "payment" in cfg["humanOnly"] and cfg["autoQueue"] is True
    r = _ask(client, riya, "I want a refund of my money"); assert r.status_code == 200, r.text; j = r.json()
    assert j["handledBy"] == "person" and j["kind"] == "ticket" and j["ticket"]["code"] and j["ticket"]["code"] in j["say"]
    assert isinstance(j["team"]["online"], bool) and ("in its hours now" in j["say"]) == j["team"]["online"]
    mine = client.get("/rji/support/account", headers=riya).json(); assert j["ticket"]["code"] in [t["code"] for t in mine["tickets"]]


def test_unknown_question_is_queued_and_autoqueue_off_only_says_so(client, riya, admin, on):
    on(); j = _ask(client, riya, "zzqx plorf wibble").json(); assert j["handledBy"] == "person" and j["ticket"]
    assert client.put("/admin/rji/agent", headers=admin, json={"autoQueue": False}).status_code == 200
    j = _ask(client, riya, "qqzx blarf wobble").json(); assert j["handledBy"] == "person" and j["ticket"] is None and "could not open" in j["say"]


def test_account_question_reads_my_own_account_and_my_switch_wins(client, riya, on):
    on(); j = _ask(client, riya, "what is my plan?").json()
    assert j["handledBy"] == "rji" and j["kind"] == "account" and j["account"]["account"]["handle"] and "your account" in j["account"]["sources"]
    client.put("/rji/settings", headers=riya, json={"switches": {"accountChecks": False}})
    j = _ask(client, riya, "what is my plan?").json(); assert j["kind"] == "answer" and "account" not in j and "off in your RJI AI settings" in j["say"]
    assert client.get("/rji/support/account", headers=riya).status_code == 403
    client.put("/rji/settings", headers=riya, json={"switches": {"support": False}})
    assert _ask(client, riya, "what is my plan?").status_code == 403                 # the person's whole-support OFF wins over the admin's ON


def test_playbook_goes_out_word_for_word_and_admin_input_is_checked(client, riya, admin, on):
    on(); assert client.put("/admin/rji/agent", headers=admin, json={"playbooks": {"nonsense": "x"}}).status_code == 422
    assert client.put("/admin/rji/agent", headers=admin, json={"langs": ["xx"]}).status_code == 422
    r = client.put("/admin/rji/agent", headers=admin, json={"humanOnly": ["payment"], "playbooks": {"login": "Tap Forgot password on the sign-in screen."}, "tone": "friendly", "langs": ["en", "hi"]})
    assert r.status_code == 200 and r.json()["tone"] == "friendly"
    j = _ask(client, riya, "my otp is not coming at login").json()
    assert j["handledBy"] == "rji" and j["kind"] == "playbook" and j["say"] == "Tap Forgot password on the sign-in screen."
    assert client.put("/admin/rji/agent", headers=riya, json={"tone": "short"}).status_code in (401, 403)


def test_voice_goes_through_the_same_desk(client, riya, on, monkeypatch):
    from app import speech
    on(); monkeypatch.setattr(speech, "clip_to_text", lambda db, u, url, lang, max_sec: ("what is my plan", "en"))
    client.put("/rji/settings", headers=riya, json={"switches": {"microphone": False}})
    assert client.post("/rji/agent/voice", headers=riya, json={"url": "/media/a.m4a"}).status_code == 403           # the person's microphone OFF wins
    client.put("/rji/settings", headers=riya, json={"switches": {"microphone": True}})
    r = client.post("/rji/agent/voice", headers=riya, json={"url": "/media/a.m4a"}); assert r.status_code == 200, r.text; j = r.json()
    assert j["heard"] == "what is my plan" and j["kind"] == "account" and j["handledBy"] == "rji" and "speak" in j
    monkeypatch.setattr(speech, "clip_to_text", lambda db, u, url, lang, max_sec: ("", None))
    assert "did not catch" in client.post("/rji/agent/voice", headers=riya, json={"url": "/media/a.m4a"}).json()["say"]
