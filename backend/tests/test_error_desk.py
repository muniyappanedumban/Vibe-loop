"""Admin, 17 Dec part D: sign-in problems on one list, the error desk, and who opened a person's data."""
from app import ato, error_desk as ED, models as M, observability as O
from app.db import SessionLocal


def test_wrong_passwords_are_kept_without_the_password(client, admin, riya):
    ato.reset(); name = "@riya.makes"
    for _ in range(2): assert client.post("/auth/login", json={"email": name, "password": "not-the-Password-77"}).status_code == 401
    assert client.post("/auth/login", json={"email": "nobody.here@example.com", "password": "not-the-Password-77"}).status_code == 401
    r = client.get("/admin/signin-problems?kind=wrong", headers=admin); d = r.json(); assert r.status_code == 200 and len(d["items"]) == 2 and d["unknown"] == 1, r.text
    assert d["items"][0]["account"] == "@ri•••" and "riya.makes" not in r.text and "not-the-Password" not in r.text and "nobody.here" not in r.text
    one = client.get("/admin/signin-problems", params={"q": name}, headers=admin).json(); assert {x["userId"] for x in one["items"]} == {"usr_riya"}
    assert client.get("/admin/signin-problems", params={"q": "@nobodyatall"}, headers=admin).json()["items"] == []
    assert client.get("/admin/signin-problems?day=2020-01-01", headers=admin).json()["items"] == [] and client.get("/admin/signin-problems?kind=x", headers=admin).status_code == 422
    assert client.get("/admin/signin-problems", headers=riya).status_code == 403
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="signin.look").count() == 2
    assert client.get("/me/security-events", headers=riya).json()["items"][0]["kind"] in ("Wrong password", "sign_in", "new_device")

def test_codes_sessions_resets_pages_and_the_cap(client, admin):
    now = M.now_ms()
    with SessionLocal() as db:
        db.add(M.OtpRequest(identifier="someone@example.com", attempts=2, at=now - 5000)); db.add(M.OtpRequest(identifier="other@example.com", attempts=50, at=now - 4000))
        for i, k in enumerate(("sessions_revoked", "password_reset", "suspicious_sign_in")): db.add(M.SecurityEvent(user_id="u4", kind=k, at=now - 3000 + i))
        u = db.get(M.User, "u4"); ato.reset()
        for _ in range(ato.KEEP_AN_HOUR + 5): ato._note(db, "@x", "1.2.3.4", [u])
        assert db.query(M.SecurityEvent).filter_by(user_id="u4", kind="password_wrong").count() == ato.KEEP_AN_HOUR
    g = lambda q: client.get("/admin/signin-problems?" + q, headers=admin).json()  # noqa: E731
    assert [g("kind=" + k)["items"][0]["kind"] for k in ("code", "locked", "ended", "reset", "unusual")] == ["code", "locked", "ended", "reset", "unusual"] and "someone@example" not in str(g("kind=code"))
    a = g("limit=10"); b = g(f"limit=10&before={a['next']}"); assert len(a["items"]) == 10 and b["items"] and not {x["id"] for x in a["items"]} & {x["id"] for x in b["items"]}

def test_a_fault_stands_once_is_solved_and_comes_back(client, admin, riya):
    with O._lock: O._ring.clear()
    for n in (1, 2): O.capture("api", f"ValueError: order {n} broke for a@b.com", "File x.py, line 3", path="/shop/orders", method="GET", rid="rid-77")
    assert client.post("/client-errors", json={"source": "website", "message": "TypeError: no menu", "route": "/about"}).status_code == 200
    assert client.post("/client-errors", json={"source": "mobile", "platform": "web", "message": "TypeError: no chat"}).status_code == 200
    g = lambda q="": client.get("/admin/faults?" + q, headers=admin).json()  # noqa: E731
    d = g(); f = next(x for x in d["items"] if x["source"] == "api"); assert (f["count"], f["severity"], f["module"], f["rid"], f["solved"]) == (2, "high", "shop", "rid-77", False) and "a@b.com" not in str(d)
    assert {"website", "web"} <= {x["source"] for x in d["items"]} and g()["items"][0]["count"] + 0 and next(x for x in g()["items"] if x["id"] == f["id"])["count"] == 2      # read twice, counted once
    assert len(g("q=rid-77")["items"]) == 1 == len(g("source=website")["items"]) and g("severity=high&q=menu")["items"] == []
    assert client.post(f"/admin/faults/{f['id']}", headers=riya, json={"solved": True}).status_code == 403 == client.get("/admin/faults", headers=riya).status_code
    r = client.post(f"/admin/faults/{f['id']}", headers=admin, json={"solved": True, "note": "Fixed in the shop"}).json(); assert r["solved"] and r["log"][-1]["note"] == "Fixed in the shop"
    assert f["id"] not in [x["id"] for x in g()["items"]] and f["id"] in [x["id"] for x in g("state=solved")["items"]]
    O.capture("api", "ValueError: order 9 broke for c@d.com", "File x.py, line 3", path="/shop/orders")
    x = next(x for x in g()["items"] if x["id"] == f["id"]); assert (x["count"], x["back"], len(x["log"])) == (3, True, 1)
    with SessionLocal() as db: assert ED.keep(db) == 0 and db.query(M.Audit).filter_by(action="fault.solved").count() == 1

def test_an_outside_service_is_told_once(monkeypatch):
    from app import resilience as R
    with O._lock: O._ring.clear()
    monkeypatch.setitem(R._state, "pay.example", {"fails": 0, "opened": 0.0, "trial": False, "state": "closed", "lastError": ""})
    for _ in range(R.FAILS + 3): R._after("pay.example", False, "no answer")
    assert [e["source"] for e in O.recent(10)] == ["service"]

def test_opening_a_persons_data_is_written_once_an_hour(client, admin):
    for _ in range(2):
        for p in ("/admin/users/u4", "/admin/users/u4/security"): assert client.get(p, headers=admin).status_code == 200
    with SessionLocal() as db: assert [db.query(M.Audit).filter_by(action=x, detail="u4").count() for x in ("users.view", "users.security.view")] == [1, 1]


def test_the_error_desk_can_be_loaded_first():
    """The error desk and the error reporter need each other: whichever a script or a worker loads first, the other one is found."""
    import subprocess, sys
    from pathlib import Path
    for m in ("app.error_desk", "app.observability"):
        r = subprocess.run([sys.executable, "-c", f"import {m}"], cwd=Path(__file__).parents[1], capture_output=True, text=True)
        assert r.returncode == 0, f"{m}: {r.stderr[-400:]}"
