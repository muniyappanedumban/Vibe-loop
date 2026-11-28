"""vlq #371 V2 F021 Library: OFF by default; history from real views; clear always works; saved from save edges."""
from tests.conftest import login

def _cfg(c, admin, **feats):
    r = c.put("/admin/config/base", json={"features": feats}, headers=admin); assert r.status_code < 400, r.text

def test_library(client, admin, riya):
    assert client.get("/me/library/history", headers=riya).status_code == 403
    assert client.delete("/me/library/history", headers=riya).status_code == 200     # data right works even when OFF
    _cfg(client, admin, library=True)
    u5 = login(client, "u5@demo.vibeloop.app")
    r = client.post("/me/views", headers=u5, json={"items": [{"postId": "p9", "watchMs": 4000, "completed": False, "source": "feed"}]})
    assert r.status_code in (200, 204), r.text
    h = client.get("/me/library/history", headers=u5).json(); assert [x["id"] for x in h["items"]][:1] == ["p9"] and h["items"][0]["watchedAt"]
    client.post("/edges/save/p9", headers=u5)
    assert [x["id"] for x in client.get("/me/library/saved", headers=u5).json()["items"]] == ["p9"]
    assert client.delete("/me/library/history", headers=u5).json()["removed"] >= 1
    assert client.get("/me/library/history", headers=u5).json()["items"] == []
