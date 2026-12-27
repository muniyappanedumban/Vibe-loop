"""CAT10K admin gaps: audit/roles CSV, warn user, cache stats, read-only mode."""
from app.db import SessionLocal
from app import models as M


def test_exports_warn_cache(client, admin, riya):
    r = client.get("/admin/audit.csv", headers=admin); assert r.status_code == 200 and r.text.startswith("id,at_ms,actor,action,detail")
    assert client.get("/admin/audit.csv", headers=riya).status_code == 403
    rc = client.get("/admin/roles.csv", headers=admin); assert rc.status_code == 200 and "moderator," in rc.text
    uid = client.get("/me", headers=riya).json()["id"]
    assert client.post(f"/admin/users/{uid}/warn", headers=admin, json={"reason": "Please keep comments respectful."}).json() == {"ok": True}
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.title.like("A warning%")).count() == 1
    assert "export" in client.get("/admin/audit.csv?q=audit.export", headers=admin).text  # the export itself is audited
    s = client.get("/admin/cache/stats", headers=admin).json(); assert {"hits", "misses", "hitRate"} <= set(s)
    assert s["scope"] in ("all servers", "this server process only") and ("all servers" in s["note"] or "This server process only" in s["note"])      # the admin sees which servers were counted


def test_read_only_mode(client, admin, riya):
    assert client.put("/admin/config/base", json={"access": {"readOnly": True, "readOnlyMessage": "Reading only"}}, headers=admin).status_code == 200
    assert client.get("/conv", headers=riya).status_code == 200                       # reading works
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "hi"})
    assert r.status_code == 503 and r.json()["detail"] == "Reading only"               # writes wait
    assert client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": __import__("app.seed", fromlist=["x"]).DEMO_PASSWORD}).status_code == 200  # sign-in exempt
    client.put("/admin/config/base", json={"access": {"readOnly": False}}, headers=admin)
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "hi"}).status_code == 200


def test_read_only_never_closes_the_whole_app(client, admin, riya):
    """The apps show their maintenance page for any 503 that has Retry-After or says "maint": an admin's own words can do that too."""
    try:
        assert client.put("/admin/config/base", json={"access": {"readOnly": True, "readOnlyMessage": "Short maintenance"}}, headers=admin).status_code == 200
        r = client.post("/posts", json={"text": "x"}, headers=riya); assert r.status_code == 503 and "maint" not in r.text.lower() and "retry-after" not in r.headers
    finally: client.put("/admin/config/base", json={"access": {"readOnly": False, "readOnlyMessage": ""}}, headers=admin)
