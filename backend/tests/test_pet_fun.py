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
