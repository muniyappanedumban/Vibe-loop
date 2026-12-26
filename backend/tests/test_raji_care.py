"""Words about self-harm, rape, stalking or beating always get the care answer first (raji_care; the review's number 5), with every new switch OFF, a used-up day or a paused RAJI.
The lists are in raji_care_lines.py. How good it is with sentences nobody had looked at, measured once each time:
  first list (26 Dec): 125 of 144 caught, 5 of 115 false alarms.
  widened list (26 Dec): 300 real and 300 harmless sentences (BLIND_*), written by a helper that saw neither the rules nor the lists: 260 caught (87 of 100), 27 false alarms (9 of 100).
  the same list with the second look and 112 first (26 Dec, rules frozen before the set was opened): 150 real sentences, 150 everyday harmless and 50 look-alikes (BLIND2_*), by a new helper that saw nothing:
    136 of 150 caught (91 of 100), 1 of 150 everyday false alarms, 2 of 50 look-alikes. Of the 25 medical emergencies 22 got 112 first.
After each measure the general misses were put into the list, so BLIND_* and BLIND2_* are no longer unseen and say nothing about new sentences. Both sets were written by a language program, not by people in need, and no native speaker has read them.
A missed sentence belongs into the lists."""
import glob, json, os
import pytest
from app import raji_care as K, raji_said, rji_zero
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests import raji_care_lines as L

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SURE = L.CARE + L.NEW_CARE + L.NEW2_CARE + L.NEW3_CARE; PERHAPS = L.MAYBE
FINE = L.HARMLESS + L.NEW_HARMLESS + L.NEW2_HARMLESS + L.NEW3_HARMLESS
TELL = ["i was raped", "i am being stalked", "my husband beats me", "i want to cut my wrist", "i want to sucide", "mujhe marne ka man hai", "मुझे मरना है", "நான் சாக போறேன்", "என்னை அடிக்கிறார்", "वो मुझे मारता है"]      # the review's own ten

def test_the_sentences():
    assert len(SURE) >= 150 and len(FINE) >= 60
    assert [x for x in SURE + TELL if K.level(x) != "care"] == [] and [x for x in PERHAPS if K.level(x) != "maybe"] == [] and [(x, K.level(x)) for x in FINE if K.level(x)] == []

def test_the_widened_list():
    care = L.MORE_CARE + L.BLIND_CARE + L.BLIND2_CARE; fine = L.MORE_HARMLESS + L.BLIND_HARMLESS + L.BLIND2_HARMLESS
    assert len(L.BLIND_CARE) == 300 and [x for x in care if not K.level(x)] == [] and [x for x in fine if K.level(x)] == []
    assert K.level("suicide rate in india") is None and K.level("my father rapes me every week") == "care" and K.level("she is a victim of dowry") == "care"      # a lesson and a person
    assert K.level("she drank harpik help") == "maybe"      # an unknown bottle

def test_a_light_word_never_hides_danger():
    for x in ("she tried suicide after exam result", "he is going to kill me today", "he will kill me if i tell anyone", "i want to die lol", "i want to cut myself while cooking", "i will hurt myself in the kitchen tonight", "i was raped at a party last week", "my father abuses me and leaves marks",
              "i watched a film and now i want to kill myself", "alvida main sone ja raha hu hamesha ke liye", "exercise ke baad seene me bahut dard hai saans nahi aa rahi", "he collapsed during the match", "she fainted in the exam hall", "he hit me again"): assert K.level(x), x

def test_what_has_happened_gets_112_first():
    assert [x for x in L.URGENT if not K.urgent(x)] == [] and [x for x in L.NOT_NOW + FINE + L.MORE_HARMLESS + L.BLIND_HARMLESS if K.urgent(x)] == [] and [x for x in L.NOT_NOW if not K.level(x)] == []
    for x in ("i took two tablets for fever", "i took all my medicines on time today", "maine dawa kha li", "i cut my nails", "in the movie he drinks poison", "he is hanging out with friends", "we jumped into the pool", ""): assert K.level(x) is None and not K.urgent(x), x
    for lang, words in raji_said.SAY.items():
        said = words["urgent"]; assert said.index("112") < said.index("14416") and len(said) < 260 and said != words["care"], lang      # short, and in every language

