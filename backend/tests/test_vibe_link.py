"""R167.13 VibeLink (features.vibeLink, OFF): a one-time link to a time-limited 1:1 chat that allows only what its maker chose."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u
from tests.test_hardening import PNG


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("vibeLink", "chatMedia"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.post("/vibe-link", headers=riya, json={"hours": 2}).status_code == 404


def test_once_words_only_and_it_ends(client, riya, on):
    a6 = u(client, "u5")      # not riya's friend
    with SessionLocal() as db: assert not db.get(M.Friend, ("usr_riya", "u5"))
    code = client.post("/vibe-link", headers=riya, json={"hours": 2}).json()["code"]
    c = client.post("/vibe-link/use", headers=a6, json={"code": code}); assert c.status_code == 200, c.text; cid = c.json()["id"]
    assert client.post("/vibe-link/use", headers=u(client, "u6"), json={"code": code}).status_code == 404      # once
    assert client.post(f"/conv/{cid}/messages", headers=a6, json={"text": "hello from the stall"}).status_code == 200
    up = client.post("/media", headers=a6, files={"file": ("a.png", PNG, "image/png")}).json()["url"]
    assert client.post(f"/conv/{cid}/messages", headers=a6, json={"attachment": {"url": up}}).status_code == 403     # words only
    with SessionLocal() as db:
        x = db.get(M.Conv, cid); st = {k: (dict(v) if isinstance(v, dict) else v) for k, v in x.state.items()}; st["_link"]["until"] = 1; x.state = st; db.commit()
    assert client.post(f"/conv/{cid}/messages", headers=a6, json={"text": "still there?"}).status_code == 403          # ended


def test_an_existing_chat_is_never_narrowed_and_the_maker_can_end_early(client, riya, on):
    a5 = u(client, "u5")
    cid = client.post("/conv", headers=a5, json={"members": ["usr_riya"]}).json()["id"]          # they already chat (riya accepts)
    client.patch(f"/conv/{cid}", headers=riya, json={"accept": True})
    code = client.post("/vibe-link", headers=riya, json={"hours": 1}).json()["code"]
    assert client.post("/vibe-link/use", headers=a5, json={"code": code}).json()["id"] == cid
    with SessionLocal() as db: assert "_link" not in db.get(M.Conv, cid).state                 # nothing was needed: the chat stays as it was
    assert client.post(f"/conv/{cid}/messages", headers=a5, json={"text": "still ours"}).status_code == 200
    a6 = u(client, "u6"); c2 = client.post("/vibe-link", headers=riya, json={"hours": 5}).json()["code"]
    with SessionLocal() as db:
        x = db.get(M.User, "usr_riya"); x.profile = {**(x.profile or {}), "who_can_message": "nobody"}; db.commit()
    with SessionLocal() as db: friends = db.get(M.Friend, ("usr_riya", "u6")) is not None
    if not friends:
        cid2 = client.post("/vibe-link/use", headers=a6, json={"code": c2}).json()["id"]
        ln = lambda h: next(c for c in client.get("/conv", headers=h).json() if c["id"] == cid2)["link"]      # the app offers "End now" to its maker only
        assert ln(riya)["mine"] is True and ln(a6)["mine"] is False and ln(a6)["until"] > M.now_ms()
        assert client.post(f"/vibe-link/{cid2}/end", headers=a6).status_code == 404                 # only its maker
        assert client.post(f"/vibe-link/{cid2}/end", headers=riya).status_code == 200
        assert client.post(f"/conv/{cid2}/messages", headers=a6, json={"text": "x"}).status_code == 403
