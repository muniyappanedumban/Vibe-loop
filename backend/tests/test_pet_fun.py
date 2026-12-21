from app import pet_fun as F

def test_week_counts_last_seven_days():
    now = 10 * F.DAY
    moods = [{"mood": "happy", "at": now - 1000}, {"mood": "happy", "at": now - 2000}, {"mood": "sad", "at": now - 1000},
             {"mood": "calm", "at": now - 3 * F.DAY + 5}, {"mood": "sleepy", "at": now - 8 * F.DAY}]
    d = F.week(moods, now)
    assert len(d) == 7 and d[-1]["counts"] == {"happy": 2, "sad": 1} and d[-1]["top"] == "happy"
    assert d[4]["top"] == "calm" and all("sleepy" not in x["counts"] for x in d)

def test_switches_off_by_default():
    from app.config_resolver import BASE
    for k in ("petMoodWeek", "petSounds", "petStickers", "petMagic"): assert BASE["features"][k] is False

def test_routes_closed_when_off(client, riya):
    for p in ("/pets/fun/sounds", "/pets/fun/stickers", "/pets/fun/magic"):
        assert client.get(p, headers=riya).status_code == 404

def test_sticker_defaults_cover_moods():
    from app.pet_care import MOODS
    assert set(F.STICKERS) <= set(MOODS)
