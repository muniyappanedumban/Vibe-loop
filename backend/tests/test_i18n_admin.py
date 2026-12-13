from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_coverage_edit_and_app_config(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"features": {"languagePacks": True}}).status_code == 200   # R100: other languages only once an admin turns languagePacks on (CE 2 Dec)
    from app.config_resolver import ALL_LANGS; assert client.put("/admin/languages", headers=admin, json={"available": ALL_LANGS, "default": "en"}).status_code == 200      # each language has its own switch, OFF by default (owner, 13 Dec)
    ov = client.get("/admin/i18n", headers=admin).json()
    ta = next(x for x in ov["languages"] if x["lang"] == "ta"); total = ov["keys"]; before = ta["translated"]
    assert total >= 20 and ta["missing"] == total - before
    r = client.put("/admin/i18n/ta", json={"strings": {"nav.Home": "முகப்பு", "name.tip": "பாராட்டு"}}, headers=admin).json()
    assert r["configVersion"] and r["changed"] >= 1
    rows = {x["key"]: x for x in client.get("/admin/i18n/ta", headers=admin).json()["rows"]}
    assert rows["nav.Home"]["text"] == "முகப்பு" and rows["nav.Home"]["english"] == "Hub" and not rows["nav.Home"]["missing"]
    cfg = client.get("/app-config?lang=ta").json()
    assert cfg["languages"]["strings"]["name.tip"] == "பாராட்டு"
    assert client.put("/admin/i18n/ta", json={"strings": {"bad key!": "x"}}, headers=admin).status_code == 400
    assert client.put("/admin/i18n/ta", json={"strings": {"nav.Home": "x" * 201}}, headers=admin).status_code == 400
    assert client.put("/admin/i18n/ta", json={"strings": {"name.tip": None}}, headers=admin).json()["changed"] == 1
    assert client.get("/admin/i18n/en", headers=admin).status_code == 200  # English is editable (base layer)
    assert client.get("/admin/i18n/zz", headers=admin).status_code == 404

def test_keys_export_import(client, admin):
    assert client.put("/admin/i18n/keys", json={"feed.empty": "Nothing here yet"}, headers=admin).json()["keys"] >= 1
    rows = {x["key"]: x for x in client.get("/admin/i18n/hi", headers=admin).json()["rows"]}
    assert rows["feed.empty"]["missing"] and rows["feed.empty"]["english"] == "Nothing here yet"
    csv = client.get("/admin/i18n/hi/export.csv", headers=admin)
    assert csv.status_code == 200 and csv.text.startswith("key,english,text") and "feed.empty" in csv.text
    assert client.post("/admin/i18n/hi/import", json={"csv": csv.text}, headers=admin).json()["changed"] == 0      # the file as it came changes nothing
    assert client.post("/admin/i18n/hi/import", json={"csv": "key,english,text\nfeed.empty,x,'\n"}, headers=admin).json()["changed"] == 0      # an older file
    bad = client.post("/admin/i18n/hi/import", json={"csv": "key,english,text\nfeed.empty,x,अभी कुछ नहीं\nbad key,x,y\n"}, headers=admin)
    assert bad.status_code == 400 and bad.json()["detail"]["errors"][0]["row"] == 2
    assert {x["key"]: x for x in client.get("/admin/i18n/hi", headers=admin).json()["rows"]}["feed.empty"]["missing"]  # all-or-nothing
    ok = client.post("/admin/i18n/hi/import", json={"csv": "key,english,text\nfeed.empty,x,अभी कुछ नहीं\nnav.Home,Hub,\n"}, headers=admin).json()
    assert ok["changed"] == 1
    db = SessionLocal(); acts = {a.action for a in db.query(M.Audit).filter(M.Audit.action.like("i18n.%"))}; db.close()
    assert {"i18n.keys", "i18n.export", "i18n.import"} <= acts

def test_rbac(client, riya):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "support"; db.commit(); email = u.email; db.close()
    h = login(client, email)
    for hd in (h, riya):
        assert client.get("/admin/i18n", headers=hd).status_code == 403
        assert client.put("/admin/i18n/ta", json={"strings": {"nav.Home": "x"}}, headers=hd).status_code == 403
        assert client.put("/admin/i18n/keys", json={"a.b": "x"}, headers=hd).status_code == 403


