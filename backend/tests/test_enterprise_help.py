"""Enterprise help pages: off means 404; the starter adds the category once and never overwrites a page; readers see the pages only while entHelp is on."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.enterprise_help import CAT, STARTER
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture
def cfg(monkeypatch):
    from app import config
    from app.config_resolver import BASE
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def turn(**kw):
        for k, v in kw.items(): monkeypatch.setitem(BASE["features"], k, v)
        cache.clear()
    return turn


def test_off_by_default_and_registered(client, cfg):
    from app.config_resolver import BASE
    from app import feature_registry as FR
    assert BASE["features"]["entHelp"] is False and FR.META["entHelp"][3] == ["enterprise"] and CAT["feature"] == "entHelp"
    admin = login(client, "admin@vibeloop.app"); riya = login(client, "riya@vibeloop.app")
    assert client.post("/admin/ent/help/starter", headers=admin).status_code == 404
    assert client.get("/ent/help", headers=riya).status_code == 404
    assert client.get("/ent/help").status_code in (401, 403)


def test_starter_adds_once_and_readers_need_the_switch(client, cfg):
    admin = login(client, "admin@vibeloop.app"); riya = login(client, "riya@vibeloop.app")
    cfg(adsManager=True, enterprise=True)
    assert client.post("/admin/ent/help/starter", headers=riya).status_code == 403          # staff with the content permission only
    r = client.post("/admin/ent/help/starter", headers=admin); assert r.status_code == 200, r.text
    assert r.json() == {"category": True, "pages": [s[0] for s in STARTER], "shown": False}
    assert client.get("/ent/help", headers=riya).status_code == 404                           # entHelp still off
    assert all(a["slug"] not in {s[0] for s in STARTER} for a in client.get("/support/help").json()["items"])
    with SessionLocal() as db: p = db.get(M.Page, "ent-request"); p.title = "Edited by staff"; db.commit()
    again = client.post("/admin/ent/help/starter", headers=admin).json(); assert again["category"] is False and again["pages"] == []
    cfg(entHelp=True)
    got = client.get("/ent/help", headers=riya).json()["items"]
    assert {a["slug"] for a in got} == {s[0] for s in STARTER} and next(a for a in got if a["slug"] == "ent-request")["title"] == "Edited by staff"
    assert [a["slug"] for a in got] == [s[0] for s in STARTER]                                # the order the starter wrote them in
    assert "ent-request" in {a["slug"] for a in client.get("/support/help").json()["items"]}
    with SessionLocal() as db: db.get(M.Page, "ent-frozen").published = False; db.commit()    # staff turn one page off
    assert "ent-frozen" not in {a["slug"] for a in client.get("/ent/help", headers=riya).json()["items"]}
    cfg(enterprise=False); assert client.get("/ent/help", headers=riya).status_code == 404


def test_pages_make_no_claims_the_owner_ruled_out():
    text = " ".join(" ".join(s) for s in STARTER)
    assert "lifetime" not in text.lower() and "—" not in text
