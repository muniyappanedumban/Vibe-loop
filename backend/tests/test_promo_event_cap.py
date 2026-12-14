"""B16 (hardcoded audit): events of one type counted per promotion, person and day come from admin (1–20, 20 as built)."""


def test_event_cap_setting(client, admin):
    s = client.get("/admin/promotions/settings", headers=admin).json(); assert s["eventCap"] == 20
    for bad in (0, 21, True, "5"): assert client.put("/admin/promotions/settings", headers=admin, json={"eventCap": bad}).status_code == 400
    assert client.put("/admin/promotions/settings", headers=admin, json={"eventCap": 5}).json()["eventCap"] == 5


def test_brand_enquiry_band_words(client, admin):
    """B23 (hardcoded audit): the budget bands' words come from admin; the bands stay fixed; a band can be left out of the form."""
    s = client.get("/admin/brand-enquiries/settings", headers=admin).json()
    assert s["labels"]["under_10k"] == "Under ₹10k" and s["shown"] == s["bands"]
    assert client.put("/admin/brand-enquiries/settings", headers=admin, json={"labels": {"nope": "x"}, "reason": "words test"}).status_code == 400
    for bad in ("<b>x", "x>"): assert client.put("/admin/brand-enquiries/settings", headers=admin, json={"labels": {"under_10k": bad}, "reason": "words test"}).status_code == 400
    r = client.put("/admin/brand-enquiries/settings", headers=admin, json={"labels": {"under_10k": " Up to ₹10,000 "}, "hidden": ["not_sure"], "reason": "words test"}).json()
    assert r["labels"]["under_10k"] == "Up to ₹10,000" and r["labels"]["2l_plus"] == "₹2L+" and "not_sure" not in r["shown"]
