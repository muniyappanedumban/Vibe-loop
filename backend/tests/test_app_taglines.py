"""Taglines: OFF by default, the person's own off, public website lines only, admin EN/TA/HI, no emoji, back to the old lines."""
from tests.test_shop_ads import sw  # noqa: F401


def test_off_by_default(client, riya):
    assert client.get("/taglines", headers=riya).json() == {"on": False, "lines": {}}
    assert client.get("/public/taglines?place=website").json() == {"on": False}


def test_on_own_off_and_public(client, riya, sw):
    sw("taglines")
    t = client.get("/taglines", headers=riya).json()
    assert t["on"] and t["lines"]["splash"][0] == "India's own super app" and t["lines"]["m.lift"] == ["Ride together. Save together."]
    p = client.get("/public/taglines?place=website").json()
    assert p["on"] and p["lines"]["ta"] == p["lines"]["en"] and "indiaFlag" in p["icons"]
    assert client.get("/public/taglines?place=splash").status_code == 404
    a = client.get("/public/taglines?place=app").json(); assert a["lines"]["signin"][0] == "Tap in." and "about" not in a["lines"]
    client.put("/me/taglines", headers=riya, json={"off": True})
    assert client.get("/taglines", headers=riya).json()["on"] is False
    client.put("/me/taglines", headers=riya, json={"off": False})


def test_admin_lines_rotate_reset(client, riya, admin, sw):
    sw("taglines")
    assert client.put("/admin/taglines", headers=riya, json={}).status_code == 403
    assert client.put("/admin/taglines", headers=admin, json={"places": {"nope": {}}}).status_code == 422
    assert client.put("/admin/taglines", headers=admin, json={"places": {"empty": {"lines": {"en": ["Hi \U0001F600"]}}}}).status_code == 422
    assert client.put("/admin/taglines", headers=admin, json={"rotate": "daily", "places": {"empty": {"lines": {"ta": ["லூப்பில் இணையுங்கள்"]}}, "about": {"on": False}}}).status_code == 200
    t = client.get("/taglines?lang=ta", headers=riya).json()
    assert t["rotate"] == "daily" and t["lines"]["empty"] == ["லூப்பில் இணையுங்கள்"] and "about" not in t["lines"]
    client.post("/admin/taglines/reset", headers=admin)
    t = client.get("/taglines", headers=riya).json(); assert t["rotate"] == "off" and "about" in t["lines"]
