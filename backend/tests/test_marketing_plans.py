"""R136 item 5: no spending without an approved plan and room under every limit; a repeat counts once; what was approved can't be changed quietly."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
U = "/admin/marketing/plans"; PLAN = {"title": "Diwali posters", "date": "2026-11-01", "channel": "print", "zone": "IN-TN", "budgetCap": 50000}; WHY = {"reason": "agreed in the meeting"}

def test_marketing_plans(client, admin, riya, monkeypatch):
    assert BASE["features"]["marketingPlans"] is False and client.get(U, headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "marketingPlans", True); from app.cache import cache; cache.clear()
    assert client.get(U, headers=riya).status_code == 403
    with SessionLocal() as db: db.get(M.User, "u5").role = "marketing_admin"; db.commit()
    mk = login(client, "u5@demo.vibeloop.app"); p = client.post(U, headers=mk, json=PLAN).json(); i = f"{U}/{p['id']}"; assert p["status"] == "draft" and p["spent"] == 0
    spend = lambda n, k, h=mk: client.post(i + "/spend", headers=h, json={"amount": n, "note": "printing", "key": k})
    go = lambda a, h=mk: client.post(f"{i}/{a}", headers=h, json=WHY).status_code
    assert spend(1000, "key-00001").status_code == 409 and go("approve", admin) == 409 and go("submit") == 200 and go("approve") == 403 and go("approve", admin) == 200; _changed_by_the_approver(client, mk)
    assert client.put(i, headers=mk, json={**PLAN, "budgetCap": 900000}).status_code == 409
    assert spend(1000, "key-00001").status_code == 409      # the limits start at 0
    caps = {"daily": 30000, "monthly": 40000, "reason": "first month"}
    assert client.put("/admin/marketing/caps", headers=mk, json=caps).status_code == 403 and client.put("/admin/marketing/caps", headers=admin, json=caps).status_code == 200
    assert spend(20000, "key-00001").json()["spent"] == 20000 and spend(20000, "key-00001").json()["spent"] == 20000 and spend(5, "key-00001").status_code == 422 and spend(500, "key-00001").status_code == 409
    assert spend(10001, "key-00002").status_code == 409 and spend(10000, "key-00002").json()["spent"] == 30000 and client.get("/admin/marketing/caps", headers=mk).json()["spentToday"] == 30000
    assert go("pause") == 200 and client.put("/admin/marketing/caps", headers=admin, json={**caps, "daily": 90000}).status_code == 200 and spend(1000, "key-00003").status_code == 409
    assert go("resume") == 200 and spend(10001, "key-00003").status_code == 409 and spend(10000, "key-00003").status_code == 200      # the month's limit


def _changed_by_the_approver(client, mk):
    """An admin who raises another person's budget can't be the one who approves it."""
    with SessionLocal() as db: db.get(M.User, "u6").role = "super_admin"; db.commit()
    boss = login(client, "u6@demo.vibeloop.app"); p = client.post(U, headers=mk, json=PLAN).json(); i = f"{U}/{p['id']}"
    assert client.put(i, headers=boss, json={**PLAN, "budgetCap": 900000}).status_code == 200 and client.post(i + "/submit", headers=mk, json=WHY).status_code == 200
    r = client.post(i + "/approve", headers=boss, json=WHY); assert r.status_code == 403 and "changed" in r.json()["detail"], r.text

def test_two_spends_at_the_same_moment_stay_under_the_limit(client, admin, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "marketingPlans", True); cache.clear()
    with SessionLocal() as db: db.get(M.User, "u5").role = "marketing_admin"; db.commit()
    mk = login(client, "u5@demo.vibeloop.app"); i = f"{U}/{client.post(U, headers=mk, json=PLAN).json()['id']}"
    mine = f"{U}/{client.post(U, headers=admin, json=PLAN).json()['id']}"; client.post(mine + "/submit", headers=admin, json=WHY)
    assert client.post(mine + "/approve", headers=admin, json=WHY).status_code == 403      # not even the owner approves their own
    client.post(i + "/submit", headers=mk, json=WHY); assert client.post(i + "/approve", headers=admin, json=WHY).status_code == 200
    client.put("/admin/marketing/caps", headers=admin, json={"daily": 10**8, "monthly": 10**8, "reason": "room enough"})
    with ThreadPoolExecutor(4) as ex: codes = sorted(ex.map(lambda n: client.post(i + "/spend", headers=mk, json={"amount": 30000, "note": "printing", "key": f"together-{n}"}).status_code, range(4)))
    assert codes == [200, 409, 409, 409] and next(p for p in client.get(U, headers=mk).json() if i.endswith(p["id"]))["spent"] == 30000      # the budget is 50000
