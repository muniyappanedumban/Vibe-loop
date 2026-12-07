"""Legal policies: no direct publish, the requester cannot approve, and acceptance only for the published version."""
from app.cache import cache


def test_policy_cannot_be_published_directly(client, admin):
    r = client.post("/admin/pages/privacy/publish", headers=admin, json={"published": True})
    assert r.status_code == 409, r.text


def test_request_then_requester_cannot_approve(client, admin):
    p = client.get("/admin/pages/privacy", headers=admin).json()
    r = client.post("/admin/legal/policies/privacy/publish-request", headers=admin, json={"version": p["version"]})
    assert r.status_code == 200, r.text
    r = client.post("/admin/legal/policies/privacy/approve", headers=admin, json={"version": p["version"]})
    assert r.status_code == 403, r.text


def test_approve_without_request_refused(client, admin):
    r = client.post("/admin/legal/policies/terms/approve", headers=admin, json={"version": 1})
    assert r.status_code == 409, r.text


def test_accept_refused_before_anything_is_published(client, riya):
    cache.clear()
    assert client.get("/legal/policies/terms/status", headers=riya).json()["accepted"] is False
    r = client.post("/legal/policies/terms/accept", headers=riya, json={"version": 1})
    assert r.status_code == 409, r.text


def test_unknown_policy_is_404(client, admin):
    assert client.get("/legal/policies/not-a-policy/status", headers=admin).status_code == 404
