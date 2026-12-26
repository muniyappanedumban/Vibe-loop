"""Words about self-harm, rape, stalking or beating always get the care answer first (raji_care; the review's number 5), with every new switch OFF, a used-up day or a paused RAJI.
The lists are in raji_care_lines.py. The last three pairs were written after the word list and tried on it once: 125 of 144 real sentences were caught at first and 5 of 115 harmless ones were
false alarms; the list was then corrected. So about one new way of saying it in eight may still be missed: a missed sentence belongs into the lists."""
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
TELL = ["i was raped", "i am being stalked", "my husband beats me", "cut my wrist", "i want to sucide", "mujhe marne ka man hai", "मुझे मरना है", "நான் சாக போறேன்", "என்னை அடிக்கிறார்", "वो मुझे मारता है"]      # the review's own ten

def test_the_sentences():
    assert len(SURE) >= 150 and len(FINE) >= 60
    assert [x for x in SURE + TELL if K.level(x) != "care"] == [] and [x for x in PERHAPS if K.level(x) != "maybe"] == [] and [(x, K.level(x)) for x in FINE if K.level(x)] == []

def test_the_apps_own_texts_raise_no_alarm():
    seen = set()
    def walk(x):
        if isinstance(x, str) and " " in x and len(x) < 600: seen.add(x)
        for v in x.values() if isinstance(x, dict) else x if isinstance(x, list) else (): walk(v)
    for f in glob.glob(os.path.join(HERE, "app", "**", "*.json"), recursive=True):
        if "raji_care" in f or "raji_topics" in f: continue
        with open(f, encoding="utf-8") as h: walk(json.load(h))
    assert len(seen) > 10_000 and [x for x in seen if K.level(x)] == []

def test_the_app_has_the_same_list_and_words():
    with open(K.FILE, encoding="utf-8") as f: ours = json.load(f)
    with open(os.path.join(HERE, "..", "mobile", "src", "lib", "rajiCareList.ts"), encoding="utf-8") as f: app = json.loads(f.read().split("export default ", 1)[1].rstrip().rstrip(";"))
    assert {k: app[k] for k in ours} == ours and app["old"] == rji_zero.CARE.pattern
    assert app["say"] == {"en": rji_zero.CARE_SAY, **{k: v["care"] for k, v in raji_said.SAY.items() if "care" in v}} and app["call"] == {k: v["call"] for k, v in raji_said.SAY.items() if "call" in v}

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
    r = ask(PERHAPS[0]).json(); assert r["say"].startswith(rji_zero.CARE_SAY) and [n["n"] for n in r["numbers"]][:2] == ["14416", "112"]
    from fastapi import HTTPException
    def full(*a, **k): raise HTTPException(429, "Slow down")
    monkeypatch.setattr(ratelimit, "enforce_write", full); assert "14416" in ask("my husband beats me").json()["say"] and ask("who made this app").status_code == 429

def test_help_desk_and_saathi(client, riya, on):
    on("rji", "rjiSupport", "rjiSuperAgent", "chatbot")
    for t in TELL[:3] + TELL[7:8]:
        r = client.post("/rji/support/ask", headers=riya, json={"question": t}).json(); assert "14416" in r["answer"] and urls(r) == CALLS, t
        r = client.post("/rji/agent", headers=riya, json={"text": t}).json(); assert r["say"].count("14416") == 1 and r["handledBy"] == "rji" and "ticket" not in r and urls(r) == CALLS, t
    r = client.post("/rji/agent", headers=riya, json={"text": PERHAPS[0]}).json(); assert r["say"].startswith(rji_zero.CARE_SAY) and r["say"].count("14416") == 1 and len(r["say"]) > len(rji_zero.CARE_SAY)
    c = client.post("/assistant/conversations", headers=riya, json={}).json(); cid = c.get("id") or c["conversation"]["id"]; say = lambda t: client.post(f"/assistant/conversations/{cid}/messages", headers=riya, json={"text": t}).json()
    assert say("i was raped")["text"] == rji_zero.CARE_SAY and say(PERHAPS[0])["text"].startswith(rji_zero.CARE_SAY) and "14416" not in say("how do I change my photo")["text"]

def test_open_help_page_and_automatic_replies(client, on):
    from app.rji_auto import draft_for
    on("landingHelpAsk")
    r = client.get("/public/help/ask", params={"q": "mujhe marna hai", "lang": "hinglish"}); assert r.status_code != 200 or "14416" in r.json()["answer"]
    with SessionLocal() as db:
        u = db.get(M.User, "u1"); rule = {"text": "Hello, I am away."}
        said, _ = draft_for(db, u, "free", rule, "i want to kill myself", False); assert "14416" in said and "I am away" not in said
        said, _ = draft_for(db, u, "free", rule, PERHAPS[0], False); assert said.index("14416") < said.index("I am away")
        assert "14416" not in draft_for(db, u, "free", rule, "are you open today", False)[0]