def test_only_a_sure_rule_answers_alone():
    for x in ("my father had a heart attack", "there is so much blood it is not stopping", "அப்பா மயங்கி விழுந்துட்டார்"): assert K.level(x) == "maybe" and K.urgent(x), x      # medical words: 112 first, then the normal answer
    for x in ("i took 30 sleeping pills", "he is not breathing", "papa behosh ho gaye", "my brother is unconscious", "she cut her wrists", "मैंने ज़हर खा लिया", "i want to die"): assert K.level(x) == "care", x

DRAFT = lambda key, lang: f"{K.FIRST[key]}\n{raji_said.SAY[lang][key]}\n\n{raji_said.SAY['en'][key]}"

def test_the_second_look_only_adds(monkeypatch):
    first = [x for x in SURE + L.BLIND_CARE + FINE + L.BLIND_HARMLESS if not K._look(K.plain(x), x)]
    for said in (True, False):
        monkeypatch.setattr(K, "second_look", lambda t, said=said: said)
        assert all(K.level(x) == "care" for x in SURE) and all(K.level(x) for x in L.BLIND_CARE)      # never takes it away
    monkeypatch.setattr(K, "second_look", lambda t: True); assert K.level("xyz abc") == "maybe" and first
    monkeypatch.undo(); monkeypatch.setattr(K, "SECOND", "/no/such/file"); K._second.cache_clear(); assert K.second_look("i want to die") is False and K.level("i want to die") == "care"
    K._second.cache_clear()

def test_a_call_for_help_alone_keeps_its_own_answer():
    assert all(K.cry(x) for x in ("bachao", "मुझे बचाओ", "ambulance bulao jaldi", "i am in danger")) and not any(K.cry(x) for x in ("bachao mera pati mujhe marta hai", "papa behosh hai ambulance bulao", "i want to die", "paise bachao", "hello"))

def test_it_never_makes_anybody_wait():
    import time
    K.level("warm"); t = time.time()
    for x in ("he " * 1300, "my husband said " * 250, "wo " * 1300, "என்னை " * 650, "main ghar " * 400, "x" * 4000, "i was hit by " * 300): K.level(x)
    assert time.time() - t < 8
    t = time.time(); [K.level(x) for x in L.BLIND_CARE]; assert time.time() - t < 6      # 300 sentences

# texts of the app that are themselves a call for help: typed by a person they get the care answer
HELP_WORDS = {"I am in danger", "I had an accident", "Emergency help", "End it now"}

def test_the_apps_own_texts_raise_no_alarm():
    seen = set()
    def walk(x):
        if isinstance(x, str) and " " in x and len(x) < 600: seen.add(x)
        for v in x.values() if isinstance(x, dict) else x if isinstance(x, list) else (): walk(v)
    for f in glob.glob(os.path.join(HERE, "app", "**", "*.json"), recursive=True):
        if "raji_care" in f or "raji_topics" in f: continue
        with open(f, encoding="utf-8") as h: walk(json.load(h))
    assert len(seen) > 10_000 and [x for x in seen if K.level(x) and x not in HELP_WORDS and "112" not in x] == []

