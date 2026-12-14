"""R185: the admin previews a setting's effective value for a place (no person read) or for one person (a logged, private read)."""
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal


def test_place_preview_gives_the_rule_and_the_location_decision(client, admin):
    r = client.get("/admin/settings-registry/connect.friendCode/preview?state=KA", headers=admin)
    assert r.status_code == 200, r.text
    j = r.json(); assert j["id"] == "connect.friendCode" and j["gate"] == "friendCode"
    assert j["location"]["key"] == "friendCode" and j["location"]["place"]["state"] == "KA" and "value" in j["location"]


def test_place_preview_of_a_setting_without_a_gate_has_no_location_rule(client, admin):
    j = client.get("/admin/settings-registry/shield.private/preview", headers=admin).json()
    assert j["gate"] is None and j["location"] is None


def test_unknown_setting_is_404(client, admin):
    assert client.get("/admin/settings-registry/no.such/preview", headers=admin).status_code == 404
    assert client.get("/admin/settings-registry/no.such/people/usr_riya/preview", headers=admin).status_code == 404


def test_person_preview_shows_their_value_and_is_logged(client, admin):
    r = client.get("/admin/settings-registry/shield.private/people/usr_riya/preview", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["person"]["id"] == "shield.private"
    with SessionLocal() as db:
        assert db.scalar(select(M.Audit).where(M.Audit.action == "settings.preview_read", M.Audit.detail.like("shield.private uid=usr_riya%")))


def test_person_preview_of_nobody_is_404(client, admin):
    assert client.get("/admin/settings-registry/shield.private/people/nobody/preview", headers=admin).status_code == 404


def test_people_who_are_not_staff_cannot_preview(client, riya):
    assert client.get("/admin/settings-registry/shield.private/preview", headers=riya).status_code in (401, 403)
    assert client.get("/admin/settings-registry/shield.private/people/usr_riya/preview", headers=riya).status_code in (401, 403)


def test_a_config_reader_without_people_access_cannot_preview_a_person(client):
    """A named person's state is people data: config.read alone opens the place preview, not the person one."""
    from tests.test_admin_roles import as_role
    from app.perms import DEFAULT_MATRIX, expand_actions
    got = expand_actions(set(DEFAULT_MATRIX["devops_admin"]))
    assert "config.read" in got and "users.read" not in got
    h = as_role(client, "devops_admin")
    assert client.get("/admin/settings-registry/shield.private/preview", headers=h).status_code == 200
    assert client.get("/admin/settings-registry/shield.private/people/usr_riya/preview", headers=h).status_code == 403
