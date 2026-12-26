"""Friend rings (features.friendRings, ON since 27 Dec): GET /friends says on which day each side last wrote to the other; without the switch it says nothing new."""
from app.config_resolver import BASE
from app.routes_micro import today
from tests.conftest import login

def test_each_half_is_what_that_person_did(client, riya, monkeypatch):
    f = lambda h: {x["id"]: x for x in client.get("/friends", headers=h).json()["friends"]}
    monkeypatch.setitem(BASE["features"], "friendRings", False)
    mine = f(riya); assert mine and all("wrote" not in x for x in mine.values())
    monkeypatch.setitem(BASE["features"], "friendRings", True)
    conv = next(c for c in client.get("/conv", headers=riya).json() if c["id"] == "cv_u1"); assert not conv["group"]
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "Hello"}).status_code == 200
    a, b = f(riya)["u1"]["wrote"], f(login(client, "u1@demo.vibeloop.app")); me = next(x for x in b.values() if x["handle"] == "@riya" or x["name"].startswith("Riya"))["wrote"]
    assert a[0] == today() == me[1] and a == me[::-1]      # the same two numbers, seen from the other side
