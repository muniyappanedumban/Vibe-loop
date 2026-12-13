"""RJI help for a company (features.entRji, OFF): 404 until every switch and the company's own switch are on; figures follow the asker's role
and part of the company; another company's figures are never reached; help answers come only from published Enterprise help pages."""
import pytest
from app.db import SessionLocal
from app.enterprise_models import EntCompany
from tests.conftest import login
from tests.test_enterprise import brand, member, open_company, rows
pytestmark = pytest.mark.usefixtures("dated")
KEYS = ("enterprise", "entBulkSetup", "entRequestForm", "adsManager", "ads", "rji")


@pytest.fixture
def turn(client, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def f(**kw):
        for k, v in kw.items(): monkeypatch.setitem(BASE["features"], k, v)
        cache.clear()
    f(**{k: True for k in KEYS}); return f

def rji_for(cid, yes=True):
    with SessionLocal() as db: co = db.get(EntCompany, cid); co.features = {**co.features, "rji": yes}; db.commit()

def ask(c, h, q): return c.post("/ent/rji/ask", json={"question": q}, headers=h)


def test_off_until_every_switch_and_the_company_say_yes(client, turn):
    from app.config_resolver import BASE
    from app import feature_registry as FR
    assert "enterprise" in FR.META["entRji"][3]
    admin = login(client, "admin@vibeloop.app"); riya = login(client, "riya@vibeloop.app"); cid = open_company(client, admin, riya)
    assert BASE["features"]["entRji"] is False and client.get("/ent/rji", headers=riya).status_code == 404 and ask(client, riya, "how many branches").status_code == 404
    turn(entRji=True); assert client.get("/ent/rji", headers=riya).status_code == 404      # the company's own switch is still off
    rji_for(cid); assert client.get("/ent/rji", headers=riya).status_code == 200
    turn(rji=False); assert ask(client, riya, "how many branches").status_code == 404      # RJI AI itself off
    turn(rji=True, enterprise=False); assert ask(client, riya, "how many branches").status_code == 404
    turn(enterprise=True); assert ask(client, login(client, "u3@demo.vibeloop.app"), "how many branches").status_code == 404      # not a member of any company
    assert client.post("/ent/rji/ask", json={"question": "how many branches"}).status_code in (401, 403)


def test_figures_follow_role_and_part_and_stay_in_the_company(client, turn):
    turn(entRji=True); admin = login(client, "admin@vibeloop.app"); riya = login(client, "riya@vibeloop.app")
    cid = open_company(client, admin, riya); rji_for(cid); b1, b2 = brand(cid, "Nila Kitchen"), brand(cid, "Chai Corner")
    r = client.post("/ent/branches/import", json={"csv": rows(f"A,North A,{b1},North,,", f"B,South A,{b1},South,,", f"C,North C,{b2},North,,"), "idem": "three-rows"}, headers=riya); assert r.status_code == 200, r.text
    a = ask(client, riya, "How many branches do we have?").json(); assert a["kind"] == "data" and a["answer"].startswith("3 branches:") and a["automated"] is True
    assert "2 brands" in ask(client, riya, "how many brands").json()["answer"] and "Chai Corner" in ask(client, riya, "list our brands").json()["answer"]
    assert "₹0" in ask(client, riya, "what is our spending limit").json()["answer"] and ask(client, riya, "are we frozen?").json()["answer"] == "Your company is active."
    h, uid = member(client, riya, "u2@demo.vibeloop.app", "campaign_manager")
    assert ask(client, h, "how many branches").json()["answer"].startswith("0 branches")      # no part chosen yet: nothing
    assert client.put(f"/ent/people/{uid}/scope", json={"brandIds": [b1], "zones": ["North"]}, headers=riya).status_code == 200
    a = ask(client, h, "how many branches").json(); assert a["answer"].startswith("1 branches in the part of the company you look after")
    a = ask(client, h, "how many brands").json(); assert a["answer"].startswith("1 brands") and "Chai Corner" not in a["answer"]
    for q in ("how many people are in the team", "what is our spending limit"):
        a = ask(client, h, q).json(); assert a["kind"] == "refused" and "can't see that" in a["answer"], q
    assert "campaign manager" in ask(client, h, "what is my role").json()["answer"] and "people" not in client.get("/ent/rji", headers=h).json()["topics"]
    h, uid = member(client, riya, "u3@demo.vibeloop.app", "billing_manager"); assert client.put(f"/ent/people/{uid}/scope", json={"brandIds": [b1]}, headers=riya).status_code == 200
    assert ask(client, h, "what is our spending limit").json()["kind"] == "refused" and "limits" not in client.get("/ent/rji", headers=h).json()["topics"]      # one brand only: not the whole company's limits (vibeloop6)
    kabir = login(client, "u5@demo.vibeloop.app"); c2 = open_company(client, admin, kabir, "Other Retail Group"); rji_for(c2)
    assert ask(client, kabir, "how many branches").json()["answer"].startswith("0 branches") and "Nila" not in ask(client, kabir, "list our brands").json()["answer"]


def test_help_answers_come_only_from_published_enterprise_pages(client, turn):
    turn(entRji=True); admin = login(client, "admin@vibeloop.app"); riya = login(client, "riya@vibeloop.app"); rji_for(open_company(client, admin, riya))
    q = "How do I add many branches from a file?"
    a = ask(client, riya, q).json(); assert a["kind"] == "none" and a["answer"] is None and a["contact"] is True      # help pages off: no answer, nothing invented
    turn(entHelp=True); assert client.post("/admin/ent/help/starter", headers=admin).status_code == 200
    a = ask(client, riya, q).json(); assert a["kind"] == "help" and a["source"]["slug"] == "ent-bulk-branches" and a["automated"] is True
    assert client.get("/ent/rji", headers=riya).json()["helpPages"] >= 7
    assert ask(client, riya, "what is the weather on the moon today").json()["kind"] == "none"
