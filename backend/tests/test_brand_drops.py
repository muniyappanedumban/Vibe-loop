"""SOC-122 Brand Drops."""
from tests.test_v4 import upload, PNG


def test_brand_drops(client, admin, riya):
    from app import models as M
    b = client.post("/admin/brands", json={"name": "Shopkart Store", "ownership": "own"}, headers=admin).json()
    assert client.post(f"/admin/brands/{b['id']}/drops", json={"title": "Festive kit"}, headers=riya).status_code == 403
    assert client.post(f"/admin/brands/{b['id']}/drops", json={"title": "Bad", "link": "http://x.in"}, headers=admin).status_code == 422
    img = upload(client, admin, "kit.png", PNG)["url"]
    live = client.post(f"/admin/brands/{b['id']}/drops", json={"title": "Festive kit is here", "mediaUrl": img, "link": "https://shopkart.store/kit"}, headers=admin).json()
    later = client.post(f"/admin/brands/{b['id']}/drops", json={"title": "Coming soon", "launchAt": M.now_ms() + 86_400_000}, headers=admin).json()
    assert live["state"] == "live" and later["state"] == "scheduled" and live["label"] == "Brand drop"
    assert client.get(f"/brands/{b['id']}/drops").json() == []            # features.brandDrops is off by default
    client.put("/admin/config/base", json={"features": {"brandDrops": True}}, headers=admin)
    pub = client.get(f"/brands/{b['id']}/drops").json(); assert [d["id"] for d in pub] == [live["id"]]
    assert client.get("/glow/brand-drops").json()[0]["brand"]["name"] == "Shopkart Store"
    client.put(f"/admin/brands/{b['id']}/drops/{live['id']}", json={"title": "Festive kit — now live"}, headers=admin)
    assert client.get(f"/brands/{b['id']}/drops").json()[0]["title"] == "Festive kit — now live"
    client.post(f"/admin/brands/{b['id']}/drops/{live['id']}/archive", headers=admin)
    assert client.get(f"/brands/{b['id']}/drops").json() == [] and len(client.get(f"/admin/brands/{b['id']}/drops", headers=admin).json()) == 2
    client.post(f"/admin/brands/{b['id']}/archive", headers=admin)
    assert client.get(f"/brands/{b['id']}/drops").status_code == 404 and client.get("/glow/brand-drops").json() == []


def test_archiving_makes_room(client, admin, monkeypatch):
    from app import brand_drops as B
    monkeypatch.setattr(B, "LIVE_MAX", 2); monkeypatch.setattr(B, "KEPT_MAX", 1)
    u = f"/admin/brands/{client.post('/admin/brands', json={'name': 'Room Store', 'ownership': 'own'}, headers=admin).json()['id']}/drops"
    add = lambda t: client.post(u, json={"title": t}, headers=admin)      # noqa: E731
    a, b = add("First").json(), add("Second").json(); assert add("Third").status_code == 400
    client.post(f"{u}/{a['id']}/archive", headers=admin); assert add("Third").status_code == 200
    client.post(f"{u}/{b['id']}/archive", headers=admin); assert add("Fourth").status_code == 200
    assert [d["title"] for d in client.get(u, headers=admin).json()] == ["Fourth", "Third", "Second"]      # the oldest archived one went
