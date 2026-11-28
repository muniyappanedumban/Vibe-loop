"""EM-12-008 live @ID check; EM-12-083 Vibe reactions."""
from tests.test_v6 import u


def test_handle_check(client, riya):
    mine = client.get("/me", headers=riya).json()["handle"]
    r = client.get(f"/handles/check?h={mine}").json(); assert r["available"] is False and "taken" in r["reason"]
    assert client.get("/handles/check?h=ab").json()["available"] is False
    assert client.get("/handles/check?h=Fresh.Name_42").json() == {"handle": "@fresh.name_42", "available": True, "reason": None}


def test_status_react(client, riya):
    a1 = u(client, "u1")
    sid = client.post("/status", headers=a1, json={"kind": "text", "text": "chai time"}).json()["id"]
    r = client.post(f"/status/{sid}/react", headers=riya, json={"moji": 42})
    assert r.status_code == 200, r.text
    assert r.json()["message"]["reactions"] == [{"moji": 42, "by": "me"}] and "chai time" in r.json()["message"]["text"]
    assert client.post(f"/status/{sid}/react", headers=riya, json={"moji": 3}).status_code == 409
    assert client.post(f"/status/{sid}/react", headers=a1, json={"moji": 3}).status_code == 400
