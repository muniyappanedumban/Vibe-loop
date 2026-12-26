"""Parallel first-time saves must never 500 on a duplicate kv key (found by the V2 race tests)."""
import concurrent.futures as cf
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


def parallel(n, fn):
    with cf.ThreadPoolExecutor(n) as ex: return list(ex.map(lambda _: fn(), range(n)))

def test_account_mode_parallel_first_save(client, riya):
    codes = parallel(6, lambda: client.put("/me/account-mode", headers=riya, json={"platform": "both"}).status_code)
    assert set(codes) == {200}, codes
    assert client.get("/me/account-mode", headers=riya).json()["platform"] == "both"

def test_pro_profile_parallel_first_save(client, riya):
    body = {"headline": "Dev", "skills": ["Kotlin"], "jobApplicationsOptIn": True}
    codes = parallel(6, lambda: client.put("/me/pro-profile", headers=riya, json=body).status_code)
    assert set(codes) == {200}, codes

def test_locking_a_row_twice_in_one_request_keeps_what_was_changed_in_between(client):
    """The second lock reads the row fresh; a change that was not written yet was thrown away without a word (a reminder that RAJI asked the time for was lost this way)."""
    from app import models as M
    from app.db import SessionLocal
    from app.kvutil import kv_lock
    with SessionLocal() as db:
        kv_lock(db, "t_twice", "a", {"n": 0}).value = {"n": 1}
        row = kv_lock(db, "t_twice", "a"); assert row.value == {"n": 1}
        row.value = {**row.value, "m": 2}; db.commit()
    with SessionLocal() as db: assert db.get(M.KV, ("t_twice", "a")).value == {"n": 1, "m": 2}