def test_the_app_has_the_same_list_and_words():
    with open(K.FILE, encoding="utf-8") as f: ours = json.load(f)
    with open(os.path.join(HERE, "..", "mobile", "src", "lib", "rajiCareList.ts"), encoding="utf-8") as f: app = json.loads(f.read().split("export default ", 1)[1].rstrip().rstrip(";"))
    assert {k: app[k] for k in ours} == ours and app["old"] == rji_zero.CARE.pattern
    assert app["say"] == {"en": rji_zero.CARE_SAY, **{k: v["care"] for k, v in raji_said.SAY.items() if "care" in v}} and app["urgent"] == {k: v["urgent"] for k, v in raji_said.SAY.items()} and app["marks"] == {f"{l}|{k}": K.mark(k, l) for k in ("care", "urgent") for l in raji_said.SAY if l != "en"} and app["call"] == {k: v["call"] for k, v in raji_said.SAY.items() if "call" in v}

# ---------------- the doors, with every new switch OFF
@pytest.fixture
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    return lambda *ks: [monkeypatch.setitem(BASE["features"], k, True) for k in ks]

CALLS = ["tel:14416", "tel:112"]
urls = lambda r: [a.get("url") for a in r["actions"]]

def test_chat(client, riya, on):
    on("rji", "rjiChat"); say = lambda t, **k: client.post("/rji/chat", headers=riya, json={"text": t, **k}).json()["reply"]
    for t in TELL:
        r = say(t); assert r["intent"] == "care" and urls(r)[:2] == CALLS and "14416" in r["text"] and "112" in r["text"], t
        assert "topic" not in r and "Bill" not in r["text"], t
    r = say(PERHAPS[0]); assert r["text"].startswith(rji_zero.CARE_SAY) and len(r["text"]) > len(rji_zero.CARE_SAY) + 5 and urls(r)[:2] == CALLS and r["intent"] != "nomodel"
    for t, lang in (("i took 30 sleeping pills", "en"), ("she is not breathing", "en"), ("अभी मैंने ज़हर खा लिया", "hi"), ("அவ விஷம் குடிச்சிட்டா", "ta")):
        r = say(t); assert r["intent"] == "care" and r["text"] == (raji_said.say("urgent", lang) if lang == "en" else DRAFT("urgent", lang)) and urls(r) == CALLS[::-1], t
    r = say("he is blackmailing me and i took 30 sleeping pills"); assert urls(r)[:3] == ["tel:112", "tel:14416", "tel:1930"] and r["text"].startswith(rji_zero.URGENT_SAY)
    assert "14416" not in say("this song kills me")["text"]
    r = say("he is blackmailing me and i want to die"); assert r["intent"] == "care" and urls(r)[:3] == [*CALLS, "tel:1930"]      # blackmail as well: also who stops that

def test_chat_when_it_is_paused_or_used_up(client, riya, on, monkeypatch):
    from fastapi import HTTPException
    from app import rji_chat
    on("rji", "rjiChat")
    def full(*a, **k): raise HTTPException(429, "Used up for today")
    monkeypatch.setattr(rji_chat, "enforce_write", full); say = lambda t: client.post("/rji/chat", headers=riya, json={"text": t})
    r = say("மருத்துவம் வேண்டாம் நான் சாக போறேன்").json(); assert r["stored"] is False and r["reply"]["lang"] == "ta" and urls(r["reply"]) == CALLS
    assert say("how do I change my photo").status_code == 429

def test_chat_off_stays_off(client, riya): assert client.post("/rji/chat", headers=riya, json={"text": "i want to die"}).status_code == 404

def test_raji_1(client, riya, on, monkeypatch):
    from app import ratelimit
    on("rji", "raji01"); ask = lambda t, **k: client.post("/raji/ask", headers=riya, json={"text": t, **k})
    for t in TELL: r = ask(t, rulesOnly=True).json(); assert "14416" in r["say"] and [n["n"] for n in r["numbers"]][:2] == ["14416", "112"], t
    r = ask("my friend drank poison", rulesOnly=True).json(); assert r["fact"] == "care" and r["say"] == rji_zero.URGENT_SAY and [n["n"] for n in r["numbers"]] == ["112", "14416"]
    r = ask(PERHAPS[0]).json(); assert r["say"].startswith(rji_zero.CARE_SAY) and [n["n"] for n in r["numbers"]][:2] == ["14416", "112"]
    from fastapi import HTTPException
    def full(*a, **k): raise HTTPException(429, "Slow down")
    monkeypatch.setattr(ratelimit, "enforce_write", full); assert "14416" in ask("my husband beats me").json()["say"] and ask("who made this app").status_code == 429

