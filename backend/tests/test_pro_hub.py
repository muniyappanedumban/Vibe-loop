"""The professional hub: off by default, adults only, only one's own numbers, jobs only while the job board is ON."""
import pytest
from app import config_resolver as R, models as M
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")      # known adults

def test_hub(client, monkeypatch):
    h = login(client, "u1@demo.vibeloop.app"); get = lambda: client.get("/pro/home", headers=h)   # noqa: E731
    assert get().status_code == 404; monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "proHub", True); monkeypatch.setitem(R.BASE["features"], "jobs", False); cache.clear()
    client.delete("/me/pro-profile", headers=h); r = get().json(); assert r["adult"] and r["jobs"] is None and [s["id"] for s in r["nextSteps"]] == ["create_profile"]
    assert client.put("/me/pro-profile", headers=h, json={"headline": "Cook"}).status_code == 200; monkeypatch.setitem(R.BASE["features"], "jobs", True); cache.clear(); was = get().json()["jobs"]["newApplications"]
    with SessionLocal() as db:
        js = [M.JobPost(owner_id=o, title="Cook", status="open") for o in ("u1", "u3")]; db.add_all(js); db.flush(); db.add_all([M.JobApplication(job_id=j.id, applicant_id="u2") for j in js]); db.commit(); ids = [j.id for j in js]
    r = get().json(); assert r["jobs"]["newApplications"] == was + 1 and [s["id"] for s in r["nextSteps"]] == ["answer_applications", "verify"]      # u3's isn't counted
    monkeypatch.setattr("app.pro_hub.is_known_adult", lambda u: False); assert get().json() == {"adult": False, "profile": None, "jobs": None, "nextSteps": [{"id": "adults_only"}]}
    with SessionLocal() as db: db.query(M.JobApplication).filter(M.JobApplication.job_id.in_(ids)).delete(); db.query(M.JobPost).filter(M.JobPost.id.in_(ids)).delete(); db.commit()
    client.delete("/me/pro-profile", headers=h); cache.clear()
