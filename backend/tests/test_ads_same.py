"""adsSamePages (OFF): the app sends a campaign back as it was read (lib/adMore.bodyOf): the same people, places and ad stay; a copy is a new draft with its ads."""
import time
import pytest
from tests.test_org import biz
pytestmark = pytest.mark.usefixtures("dated")
KEEP = ("type", "objective", "postId", "creative", "pricing", "budget", "dailyCap", "startAt", "endAt", "targeting", "placements")


def test_switch_is_off(client): assert client.get("/app-config").json()["features"].get("adsSamePages") is False


def test_edit_and_copy_keep_the_rest(client, admin, riya):
    biz(client, admin, riya); aid = client.get("/business/account", headers=riya).json()["id"]; client.post(f"/admin/advertisers/{aid}/verify", json={"status": "verified", "note": "checked papers"}, headers=admin)
    now = int(time.time() * 1000); mk = {"name": "Dosa", "type": "profile_promotion", "budget": 5_000_00, "dailyCap": 1_000_00, "startAt": now + 86_400_000, "endAt": now + 6 * 86_400_000, "targeting": {"countries": ["IN"], "interests": ["Food"]}, "placements": ["feed"]}
    r = client.post("/business/campaigns", json=mk, headers=riya); assert r.status_code == 200, r.text
    cid = r.json()["id"]; c = client.get(f"/business/campaigns/{cid}/report", headers=riya).json(); body = {k: c[k] for k in KEEP}
    r = client.put(f"/business/campaigns/{cid}", json={**body, "name": "Dosa day", "budget": 6_000_00}, headers=riya); assert r.status_code == 200, r.text
    e = client.get(f"/business/campaigns/{cid}/report", headers=riya).json()
    assert e["name"] == "Dosa day" and e["budget"] == 6_000_00 and all(e[k] == c[k] for k in KEEP if k != "budget")
    ad = client.post(f"/business/campaigns/{cid}/creatives", json={"format": "image", "title": "Hot dosa", "body": "Today", "url": "https://example.com"}, headers=riya)
    n = client.post("/business/campaigns", json={**body, "name": "Dosa (copy)"}, headers=riya).json(); assert n["id"] != cid and n["status"] == "draft" and n["targeting"] == e["targeting"]
    if ad.status_code == 200:
        assert client.post(f"/business/creatives/{ad.json()['id']}/copy", json={"campaignId": n["id"]}, headers=riya).status_code == 200
        assert len(client.get(f"/business/campaigns/{n['id']}/creatives", headers=riya).json()["creatives"]) == 1
    else: assert ad.status_code in (400, 422), ad.text
    h = client.get(f"/business/campaigns/{cid}/versions", headers=riya).json(); assert [x["action"] for x in h] == ["edit", "create"] and h[0]["snapshot"]["budget"] == 6_000_00
