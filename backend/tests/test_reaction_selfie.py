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


def test_not_in_a_sealed_message(client, riya, on):
    """A sealed message's selfie mark would sit in the clear beside its ciphertext (bg vibeloop2's read): refused, and nothing is stored.
    (A forward starts a fresh meta holding only the forward count, routes_chat.forward, so a selfie mark never travels.)"""
    on()
    first = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "sealed target"}).json()["id"]
    sealed = {"text": "", "replyTo": first, "selfie": True, "enc": {"v": 2, "nonce": "bm9uY2Vub25jZW5vbmNlbm9uY2U=", "box": "Ym94", "senderKey": "a2V5"}}
    assert client.post("/conv/cv_u1/messages", headers=riya, json=sealed).status_code >= 400
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        assert db.query(M.ChatMsg).filter(M.ChatMsg.reply_to == first).count() == 0
