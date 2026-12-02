"""R78 §5 internships (vibeloop2): OFF by default (404); only verified winners (18+) may apply, with consent and saved details; staff steps
in order with an audit and history; a certificate on completion; withdrawal; erasure removes the applications."""
from app import config, models as M
from app.config_resolver import BASE
from app.db import SessionLocal


def _on(mp):
    mp.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("internships", "winnerDetails"): mp.setitem(BASE["features"], k, True)
    from app import r78_rewards as R
    mp.setattr(R, "on", lambda db, u, key, mode="glow": True)
    mp.setattr("app.adult.is_known_adult", lambda u: True)


def _prog(client, admin, pid="intern-dev", open_=True):
    r = client.put(f"/admin/internships/{pid}", headers=admin, json={"title": "Junior developer", "partner": "Partner Co (test)", "closesAt": M.now_ms() + 86_400_000, "open": open_})
    assert r.status_code == 200, r.text


def _winner(uid="usr_riya"):
    with SessionLocal() as db: db.merge(M.KV(ns="r78winner", key=f"{uid}:w1", value={"rank": 1})); db.commit()


def test_off_by_default(client, riya):
    assert client.get("/internships", headers=riya).status_code == 404
    assert client.post("/internships/x/apply", headers=riya, json={}).status_code == 404     # 404 before the body is read


def test_only_verified_winners_apply_and_staff_steps_in_order(client, riya, admin, monkeypatch):
    _on(monkeypatch); _prog(client, admin)
    assert client.put("/admin/internships/intern-dev", headers=riya, json={"title": "x" * 5, "partner": "p" * 3, "closesAt": 1}).status_code == 403
    assert client.get("/internships", headers=riya).json()["eligible"] is False
    assert client.post("/internships/intern-dev/apply", headers=riya, json={"consent": True}).status_code == 403          # not a winner
    _winner()
    assert client.post("/internships/intern-dev/apply", headers=riya, json={"consent": True}).status_code == 409          # no details saved
    assert client.put("/me/r78/details", headers=riya, json={"consent": True, "name": "Riya", "location": "Chennai", "skills": ["python"], "profession": "student", "phone": "", "email": "", "address": ""}).status_code == 200
    assert client.post("/internships/intern-dev/apply", headers=riya, json={"consent": False}).status_code == 400
    a = client.post("/internships/intern-dev/apply", headers=riya, json={"consent": True}); assert a.status_code == 200 and a.json()["status"] == "applied", a.text
    assert "guarantee" in a.json()["note"]
    assert client.post("/internships/intern-dev/apply", headers=riya, json={"consent": True}).status_code == 409
    apps = client.get("/admin/internships/intern-dev/applications", headers=admin).json()["items"]; assert apps[0]["profile"]["name"] == "Riya" and "phone" not in str(apps)
    step = lambda s: client.post("/admin/internships/intern-dev/applications/usr_riya", headers=admin, json={"status": s, "note": "reviewed by staff"})
    assert step("selected").status_code == 409                                    # no skipping the interview
    for s in ("screening", "interview", "selected"): assert step(s).status_code == 200, s
    assert client.delete("/me/internships/intern-dev", headers=riya).status_code == 409   # decided
    done = step("completed").json(); assert len(done["certificate"]) == 23 and [h["status"] for h in done["history"]] == ["applied", "screening", "interview", "selected", "completed"]
    mine = client.get("/me/internships", headers=riya).json()["items"][0]; assert mine["certificate"] == done["certificate"]
    assert all(set(h) == {"status", "at"} for h in mine["history"]) and "reviewed by staff" not in str(mine)        # staff notes stay with staff
    v = client.get(f"/certificates/{done['certificate']}"); assert v.status_code == 200 and v.json()["partner"] == "Partner Co (test)" and "Riya" not in v.text
    assert client.get("/certificates/VL-INT-0000000000000000").status_code == 404


def test_withdraw_and_reapply_and_closed_programmes(client, riya, admin, monkeypatch):
    _on(monkeypatch); _prog(client, admin, "intern-ops"); _prog(client, admin, "intern-shut", open_=False); _winner()
    client.put("/me/r78/details", headers=riya, json={"consent": True, "name": "Riya", "location": "Chennai", "skills": ["ops"], "profession": "student", "phone": "", "email": "", "address": ""})
    ids = {p["id"] for p in client.get("/internships", headers=riya).json()["items"]}; assert "intern-ops" in ids and "intern-shut" not in ids
    assert client.post("/internships/intern-shut/apply", headers=riya, json={"consent": True}).status_code == 404
    assert client.post("/internships/intern-ops/apply", headers=riya, json={"consent": True}).status_code == 200
    assert client.delete("/me/internships/intern-ops", headers=riya).json()["status"] == "withdrawn"
    assert client.post("/internships/intern-ops/apply", headers=riya, json={"consent": True}).status_code == 200


def test_erasure_removes_applications():
    from app import erase_extra as E
    assert "intapp" in E.BY_PERSON


def test_seats_are_enforced(client, riya, admin, monkeypatch):
    _on(monkeypatch); _winner()
    assert client.put("/admin/internships/intern-one", headers=admin, json={"title": "One seat", "partner": "Partner", "closesAt": M.now_ms() + 86_400_000, "open": True, "seats": 1}).status_code == 200
    client.put("/me/r78/details", headers=riya, json={"consent": True, "name": "Riya", "location": "C", "skills": [], "profession": "", "phone": "", "email": "", "address": ""})
    client.post("/internships/intern-one/apply", headers=riya, json={"consent": True})
    with SessionLocal() as db: db.merge(M.KV(ns="intapp", key="usr_other:intern-one", value={"status": "selected", "at": 1, "history": []})); db.commit()
    for s in ("screening", "interview"): client.post("/admin/internships/intern-one/applications/usr_riya", headers=admin, json={"status": s, "note": "looks fine"})
    assert client.post("/admin/internships/intern-one/applications/usr_riya", headers=admin, json={"status": "selected", "note": "looks fine"}).status_code == 409
