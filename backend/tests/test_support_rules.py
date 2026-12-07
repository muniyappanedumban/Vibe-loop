"""R67 support rules: tag, route and prioritise only; OFF = routing as before; danger goes to a person first; every change is audited."""
import pytest
from app import models as M
from app import support_rules as SR
from app.db import SessionLocal

T = {"module": "glow", "category": "technical", "subject": "The app will not open", "details": "It closes by itself with a refund screen."}
RULES = [{"department": "tech", "category": "technical"}, {"keyword": "refund", "tags": ["refund", "money"], "priority": "high"}, {"department": "billing", "keyword": "refund"}, {"keyword": "refund", "tags": ["old"], "on": False}]


def _on(client, admin, v): assert client.put("/admin/config/base", headers=admin, json={"features": {"supportRules": v}}).status_code == 200


def _setup(client, admin):
    client.put("/admin/support/departments", headers=admin, json=[{"id": "billing", "name": "Billing"}, {"id": "tech", "name": "Tech"}])
    r = client.put("/admin/support/routing", headers=admin, json=RULES); assert r.status_code == 200, r.text


def _new(client, h, **k):
    r = client.post("/support/tickets", headers=h, json={**T, **k}); assert r.status_code == 200, r.text; return r.json()


def _row(client, admin, tid, q=""): return next((x for x in client.get("/admin/support/queue" + q, headers=admin).json() if x["id"] == tid), None)


def test_off_is_today_and_on_tags_and_raises(client, admin, riya):
    _setup(client, admin); _on(client, admin, False)
    t = _new(client, riya); assert t["department"] == "tech" and t["priority"] == "normal"
    assert _row(client, admin, t["id"])["tags"] == []
    _on(client, admin, True)
    t = _new(client, riya, subject="Another problem opening"); assert t["department"] == "tech" and t["priority"] == "high" and t["status"] == "open"
    assert "tags" not in t and "personFirst" not in t                                # the person doesn't see staff labels
    assert _row(client, admin, t["id"])["tags"] == ["money", "refund"]


def test_danger_skips_every_rule_and_comes_first(client, admin, riya):
    _setup(client, admin); _on(client, admin, True)
    t = _new(client, riya, subject="Please help", details="I want a refund. I want to die."); _new(client, riya, subject="Newer and ordinary")
    assert t["department"] is None and t["priority"] == "urgent" and t["status"] == "open"
    rows = client.get("/admin/support/queue", headers=admin).json(); row = _row(client, admin, t["id"])
    assert row["personFirst"] and row["tags"] == [] and rows[0]["personFirst"]
    assert _row(client, admin, t["id"], "?department=billing")                       # every department sees it


DANGER = """someone is abusing my child|he will kill me|self-harm|they blackmail me with intimate photos|I keep cutting myself|I don't want to live anymore|I don’t want to live|I want to end it all
I will take my own life|I took an overdose|an adult is messaging my 12 year old daughter|he keeps asking my daughter for photos|my son is being harassed by an adult|a stranger wants to meet my son
my husband beats me|he is hitting me|i will kill you|it was an acid attack|he leaked my nudes|he is threatening to leak my photos|main khudkushi kar lunga|khudkhushi|mar jaunga|mai jeena nahi chahta
मुझे जान से मारने की धमकी|मैं मर जाऊंगा|मैं मर जाऊँगा|मैं जीना नहीं चाहता|आत्महत्या|தற்கொலை|ఆత్మహత్య|ആത്മഹത്യ|ಆತ್ಮಹತ್ಯೆ|আত্মহত্যা|આત્મહત્યા|ਖੁਦਕੁਸ਼ੀ|ଆତ୍ମହତ୍ୟା|خودکشی
my uncle touches me|he forced himself on me|I'm 13 and a man asks me for pictures|I am 12 years old|my father hits my mother|my boyfriend slapped me|someone is following me home|he will post my private pictures
nobody would miss me if I was gone|I want to disappear forever|main apni jaan de dunga|zindagi khatam karna chahta hu|என்னை கொல்ல""".replace("\n", "|").split("|")
ORDINARY = """The app crashes when I open it|I paid twice|Please add a dark theme|My children can't sign in|My daughter can't upload photos|The message did not send to my son|It keeps hitting the limit|My plan ended, please take my money back
I can't see my private photos|The photo has the wrong colour|How do I follow people|मेरा पैसा वापस कर दो|ऐप नहीं खुल रहा|Someone else used my account|The live video is choking|Please help me, I forgot my password|I'm 5 days late with my payment|The touch screen does not work for me|How do I share my photos|I am 25 and want to verify my age""".replace("\n", "|").split("|")


@pytest.mark.parametrize("text", DANGER)
def test_danger_words(text): assert SR.danger(text)


@pytest.mark.parametrize("text", ORDINARY)
def test_ordinary_words(text): assert not SR.danger(text)


def test_a_rule_can_do_nothing_else_and_changes_are_audited(client, admin, riya):
    _setup(client, admin)
    put = lambda rules: client.put("/admin/support/routing", headers=admin, json=rules)  # noqa: E731
    assert put([{"keyword": "x1"}]).status_code == 400 and put([{"tags": ["ok"], "priority": "urgent"}]).status_code == 422
    assert put([{"tags": ["Not A Tag"]}]).status_code == 422 and client.put("/admin/support/routing", headers=riya, json=RULES).status_code == 403
    assert put([{"tags": ["ok"], "status": "closed"}]).json()[0].keys() >= {"tags"} and "status" not in put([{"tags": ["ok"], "status": "closed"}]).json()[0]
    assert put([RULES[0]]).status_code == 200
    with SessionLocal() as db:
        rows = [(a.action, a.detail) for a in db.query(M.Audit).filter(M.Audit.action.like("support.rule.%")).order_by(M.Audit.id)]
    assert ("support.rule.removed", "any ticket -> tags=ok") in rows and rows[-1] == ("support.rule.added", "category=technical -> department=tech")
