# EM-17-086/087 followers/following lists: counts match, search, private + block rules, no last-seen leak.
from tests.conftest import login

def test_follow_lists(client, riya, admin):
    me = client.get("/me", headers=riya).json()["id"]; ad = client.get("/me", headers=admin).json()["id"]
    if not client.get(f"/users/{me}/followers", headers=admin).json()["items"] or ad not in [x["id"] for x in client.get(f"/users/{me}/followers", headers=admin).json()["items"]]:
        client.post(f"/edges/follow/{me}", headers=admin)
    r = client.get(f"/users/{me}/followers", headers=riya).json()
    assert ad in [x["id"] for x in r["items"]] and r["total"] >= 1 and all("lastSeen" not in x for x in r["items"])
    h = next(x["handle"] for x in r["items"] if x["id"] == ad)
    assert [x["id"] for x in client.get(f"/users/{me}/followers?q={h.lstrip('@')}", headers=riya).json()["items"]] == [ad]
    assert me in [x["id"] for x in client.get(f"/users/{ad}/following", headers=riya).json()["items"]]
    client.post(f"/edges/block/{ad}", headers=riya)
    assert client.get(f"/users/{me}/followers", headers=admin).status_code == 404
    assert ad not in [x["id"] for x in client.get(f"/users/{me}/followers", headers=riya).json()["items"]]
    client.post(f"/edges/block/{ad}", headers=riya, json={"on": False})   # said in words: a bare repeat doesn't unblock
