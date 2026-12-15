"""Owner 15 Dec (preview f9c4d54b): admin promotions for our own products — new formats and places, switches OFF, rules, direct publishing."""
from tests.test_promotions import staff, brand, P, act, live, slot, sid, place, IMG

FR = [{"url": "https://cdn.example.in/1.jpg", "kind": "image", "title": "One"}, {"url": "https://cdn.example.in/2.jpg", "kind": "image", "title": "Two"}]


def test_new_place_is_off_until_switched_on_and_carousel_needs_frames(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    assert client.post("/admin/promotions", json=P(bid, format="carousel", surfaces=["stories"]), headers=admin).status_code == 400
    p = live(client, admin, rev, P(bid, format="carousel", surfaces=["stories"], style={"frames": FR}))
    assert slot(client, riya, surface="stories") is None                       # new place: OFF
    assert client.put("/admin/promotions/settings", json={"places": {"stories": True}}, headers=admin).status_code == 200
    it = slot(client, riya, surface="stories"); assert it["id"] == p["id"] and len(it["frames"]) == 2
    client.put("/admin/promotions/settings", json={"enabled": False}, headers=admin)
    assert slot(client, riya, surface="stories") is None                       # a higher OFF wins
    client.put("/admin/promotions/settings", json={"enabled": True}, headers=admin)


def test_product_switch_days_and_gender_rules(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    p = live(client, admin, rev, P(bid, segment={"gender": "female"}))
    assert sid(client, riya) != p["id"]                                        # nothing told us her gender: never guessed
    assert client.post("/admin/promotions", json=P(bid, segment={"days": [9]}), headers=admin).status_code == 400
    assert client.post("/admin/promotions", json=P(bid, surfaces=["landing"], segment={"langs": ["ta"]}), headers=admin).status_code == 400


def test_publish_own_needs_its_switch_and_an_own_brand(client, admin):
    bid = brand(client, admin)
    pid = client.post("/admin/promotions", json=P(bid), headers=admin).json()["id"]
    assert client.post(f"/admin/promotions/{pid}/publish-own", headers=admin).status_code == 403
    client.put("/admin/promotions/settings", json={"ownDirect": True}, headers=admin)
    r = client.post(f"/admin/promotions/{pid}/publish-own", headers=admin); assert r.status_code == 200, r.text
    assert r.json()["status"] in ("live", "scheduled")
    client.put("/admin/promotions/settings", json={"ownDirect": False}, headers=admin)
