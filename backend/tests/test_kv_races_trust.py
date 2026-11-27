"""Parallel first-time guardian-consent requests and email-change starts: no 500s, daily caps still hold."""
import concurrent.futures as cf
from tests.test_dpdp import make_teen, cfg


def parallel(n, fn):
    with cf.ThreadPoolExecutor(n) as ex: return list(ex.map(lambda _: fn(), range(n)))

def test_guardian_parallel_first_requests(client, admin, riya):
    make_teen(); cfg(client, admin, {"safety": {"parentalConsent": True}})
    codes = parallel(8, lambda: client.post("/me/guardian-consent", headers=riya, json={"name": "Amma", "email": "amma@example.com"}).status_code)
    assert 500 not in codes and codes.count(200) == 5 and codes.count(429) == 3, codes      # daily cap of 5 holds under concurrency

def test_email_change_parallel_starts(client, riya):
    codes = parallel(6, lambda: client.post("/me/email/change/start", headers=riya, json={"newEmail": "new-riya@example.com"}).status_code)
    assert 500 not in codes and codes.count(200) <= 3, codes
