"""Real calls to outside services are counted (section 57, integrationHealth, OFF): times and counts only, a refused key is a failure, retry numbers are the admin's."""
import httpx, pytest
from app import integration_health as I, models as M, resilience as X
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture(autouse=True)
def clean():
    was = X.RETRIES, X.FAILS, X.COOL; X.reset(); I._seen.clear(); yield
    X.RETRIES, X.FAILS, X.COOL = was; X.reset(); I._seen.clear()


def test_names():
    assert I.name_of("https://api.razorpay.com/v1/orders") == "razorpay" and I.name_of("https://api.razorpay.com/v1/payouts/x") == "razorpayx"
    assert I.name_of("https://api.cashfree.com/payout/transfers") == "cashfreePayouts" and I.name_of("https://sandbox.cashfree.com/pg/orders") == "cashfree" and I.name_of("https://example.org/x") is None


def test_real_calls_are_counted(client, admin, monkeypatch):
    codes = iter([200, 401, 401, 401]); monkeypatch.setattr(httpx, "post", lambda url, **k: httpx.Response(next(codes), request=httpx.Request("POST", url)))
    call = lambda: X.http.post("https://control.msg91.com/api/v5/otp")
    call()
    with SessionLocal() as db: assert I.flush(db) == 0 and db.get(M.KV, (I.NS, "msg91")) is None      # OFF: dropped, nothing kept
    assert client.get("/admin/integrations/health", headers=admin).status_code == 404
    assert client.put("/admin/integrations/health/retry", headers=admin, json={"tries": 1, "fails": 3, "restSec": 60, "reason": "slow line"}).status_code == 404
    monkeypatch.setitem(BASE["features"], "integrationHealth", True); from app.cache import cache; cache.clear()
    for _ in range(3): call()
    with SessionLocal() as db: assert I.flush(db) == 1 and I.flush(db) == 0
    m = next(i for i in client.get("/admin/integrations/health", headers=admin).json()["items"] if i["name"] == "msg91")
    assert (m["okToday"], m["badToday"], m["failsInRow"], m["alert"], m["lastOk"]) == (0, 3, 3, True, None) and m["lastFail"] and m["counted"]
    I.count("msg91", True)
    with SessionLocal() as db: I.flush(db)
    m = next(i for i in client.get("/admin/integrations/health", headers=admin).json()["items"] if i["name"] == "msg91"); assert (m["okToday"], m["badToday"], m["failsInRow"]) == (1, 3, 0) and m["lastOk"]


def test_messages_from_them_and_retry(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "integrationHealth", True); from app.cache import cache; cache.clear()
    with SessionLocal() as db: db.add(M.WebhookEvent(provider="razorpay", event_id="evt_oh1")); db.commit()
    r = client.get("/admin/integrations/health", headers=admin).json(); got = {i["name"]: i for i in r["items"]}
    assert got["razorpay"]["hooks"] and got["razorpay"]["lastHook"] and got["razorpay"]["hooks24h"] == 1 and not got["smtp"]["hooks"] and got["cashfree"]["lastHook"] is None
    assert r["retry"] == {"tries": 2, "fails": 5, "restSec": 30}
    put = lambda h=admin, **k: client.put("/admin/integrations/health/retry", headers=h, json={"tries": 1, "fails": 3, "restSec": 60, "reason": "slow line", **k}).status_code
    assert put(riya) in (401, 403) and put(tries=9) == 422 and put(restSec=1) == 422 and put() == 200
    X.RETRIES = 2
    with SessionLocal() as db: I.flush(db)      # another process takes it over
    assert (X.RETRIES, X.FAILS, X.COOL) == (1, 3, 60.0)
