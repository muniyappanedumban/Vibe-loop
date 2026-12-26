"""R164 L1208 Batch Drop (older address; features.chatMultiSend, OFF): several files in one send, by the one way of sending; one bad file sends none."""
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
    for k in ("chatMultiSend", "chatMedia"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()


def up(client, h, n=b"a"): return client.post("/media", headers=h, files={"file": (f"{n.decode()}.png", PNG + n, "image/png")}).json()["url"]


def test_off(client, riya):
    assert client.post("/conv/cv_u1/batch", headers=riya, json={"urls": ["/media/a.png", "/media/b.png"]}).status_code == 404


def test_files_not_mine_send_nothing_then_each_is_sent(client, riya, on):
    a, b = up(client, riya, b"a"), up(client, riya, b"b"); theirs = up(client, u(client, "u1"), b"c")
    with SessionLocal() as db: before = db.query(M.ChatMsg).filter_by(conv_id="cv_u1").count()
    assert client.post("/conv/cv_u1/batch", headers=riya, json={"urls": [a, theirs]}).status_code == 400
    with SessionLocal() as db: assert db.query(M.ChatMsg).filter_by(conv_id="cv_u1").count() == before      # nothing sent
    r = client.post("/conv/cv_u1/batch", headers=riya, json={"urls": [a, b], "text": "two photos"}).json()["messages"]
    assert len(r) == 2 and r[0]["text"] == "two photos" and r[1]["text"] == "" and all(m["attachment"] for m in r)
