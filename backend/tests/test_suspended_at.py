"""Every staff suspension starts the appeal window; people suspended before this existed can still appeal."""
import ast, pathlib
import pytest
from app import models as M, routes_trust as T
from app.db import SessionLocal
from tests.conftest import login

APP = pathlib.Path(T.__file__).parent
DAY = 86_400_000


def mk(**s): return M.User(id="x", handle="@x", email="x@x", name="x", role="creator", settings=s, suspended=False)


def test_unit_suspend_and_lift():
    u = mk(hush={"a": 1}, _deactivatedAt=5); T.suspend(u)
    assert u.suspended and u.settings["suspendedAt"] and u.settings["hush"] == {"a": 1}
    T.unsuspend(u); assert not u.suspended and "suspendedAt" not in u.settings and u.settings["hush"] == {"a": 1}


def test_unit_a_new_decision_restarts_the_window():
    u = mk(suspendedAt=1); T.suspend(u); assert u.settings["suspendedAt"] > 1


def test_nothing_else_sets_the_flag_directly():
    """suspend() is the only staff way. Allowed: suspend/unsuspend, account erasure, self-deactivation and its return (#346), and Hoods."""
    found = set()
    for p in APP.rglob("*.py"):
        for fn in [n for n in ast.walk(ast.parse(p.read_text())) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            for n in ast.walk(fn):
                for t in (n.targets if isinstance(n, ast.Assign) else []):
                    if isinstance(t, ast.Attribute) and t.attr == "suspended" and isinstance(t.value, ast.Name) and t.value.id == "u": found.add((p.name, fn.name))
    extra = found - {("routes_trust.py", "suspend"), ("routes_trust.py", "unsuspend"), ("routes_trust.py", "purge_user"), ("routes_deactivate.py", "deactivate"), ("routes_deactivate.py", "reactivate")}
    assert ("routes_trust.py", "suspend") in found and not extra, extra


def suspended_at(uid):
    with SessionLocal() as db: u = db.get(M.User, uid); return u.suspended, (u.settings or {}).get("suspendedAt")


def test_speak_up_suspension_sets_it(client, riya, admin):
    t = client.post("/speakup", headers=riya, json={"category": "harassment", "targetType": "user", "targetId": "u1", "details": "please check"}).json()
    with SessionLocal() as db:
        from app import routes_speakup as SU
        assert "suspended" in SU.do_action(db, db.query(M.User).filter_by(role="owner").first(), db.get(M.Ticket, t["id"]), "suspend_user"); db.commit()
    s, at = suspended_at("u1"); assert s and at


def test_admin_switch_both_ways(client, admin):
    client.patch("/admin/users/u1", headers=admin, json={"suspended": True}); s, at = suspended_at("u1"); assert s and at
    client.patch("/admin/users/u1", headers=admin, json={"suspended": False}); assert suspended_at("u1") == (False, None)


def appeal(client, uid, at):
    h = login(client, f"{uid}@demo.vibeloop.app")
    with SessionLocal() as db:
        u = db.get(M.User, uid); u.suspended = True; u.settings = {k: v for k, v in {**(u.settings or {}), "suspendedAt": at}.items() if v}; db.commit()
    return client.post("/appeals", headers=h, json={"kind": "ban", "reason": "I think this was a mistake"})


@pytest.mark.parametrize("at,code", [(None, 200), ("now", 200), ("old", 409)])
def test_window(client, admin, at, code):
    when = {None: None, "now": M.now_ms(), "old": M.now_ms() - 400 * DAY}[at]; r = appeal(client, "u1", when)
    assert r.status_code == code, r.text            # None = suspended before this existed: never locked out


def test_a_reversed_ban_leaves_no_date_behind(client, admin):
    r = appeal(client, "u1", M.now_ms()); assert client.post(f"/admin/appeals/{r.json()['id']}/decide", headers=admin, json={"decision": "reverse"}).status_code == 200
    assert suspended_at("u1") == (False, None)
