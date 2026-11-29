"""HGV2-31 (#182): module report targets — registry, IDOR visibility rule, staff info and removal."""
from app import routes_speakup as SU
from app import models as M


def test_registry(client, admin, riya):
    removed = []
    SU.register_target("demo_job", info=lambda db, i: {"label": f"Job {i}", "userId": "u4"},
                       visible=lambda db, u, i: i != "hidden", remove=lambda db, i: removed.append(i) or f"removed demo_job:{i}")
    try:
        assert client.post("/speakup", headers=riya, json={"category": "scam", "targetType": "nope", "targetId": "x", "details": "d"}).status_code == 422
        assert client.post("/speakup", headers=riya, json={"category": "scam", "targetType": "demo_job", "targetId": "hidden", "details": "d"}).status_code == 404
        t = client.post("/speakup", headers=riya, json={"category": "scam", "targetType": "demo_job", "targetId": "j1", "details": "fee asked"}).json()
        a = client.get(f"/admin/speakup/{t['id']}", headers=admin).json()
        assert a["target"] == {"label": "Job j1", "userId": "u4"}
        r = client.patch(f"/admin/speakup/{t['id']}", headers=admin, json={"action": "remove_content"}).json()
        assert removed == ["j1"] and r["status"] == "actioned"
    finally:
        SU.REPORT_TARGETS.pop("demo_job", None)
