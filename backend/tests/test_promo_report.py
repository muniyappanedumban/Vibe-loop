"""Owner's text of 15 Dec: goal, small print, words per language, phone or tablet, app version, plan, rule templates, report by place and as a file, stop reason."""
from app import models as M
from app.db import SessionLocal
from tests.test_promotions import staff, brand, P, live, slot, sid, place
from tests.test_promo_plus import act


def test_device_version_and_plan_narrow_and_unknown_never_matches(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    for bad in ({"devices": ["fridge"]}, {"accounts": ["x"]}, {"minVersion": "one"}, {"minVersion": "2.0", "maxVersion": "1.0"}):
        assert client.post("/admin/promotions", json=P(bid, segment=bad), headers=admin).status_code == 400, bad
    assert client.post("/admin/promotions", json=P(bid, surfaces=["landing"], segment={"devices": ["phone"]}), headers=admin).status_code == 400
    t = live(client, admin, rev, P(bid, segment={"devices": ["tablet"], "minVersion": "1.4"}, perUserDaily=20))["id"]
    get = lambda q, v=None: (client.get("/promos/slot?surface=home" + q, headers={**riya, **({"X-App-Version": v} if v else {})}).json()["item"] or {}).get("id")      # noqa: E731
    assert get("", "1.5.0") != t and get("&device=phone", "1.5.0") != t and get("&device=tablet", "1.3.9") != t and get("&device=tablet") != t and get("&device=tablet", "1.5.0") == t
    act(client, admin, t, "pause")
    f = live(client, admin, rev, P(bid, segment={"plans": ["free"]}, perUserDaily=20))["id"]; assert get("") == f
    act(client, admin, f, "pause")
    q = live(client, admin, rev, P(bid, segment={"plans": ["pro"]}))["id"]; assert get("") != q


def test_words_follow_the_language_only_when_that_version_is_on(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    assert client.post("/admin/promotions", json=P(bid, style={"words": {"xx": {"title": "a"}}}), headers=admin).status_code == 400
    w = {"ta": {"title": "Vanakkam", "text": "Puthusu", "note": "Small T", "on": True}, "hi": {"title": "Namaste", "on": False}}
    p = live(client, admin, rev, P(bid, style={"note": "Terms apply", "words": w, "goal": "installs"}, perUserDaily=20))
    def lang(k):
        with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "lang": k}; db.commit()
        return slot(client, riya)
    assert (lang("ta")["title"], lang("ta")["note"]) == ("Vanakkam", "Small T")
    i = lang("hi"); assert i["id"] == p["id"] and i["title"] == p["title"] and i["note"] == "Terms apply"      # not checked yet: the main words


def test_report_by_place_file_and_summary(client, admin, riya):
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    pid = live(client, admin, rev, P(bid, surfaces=["home", "explore"], style={"goal": "installs"}, perUserDaily=20))["id"]
    for q in ("home&platform=android&device=phone", "home&platform=android&device=phone", "explore&platform=ios&device=tablet"):
        assert client.get(f"/promos/slot?surface={q}", headers=riya).json()["item"]["id"] == pid
    r = client.get(f"/admin/promotions/{pid}/seen", headers=admin).json()
    assert r["byPlace"] == [{"name": "home", "views": 2, "people": 1}, {"name": "explore", "views": 1, "people": 1}]
    assert r["byPlatform"][0] == {"name": "android phone", "views": 2, "people": 1}
    c = client.get(f"/admin/promotions/{pid}/seen.csv", headers=admin); assert c.headers["content-type"].startswith("text/csv") and "Place,home,2,1" in c.text and "riya" not in c.text
    s = client.get("/admin/promotions/summary", headers=admin).json()
    assert s["views"] >= 3 and {"name": "installs", "views": 3} in s["byGoal"] and s["byStatus"]["live"] >= 1 and s["byCost"][0]["name"] == "free"
    for u in (f"/admin/promotions/{pid}/seen.csv", "/admin/promotions/summary", "/admin/promotions/rule-templates"): assert client.get(u, headers=riya).status_code == 403
    assert client.get("/admin/promotions/summary?days=400", headers=admin).status_code == 400


def test_templates_are_copies_and_the_stop_keeps_its_reason(client, admin, riya):
    u = "/admin/promotions/rule-templates"
    assert client.put(u, json={"name": "Bad", "segment": {"days": "x"}}, headers=admin).status_code == 400
    r = client.put(u, json={"name": " Tamil  Nadu ", "segment": {"langs": ["ta"]}, "zone": {"states": ["TN"]}, "perUserDaily": 2}, headers=admin); assert r.status_code == 200, r.text
    assert r.json()["items"] == [{"name": "Tamil Nadu", "segment": {"langs": ["ta"]}, "zone": {"states": ["TN"]}, "perUserDaily": 2}]
    assert client.put(u, json={"name": "x"}, headers=riya).status_code == 403
    got = client.delete(u + "/Tamil Nadu", headers=admin); assert got.json()["items"] == []; got = client.delete(u + "/Tamil Nadu", headers=admin); assert got.status_code == 404
    assert client.post("/admin/promotions/kill", json={"reason": "wrong picture"}, headers=admin).json()["killedAt"]
    with SessionLocal() as db: assert "wrong picture" in db.query(M.Audit).filter(M.Audit.action == "promotions.kill").one().detail
    assert client.post("/admin/promotions/kill", headers=admin).status_code == 200      # no reason: still stops


def test_profile_and_business_pages_are_off_and_ours_only(client, admin, riya):
    """Owner 16 Dec: own promotions on profile and business pages, each with its own switch, OFF."""
    rev = staff(client, "u5"); bid = brand(client, admin); place()
    for k in ("profile", "business"):
        assert client.post("/admin/promotions", json=P(bid, klass="commercial", surfaces=[k]), headers=admin).status_code == 400
        pid = live(client, admin, rev, P(bid, surfaces=[k]))["id"]; assert slot(client, riya, surface=k) is None
        client.put("/admin/promotions/settings", json={"places": {k: True}}, headers=admin); assert slot(client, riya, surface=k)["id"] == pid
    assert client.get("/promos/slot?surface=register", headers=riya).status_code == 422      # sign-up and password reset: no such place
