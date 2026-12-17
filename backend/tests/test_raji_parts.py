"""RAJI and the new parts (16 Dec): a sentence opens the right part filled in, only when it is on; a task in own words is shown before it starts; never money."""
import datetime as dt
import pytest
from app.config_resolver import BASE
from app.raji_parts import read_task
from app.rji_auto import IST, parse_when

def _on(mp, *keys):
    for k in keys: mp.setitem(BASE["features"], k, True)

@pytest.mark.parametrize("text,when,then,path", [
    ("Every morning at 8, remind me to drink water", "Every day at 8 am", "Remind me: drink water", "/rji/tasks"),
    ("remind me to call Amma on Friday at 6.30 pm", "On Friday at 6:30 pm", "Remind me: call Amma", "/rji/tasks"),
    ("every monday at 9 am send me to the gym", "Every Monday at 9 am", "Remind me: send me to the gym", "/rji/tasks"),
    ("in 2 hours remind me to take the medicine", "In 2 hours", "Remind me: take the medicine", "/rji/tasks"),
    ("every evening tell me what is new", "Every day at 7 pm", "Tell me what is new and what waits for me", "/rji/tasks"),
    ("When someone comments “price”, tell me", "Someone comments on my post with “price”", "Tell me", "/rji/rules"),
    ("when somebody messages me about the order, remind me in 2 hours to answer", "Someone writes to me with “the order”", "Remind me after 2 hours to answer", "/rji/rules"),
    ("if someone writes while I'm away, reply: I will write back tonight", "Someone writes to me while I am away", "Prepare this reply: “I will write back tonight”", "/rji/rules"),
    ("when a new lead comes in, tell me", "A new lead comes in", "Tell me", "/rji/rules")])
def test_own_words(text, when, then, path):
    r = read_task(text); assert r["ok"] and (r["when"], r["then"], r["start"]["path"]) == (when, then, path), r
    if path == "/rji/rules": assert r["start"]["body"]["mode"] == "approve"      # never sends by itself
    else: assert parse_when(r["start"]["body"]["when"], 1797400000000)

def test_never_money_and_asks_when_unsure():
    for t in ("every month pay the rent", "send ₹500 to Ravi on Friday", "tomorrow buy milk for ₹60"): assert read_task(t)["ok"] is False
    assert "when" in read_task("water the plants")["say"].lower() and "remind you of" in read_task("tomorrow at 8")["say"]

def test_a_weekday_is_the_next_one():
    wed = int(dt.datetime(2026, 12, 16, 12, 0, tzinfo=IST).timestamp() * 1000); day = lambda s: dt.datetime.fromtimestamp(parse_when(s, wed) / 1000, IST).strftime("%d %H:%M")
    assert (day("on friday at 18:00"), day("on wednesday at 10:00"), day("on wednesday at 13:00"), day("on monday"), day("tomorrow"), day("at 11:00")) == ("18 18:00", "23 10:00", "16 13:00", "21 09:00", "17 09:00", "17 11:00")

def test_raji_opens_the_part(client, riya, monkeypatch):
    ask = lambda t: client.post("/raji/ask", headers=riya, json={"text": t}).json()
    _on(monkeypatch, "rji", "raji01", "myDay", "myDayJars", "myDayTimer", "myDayBrief", "myDayHead")
    assert ask("put ₹500 in the Goa jar")["kind"] != "part"      # its own switch is off
    _on(monkeypatch, "rajiParts"); r = ask("put ₹500 in the Goa jar"); assert (r["kind"], r["open"], r["params"]) == ("part", "MyDayJars", {"amount": 500, "jar": "Goa"}) and "no money moves" in r["say"]
    assert ask("take 1,200 from my new phone jar")["params"] == {"amount": -1200, "jar": "new phone"}
    assert ask("focus for 25 minutes on the report")["params"] == {"min": 25, "text": "report"} and ask("read me my day")["open"] == "MyDayBrief"
    assert ask("empty my head: call the dentist, buy milk")["params"] == {"text": "call the dentist, buy milk"}
    assert ask("make an ad for my tea shop").get("open") != "AdPictures" and ask("open my habits")["kind"] != "part"      # both off: never a button to a closed page
    inv = "make a 3d invitation for my wedding"; assert ask(inv).get("open") != "StoryMaker"; _on(monkeypatch, "story3d"); assert ask(inv).get("open") != "StoryMaker"; _on(monkeypatch, "storyMaker"); r = ask(inv); assert (r["kind"], r["open"]) == ("part", "StoryMaker") and "Nothing is posted" in r["say"]
    _on(monkeypatch, "adPictures"); assert ask("make an ad for my tea shop")["params"] == {"text": "make an ad for my tea shop"}

def test_reading_stores_nothing(client, riya, monkeypatch):
    P = "/rji/tasks/read"; go = lambda t: client.post(P, headers=riya, json={"text": t}); t = "every morning at 8 remind me to drink water"
    assert BASE["features"]["rajiParts"] is False and BASE["features"]["rajiOwnTasks"] is False and go(t).status_code == 404
    _on(monkeypatch, "rji", "rjiScheduling", "rajiOwnTasks"); before = client.get("/rji/tasks", headers=riya).json()["items"]; r = go(t).json(); assert r["ok"] and client.get("/rji/tasks", headers=riya).json()["items"] == before
    assert go("when someone comments “price”, tell me").json()["ok"] is False
    _on(monkeypatch, "rjiAutomation"); s = go("when someone comments “price”, tell me").json()["start"]; assert client.put(s["path"], headers=riya, json=s["body"]).status_code == 200
    assert client.post(r["start"]["path"], headers=riya, json=r["start"]["body"]).status_code == 200
