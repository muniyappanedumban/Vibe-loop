"""Audit A/P2 profile themes: OFF by default, fixed choices only, visitors see the owner's look."""
from tests.conftest import login


def test_profile_theme(client, admin, riya):
    look = {"colour": "ocean", "font": "serif", "layout": "mosaic"}; put = lambda **x: client.put("/me/profile-theme", headers=riya, json={**look, **x})  # noqa: E731
    other = login(client, "u4@demo.vibeloop.app"); seen = lambda h: client.get("/users/usr_riya/posts", headers=h).json()["user"].get("theme")  # noqa: E731
    assert put().status_code == 404 and client.get("/me/profile-theme", headers=riya).status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"profileThemes": True}}).status_code == 200
    assert client.get("/me/profile-theme", headers=riya).json() == {"colour": "", "font": "", "layout": "", "frame": ""} and seen(other) is None
    look["frame"] = ""; assert put().json() == look and seen(other) == look and seen(riya) == look
    assert put(frame="soft").json()["frame"] == "soft" and put(frame="star").status_code == 422; put()   # M14 photo frame: fixed shapes only
    assert put(colour="url(evil)").status_code == 422 and seen(other) == look
    client.patch("/me/profile", headers=riya, json={"tagline": "Potter"}); assert seen(other) == look      # saving the profile keeps the look
    client.put("/admin/config/base", headers=admin, json={"features": {"profileThemes": False}}); assert seen(other) is None
