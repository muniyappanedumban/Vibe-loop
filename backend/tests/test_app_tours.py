"""Guided tours and how-to videos: OFF by default, once per module, the person's own off, admin steps in EN/TA/HI, video hidden until uploaded."""
from tests.test_shop_ads import sw  # noqa: F401

def test_off_by_default(client, riya):
    assert client.get("/tours/glow", headers=riya).json() == {"show": False, "video": None}

def test_once_then_again_and_own_off(client, riya, sw):
    sw("appTour")
    t = client.get("/tours/glow", headers=riya).json(); assert t["show"] and 1 <= len(t["steps"]) <= 5 and t["video"] is None
    assert client.get("/tours/nope", headers=riya).status_code == 404
    client.post("/tours/glow/seen", headers=riya); assert client.get("/tours/glow", headers=riya).json()["show"] is False
    client.post("/me/tours/again", headers=riya); assert client.get("/tours/glow", headers=riya).json()["show"] is True
    client.put("/me/tours", headers=riya, json={"off": True}); assert client.get("/tours/hush", headers=riya).json()["show"] is False
    client.put("/me/tours", headers=riya, json={"off": False})

def test_admin_steps_languages_video(client, riya, admin, sw):
    sw("appTour", "adsManagerApp", "adsManager")
    assert client.put("/admin/tours", headers=riya, json={"module": "ads", "value": {}}).status_code == 403
    step = {"spot": "ads.new", "title": "புதிய விளம்பரம்", "text": "இங்கே தொடங்குங்கள்"}
    assert client.put("/admin/tours", headers=admin, json={"module": "ads", "value": {"steps": {"xx": [step]}}}).status_code == 422
    assert client.put("/admin/tours", headers=admin, json={"module": "ads", "value": {"video": {"en": "http://x/y.mp4"}}}).status_code == 422
    assert client.put("/admin/tours", headers=admin, json={"module": "ads", "value": {"steps": {"ta": [step]}, "video": {"en": "/media/m1.mp4"}}}).status_code == 200
    assert client.get("/tours/ads?lang=ta", headers=riya).json()["steps"] == [step]
    t = client.get("/tours/ads?lang=hi", headers=riya).json(); assert t["video"] == "/media/m1.mp4" and t["steps"][0]["spot"] == "ads.new"
    client.put("/admin/tours", headers=admin, json={"module": "ads", "value": {"on": False}})
    assert client.get("/tours/ads", headers=riya).json() == {"show": False, "steps": [], "video": None, "name": "Ads Manager"}

def test_a_module_switched_off_has_no_tour(client, riya, admin, sw):
    sw("appTour")
    assert client.get("/tours/ads", headers=riya).json() == {"show": False, "video": None}      # adsManagerApp OFF by default
    assert client.get("/tours/raji", headers=riya).json() == {"show": False, "video": None}     # rji OFF by default
    assert client.get("/tours/hush", headers=riya).json()["show"] is True
    assert client.put("/admin/main-switches/hush", headers=admin, json={"on": False, "reason": "test the tour"}).status_code == 200
    try: assert client.get("/tours/hush", headers=riya).json() == {"show": False, "video": None}
    finally: client.put("/admin/main-switches/hush", headers=admin, json={"on": True, "reason": "test the tour"})
