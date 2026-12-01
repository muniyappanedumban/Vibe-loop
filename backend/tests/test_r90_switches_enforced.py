"""R90: every app section switch with a server side is refused on the server when off (new actions only); menus have none."""
from app import flags_enforce as F
from app.config_resolver import BASE

SECTIONS = ["addonsHub", "brandEnquiries", "callLinks", "catalog", "collabRequests", "createHub", "creatorTools", "duets", "earn", "feedPrefs",
            "groupInvites", "iconKit", "insights", "keepers", "leadForms", "levelUp", "library", "live", "loops", "memeMaker", "nearby",
            "postArchive", "posterMaker", "recall", "socOriginals", "studioFx"]
APP_MENUS = {"addonsHub", "createHub", "iconKit", "memeMaker", "posterMaker", "levelUp", "recall", "keepers", "feedPrefs"}   # no server endpoint
IN_ROUTE = {"brandEnquiries", "callLinks", "collabRequests", "creatorTools", "duets", "earn", "groupInvites", "leadForms",
            "library", "live", "postArchive", "socOriginals"}   # checked inside their own routes (live: middleware.config_area), verified by grep


def test_every_section_is_accounted_for():
    table = {f for _, _, f in F.RULES}
    for s in SECTIONS: assert s in table or s in APP_MENUS or s in IN_ROUTE, s


def test_new_actions_refused_reads_of_your_own_and_leaving_open():
    assert F.flags_for("POST", "/loops") == ["loops"] and "loops" in F.flags_for("PUT", "/loops/l1/join")
    assert F.flags_for("POST", "/loops/l1/leave") == [] and F.flags_for("POST", "/loops/l1/withdraw") == []
    assert F.flags_for("GET", "/posts/p1/insights") == ["insights"] and F.flags_for("GET", "/me/growth") == ["insights"]
    assert F.flags_for("GET", "/admin/audience/reviews") == []


def test_off_is_403_on_the_server(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "insights", False)
    assert client.get("/me/growth", headers=riya).status_code == 403
    monkeypatch.setitem(BASE["features"], "loops", False)
    assert client.post("/loops", headers=riya, json={"title": "x", "template": "trip"}).status_code == 403
