"""R186 Learn Route, Bucket 2: categories and listings. OFF by default; app and website each have their own switch, asked on the server;
nothing shows before staff verify it; links only while navigation is on; a dropped category is archived, never deleted."""
from tests.test_trust_safety import cfg
from tests.test_app_family import second_staff

ALL = {k: True for k in ("learnRoute", "learnRouteMobile", "learnRouteWeb", "learnRoutePhysical", "learnRouteOnline", "learnRouteFree",
                         "learnRoutePaid", "learnRouteNavigate", "learnRouteSearch", "learnRouteFeatured")}
APP, WEB = {"X-Platform": "android"}, {"X-Platform": "web"}
WHY = {"reason": "test listing"}


def _setup(client, admin):
    assert client.post("/admin/learn-route/categories/starter", headers=admin, json=WHY).json()["added"] == 20
    cats = client.get("/admin/learn-route/categories", headers=admin).json()["items"]
    body = [{"id": c["id"], "name": c["name"], "published": c["name"] in ("Coaching Centres", "Online Courses")} for c in cats]
    client.put("/admin/learn-route/categories", headers=admin, json={"items": body, "reason": "publish two"})
    return {c["name"]: c["id"] for c in cats}


def _place(client, admin, cat, **kw):
    b = {"category": cat, "kind": "physical", "name": "Test Coaching Hall", "address": "12 Test Road, Test Nagar, Bengaluru 560001",
         "price": "paid", "published": True, **WHY, **kw}
    r = client.post("/admin/learn-route/listings", headers=admin, json=b); assert r.status_code == 200, r.text
    return r.json()["id"]


def test_off_by_default_and_staff_only(client, admin, riya):
    assert client.get("/learn-route/categories", headers={**riya, **APP}).status_code == 404
    assert client.post("/admin/learn-route/categories/starter", headers=riya, json=WHY).status_code == 403
    assert client.post("/admin/learn-route/categories/starter", headers=admin, json=WHY).json()["added"] == 20
    assert client.post("/admin/learn-route/categories/starter", headers=admin, json=WHY).json()["added"] == 0      # once; never overwrites
    assert all(c["published"] is False for c in client.get("/admin/learn-route/categories", headers=admin).json()["items"])


def test_each_surface_has_its_own_switch(client, admin, riya):
    _setup(client, admin)
    cfg(client, admin, {"features": {**ALL, "learnRouteWeb": False}})
    assert [c["name"] for c in client.get("/learn-route/categories", headers={**riya, **APP}).json()["items"]] == ["Coaching Centres", "Online Courses"]
    assert client.get("/learn-route/categories", headers={**riya, **WEB}).status_code == 404       # app on, website off
    assert client.get("/learn-route/categories", headers=riya).status_code == 404                  # no platform named: nothing
    cfg(client, admin, {"features": {**ALL, "learnRoute": False}})
    assert client.get("/learn-route/categories", headers={**riya, **APP}).status_code == 404       # the master closes every surface


def test_nothing_shows_before_it_is_verified_and_links_need_navigation(client, admin, riya):
    other = second_staff(client); ids = _setup(client, admin); cfg(client, admin, {"features": ALL})
    lid = _place(client, admin, ids["Coaching Centres"])
    h = {**riya, **APP}
    assert client.get("/learn-route/listings", headers=h).json()["items"] == []                    # pending
    assert client.get(f"/learn-route/listings/{lid}", headers=h).status_code == 404
    assert client.post(f"/admin/learn-route/listings/{lid}/verify", headers=other, json=WHY).json()["status"] == "verified"
    one = client.get(f"/learn-route/listings/{lid}", headers=h).json()
    assert one["navigate"].startswith("https://www.google.com/maps/search/?api=1&query=12%20Test%20Road") and "distance" not in one
    cfg(client, admin, {"features": {**ALL, "learnRouteNavigate": False}})
    assert "navigate" not in client.get(f"/learn-route/listings/{lid}", headers=h).json()
    cfg(client, admin, {"features": {**ALL, "learnRoutePaid": False}})
    assert client.get("/learn-route/listings", headers=h).json()["items"] == []                    # paid listings off
    cfg(client, admin, {"features": ALL})
    edit = {"category": ids["Coaching Centres"], "kind": "physical", "name": "Test Coaching Hall 2", "address": "12 Test Road, Test Nagar, Bengaluru 560001",
            "price": "paid", "published": True, **WHY}
    assert client.put(f"/admin/learn-route/listings/{lid}", headers=admin, json=edit).json()["status"] == "pending"      # an edit is checked again
    assert client.get("/learn-route/listings", headers=h).json()["items"] == []


