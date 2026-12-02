"""ONE LIST 923 saved searches: off by default, per person and per module, normalised, capped, never visible to others."""
import pytest
from app.config_resolver import BASE
from app import routes_saved_search
from tests.conftest import login


@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "savedSearches", True)


def test_off_when_switched_off(client, riya, monkeypatch):
    import app.config_resolver as _CR; [monkeypatch.setitem(_CR.BASE["features"], _k, False) for _k in ("savedSearches",)]   # R112 put these ON in BASE; this test checks the switch when OFF
    assert client.get("/me/saved-searches", headers=riya).status_code == 403
    assert client.post("/me/saved-searches", headers=riya, json={"q": "coffee"}).status_code == 403


def test_save_list_move_to_top_remove(client, riya, on):
    assert client.post("/me/saved-searches", headers=riya, json={"q": "  Filter   Coffee "}).json()["items"][0]["q"] == "filter coffee"
    client.post("/me/saved-searches", headers=riya, json={"q": "#salem"})
    items = client.post("/me/saved-searches", headers=riya, json={"q": "filter coffee"}).json()["items"]
    assert [x["q"] for x in items] == ["filter coffee", "#salem"]                       # again = to the top, no duplicate
    assert client.get("/me/saved-searches?module=hush", headers=riya).json()["items"] == []   # Glow and Hush apart
    assert [x["q"] for x in client.delete("/me/saved-searches?q=FILTER%20coffee", headers=riya).json()["items"]] == ["#salem"]
    assert client.post("/me/saved-searches", headers=riya, json={"q": "   "}).status_code == 400


def test_cap_and_isolation(client, riya, on, monkeypatch):
    monkeypatch.setattr(routes_saved_search, "MAX", 2)
    client.post("/me/saved-searches", headers=riya, json={"q": "a"}); client.post("/me/saved-searches", headers=riya, json={"q": "b"})
    assert client.post("/me/saved-searches", headers=riya, json={"q": "c"}).status_code == 409
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get("/me/saved-searches", headers=other).json()["items"] == []        # nobody else sees my list


def test_signed_out(client):
    assert client.get("/me/saved-searches").status_code == 401


def test_a_privacy_change_meanwhile_survives_a_save(client, riya, on):
    """SS1: the save re-reads users.social under a row lock, so a change made after this request loaded the person is kept.
    (By id: one email can hold up to 5 accounts, so a lookup by email is not unique.)"""
    from sqlalchemy import select
    from app import models as M
    from app.db import SessionLocal
    from app.routes_saved_search import save, SaveIn
    with SessionLocal() as a, SessionLocal() as b:
        ua = a.get(M.User, "usr_riya"); _ = ua.social   # request A has loaded Riya
        ub = b.get(M.User, "usr_riya")
        ub.social = {**(ub.social or {}), "privacy": {**((ub.social or {}).get("privacy") or {}), "privateAccount": True}}; b.commit()  # another phone
        save(SaveIn(q="coffee"), ua, a)
    with SessionLocal() as c:
        s = c.get(M.User, "usr_riya").social
        assert s["privacy"]["privateAccount"] is True and s["savedSearches"]["glow"][0]["q"] == "coffee"
