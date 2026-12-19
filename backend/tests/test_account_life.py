"""Account states (features.accountLife, OFF): moves, reason and dates, history, sign-out, restricted features, second approval, bulk preview, end dates."""
from app import models as M
from app.db import SessionLocal
from tests.test_makerchecker import finance_staff
from tests.test_shop_ads import sw  # noqa: F401

DAY = 86_400_000
def soon(d=3): return M.now_ms() + d * DAY

def test_off_by_default(client, admin):
    assert client.get("/admin/account-life", headers=admin).status_code == 404
    assert client.post("/admin/users/u4/life", headers=admin, json={"to": "hold", "reason": "checking a report", "until": soon()}).status_code == 404

def test_hold_signs_out_and_comes_back(client, admin, riya, sw):
    sw(KEY := "accountLife"); uid = client.get("/me", headers=riya).json()["id"]
    assert client.post(f"/admin/users/{uid}/life", headers=admin, json={"to": "hold", "reason": "no"}).status_code == 422          # reason too short
    assert client.post(f"/admin/users/{uid}/life", headers=admin, json={"to": "hold", "reason": "checking a report"}).status_code == 422   # no end date
    assert client.post(f"/admin/users/{uid}/life", headers=admin, json={"to": "deleted", "reason": "checking a report"}).status_code == 409  # not a valid move
    r = client.post(f"/admin/users/{uid}/life", headers=admin, json={"to": "hold", "reason": "checking a report", "until": soon()})
    assert r.status_code == 200, r.text
    assert client.get("/me", headers=riya).status_code in (401, 403)                                  # the old token no longer works
    one = client.get(f"/admin/users/{uid}/life", headers=admin).json()
    assert one["state"] == "hold" and one["by"] and one["history"][0]["from"] == "active" and "running" in one
    assert [p["id"] for p in client.get("/admin/account-life?state=hold&reason=report", headers=admin).json()["people"]] == [uid]
    assert client.post(f"/admin/users/{uid}/life", headers=admin, json={"to": "active", "reason": "report closed"}).status_code == 200
    db = SessionLocal(); assert db.get(M.User, uid).suspended is False; db.close()

def test_restricted_turns_features_off_for_that_person(client, admin, riya, sw):
    sw("accountLife"); uid = client.get("/me", headers=riya).json()["id"]
    assert client.post(f"/admin/users/{uid}/life", headers=admin, json={"to": "restricted", "reason": "too many reports", "features": ["nope"]}).status_code == 422
    assert client.post(f"/admin/users/{uid}/life", headers=admin, json={"to": "restricted", "reason": "too many reports", "features": ["live"]}).status_code == 200
    assert client.get("/app-config", headers=riya).json()["features"].get("live") is False
    assert client.post(f"/admin/users/{uid}/life", headers=admin, json={"to": "active", "reason": "all fine again"}).status_code == 200
    with SessionLocal() as db:
        from app.config_resolver import USER_NS
        r = db.get(M.KV, (USER_NS, uid)); assert "live" not in ((r.value or {}).get("features") or {}) if r else True

def test_permanent_needs_a_second_person_and_bulk_has_a_preview(client, admin, riya, sw):
    sw("accountLife"); uid = client.get("/me", headers=riya).json()["id"]; fin = finance_staff(client)
    move = {"to": "suspended_perm", "reason": "repeated fraud"}
    p = client.post("/admin/account-life/preview", headers=admin, json={"ids": [uid, "nobody"], "move": move}).json()
    assert p["secondApproval"] and p["signsOut"] and p["ok"] == 1 and p["rows"][1]["why"] == "Not found"
    assert client.post("/admin/account-life/bulk", headers=admin, json={"ids": [uid], "move": move}).status_code == 422          # confirm first
    r = client.post("/admin/account-life/bulk", headers=admin, json={"ids": [uid], "move": move, "confirm": True})
    assert r.status_code == 202; rid = r.json()["request"]["id"]
    db = SessionLocal(); assert db.get(M.User, uid).suspended is False; db.close()                    # nothing yet
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=admin).status_code == 403  # not one's own
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=fin, json={"note": "seen"}).status_code == 200
    one = client.get(f"/admin/users/{uid}/life", headers=admin).json(); assert one["state"] == "suspended_perm" and "+" in one["by"]

def test_an_end_date_ends_by_itself(client, admin, riya, sw):
    sw("accountLife"); uid = client.get("/me", headers=riya).json()["id"]
    assert client.post(f"/admin/users/{uid}/life", headers=admin, json={"to": "suspended_temp", "reason": "spam for a week", "until": soon(1)}).status_code == 200
    with SessionLocal() as db:
        u = db.get(M.User, uid); s = dict(u.settings); s["life"] = {**s["life"], "until": M.now_ms() - 1}; u.settings = s; db.commit()
        from app.account_life import due
        assert due(db) == 1
    one = client.get(f"/admin/users/{uid}/life", headers=admin).json(); assert one["state"] == "active" and one["by"] == "system"
