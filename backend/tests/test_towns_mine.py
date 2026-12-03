"""GET /towns?mine=true: only the Hoods a person runs (the Hood picker of a lead form)."""
from tests.conftest import login


def test_mine_lists_only_the_towns_i_run(client):
    a, b = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    t = client.post("/towns", headers=a, json={"name": "Mine Lab", "open": True}).json()["id"]
    client.post(f"/towns/{t}/join", headers=b, json={"acceptRules": True})
    ids = lambda h, q="": {x["id"] for x in client.get(f"/towns{q}", headers=h).json()}
    assert t in ids(a, "?mine=true")
    assert t not in ids(b, "?mine=true")          # a member, not running it
    assert t in ids(b)                            # the ordinary list is unchanged
    assert all(x["role"] in ("owner", "admin") for x in client.get("/towns?mine=true", headers=a).json())
