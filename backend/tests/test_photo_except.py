"""R163 profile-photo privacy "except chosen people" (features.photoExcept, OFF): the people on hush.photoHideFrom never get the chat photo, whatever photoVisibility says."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "photoExcept", True); cache.clear(); yield; cache.clear()


def photo(client, h):
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.avatar_chat = "/media/riyaface.jpg"; x.avatar_social = None; db.commit()
    return client.get("/users/usr_riya", headers=h).json().get("avatar") if client.get("/users/usr_riya", headers=h).status_code == 200 else \
        next((m.get("avatar") for c in client.get("/conv", headers=h).json() for m in c["members"] if m["id"] == "usr_riya"), "absent")


def test_off_refuses_a_list_and_emptying_always_works(client, riya):
    assert client.patch("/me/hush-settings", headers=riya, json={"photoHideFrom": ["u1"]}).status_code == 403
    assert client.patch("/me/hush-settings", headers=riya, json={"photoHideFrom": []}).status_code == 200


def test_hidden_from_the_chosen_only(client, riya, on):
    a1, a4 = u(client, "u1"), u(client, "u4")
    assert client.patch("/me/hush-settings", headers=riya, json={"photoVisibility": "everyone", "photoHideFrom": ["u1", "nobody_here", "usr_riya"]}).status_code == 200
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").settings["hush"]["photoHideFrom"] == ["u1"]      # unknown ids and oneself fall out
    from app.v2common import VIEWER, photo_visible
    with SessionLocal() as db:
        r = db.get(M.User, "usr_riya"); r.avatar_chat = "/media/riyaface.jpg"
        for who, sees in (("u1", False), ("u4", True), ("usr_riya", True)):
            t = VIEWER.set({"id": who, "lsv": True})
            try: assert photo_visible(r) is sees, who
            finally: VIEWER.reset(t)