def test_lexicon_seed_status_meta_and_rename(client, admin):
    ov = client.get("/admin/i18n", headers=admin).json(); assert 11 <= ov["keys"] < 150  # name.* are brand words: not counted in coverage
    rows = {x["key"]: x for x in client.get("/admin/i18n/ta", headers=admin).json()["rows"]}
    assert rows["name.Cockpit"]["english"] == "Cockpit" and rows["ui.action.post"]["english"] == "Post"
    # machine-drafted import, then a staff edit marks one key reviewed
    client.post("/admin/i18n/ta/import", json={"csv": "key,text\nname.Cockpit,காக்பிட்\nui.action.post,பதிவிடு\n", "status": "machine"}, headers=admin)
    client.put("/admin/i18n/ta", json={"strings": {"ui.action.post": "இடு"}}, headers=admin)
    rows = {x["key"]: x for x in client.get("/admin/i18n/ta", headers=admin).json()["rows"]}
    assert rows["name.Cockpit"]["status"] == "machine" and rows["ui.action.post"]["status"] == "reviewed"
    assert client.put("/admin/i18n/ta", json={"status": {"name.Cockpit": "bogus"}}, headers=admin).status_code == 400
    assert client.put("/admin/i18n/ta/meta", json={"source": "native", "reviewed": True, "reviewer": "Native Reviewer", "native": True}, headers=admin).json()["reviewed"] is True
    assert client.put("/admin/i18n/hi/meta", json={"reviewed": True}, headers=admin).status_code == 400   # §13: reviewer + native required
    from app.config_resolver import ALL_LANGS; assert client.put("/admin/languages", headers=admin, json={"available": ALL_LANGS, "default": "en"}).status_code == 200
    assert client.put("/admin/config/base", headers=admin, json={"features": {"languagePacks": True}}).status_code == 200      # the app is told only about languages that are on
    meta = client.get("/app-config?lang=ta").json()["languages"]["meta"]
    assert meta["ta"]["source"] == "native" and meta["ta"]["reviewed"] and 0 < meta["ta"]["coverage"] <= 1 and meta.get("sat", {}).get("coverage", 0) < 1 and meta["en"]["coverage"] == 1
    assert meta["hi"]["source"] == "machine" and meta["hi"]["reviewed"] is False
    # rename a Lexicon name in English without an app release
    assert client.put("/admin/i18n/en", json={"strings": {"name.Cockpit": "Mission"}}, headers=admin).status_code == 200
    assert client.get("/app-config").json()["languages"]["strings"]["name.Cockpit"] == "Mission"
    en = {x["key"]: x for x in client.get("/admin/i18n/en", headers=admin).json()["rows"]}
    assert en["name.Cockpit"]["renamed"] and en["name.Cockpit"]["english"] == "Mission"
    assert client.put("/admin/i18n/en/meta", json={"reviewed": True}, headers=admin).status_code == 400


def test_native_review_of_machine_drafts(client, admin, riya, monkeypatch):
    """Owner yes, 13 Dec: reviewer per language, the draft beside the English, approve → reviewed and served even with langDrafts off."""
    from app import config, i18n_admin
    from app.config_resolver import BASE
    assert BASE["features"]["langReview"] is False and client.get("/admin/i18n/hi/review", headers=admin).status_code == 404
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "langReview", True)
    assert client.put("/admin/config/base", headers=admin, json={"features": {"languagePacks": True}}).status_code == 200
    from app.config_resolver import ALL_LANGS; assert client.put("/admin/languages", headers=admin, json={"available": ALL_LANGS, "default": "en"}).status_code == 200      # each language has its own switch, OFF by default (owner, 13 Dec)
    assert client.get("/admin/i18n/hi/review", headers=riya).status_code in (401, 403)
    q = client.get("/admin/i18n/hi/review?limit=3", headers=admin).json()
    assert q["total"] > 100 and q["left"] == q["total"] and len(q["items"]) == 3 and q["reviewer"] is None
    it = q["items"][0]; assert it["english"] and it["draft"]
    assert client.get("/app-config?lang=hi").json()["languages"]["strings"].get(it["key"]) is None          # an unapproved draft is not served (langDrafts off)
    assert client.put("/admin/i18n/hi/reviewer", json={"userId": "usr_riya"}, headers=admin).status_code == 422      # staff only
    assert client.put("/admin/i18n/hi/reviewer", json={"userId": "usr_admin"}, headers=admin).status_code == 200
    assert client.get("/admin/i18n/hi/review", headers=admin).json()["reviewer"]["id"] == "usr_admin"
    assert client.post("/admin/i18n/hi/review", json={"key": "no.such.key", "text": "x"}, headers=admin).status_code == 404
    r = client.post("/admin/i18n/hi/review", json={"key": it["key"], "text": it["draft"]}, headers=admin).json()
    assert r["status"] == "reviewed" and r["left"] == q["total"] - 1
    assert client.get("/app-config?lang=hi").json()["languages"]["strings"][it["key"]] == it["draft"]       # served now, with langDrafts still off
    with SessionLocal() as db: assert i18n_admin.key_status(db, "hi")[it["key"]] == "reviewed"
    assert it["key"] not in [x["key"] for x in client.get("/admin/i18n/hi/review?limit=200", headers=admin).json()["items"]]
    monkeypatch.setattr(i18n_admin, "reviewer_of", lambda db, lang: "someone_else")
    with SessionLocal() as db: role = db.get(M.User, "usr_admin").role
    if role != "owner": assert client.post("/admin/i18n/hi/review", json={"key": q["items"][1]["key"], "text": "x"}, headers=admin).status_code == 403
