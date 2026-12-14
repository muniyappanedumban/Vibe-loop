"""Gap L362: Glow search finds open jobs and businesses with a live page, while features.searchMoreTypes is on (OFF)."""
from app.db import SessionLocal
from app import models as M, models_ads as A
from app.models_hiring import Job
from app.config_resolver import BASE


def _seed():
    with SessionLocal() as db:
        db.add(Job(id="job_t1", poster_id="usr_riya", title="Tandoor cook", category="food", description="x", work_mode="onsite", location="Kovai",
                   deadline_at=M.now_ms() + 86_400_000, platform="glow", status="open"))
        db.add(Job(id="job_t2", poster_id="usr_riya", title="Tandoor helper", category="food", description="x", work_mode="onsite",
                   deadline_at=M.now_ms() - 1, platform="glow", status="open"))          # deadline passed: not found
        db.add(A.Advertiser(id="adv_t1", owner_id="u3", business_name="Tandoor House", email="t@h.in", category="food", status="verified"))
        db.add(A.Advertiser(id="adv_t2", owner_id="u4", business_name="Tandoor Hidden", email="t@h.in", category="food", status="verified"))
        db.merge(M.KV(ns="biz_prof", key="adv_t1", value={"live": True, "handle": "tandoorhouse", "owner": "u3"}))
        db.merge(M.KV(ns="biz_prof", key="adv_t2", value={"live": False, "owner": "u4"}))      # page not live: not found
        db.commit()


def test_jobs_and_businesses(client, riya, monkeypatch):
    from app.cache import cache
    _seed()
    ids = lambda **k: {(x["type"], x["id"]) for x in client.get("/search/v3", params={"q": "tandoor", **k}, headers=riya).json()["results"]}
    assert not {t for t, _ in ids()} & {"jobs", "businesses"}                                   # OFF
    monkeypatch.setitem(BASE["features"], "searchMoreTypes", True); cache.clear()
    got = ids(); assert ("jobs", "job_t1") in got and ("businesses", "adv_t1") in got
    assert ("jobs", "job_t2") not in got and ("businesses", "adv_t2") not in got
    assert {t for t, _ in ids(type="jobs")} == {"jobs"} and not {t for t, _ in ids(module="hush")} & {"jobs", "businesses"}
    with SessionLocal() as db: db.get(M.User, "u3").suspended = True; db.commit()
    assert ("businesses", "adv_t1") not in ids()                                                # owner suspended: not found (vibeloop4)
    with SessionLocal() as db: db.get(M.User, "u3").suspended = False; db.commit()
    with SessionLocal() as db: db.add(M.Edge(user_id="u3", target="usr_riya", kind="block")); db.commit()
    assert ("businesses", "adv_t1") not in ids()                                                # blocked either way: not found
    import app.routes_trust as RT
    monkeypatch.setattr(RT, "is_teen", lambda u: True); assert ("jobs", "job_t1") not in ids()    # jobs are 18+
    assert client.get("/search/v3", params={"q": "%"}, headers=riya).status_code in (200, 400)
