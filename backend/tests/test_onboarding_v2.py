"""Onboarding v2: steps (admin per-step), Vibe Quiz, interests, privacy presets, follow suggestions, bulk follow, progress."""
from tests.test_v5 import set_features
from tests.test_v6 import u


def test_onboarding_flow(client, riya, admin):
    a = u(client, "u5")
    ob = client.get("/onboarding", headers=a).json()
    assert ob["steps"][0] == "welcome" and len(ob["steps"]) <= 11 and not ob["done"]
    assert len(ob["quiz"]) == 5 and "interests" not in str(ob["quiz"]) and {p["id"] for p in ob["presets"]} == {"open", "balanced", "ghost"}

    # Vibe Quiz
    r = client.post("/onboarding/quiz", headers=a, json={"answers": {"weekend": "cafe", "scroll": "places", "move": "gym", "pace": "calm", "circle": "new"}}).json()
    assert r["vibe"]["key"] in ("explorer", "foodie") and "Food" in r["interests"] and r["feedDial"] == {"friends": 0.15, "hype": 0.2}
    assert client.post("/onboarding/quiz", headers=a, json={"answers": {"weekend": "nope"}}).status_code == 400
    assert client.post("/onboarding/quiz", headers=a, json={"answers": {"weekend": "cafe"}}).status_code == 400

    # interests
    assert client.put("/me/interests", headers=a, json={"interests": ["food", "Travel", "Food"]}).json()["interests"] == ["Food", "Travel"]
    assert client.put("/me/interests", headers=a, json={"interests": ["Crypto"]}).status_code == 400
    assert client.put("/me/interests", headers=a, json={"interests": ["Food"] * 11}).status_code == 400  # over maxPerUser (admin setting, default 10)

    # follow suggestions: interest matches first, never self / already-followed
    s = client.get("/onboarding/suggestions?limit=8", headers=a).json()
    ids = [x["user"]["id"] for x in s]
    assert s and "u5" not in ids and s[0]["reason"].startswith("Posts about")
    f = client.post("/onboarding/follow", headers=a, json={"ids": ids[:3] + ["u5", "nobody_x"]}).json()
    assert f["following"] + f["requested"] == 3 and f["results"]["u5"] == "skipped" and f["results"]["nobody_x"] == "skipped"
    again = client.get("/onboarding/suggestions?limit=30", headers=a).json()
    assert not ({x["user"]["id"] for x in again} & {k for k, v in f["results"].items() if v == "following"})

    # privacy presets round-trip
    g = client.post("/me/privacy-preset", headers=a, json={"preset": "ghost"}).json()
    assert g["private"] and not g["lastSeen"] and g["whoCanCall"] == "friends"
    assert client.get("/onboarding", headers=a).json()["preset"] == "ghost"
    assert client.post("/me/privacy-preset", headers=a, json={"preset": "open"}).json()["whoCanMessage"] == "everyone"
    assert client.get("/onboarding", headers=a).json()["preset"] == "open"
    assert client.post("/me/privacy-preset", headers=a, json={"preset": "wide"}).status_code == 422

    # progress + done
    assert client.post("/onboarding/progress", headers=a, json={"step": "follow"}).json() == {"step": "follow", "done": False}
    assert client.post("/onboarding/progress", headers=a, json={"step": "zzz"}).status_code == 400
    client.post("/onboarding/progress", headers=a, json={"step": "done", "done": True})
    ob = client.get("/onboarding", headers=a).json(); assert ob["done"] and ob["vibe"]["title"] and ob["interests"] == ["Food", "Travel"]


def test_onboarding_admin_switches(client, admin):
    a = u(client, "u6")
    base = client.get("/admin/config/layers", headers=admin).json().get("base") or {}
    base["defaults"] = {**(base.get("defaults") or {}), "onboarding": {"steps": ["welcome", "privacy", "done"]}}
    assert client.put("/admin/config/base", json=base, headers=admin).status_code == 200
    assert client.get("/onboarding", headers=a).json()["steps"] == ["welcome", "privacy", "done"]
    set_features(client, admin, onboardingV2=False)
    assert client.get("/onboarding", headers=a).status_code == 403
    assert client.post("/me/privacy-preset", headers=a, json={"preset": "open"}).status_code == 403
