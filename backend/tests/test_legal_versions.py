"""Legal policies: no direct publish, the requester cannot approve, and acceptance only for the published version."""
from app.cache import cache


def test_policy_cannot_be_published_directly(client, admin):
    r = client.post("/admin/pages/privacy/publish", headers=admin, json={"published": True})
    assert r.status_code == 409, r.text


def test_request_then_requester_cannot_approve(client, admin):
    assert client.post("/admin/legal/drafts", headers=admin).status_code in (200, 201)
    p = client.get("/admin/pages/privacy", headers=admin).json()
    r = client.post("/admin/legal/policies/privacy/publish-request", headers=admin, json={"version": p["version"]})
    assert r.status_code == 200, r.text
    r = client.post("/admin/legal/policies/privacy/approve", headers=admin, json={"version": p["version"]})
    assert r.status_code == 403, r.text


def test_approve_without_request_refused(client, admin):
    assert client.post("/admin/legal/drafts", headers=admin).status_code in (200, 201)
    r = client.post("/admin/legal/policies/terms/approve", headers=admin, json={"version": 1})
    assert r.status_code == 409, r.text


def test_accept_refused_before_anything_is_published(client, riya):
    cache.clear()
    assert client.get("/legal/policies/terms/status", headers=riya).json()["accepted"] is False
    r = client.post("/legal/policies/terms/accept", headers=riya, json={"version": 1})
    assert r.status_code == 409, r.text


def test_unknown_policy_is_404(client, admin):
    assert client.get("/legal/policies/not-a-policy/status", headers=admin).status_code == 404


def test_second_staff_approves_then_user_accepts_the_published_version(client, admin, riya, monkeypatch):
    from tests.conftest import login
    from app import models as UM
    from app.db import SessionLocal
    assert client.post("/admin/legal/drafts", headers=admin).status_code in (200, 201)
    with SessionLocal() as db:
        x = db.get(UM.User, "u6"); x.role = "super_admin"; db.commit(); email = x.email
    second = login(client, email)
    v = client.get("/admin/pages/privacy", headers=admin).json()["version"]
    assert client.post("/admin/legal/policies/privacy/publish-request", headers=admin, json={"version": v}).status_code == 200
    r = client.post("/admin/legal/policies/privacy/approve", headers=second, json={"version": v})
    assert r.status_code == 200, r.text
    live = r.json()["version"]      # publishing is itself a page version
    st = client.get("/legal/policies/privacy/status", headers=riya).json()
    assert st == {"slug": "privacy", "version": live, "accepted": False}
    assert client.post("/legal/policies/privacy/accept", headers=riya, json={"version": v - 1 if v > 1 else 999}).status_code == 409
    assert client.post("/legal/policies/privacy/accept", headers=riya, json={"version": live}).status_code == 200
    assert client.get("/legal/policies/privacy/status", headers=riya).json()["accepted"] is True
    assert client.patch("/admin/pages/privacy", headers=admin, json={"summary": "edited draft"}).status_code == 200
    assert client.get("/legal/policies/privacy/status", headers=riya).json()["accepted"] is True


def test_words_nobody_wrote_yet_are_never_published(client, admin):
    assert client.post("/admin/legal/drafts", headers=admin).status_code in (200, 201)
    for slug in ("subscription-policy", "creator-agreement", "brand-agreement"):
        p = client.get(f"/admin/pages/{slug}", headers=admin).json(); r = client.post(f"/admin/legal/policies/{slug}/publish-request", headers=admin, json={"version": p["version"]})
        assert r.status_code == 409 and "not written" in r.json()["detail"], r.text