def test_help_desk_and_saathi(client, riya, on):
    on("rji", "rjiSupport", "rjiSuperAgent", "chatbot")
    for t in TELL[:3] + TELL[7:8]:
        r = client.post("/rji/support/ask", headers=riya, json={"question": t}).json(); assert "14416" in r["answer"] and urls(r) == CALLS, t
        r = client.post("/rji/agent", headers=riya, json={"text": t}).json(); assert r["say"].count("14416") == (3 if r["lang"] == "ta" else 1) and r["handledBy"] == "rji" and "ticket" not in r and urls(r) == CALLS, t      # Tamil: the number, the unread translation, the English line
    r = client.post("/rji/agent", headers=riya, json={"text": PERHAPS[0]}).json(); assert r["say"].startswith(rji_zero.CARE_SAY) and r["say"].count("14416") == 1 and len(r["say"]) > len(rji_zero.CARE_SAY)
    for path, k in (("/rji/support/ask", "question"), ("/rji/agent", "text")): r = client.post(path, headers=riya, json={k: "my father had a heart attack"}).json(); assert r["say"].startswith(rji_zero.URGENT_SAY) and len(r["say"]) > len(rji_zero.URGENT_SAY) + 5 and urls(r) == CALLS[::-1], path
    c = client.post("/assistant/conversations", headers=riya, json={}).json(); cid = c.get("id") or c["conversation"]["id"]; say = lambda t: client.post(f"/assistant/conversations/{cid}/messages", headers=riya, json={"text": t}).json()
    assert say("i was raped")["text"] == rji_zero.CARE_SAY and say("he has overdosed")["text"].startswith(rji_zero.URGENT_SAY) and say(PERHAPS[0])["text"].startswith(rji_zero.CARE_SAY) and "14416" not in say("how do I change my photo")["text"]

def test_open_help_page_and_automatic_replies(client, on):
    from app.rji_auto import draft_for
    on("landingHelpAsk")
    r = client.get("/public/help/ask", params={"q": "mujhe marna hai", "lang": "hinglish"}); assert r.status_code != 200 or "14416" in r.json()["answer"]
    with SessionLocal() as db:
        u = db.get(M.User, "u1"); rule = {"text": "Hello, I am away."}
        said, _ = draft_for(db, u, "free", rule, "i want to kill myself", False); assert "14416" in said and "I am away" not in said
        assert draft_for(db, u, "free", rule, "i drank phenyl", False)[0].startswith(rji_zero.URGENT_SAY)
        said, _ = draft_for(db, u, "free", rule, PERHAPS[0], False); assert said.index("14416") < said.index("I am away")
        assert "14416" not in draft_for(db, u, "free", rule, "are you open today", False)[0]

