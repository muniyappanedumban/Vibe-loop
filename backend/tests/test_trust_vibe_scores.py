"""R72 slice 4: the person's own trust score and today's vibe (features.trustScore, vibeMeter OFF). Only ever about oneself."""
from app.config_resolver import BASE


def test_off_by_default_then_only_about_oneself(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.get("/me/trust-score", headers=riya).status_code == 404
    assert client.get("/me/vibe-score", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "trustScore", True); monkeypatch.setitem(BASE["features"], "vibeMeter", True)
    t = client.get("/me/trust-score", headers=riya).json()
    assert 0 <= t["score"] <= 100 and t["score"] == sum(t["parts"].values()) and all(t["parts"][k] <= t["max"][k] for k in t["parts"])
    before = client.get("/me/vibe-score", headers=riya).json()["score"]
    client.post("/status", headers=riya, json={"kind": "text", "text": "a good day"})
    after = client.get("/me/vibe-score", headers=riya).json()
    assert after["counts"]["moods"] >= 1 and after["score"] >= min(100, before + 15)
    assert client.get("/me/trust-score").status_code in (401, 403)       # nobody else's, never anonymous


def test_word_cards_come_from_the_team_and_say_who_checked(client, riya, admin, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.get("/word-cards", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "wordCards", True)
    assert client.get("/word-cards", headers=riya).json()["items"] == []          # empty until somebody adds checked words
    assert client.put("/admin/word-cards", headers=riya, json={"items": []}).status_code in (401, 403)
    card = {"word": "water", "lang": "en", "other": "पानी", "otherLang": "hi", "checkedBy": "Reviewer One"}
    assert client.put("/admin/word-cards", headers=admin, json={"items": [{**card, "checkedBy": ""}]}).status_code == 422
    assert client.put("/admin/word-cards", headers=admin, json={"items": [card]}).status_code == 200
    got = client.get("/word-cards", headers=riya).json()["items"]
    assert got == [{k: v for k, v in card.items() if k != "checkedBy"} | {"note": ""}]


def test_music_sticker_takes_only_our_own_sounds(client, riya, monkeypatch):
    from app import config
    from app.db import SessionLocal
    from app.models_sounds import Sound
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        db.merge(Sound(id="snd_own_t", title="Our hum", source="original", status="active", url="/media/a.m4a", created_by=me))
        db.merge(Sound(id="snd_lib_t", title="Licensed", source="library", status="active", url="/media/b.m4a", created_by=me)); db.commit()
    sid = client.post("/sparks", headers=riya, json={"hue": 10, "text": "music test", "hours": 1}).json()["id"]
    assert client.post(f"/sparks/{sid}/stickers", headers=riya, json={"kind": "music", "soundId": "snd_own_t"}).status_code == 403   # OFF
    monkeypatch.setitem(BASE["features"], "musicSticker", True)
    assert client.post(f"/sparks/{sid}/stickers", headers=riya, json={"kind": "music", "soundId": "snd_lib_t"}).status_code == 400
    r = client.post(f"/sparks/{sid}/stickers", headers=riya, json={"kind": "music", "soundId": "snd_own_t"})
    assert r.status_code == 200 and r.json()["kind"] == "music"
