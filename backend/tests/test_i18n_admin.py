from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_coverage_edit_and_app_config(client, admin):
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
    assert client.get("/admin/i18n/en", headers=admin).status_code == 400
    assert client.get("/admin/i18n/zz", headers=admin).status_code == 404

def test_keys_export_import(client, admin):
    assert client.put("/admin/i18n/keys", json={"feed.empty": "Nothing here yet"}, headers=admin).json()["keys"] >= 1
    rows = {x["key"]: x for x in client.get("/admin/i18n/hi", headers=admin).json()["rows"]}
    assert rows["feed.empty"]["missing"] and rows["feed.empty"]["english"] == "Nothing here yet"
    csv = client.get("/admin/i18n/hi/export.csv", headers=admin)
    assert csv.status_code == 200 and csv.text.startswith("key,english,text") and "feed.empty" in csv.text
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