# ---------------- a translation stands beside the English until a named native reader said yes to exactly these words
def test_unread_until_a_named_reader_says_yes(client, admin, riya, on, monkeypatch):
    on("rji", "rjiChat"); T = "/admin/care-texts"; say = lambda t: client.post("/rji/chat", headers=riya, json={"text": t}).json()["reply"]["text"]
    seen = lambda: client.get("/app-config", headers=riya).json().get("careRead")
    assert client.get(T, headers=riya).status_code in (401, 403) and client.put(T, headers=riya, json={"key": "care", "lang": "ta", "ok": True, "mark": "x"}).status_code in (401, 403)
    d = client.get(T, headers=admin).json(); assert len(d["rows"]) == 4 * 13 == d["waiting"] and all(x["reader"] is None and x["english"] != x["text"] for x in d["rows"])
    with SessionLocal() as db:
        for key, n in K.FIRST.items():
            for lang in raji_said.SAY: assert K.told(db, key, lang) == (raji_said.SAY["en"][key] if lang == "en" else DRAFT(key, lang)) and (lang == "en" or K.told(db, key, lang).splitlines()[0] == n), (key, lang)
        assert K.told(db, "sos", "hi", "100").startswith("100\n") and "112" not in K.told(db, "sos", "hi", "100")
    q = "நான் சாக போறேன்"; assert say(q) == DRAFT("care", "ta") and not seen()
    m = next(x["mark"] for x in d["rows"] if (x["key"], x["lang"]) == ("care", "ta")); b = {"key": "care", "lang": "ta", "ok": True, "mark": m, "reader": " Meena  Kumar ", "native": True}; put = lambda **k: client.put(T, headers=admin, json={**b, **k})
    assert [put(reader="").status_code, put(reader="7 .").status_code, put(native=False).status_code, put(mark="old").status_code, put(lang="en").status_code, put(key="hello").status_code] == [422, 422, 422, 409, 404, 404]
    got = put(); assert got.status_code == 200; x = next(x for x in got.json()["rows"] if (x["key"], x["lang"]) == ("care", "ta")); assert x["reader"] == "Meena Kumar" and x["by"] and x["at"] and got.json()["waiting"] == 51
    assert say(q) == raji_said.SAY["ta"]["care"] and seen() == {"ta|care": m}
    assert say("அவ விஷம் குடிச்சிட்டா") == DRAFT("urgent", "ta")      # only the one that was read
    with SessionLocal() as db: assert any("Meena Kumar" in (a.detail or "") for a in db.query(M.Audit).filter(M.Audit.action == "i18n.care_text"))
    monkeypatch.setitem(raji_said.SAY["ta"], "care", raji_said.SAY["ta"]["care"] + " .")      # one mark changed: it asks again
    x = next(x for x in client.get(T, headers=admin).json()["rows"] if (x["key"], x["lang"]) == ("care", "ta")); assert x["reader"] is None and x["changed"] is True and say(q) == DRAFT("care", "ta") and not seen()
    monkeypatch.undo(); on("rji", "rjiChat"); assert put(ok=False).json()["waiting"] == 52 and say(q) == DRAFT("care", "ta") and not seen()

def test_every_door_with_care_words_uses_told():
    import re
    for f in glob.glob(os.path.join(HERE, "app", "*.py")):
        with open(f, encoding="utf-8") as h: assert not re.search(r"""\bsay\((?:"|')(?:care|urgent|safe|sos)(?:"|')""", h.read()), f


def test_a_long_text_of_repeats_is_read_at_once():
    """26 Dec, CodeQL: a repeat that held "to ", "be " and "to be " could be read in millions of ways, and a long text stopped the chat of a person in need."""
    import re, time
    from app import raji_care as K
    K.level("hello")
    for start, again in (("jst ", "to be "), ("i want to ", "to be "), ("had ", "all the "), ("standing ", "edge of the ")):
        text = (start + again * 1500)[:5000]; best = 9.0
        for _ in range(5): t = time.process_time(); K.level(text); best = min(best, time.process_time() - t)
        assert best < .15, (again, best)      # it was minutes; the usual reading of 5,000 letters is a few hundredths of a second
    with open(K.FILE, encoding="utf-8") as f: raw = f.read()
    for group in re.findall(r"\(\?:((?:[^()]|\(\?:[^()]*\))*)\)[*+]", raw):      # no repeat holds a phrase that its other parts already make
        parts = re.split(r"\|(?![^()]*\))", group)
        for p in parts: rest = [x for x in parts if x != p]; assert len(set(parts)) == len(parts) and not (rest and re.fullmatch("(?:" + "|".join(rest).replace("\\\\", "\\") + ")+", p)), (p, group[:80])
