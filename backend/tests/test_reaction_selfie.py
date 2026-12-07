"""L1284 Reaction Selfie (features.reactionSelfie, OFF): a photo reply marked as a selfie reacting to one message; the app shows it round."""
import pytest
from tests.test_v6 import upload_png
from app.config_resolver import BASE


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    return lambda: monkeypatch.setitem(BASE["features"], "reactionSelfie", True)


def _photo(client, h): return upload_png(client, h)


def test_off_then_a_photo_reply_marked_selfie(client, riya, on):
    first = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "selfie target"}).json()["id"]
    url = _photo(client, riya)
    body = {"text": "", "kind": "file", "replyTo": first, "selfie": True, "attachment": {"url": url}}
    assert client.post("/conv/cv_u1/messages", headers=riya, json=body).status_code == 403          # OFF
    on()
    m = client.post("/conv/cv_u1/messages", headers=riya, json=body).json()
    assert m["selfie"] is True and m["replyTo"]["id"] == first
    plain = client.post("/conv/cv_u1/messages", headers=riya, json={**body, "selfie": False}).json()
    assert "selfie" not in plain                                                                      # an ordinary photo reply stays as it was


def test_a_selfie_answers_a_message_and_is_a_photo(client, riya, on):
    on()
    url = _photo(client, riya)
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "", "kind": "file", "selfie": True, "attachment": {"url": url}}).status_code == 400   # no replyTo
    first = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "words only"}).json()["id"]
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "hi", "replyTo": first, "selfie": True}).status_code == 400   # no photo
