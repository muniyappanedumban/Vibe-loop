from app import pet_fun as F

def test_switches_off_by_default():
    from app.config_resolver import BASE
    for k in ("petSounds", "petStickers", "petMagic"): assert BASE["features"][k] is False

def test_routes_closed_when_off(client, riya):
    for p in ("/pets/fun/sounds", "/pets/fun/stickers", "/pets/fun/magic"):
        assert client.get(p, headers=riya).status_code == 404

def test_sticker_defaults_cover_moods():
    from app.pet_care import MOODS
    assert set(F.STICKERS) <= set(MOODS)

def test_stories_closed_when_off(client, riya):
    assert client.get("/pets/fun/x/posts", headers=riya).status_code == 404
    assert client.post("/pets/fun/x/posts", json={"post": "p"}, headers=riya).status_code == 404

def test_month_totals_and_birthday():
    rows = [{"kind": "food", "paise": 50000, "at": 1_766_000_000_000}, {"kind": "vet", "paise": 20000, "at": 1_766_000_100_000}]
    m = F.month_totals(rows); assert m[0]["total"] == 70000 and m[0]["by"] == {"food": 50000, "vet": 20000}
    import datetime as dt
    now = int(dt.datetime(2026, 12, 21, 12, tzinfo=dt.timezone(dt.timedelta(hours=5, minutes=30))).timestamp() * 1000)
    assert F.days_to(12, 21, now) == 0 and F.days_to(12, 25, now) == 4 and F.days_to(1, 1, now) == 11

def test_book_parts(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    for k in ("petRoutine", "petPassport", "petVisits", "petSpend", "petBirthday", "petMemory", "petSitterSheet"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    pid = client.post("/addons/b12/pets", headers=riya, json={"name": "Bruno", "species": "dog"}).json()["id"]
    try:
        c = client.post(f"/pets/plan/{pid}/care", headers=riya, json={"kind": "vaccine", "title": "Rabies", "first": 1, "every": 365}).json()["care"][0]
        client.post(f"/pets/plan/{pid}/care/{c['id']}/done", headers=riya)
        p = client.get(f"/pets/fun/{pid}/passport", headers=riya).json(); assert p["done"][0]["title"] == "Rabies" and p["due"]
        assert client.post(f"/pets/fun/{pid}/visits", headers=riya, json={"at": 5, "text": "Ear check. All fine"}).json()["visits"][0]["short"] == "Ear check"
        assert client.post(f"/pets/fun/{pid}/spend", headers=riya, json={"kind": "food", "paise": 9900, "at": 1_766_000_000_000}).json()["months"][0]["total"] == 9900
        assert client.put(f"/pets/fun/{pid}/birthday", headers=riya, json={"month": 3, "day": 4}).json()["captions"][0] == "Happy birthday, Bruno!"
        assert client.put(f"/pets/fun/{pid}/memory", headers=riya, json={"words": "Good boy"}).json()["memory"]["words"] == "Good boy"
        assert "Rabies" in client.get(f"/pets/fun/{pid}/sitter", headers=riya).json()["text"]
    finally:
        client.delete(f"/addons/b12/pets/{pid}", headers=riya)

def test_board_and_diet(client, riya, admin, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    for k in ("petRoutine", "petWeight", "petPlaydates", "petAdoption", "petDiet", "petFood"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    pid = client.post("/addons/b12/pets", headers=riya, json={"name": "Bruno", "species": "dog"}).json()["id"]
    try:
        assert client.put(f"/pets/fun/{pid}/open/playdate", headers=riya, json={"city": "madurai", "note": "Evenings"}).json()["open"]["playdate"]["city"] == "Madurai"
        mine = client.get("/pets/fun/board/playdate?city=Madurai", headers=riya).json()["pets"]; assert all(p["id"] != pid for p in mine)   # own pet not shown to self
        seen = client.get("/pets/fun/board/playdate?city=Madurai", headers=admin)
        assert seen.status_code == 200 and any(p["id"] == pid for p in seen.json()["pets"])
        assert client.put(f"/pets/fun/{pid}/open/playdate", headers=riya, json={"city": "Madurai", "on": False}).json()["open"] == {}
        assert client.get(f"/pets/fun/{pid}/diet", headers=riya).json()["ready"] is False      # no vet check yet
    finally:
        client.delete(f"/addons/b12/pets/{pid}", headers=riya)
