"""HGV2-25: templates, audience presets, creative library + copy, campaign versions, appeals for rejected ads."""
from tests.conftest import login
from tests.test_adworks import on, business, fund, post, campaign, fake_provider  # noqa: F401
import pytest as _pt
pytestmark = _pt.mark.usefixtures("dated")   # R114 port: business accounts are for known adults on the tip


def test_templates_and_admin_edit(client, admin, riya):
    on(client, admin); business(client, admin, riya)
    t = client.get("/business/campaigns/templates", headers=riya).json()
    assert {x["objective"] for x in t["templates"]} >= {"reach", "clicks"} and "Hush" in t["note"]
    assert client.put("/admin/ads/templates", headers=admin, json={"reach": {"placements": ["chat_list"]}}).status_code == 400
    assert client.put("/admin/ads/templates", headers=riya, json={"reach": {"name": "x"}}).status_code == 403
    reach = {k: v for k, v in next(x for x in t["templates"] if x["objective"] == "reach").items() if k != "objective"}
    r = client.put("/admin/ads/templates", headers=admin, json={"reach": {**reach, "name": "Be seen in your city"}}).json()
    assert r["reach"]["name"] == "Be seen in your city"


def test_audience_presets(client, admin, riya):
    on(client, admin); business(client, admin, riya)
    assert client.post("/business/audiences", headers=riya, json={"name": "Bad", "targeting": {"gps": 1}}).status_code == 400
    p = client.post("/business/audiences", headers=riya, json={"name": "Foodies IN", "targeting": {"countries": ["IN"], "interests": ["Food"]}}).json()
    assert client.get("/business/audiences", headers=riya).json()[0]["id"] == p["id"]
    assert client.get("/business/audiences", headers=login(client, "u4@demo.vibeloop.app")).status_code in (403, 404)
    gone = client.delete(f"/business/audiences/{p['id']}", headers=riya); assert gone.json()["ok"] and client.get("/business/audiences", headers=riya).json() == []


def test_versions_library_copy_and_appeal(client, admin, riya):
    on(client, admin, cpmRate=20000); business(client, admin, riya); fund(client, riya, 200000)
    pid = post(client, riya); c1 = campaign(client, riya, pid); c2 = campaign(client, riya, pid, name="Second")
    from tests.test_ad_creatives import upload
    img = upload(client, riya)
    cr = client.post(f"/business/campaigns/{c1['id']}/creatives", headers=riya, json={"format": "image", "title": "Masala chai", "media": [{"mediaId": img}], "url": "https://chai.example"})
    assert cr.status_code == 200, cr.text
    lib = client.get("/business/creatives", headers=riya).json()["items"]; assert lib[0]["id"] == cr.json()["id"]
    assert lib[0]["status"] and lib[0]["at"] and "reviewedBy" not in lib[0]      # the Creatives page shows each one's state (it crashed without it)
    cp = client.post(f"/business/creatives/{cr.json()['id']}/copy", headers=riya, json={"campaignId": c2["id"]}).json()
    assert cp["id"] != cr.json()["id"] and cp["status"] == "draft" and len(client.get("/business/creatives", headers=riya).json()["items"]) == 2
    client.post(f"/business/campaigns/{c1['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c1['id']}/review", headers=admin, json={"action": "reject", "note": "Misleading claim"})
    v = client.get(f"/business/campaigns/{c1['id']}/versions", headers=riya).json()
    assert [x["action"] for x in v][:3] == ["reject", "submit", "create"] and v[0]["note"] == "Misleading claim" and v[0]["snapshot"]["status"] == "rejected"
    assert client.post("/appeals", headers=riya, json={"kind": "campaign", "target": c2["id"], "reason": "This was never rejected at all"}).status_code == 404
    ap = client.post("/appeals", headers=riya, json={"kind": "campaign", "target": c1["id"], "reason": "The claim is accurate, see our menu"})
    assert ap.status_code == 200, ap.text
    client.post(f"/admin/appeals/{ap.json()['id']}/decide", headers=admin, json={"decision": "reverse", "note": "ok"})
    v = client.get(f"/business/campaigns/{c1['id']}/versions", headers=riya).json()
    assert v[0]["action"] == "appeal" and v[0]["by"] == "LoopVib review" and "admin" not in str(v).lower()
    r = client.get("/business/campaigns", headers=riya).json()
    assert next(x for x in r if x["id"] == c1["id"])["status"] == "pending"  # back to review, not approved


def test_creatives_page_on_a_shared_at_and_team_keeps_handles(client, admin, riya):
    """vibeloop5 LOWs on bb793dc78: rows sharing one `at` are not skipped; a team member's edit keeps their handle, staff review does not."""
    from app.db import SessionLocal
    from app.routes_ad_creatives import AdCreative
    from tests.test_biz_roles import team, me
    from tests.test_ad_creatives import upload
    ed, _ = team(client, admin, riya, "campaign_manager")   # makes the business; then verify it as business() would
    on(client, admin, cpmRate=20000)
    aid = client.get("/business/account", headers=riya).json()["id"]
    client.post(f"/admin/advertisers/{aid}/verify", json={"status": "verified"}, headers=admin); fund(client, riya, 200000)
    pid = post(client, riya); c1 = campaign(client, riya, pid); img = upload(client, riya)
    ids = [client.post(f"/business/campaigns/{c1['id']}/creatives", headers=riya, json={"format": "image", "title": f"T{i}", "media": [{"mediaId": img}], "url": "https://chai.example"}).json()["id"] for i in range(3)]
    with SessionLocal() as db:
        for x in db.query(AdCreative).filter(AdCreative.id.in_(ids)): x.at = 1_700_000_000_000
        db.commit()
    p1 = client.get("/business/creatives?limit=2", headers=riya).json()
    p2 = client.get(f"/business/creatives?limit=2&before={p1['next']}", headers=riya).json()
    seen = [x["id"] for x in p1["items"] + p2["items"]]
    assert sorted(seen) == sorted(ids) and len(set(seen)) == 3 and p2["next"] is None
    assert client.get("/business/creatives?before=1;drop", headers=riya).status_code == 422
    assert client.put(f"/business/campaigns/{c1['id']}", headers=ed, json={"name": "Renamed by member", "postId": pid, "budget": 100000, "startAt": c1["startAt"], "endAt": c1["endAt"]}).status_code == 200
    client.post(f"/business/campaigns/{c1['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c1['id']}/review", headers=admin, json={"action": "reject", "note": "Misleading claim"})
    v = client.get(f"/business/campaigns/{c1['id']}/versions", headers=riya).json()
    by = {x["action"]: x["by"] for x in v}
    assert by["edit"] == me(client, ed)["handle"] and by["reject"] == "LoopVib review" and by["create"] == me(client, riya)["handle"]
    assert all("role" in x for x in v)
