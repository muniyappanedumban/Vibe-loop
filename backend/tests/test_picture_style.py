"""One standing photoreal picture style (owner 29 Dec 2026): off by default, admin-editable, added once after the person's words on every drawing path."""
from app import picture_style as S
from app.config_resolver import BASE
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal

def _u(db): return db.scalar(select(M.User).where(M.User.email == "u1@demo.vibeloop.app"))


def test_default_is_the_owners_words_and_the_switch_starts_off():
    assert BASE["features"]["photorealStyle"] is False and "cartoon" in S.DEFAULT and "photorealistic" in S.DEFAULT
    assert S.join("a kite", "cinematic light") == "a kite, cinematic light"
    assert S.join("a kite, Cinematic Light", "cinematic light") == "a kite, Cinematic Light"      # never twice
    assert S.join("", "x") == "x" and S.join("  a   kite ", "") == "a kite"

def test_off_leaves_the_words_alone_and_on_adds_the_set_text(client, admin, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db: assert S.styled(db, "a kite", _u(db)) == "a kite"
    d = client.get("/admin/picture-style", headers=admin).json(); assert d["on"] is False and d["isDefault"] is True and d["text"] == S.DEFAULT
    monkeypatch.setitem(BASE["features"], "photorealStyle", True)
    with SessionLocal() as db: assert S.styled(db, "a kite", _u(db)) == "a kite, " + S.DEFAULT
    d = client.put("/admin/picture-style", headers=admin, json={"text": "  soft   studio light  "}).json(); assert d["text"] == "soft studio light" and d["isDefault"] is False
    with SessionLocal() as db: assert S.styled(db, "a kite", _u(db)) == "a kite, soft studio light"
    assert client.put("/admin/picture-style", headers=admin, json={"text": ""}).json()["isDefault"] is True
    assert client.put("/admin/picture-style", headers=admin, json={"text": "x" * 1300}).status_code == 422
