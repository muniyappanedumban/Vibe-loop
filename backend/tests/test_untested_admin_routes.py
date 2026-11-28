"""Routes no screen calls yet and no test covered (EM-23-010): creator assets, media re-scan, rights check, journal
chart of accounts, campaign report. Checks the access rule of each and its basic answer."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def _asset(owner="usr_riya"):
    with SessionLocal() as db:
        a = M.Asset(owner_id=owner, title="Logo", kind="image", versions=[]); db.add(a); db.commit(); return a.id


def test_assets_versions_and_core_owner_only(client, riya):
    aid = _asset(); other = login(client, "u4@demo.vibeloop.app")
    assert client.post(f"/assets/{aid}/versions", json={"note": "v2"}, headers=other).status_code == 404
    v = client.post(f"/assets/{aid}/versions", json={"note": "new colours"}, headers=riya).json()
    assert v[-1]["v"] == 1 and v[-1]["note"] == "new colours"
    assert client.post(f"/assets/{aid}/versions", json={"note": "x" * 600}, headers=riya).status_code in (400, 422)
    assert client.post(f"/assets/{aid}/core", headers=other).status_code == 404
    assert client.post(f"/assets/{aid}/core", headers=riya).json() == {"coreIdentity": True}
    assert client.post(f"/assets/{aid}/core", headers=riya).json() == {"coreIdentity": False}


def test_staff_routes_refuse_ordinary_users(client, admin, riya):
    for m, path in [("post", "/admin/media/nope/rescan"), ("get", "/admin/rights/check?type=sound&refId=s1"),
                    ("get", "/admin/journal/accounts"), ("get", "/admin/campaigns/nope/report")]:
        assert getattr(client, m)(path, headers=riya).status_code in (401, 403), path


def test_staff_routes_answer(client, admin):
    assert client.post("/admin/media/nope/rescan", headers=admin).status_code == 404
    with SessionLocal() as db:
        db.add(M.MediaFile(id="rescan1", owner_id="usr_riya", mime="image/jpeg", size=10, kind="image")); db.commit()
    r = client.post("/admin/media/rescan1/rescan", headers=admin).json(); assert r["id"] == "rescan1" and r["status"]
    c = client.get("/admin/rights/check?type=sound&refId=snd_missing", headers=admin).json()
    assert c["type"] == "sound" and isinstance(c["usable"], bool) and "enforced" in c
    assert client.get("/admin/rights/check?type=nonsense&refId=x", headers=admin).status_code == 422
    acc = client.get("/admin/journal/accounts", headers=admin).json()
    assert acc and all({"account", "type", "partyAccount"} <= set(x) for x in acc)
    assert client.get("/admin/campaigns/nope/report", headers=admin).status_code == 404


def test_addon_moderation_routes(client, admin, riya):
    """Add-on staff actions: refused for ordinary users; for staff they answer and are audited."""
    calls = [("delete", "/admin/addons/b10/relays/links/nope"), ("delete", "/admin/addons/b15/appreciations/nope"),
             ("post", "/admin/addons/b4/meetups/nope/cancel"), ("post", "/admin/addons/b6/birthdays/remind"),
             ("delete", "/admin/addons/spark/answers/nope")]
    for m, p in calls: assert getattr(client, m)(p, headers=riya).status_code in (401, 403), p
    for m, p in calls:
        r = getattr(client, m)(p, headers=admin)
        assert (r.status_code == 404) if "meetups" in p else (r.status_code == 200), (p, r.status_code)
    assert isinstance(client.post("/admin/addons/b6/birthdays/remind", headers=admin).json()["sent"], int)
    with SessionLocal() as db:
        acts = {x.action for x in db.query(M.Audit).filter(M.Audit.action.like("addons.%"))}
    assert {"addons.b10_relay_link_remove", "addons.b15.appreciation_remove", "addons.b6_bday_remind", "addons.spark_remove"} <= acts
