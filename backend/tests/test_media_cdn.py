"""Media CDN: OFF by default, https only, admin only."""
from tests.test_shop_ads import sw  # noqa: F401


def test_cdn(client, riya, admin, sw):
    assert client.get("/media-cdn", headers=riya).json() == {"on": False}
    assert client.put("/admin/media-cdn", headers=riya, json={"base": "https://c.example"}).status_code == 403
    assert client.put("/admin/media-cdn", headers=admin, json={"base": "http://c.example"}).status_code == 422
    assert client.put("/admin/media-cdn", headers=admin, json={"base": "https://c.example/"}).json() == {"base": "https://c.example"}
    assert client.get("/media-cdn", headers=riya).json() == {"on": False}
    sw("mediaCdn")
    assert client.get("/media-cdn", headers=riya).json() == {"on": True, "base": "https://c.example"}
