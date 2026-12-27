"""A photo Mood keeps the filter it was shared with (features.snapFirst, OFF), and ends when its owner chose."""
from tests.test_moods import photo, post
from tests.test_v5 import set_features


def test_the_filter_travels_only_while_the_switch_is_on(client, riya, admin):
    set_features(client, admin, snapFirst=False, trueFilters=True); assert "lens" not in photo(client, riya, lens="lknoir")["media"]
    set_features(client, admin, snapFirst=True, trueFilters=True, filterCatalog=True, lookRecipes=True)
    s = photo(client, riya, lens="lknoir@0.6"); assert s["media"]["lens"] == "lknoir@0.6"
    assert "lens" not in photo(client, riya, lens="none")["media"] and "lens" not in photo(client, riya, lens="nothing-like-it")["media"]
    seen = next(x for x in client.get("/status", headers=riya).json() if x["id"] == s["id"]); assert seen["media"]["lens"] == "lknoir@0.6" and "sig=" in seen["media"]["url"]


def test_a_filter_the_admin_took_away_is_not_used(client, riya, admin):
    set_features(client, admin, snapFirst=True, trueFilters=True, filterCatalog=True, lookRecipes=True); rows = client.get("/admin/filters", headers=admin).json()["looks"]; one = next(x["id"] for x in rows if x["id"] != "none" and x["source"] == "look")
    assert photo(client, riya, lens=one)["media"]["lens"] == one
    r = client.put("/admin/filters", headers=admin, json={"reason": "owner asked for it", "items": {one: {"on": False}}}); assert r.status_code == 200, r.text
    assert "lens" not in photo(client, riya, lens=one)["media"]
    client.put("/admin/filters", headers=admin, json={"reason": "owner asked for it", "items": {one: {"on": True}}})


def test_it_ends_when_its_owner_chose(client, riya):
    s = post(client, riya, hours=1).json(); assert s["expiresAt"] - s["at"] == 3600_000
