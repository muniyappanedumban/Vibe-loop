"""R155 LearnLive quizzes: OFF by itself, asked while live, one answer each, and the right answer stays with the host until the question is closed."""
import pytest
from tests.conftest import login
from tests.test_loop_sessions import base, body, handle, put_rule
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")
@pytest.fixture()
def u3(client): return login(client, "u3@demo.vibeloop.app")

def on(client, admin, **functions):
    base(client, admin, {"features": {"learnLive": True}})
    r = put_rule(client, admin, "learnLive", {"functions": {"video": True, **functions}}); assert r.status_code == 200, r.text

def test_a_quiz_from_the_question_to_the_score(client, riya, admin, u1, u3):
    on(client, admin)
    s = client.post("/loop-sessions", headers=riya, json=body(module="learnLive", side="hush", invite=[handle(client, u1)])).json(); url = f"/loop-sessions/{s['id']}/quiz"
    q = {"q": "Which string is the thickest?", "options": ["The sixth", "The first"], "correct": 0}
    assert s["quizzes"] is False and client.post(url, headers=riya, json=q).status_code == 404      # the module is on, quizzes aren't
    on(client, admin, quizzes=True); client.post(f"/loop-sessions/{s['id']}/answer", headers=u1, json={"accept": True})
    assert client.post(url, headers=u1, json=q).status_code == 403 and client.get(url, headers=u3).status_code == 404
    for bad in ({"correct": 2}, {"options": ["Same", "same"]}, {"options": ["One", " "]}): assert client.post(url, headers=riya, json=q | bad).status_code == 400
    i = client.post(url, headers=riya, json=q).json()["items"][0]; one = f"{url}/{i['id']}"
    assert client.get(url, headers=u1).json()["items"] == [] and client.post(one, headers=riya, json={"action": "ask"}).status_code == 409      # not live yet
    assert client.post(f"/loop-sessions/{s['id']}/start", headers=riya).json()["status"] == "live"
    assert client.post(f"{one}/answer", headers=u1, json={"choice": 0}).status_code == 404      # not asked yet
    assert client.post(one, headers=u1, json={"action": "ask"}).status_code == 403 and client.post(one, headers=riya, json={"action": "ask"}).json()["items"][0]["status"] == "open"
    seen = client.get(url, headers=u1).json(); assert seen["items"][0]["correct"] is None and seen["items"][0]["counts"] is None and "score" not in seen
    assert client.post(f"{one}/answer", headers=riya, json={"choice": 0}).status_code == 403 and client.post(f"{one}/answer", headers=u1, json={"choice": 3}).status_code == 400
    got = client.post(f"{one}/answer", headers=u1, json={"choice": 0}).json()["items"][0]; assert got["my"] == 0 and got["correct"] is None
    assert client.post(f"{one}/answer", headers=u1, json={"choice": 1}).status_code == 409
    assert client.post(one, headers=riya, json={"action": "close"}).json()["scores"] == [{"userId": "u1", "right": 1, "of": 1}]
    end = client.get(url, headers=u1).json(); assert end["score"] == {"right": 1, "of": 1} and end["items"][0]["correct"] == 0 and end["items"][0]["counts"] == [1, 0] and "scores" not in end

def test_an_open_question_closes_with_the_session(client, riya, admin, u1):
    on(client, admin, quizzes=True)
    s = client.post("/loop-sessions", headers=riya, json=body(module="learnLive", side="hush", invite=[handle(client, u1)])).json(); url = f"/loop-sessions/{s['id']}/quiz"
    client.post(f"/loop-sessions/{s['id']}/answer", headers=u1, json={"accept": True}); client.post(f"/loop-sessions/{s['id']}/start", headers=riya)
    i = client.post(url, headers=riya, json={"q": "Is this on?", "options": ["Yes", "No"], "correct": 0}).json()["items"][0]
    client.post(f"{url}/{i['id']}", headers=riya, json={"action": "ask"}); client.post(f"/loop-sessions/{s['id']}/finish", headers=riya)
    assert client.post(f"{url}/{i['id']}/answer", headers=u1, json={"choice": 0}).status_code == 409
    assert client.get(url, headers=u1).json()["score"] == {"right": 0, "of": 1}
    base(client, admin, {"features": {"learnLive": False}})      # switched off: the host can still take it away
    assert client.get(url, headers=u1).status_code == 404 and client.delete(f"{url}/{i['id']}", headers=riya).status_code == 200
