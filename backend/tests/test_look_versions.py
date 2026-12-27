"""features.lookVersions (OFF): versions of a website's look — drafts (staff or RAJI), go live, go back; the live save stays the one store."""
from app import look_versions as LV, models as M
from app.cache import cache
from app.config_resolver import BASE
from app.site_look import EMPTY


def put(client, h, site="pages", was=EMPTY, **b): return client.put(f"/admin/site-look/{site}", headers=h, json={**EMPTY, **b, "was": was, "reason": "festival week"})


def test_off_by_default_and_the_live_save_is_version_one(client, admin):
    assert client.get("/admin/site-look/pages/versions", headers=admin).status_code == 404


def test_draft_go_live_and_go_back(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "lookVersions", True); cache.clear()
    assert client.get("/admin/site-look/pages/versions", headers=riya).status_code == 403 and client.get("/admin/site-look/nosuch/versions", headers=admin).status_code == 404
    r = put(client, admin, note="Made with care"); assert r.status_code == 200      # the ordinary save: version 1
    v = client.get("/admin/site-look/pages/versions", headers=admin).json(); assert v["live"] == 1 and [x["state"] for x in v["versions"]] == ["live"]
    assert client.get("/admin/site-look/pages/versions/1", headers=admin).json()["look"]["note"] == "Made with care"      # read from the live save, stored once
    d = client.post("/admin/site-look/pages/versions", headers=admin, json={"look": {**EMPTY, "note": "Diwali week"}, "note": "for Diwali"}).json(); assert d["n"] == 2 and d["state"] == "draft" and d["by"]
    assert client.get("/_site/").text.count("Diwali week") == 0      # a draft changes nothing for visitors
    assert client.post("/admin/site-look/pages/versions/2/live", headers=admin, json={"reason": "Diwali starts"}).json()["live"] == 2
    cache.clear(); assert "Diwali week" in client.get("/_site/").text and "Made with care" not in client.get("/_site/").text
    v = client.get("/admin/site-look/pages/versions", headers=admin).json(); st = {x["n"]: x["state"] for x in v["versions"]}; assert st == {2: "live", 1: "old"}
    assert client.get("/admin/site-look/pages/versions/1", headers=admin).json()["look"]["note"] == "Made with care"      # the look of before was kept at go-live
    assert client.post("/admin/site-look/pages/versions/1/live", headers=admin, json={"reason": "back to the old one"}).json()["live"] == 1      # go back
    cache.clear(); assert "Made with care" in client.get("/_site/").text
    assert client.post("/admin/site-look/pages/versions/1/live", headers=admin, json={"reason": "again"}).status_code == 409
    a = client.get("/admin/audit", headers=admin).text; assert "version 2 live, was 1" in a and "version 1 live, was 2" in a
    assert client.post("/admin/site-look/pages/versions", headers=admin, json={"look": {**EMPTY, "hidePages": ["about"]}, "note": "wrong site"}).status_code == 422      # the same rules as a save
    assert put(client, admin, was=client.get("/admin/site-look", headers=admin).json()["pages"]).status_code == 200      # back to empty for the other tests


def test_raji_drafts_only_the_allowed_words_or_says_it_could_not(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "lookVersions", True); cache.clear()
    from app import rji_models as RM
    monkeypatch.setattr(RM, "server_reply", lambda cfg, msgs: None)      # no model answers
    r = client.post("/admin/site-look/landing/versions/ask", headers=admin, json={"wish": "warmer words for the first screen"}).json()
    assert r["from"] == "raji" and r["drafted"] is False and "could not draft" in r["note"]
    monkeypatch.setattr(RM, "server_reply", lambda cfg, msgs: 'Sure: {"home.heroTitle": "Hello <b>India</b>", "title": "LoopVib", "evil": "x", "banner.text": "Warm welcome"}')
    r = client.post("/admin/site-look/landing/versions/ask", headers=admin, json={"wish": "warmer words for the first screen"}).json(); assert r["drafted"] is True
    look = client.get(f"/admin/site-look/landing/versions/{r['n']}", headers=admin).json()["look"]
    assert look["texts"]["home.heroTitle"] == "Hello India" and look["title"] == "LoopVib" and look["banner"]["text"] == "Warm welcome" and "evil" not in look and "evil" not in look["texts"]
    assert "Hello India" not in client.get("/_site/").text      # still a draft
