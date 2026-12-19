"""Words of each verification / opening amount (owner 19 Dec): admin writes them per kind, anyone signed in reads them."""
from tests.test_v6 import u


def test_words_per_kind(client, admin):
    h = u(client, "u1")
    r = client.get("/verify-text?kind=store", headers=h); assert r.status_code == 200 and r.json()["name"] == "Store opening amount" and r.json()["included"] == []
    assert client.get("/verify-text?kind=nope", headers=h).status_code == 404
    assert client.put("/admin/verify-text", headers=h, json={"kind": "store", "for": "x"}).status_code == 403
    r = client.put("/admin/verify-text", headers=admin, json={"kind": "store", "for": "Checks your papers once", "included": ["Paper check", " ", "Your shop page"]})
    assert r.status_code == 200, r.text
    got = client.get("/verify-text?kind=store", headers=h).json(); assert got["for"] == "Checks your papers once" and got["included"] == ["Paper check", "Your shop page"]
    assert len(client.get("/admin/verify-text", headers=admin).json()["items"]) == 8
