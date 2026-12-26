from app import raji_life as R

def test_errand_steps_ordered_and_unique():
    s = R.steps("buy milk and pay EB bill, then book a cab; buy milk")
    assert [x["text"] for x in s] == ["Pay EB bill", "Book a cab", "Buy milk"]

def test_packer_groups():
    b = R.pack(R.PackIn(place="hills", days=3, weather=["rain"], who=["kids"]))
    assert "Clothes for 3 days" in b["Basics"] and "Sweater or jacket" in b["For the place"] and "Umbrella or raincoat" in b["For the weather"] and "Snacks" in b["For who travels"]

def test_recap_and_coach():
    assert R.recap(R.DayIn()) == ["A quiet day. Tomorrow is a fresh start."]
    assert len(R.recap(R.DayIn(steps=5000, tasks=1, focus=30, water=6))) == 3
    c = R.coach({"walk": 6, "read": 2}); assert c["focus"] == "read" and c["goal"] == 4
    assert R.coach({"walk": 7})["focus"] is None

def test_all_off(client, riya):
    from app.config_resolver import BASE
    assert all(BASE["features"][k] is False for k in R.KEYS)
    assert client.post("/rji/life/errands", json={"text": "buy milk"}, headers=riya).status_code == 404
    assert client.post("/rji/life/gifts", json={"likes": ["books"], "budget": 50000}, headers=riya).status_code == 404

def test_gifts_runs_when_on(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    for k in ("rji", "raji01", "rajiGifts", "shop"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    r = client.post("/rji/life/gifts", json={"likes": ["books"], "budget": 50000}, headers=riya)
    assert r.status_code == 200, r.text; assert "gifts" in r.json()

def test_family_roles(client, riya, admin, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    from app import rji_ai
    monkeypatch.setitem(BASE["features"], "rajiFamily", True); monkeypatch.setitem(BASE["features"], "rji", True); monkeypatch.setattr(rji_ai, "on_for", lambda db, u: True); cache.clear()
    me = client.get("/me", headers=riya).json()["id"]; ad = client.get("/me", headers=admin).json()["id"]
    r = client.put("/rji/family", headers=riya, json={"members": [{"uid": ad, "role": "view"}]}); assert r.status_code == 200, r.text; assert r.json()["members"][ad] == {"role": "view", "ok": False}
    assert client.get(f"/rji/family/{me}/items", headers=admin).status_code == 404          # not accepted yet
    assert client.post(f"/rji/family/{me}/answer", headers=admin, json={"ok": True}).status_code == 200
    assert client.get(f"/rji/family/{me}/items", headers=admin).json()["role"] == "view"
    assert client.post(f"/rji/family/{me}/items", headers=admin, json={"text": "Milk"}).status_code == 403
    assert client.post(f"/rji/family/{me}/items", headers=riya, json={"text": "Milk"}).json()["items"][0]["text"] == "Milk"
    assert client.post(f"/rji/family/{me}/answer", headers=admin, json={"ok": False}).status_code == 200
    assert client.get(f"/rji/family/{me}/items", headers=admin).status_code == 404
