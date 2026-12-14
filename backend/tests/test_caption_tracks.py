"""L1636 translated caption tracks (features.captionTracks OFF): same times, original kept, machine until the author saves."""
from app import local_ai
from tests.test_captions import _video_post
from tests.test_v5 import set_features


def test_tracks(client, riya, admin, monkeypatch):
    pid = _video_post(client, riya)
    assert client.get(f"/posts/{pid}/captions/tracks", headers=riya).status_code == 403
    set_features(client, admin, captionTracks=True)
    assert client.post(f"/posts/{pid}/captions/tracks/hi/translate", headers=riya).status_code == 409   # nothing to translate yet
    client.put(f"/posts/{pid}/captions", headers=riya, json={"captions": [{"text": "chai time", "at": 0.5, "until": 2}]})
    monkeypatch.setattr(local_ai, "translate_text", lambda t, lang, source="auto": {"text": "चाय का समय", "target": lang})
    r = client.post(f"/posts/{pid}/captions/tracks/hi/translate", headers=riya).json()
    assert r["machine"] is True and r["captions"] == [{"at": 0.5, "until": 2, "align": "center", "style": "clean", "text": "चाय का समय"}]
    assert client.post(f"/posts/{pid}/captions/tracks/xx/translate", headers=riya).status_code == 422
    assert client.post(f"/posts/{pid}/captions/tracks/hi/translate", headers=admin).status_code == 404     # only the author
    r = client.put(f"/posts/{pid}/captions/tracks/hi", headers=riya, json={"captions": [{"text": "चाय टाइम", "at": 0.5, "until": 2}]}).json()
    assert r["machine"] is False and r["langs"] == ["hi"]
    assert client.get(f"/posts/{pid}/captions", headers=riya).json()["captions"][0]["text"] == "chai time"   # the original stays
    assert client.delete(f"/posts/{pid}/captions/tracks/hi", headers=riya).json()["langs"] == []
