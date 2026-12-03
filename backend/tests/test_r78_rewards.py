"""R78: rewards only to verified winners, every switch OFF until set, cash locked behind the owner's legal record, winner details private."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def turn_on(client, admin, keys, modes=("glow",)):
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    d = b.get("defaults") or {}
    for m in modes: d[m] = {**(d.get(m) or {}), "r78": {**((d.get(m) or {}).get("r78") or {}), **{k: True for k in keys}}}
    r = client.put("/admin/config/base", json={**b, "features": {**(b.get("features") or {}), **{k: True for k in keys}}, "defaults": d}, headers=admin)
    assert r.status_code == 200, r.text


def winner(client, admin, uid="usr_riya"):
    r = client.post("/admin/r78/winners", json={"uid": uid, "competition": "Carrom Cup", "game": "carrom", "rank": 1, "evidence": "tournament t-1 signed result"}, headers=admin)
    assert r.status_code == 200, r.text; return f"{uid}:{r.json()['id']}"


def test_everything_off_by_default(client, admin, riya):
    o = client.get("/admin/r78/overview", headers=admin).json()
    assert o["keys"] and all(not k["master"] for k in o["keys"]) and all(not (k["hush"] or k["glow"]) for k in o["keys"]) and o["cashLegal"]["cashConfirmed"] is False
    assert client.put("/me/r78/details", json={"consent": True, "name": "Riya"}, headers=riya).status_code == 403
    assert client.get("/me/r78/rewards", headers=riya).json()["enabled"] is False
    client.put("/admin/r78/rewards/gold-badge", json={"id": "gold-badge", "type": "badge", "name": "Gold"}, headers=admin)
    assert client.post("/admin/r78/grants", json={"winnerKey": winner(client, admin), "rewardId": "gold-badge"}, headers=admin).status_code == 403


def test_grant_once_to_a_verified_winner_and_audited(client, admin, riya):
    turn_on(client, admin, ["gameRewards", "rewardBadge"])
    client.put("/admin/r78/rewards/gold-badge", json={"id": "gold-badge", "type": "badge", "name": "Gold"}, headers=admin)
    assert client.post("/admin/r78/grants", json={"winnerKey": "usr_riya:w000000000000", "rewardId": "gold-badge"}, headers=admin).status_code == 404   # no winner record
    wk = winner(client, admin)
    a = client.post("/admin/r78/grants", json={"winnerKey": wk, "rewardId": "gold-badge"}, headers=admin).json()
    b = client.post("/admin/r78/grants", json={"winnerKey": wk, "rewardId": "gold-badge"}, headers=admin).json()
    assert a == b and a["status"] == "granted"
    mine = client.get("/me/r78/rewards", headers=riya).json()
    assert [i["rewardId"] for i in mine["items"]] == ["gold-badge"] and "never guaranteed" in mine["note"]
    b = client.get("/admin/config/layers", headers=admin).json()["layers"]["base"]   # switched OFF again: what somebody already has stays theirs
    assert client.put("/admin/config/base", json={**b, "features": {**b["features"], "gameRewards": False, "rewardBadge": False}}, headers=admin).status_code == 200
    kept = client.get("/me/r78/rewards", headers=riya).json()
    assert kept["enabled"] is False and [i["rewardId"] for i in kept["items"]] == ["gold-badge"]
    assert client.post("/admin/r78/winners", json={"uid": "usr_riya", "competition": "x1", "rank": 1, "evidence": "xxxxx"}, headers=riya).status_code == 403
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "r78.grant").count() == 1


def test_stock_runs_out(client, admin):
    turn_on(client, admin, ["gameRewards", "rewardCoupon"])
    assert client.put("/admin/r78/rewards/cpn", json={"id": "cpn", "type": "coupon", "name": "Coupon", "stock": 1}, headers=admin).status_code == 200
    assert client.post("/admin/r78/grants", json={"winnerKey": winner(client, admin), "rewardId": "cpn"}, headers=admin).status_code == 200
    assert client.post("/admin/r78/grants", json={"winnerKey": winner(client, admin, "u1"), "rewardId": "cpn"}, headers=admin).status_code == 409


def test_cash_needs_the_owners_legal_record_and_moves_no_money(client, admin, riya, dated):
    turn_on(client, admin, ["gameRewards", "rewardCash"])
    assert client.put("/admin/r78/rewards/cash50", json={"id": "cash50", "type": "cash", "name": "₹50", "amount": 500000}, headers=admin).status_code == 422   # over ₹100
    assert client.put("/admin/r78/rewards/cash50", json={"id": "cash50", "type": "cash", "name": "₹50"}, headers=admin).status_code == 400
    assert client.put("/admin/r78/rewards/cash50", json={"id": "cash50", "type": "cash", "name": "₹50", "amount": 5000}, headers=admin).status_code == 200
    wk = winner(client, admin)
    assert client.post("/admin/r78/grants", json={"winnerKey": wk, "rewardId": "cash50"}, headers=admin).status_code == 403          # switch on, no legal record
    assert client.put("/admin/r78/legal", json={"cashConfirmed": True, "reference": "opinion 2026-12"}, headers=riya).status_code == 403
    assert client.put("/admin/r78/legal", json={"cashConfirmed": True, "reference": "Adv. X opinion 2026-12-10"}, headers=admin).status_code == 200
    with SessionLocal() as db: before = (db.query(__import__("app.ledger", fromlist=["LedgerEntry"]).LedgerEntry).count(), db.query(M.Audit).filter(M.Audit.action == "r78.legal").count())
    def born(v):
        with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.profile = {**x.profile, "birthDate": v}; db.commit()
    born(None); assert client.post("/admin/r78/grants", json={"winnerKey": wk, "rewardId": "cash50"}, headers=admin).status_code == 403      # nobody knows their age
    born("1995-01-01")
    g = client.post("/admin/r78/grants", json={"winnerKey": wk, "rewardId": "cash50"}, headers=admin).json()
    assert g["status"] == "pending_payout" and g["amount"] == 5000
    with SessionLocal() as db: assert db.query(__import__("app.ledger", fromlist=["LedgerEntry"]).LedgerEntry).count() == before[0] and before[1] == 1


def test_details_private_audited_and_deletable(client, admin, riya):
    turn_on(client, admin, ["winnerDetails"])
    body = {"consent": True, "name": "Riya", "location": "Dharmapuri", "skills": ["carrom"], "profession": "student", "address": "12 Main Rd", "phone": "+91 98765 43210", "email": "r@x.in"}
    assert client.put("/me/r78/details", json={**body, "consent": False}, headers=riya).status_code == 422
    assert client.put("/me/r78/details", json=body, headers=riya).status_code == 403 and client.get("/me/r78/details", headers=riya).json() == {"saved": False, "can": False}   # not a winner
    winner(client, admin)
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); was = {**(u.profile or {}), "birthDate": "1995-01-01"}; u.profile = {**was, "teen": True}; db.commit()      # a known adult, apart from the teen mark
    assert client.put("/me/r78/details", json=body, headers=riya).status_code == 403                             # a winner under 18
    with SessionLocal() as db: db.get(M.User, "usr_riya").profile = was; db.commit()
    assert client.put("/me/r78/details", json=body, headers=riya).status_code == 200
    with SessionLocal() as db:
        raw = db.get(M.KV, ("r78prof", "usr_riya")).value
        assert "98765" not in str(raw) and "Main Rd" not in str(raw) and raw["consentVersion"] == "r78-1"   # stored encrypted
    assert client.get("/me/r78/details", headers=riya).json()["phone"] == "+91 98765 43210"
    other = login(client, "u5@demo.vibeloop.app")
    assert client.post("/admin/r78/details/usr_riya", json={"reason": "delivery"}, headers=other).status_code == 403
    assert client.post("/admin/r78/details/usr_riya", json={"reason": "ok"}, headers=admin).status_code == 400
    assert client.post("/admin/r78/details/usr_riya", json={"reason": "gift delivery"}, headers=admin).json()["address"] == "12 Main Rd"
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "r78.details.view").count() == 1
    with SessionLocal() as db: [db.delete(r) for r in db.query(M.KV).filter(M.KV.ns == "r78winner", M.KV.key.startswith("usr_riya:"))]; db.commit()
    mine = client.get("/me/r78/details", headers=riya).json(); assert mine["can"] is False and mine["phone"]      # no longer a winner: still readable and deletable
    assert client.delete("/me/r78/details", headers=riya).json() == {"deleted": True}
    assert client.get("/me/r78/details", headers=riya).json() == {"saved": False, "can": False}


def test_erase_lists_the_r78_spaces():
    from app.erase_extra import BY_PERSON
    assert {"r78prof", "r78winner", "r78grant"} <= set(BY_PERSON)


def test_concurrent_grants_give_once_and_take_stock_once(client, admin):
    import threading
    turn_on(client, admin, ["gameRewards", "rewardGift"])
    client.put("/admin/r78/rewards/mug", json={"id": "mug", "type": "gift", "name": "Mug", "stock": 5}, headers=admin)
    wk = winner(client, admin); out = []
    def go(): out.append(client.post("/admin/r78/grants", json={"winnerKey": wk, "rewardId": "mug"}, headers=admin).status_code)
    ts = [threading.Thread(target=go) for _ in range(4)]; [t.start() for t in ts]; [t.join() for t in ts]
    assert out.count(200) == 4
    items = client.get("/admin/r78/rewards", headers=admin).json()["items"]
    assert next(i for i in items if i["id"] == "mug")["stock"] == 4          # one grant, one item taken
