"""RAJI command 04/21/28: the table of what works in each language, the ticks of people who tried it, and answers only in checked languages."""
from test_rji_ai import no_model, on  # noqa: F401  the same switches and "no model" as RAJI's own tests


def rows(j): return {r["code"]: r for r in j["rows"]}


def test_the_table_says_what_is_there_and_ticks_need_it(client, admin, riya):
    assert client.get("/admin/rji/languages", headers=riya).status_code == 403
    j = client.get("/admin/rji/languages", headers=admin).json(); r = rows(j)
    assert len(r) == 23 and r["sat"]["abilities"]["answers"]["there"] is False and not any(a["checked"] for x in r.values() for a in x["abilities"].values())
    assert r["or"]["abilities"]["listening"] == {"there": False, "what": "whisper doesn't know it", "checked": False}
    assert {e["part"] for e in j["engines"]} == {"listening", "speaking", "translation", "answers"}
    assert client.put("/admin/rji/languages/sat", headers=admin, json={"checked": ["answers"]}).status_code == 409      # what isn't there can't be checked
    assert client.put("/admin/rji/languages/xx", headers=admin, json={"checked": []}).status_code == 404
    assert client.put("/admin/rji/languages/ta", headers=admin, json={"checked": ["magic"]}).status_code == 422
    ta = rows(client.put("/admin/rji/languages/ta", headers=admin, json={"checked": ["answers", "app"]}).json())["ta"]
    assert ta["abilities"]["answers"]["checked"] and ta["by"] and not ta["abilities"]["search"]["checked"]


def test_only_checked_languages_answer_when_the_admin_says_so(client, admin, riya, on, no_model):
    on(); say = lambda lang: client.post("/rji/chat", headers=riya, json={"text": "remind me to call Ravi at 3 pm", "lang": lang}).json()["reply"]["lang"]
    assert say("hi") == "hi" and say("ta") == "ta"      # as before while the switch is off
    client.put("/admin/rji/languages/ta", headers=admin, json={"checked": ["answers"]}); client.put("/admin/rji/languages", headers=admin, json={"onlyChecked": True})
    assert say("hi") == "en" and say("ta") == "ta" and say("en") == "en"