def test_search_area_and_archive(client, admin, riya):
    other = second_staff(client); ids = _setup(client, admin); cfg(client, admin, {"features": ALL}); h = {**riya, **APP}
    near = _place(client, admin, ids["Coaching Centres"], area={"pins": ["999999"]})
    web = client.post("/admin/learn-route/listings", headers=admin, json={"category": ids["Online Courses"], "kind": "online", "name": "Test Python Basics",
                      "url": "https://example.org/courses/python-basics", "price": "free", "published": True, **WHY}).json()["id"]
    for lid in (near, web): client.post(f"/admin/learn-route/listings/{lid}/verify", headers=other, json=WHY)
    assert [x["id"] for x in client.get("/learn-route/listings", headers=h).json()["items"]] == [web]      # the PIN-limited one is elsewhere
    assert client.get("/learn-route/listings?q=python", headers=h).json()["items"][0]["id"] == web
    assert client.get(f"/learn-route/listings/{web}", headers=h).json()["open"] == "https://example.org/courses/python-basics"
    cfg(client, admin, {"features": {**ALL, "learnRouteSearch": False}})
    assert client.get("/learn-route/listings?q=python", headers=h).status_code == 404
    cfg(client, admin, {"features": ALL})
    assert client.post(f"/admin/learn-route/listings/{web}/archive", headers=admin, json=WHY).json()["status"] == "archived"
    assert client.get("/learn-route/listings", headers=h).json()["items"] == []
    assert any(l["id"] == web for l in client.get("/admin/learn-route/listings?status=archived", headers=admin).json()["items"])      # kept
    cats = client.get("/admin/learn-route/categories", headers=admin).json()["items"]
    keep = [{"id": c["id"], "name": c["name"]} for c in cats if c["name"] != "Online Courses"]
    out = client.put("/admin/learn-route/categories", headers=admin, json={"items": keep, "reason": "drop one"}).json()["items"]
    assert any(c["name"] == "Online Courses" and c["archived"] for c in out)                                 # archived, not deleted


def test_links_are_checked(client, admin):
    ids = _setup(client, admin)
    bad = lambda **kw: client.post("/admin/learn-route/listings", headers=admin, json={"category": ids["Online Courses"], "kind": "online",
                                   "name": "Test course", "price": "free", **WHY, **kw}).status_code
    assert bad(url="") == 400 and bad(url="http://example.org/x") == 400 and bad(url="javascript:alert(1)") == 400
    assert bad(url="https://example.org/c", appLink="myapp://course/1") == 200
    assert bad(url="", appLink="myapp://course/1") == 400                                                    # an app link needs a web fallback
    for scheme in ("javascript://x", "intent://x", "file://x", "vibeloop://open/Payout", "http://x.in"): assert bad(url="https://example.org/c", appLink=scheme) == 400
    assert client.post("/admin/learn-route/listings", headers=admin, json={"category": ids["Coaching Centres"], "kind": "physical", "name": "No address",
                       "price": "free", **WHY}).status_code == 400
    assert client.post("/admin/learn-route/listings", headers=admin, json={"category": ids["Coaching Centres"], "kind": "physical", "name": "Bad PIN",
                       "address": "1 Some Road, Some Town", "price": "free", "area": {"pins": ["12ab"]}, **WHY}).status_code == 400


def test_a_second_person_verifies(client, admin):
    ids = _setup(client, admin); other = second_staff(client)
    lid = _place(client, admin, ids["Coaching Centres"])
    assert client.post(f"/admin/learn-route/listings/{lid}/verify", headers=admin, json=WHY).status_code == 403      # the one who added it
    assert client.post(f"/admin/learn-route/listings/{lid}/verify", headers=other, json=WHY).json()["status"] == "verified"
    edit = {"category": ids["Coaching Centres"], "kind": "physical", "name": "Test Coaching Hall 3", "address": "12 Test Road, Test Nagar, Bengaluru 560001",
            "price": "paid", "published": True, **WHY}
    client.put(f"/admin/learn-route/listings/{lid}", headers=other, json=edit)
    assert client.post(f"/admin/learn-route/listings/{lid}/verify", headers=other, json=WHY).status_code == 403      # the last editor
    assert client.post(f"/admin/learn-route/listings/{lid}/verify", headers=admin, json=WHY).json()["status"] == "verified"
    assert all("by" not in l for l in client.get("/admin/learn-route/listings", headers=admin).json()["items"])         # the tag is never handed out
