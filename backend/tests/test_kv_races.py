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
