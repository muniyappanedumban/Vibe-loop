"""EM-02-020 Hood management: detail, staff rules edit, remove member (not owner), transfer ownership — audited, notified."""
from app.db import SessionLocal
from app import models as M


def hood(client, h):
    return client.post("/towns", headers=h, json={"name": "Chai Lovers", "about": "Tea talk"}).json()["id"]


def test_detail_rules_remove_transfer(client, admin, riya):
    tid = hood(client, riya)
    with SessionLocal() as db: db.add(M.TownMember(town_id=tid, user_id="u4", role="member")); db.commit()
    d = client.get(f"/admin/towns/{tid}", headers=admin).json()
    assert d["owner"]["id"] == "usr_riya" and d["members"] == 2
    assert client.put(f"/admin/towns/{tid}/rules", headers=riya, json={"rules": "x", "reason": "because"}).status_code == 403
    assert client.put(f"/admin/towns/{tid}/rules", headers=admin, json={"rules": "Be kind. No spam.", "reason": "safety review"}).json()["rules"] == "Be kind. No spam."
    assert client.post(f"/admin/towns/{tid}/members/usr_riya/remove", headers=admin, json={"reason": "testing"}).status_code == 400
    t = client.post(f"/admin/towns/{tid}/transfer", headers=admin, json={"userId": "u4", "reason": "owner left"}).json()
    assert t["owner"]["id"] == "u4"
    assert client.post(f"/admin/towns/{tid}/members/usr_riya/remove", headers=admin, json={"reason": "abuse reports"}).json()["ok"]
    with SessionLocal() as db:
        assert db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.title.like("Removed%")).count() == 1
    assert [a["action"] for a in client.get(f"/admin/towns/{tid}", headers=admin).json()["staffActions"]][:3] == ["town.member_remove", "town.transfer", "town.rules"]
