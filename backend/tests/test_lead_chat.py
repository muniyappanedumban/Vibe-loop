"""Owner 12 Dec, leads part B: chat with a lead (features.leadChat, OFF) and a Hush group made for a lead form."""
import pytest
from app import models as M, routes_leadforms as L
from app.db import SessionLocal
from tests.test_lead_forms import person, setup
from tests.test_lead_invites import respond
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "leadChat", True); monkeypatch.setitem(BASE["features"], "adsManager", True); cache.clear()


def _rid(client, code, h, i, mkt=True):
    r = respond(client, code["web"], h, i, mkt); assert r.status_code == 200, r.text; return r.json()["id"]


def test_off_by_default(client, admin, riya):
    f, code = setup(client, admin, riya); rid = _rid(client, code, person("usr_lc_off"), 1)
    assert client.post(f"/lead-forms/{f['id']}/responses/{rid}/chat", headers=riya, json={}).status_code == 404
    assert client.post(f"/lead-forms/{f['id']}/auto-group", headers=riya).status_code == 404


def test_chat_only_with_consent_and_only_the_owner(client, admin, riya, on):
    f, code = setup(client, admin, riya)
    yes = _rid(client, code, person("usr_lc_yes"), 2); no = _rid(client, code, person("usr_lc_no"), 3, mkt=False)
    r = client.post(f"/lead-forms/{f['id']}/responses/{yes}/chat", headers=riya, json={"module": "hush"}); assert r.status_code == 200, r.text
    with SessionLocal() as db:
        c = db.get(M.Conv, r.json()["convId"]); assert not c.group and set(c.members) == {"usr_riya", "usr_lc_yes"}
        assert db.get(L.LeadResponse, yes).status == "contacted"
    assert client.post(f"/lead-forms/{f['id']}/responses/{yes}/chat", headers=riya, json={}).json()["convId"] == r.json()["convId"]   # one chat per pair
    assert client.post(f"/lead-forms/{f['id']}/responses/{no}/chat", headers=riya, json={}).status_code == 403
    assert client.post(f"/lead-forms/{f['id']}/responses/{yes}/chat", headers=person("usr_lc_other"), json={}).status_code == 404


def test_auto_group_once_and_people_still_join_only_by_saying_yes(client, admin, riya, on):
    f, code = setup(client, admin, riya)
    g = client.post(f"/lead-forms/{f['id']}/auto-group", headers=riya).json(); assert g["made"] and g["cap"] >= 1
    assert client.post(f"/lead-forms/{f['id']}/auto-group", headers=riya).json() == {**g, "made": False}
    with SessionLocal() as db: c = db.get(M.Conv, g["convId"]); assert c.group and c.members == ["usr_riya"]
    a = person("usr_lc_g1"); _rid(client, code, a, 5)
    assert client.post(f"/lead-forms/{f['id']}/invites", headers=riya, json={"all": True}).json()["queued"] == 1
    with SessionLocal() as db: assert db.get(M.Conv, g["convId"]).members == ["usr_riya"]           # invited, not added
    assert client.post(f"/me/group-invites/{f['id']}/accept", headers=a).json()["result"] == "joined"
