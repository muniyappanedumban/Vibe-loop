"""Nobody under 18 shares a location or is shown one."""
import pytest
pytestmark = pytest.mark.usefixtures("dated")
from tests.test_orbit import M, OrbitPosition, OrbitShare, db_do, on, u

def teen(uid, yes=True):
    def f(db): x = db.get(M.User, uid); x.profile = {**(x.profile or {}), "teen": yes}
    db_do(f)
def share(c, h, who=("u1",)): return c.post("/orbit/shares", headers=h, json={"viewerIds": list(who), "ttlMin": 60, "lat": 12.97, "lng": 77.59})
def open_shares(): return db_do(lambda db: db.query(OrbitShare).filter(OrbitShare.ended_at.is_(None)).count())
def places(): return db_do(lambda db: db.query(OrbitPosition).count())

@pytest.mark.parametrize("who,code", [(None, 200), ("usr_riya", 403), ("u1", 400)], ids=["two adults", "a minor shares", "shown to a minor"])
def test_starting(client, admin, riya, who, code):
    on(client, admin)
    if who: teen(who)
    assert share(client, riya).status_code == code and open_shares() == places() == (1 if code == 200 else 0)

def test_one_minor_among_adults_stops_the_whole_call_without_naming_anybody(client, admin, riya):
    on(client, admin); teen("u4"); r = share(client, riya, ("u1", "u4")); stranger = share(client, riya, ("u1", "u5"))
    assert (r.status_code, r.json()) == (stranger.status_code, stranger.json()) and open_shares() == 0

@pytest.mark.parametrize("who", ["usr_riya", "u1"])
@pytest.mark.parametrize("via", ["status", "viewer", "update"])
def test_a_share_that_exists_ends(client, admin, riya, who, via):
    on(client, admin); share(client, riya); v = u(client, "u1"); teen(who)
    if via == "status": client.get("/orbit/status", headers=riya)
    elif via == "viewer": assert client.get("/orbit/status", headers=v).json()["withMe"] == []
    else: assert client.put("/orbit/me/location", headers=riya, json={"lat": 1, "lng": 1}).status_code == 409
    assert open_shares() == 0 and places() == 0 and db_do(lambda db: db.query(OrbitShare).one().end_reason) == "minor"

def test_stopping_is_never_blocked(client, admin, riya):
    on(client, admin); share(client, riya); teen("usr_riya"); assert client.delete("/orbit/shares", headers=riya).status_code == 200
def test_two_adults_go_on_as_before(client, admin, riya):
    on(client, admin); share(client, riya); assert client.get("/orbit/status", headers=u(client, "u1")).json()["withMe"][0]["position"]

@pytest.mark.parametrize("who", ["usr_riya", "u1"])
def test_nobody_learns_from_the_end_that_the_other_is_under_18(client, admin, riya, who):
    """Compared with an ordinary end: what both people get back is the same, and no notice, push or export names the reason."""
    on(client, admin); v = u(client, "u1")
    def after():
        a, b = client.get("/orbit/status", headers=riya).json(), client.get("/orbit/status", headers=v).json()
        return a["mine"], a["withMe"], b["mine"], b["withMe"]
    share(client, riya); sid = client.get("/orbit/status", headers=riya).json()["mine"]["shares"][0]["id"]; client.delete(f"/orbit/shares/{sid}", headers=riya); usual = after()
    n = db_do(lambda db: db.query(M.Notice).count()); share(client, riya); n1 = db_do(lambda db: db.query(M.Notice).count()) - n
    teen(who); assert after() == usual and db_do(lambda db: db.query(M.Notice).count()) == n + n1
    for h in (riya, v):
        for p in ("/orbit/status", "/me/export"): assert "minor" not in client.get(p, headers=h).text.lower()
    r = db_do(lambda db: db.query(OrbitShare).filter(OrbitShare.end_reason == "minor").count()); assert r == 1      # the row keeps it

def test_the_staff_numbers_name_nobody_and_need_their_permission(client, admin, riya):
    on(client, admin); share(client, riya); teen("u1"); client.get("/orbit/status", headers=riya)
    s = client.get("/admin/orbit/stats", headers=admin); assert s.status_code == 200 and "minor" not in s.text and "usr_riya" not in s.text
    assert client.get("/admin/orbit/stats", headers=riya).status_code == 403

@pytest.mark.parametrize("who", ["usr_riya", "u1"])
def test_safe_arrival_is_not_touched_by_this_rule(client, admin, riya, who):
    """A minor who may be in danger is watched over and may watch over."""
    on(client, admin); teen(who)
    s = client.post("/addons/safe-arrival", headers=riya, json={"minutes": 30, "watchers": ["u1"], "note": "Cab home"}); assert s.status_code == 200, s.text
    assert client.get("/addons/safe-arrival", headers=u(client, "u1")).json()["watching"][0]["id"] == s.json()["id"]
    assert client.post(f"/addons/safe-arrival/{s.json()['id']}", headers=riya, json={"action": "arrived"}).status_code == 200
def test_an_urgent_report_still_shows_a_minor_the_help_lines(client, riya):
    teen("usr_riya"); assert "112" in str(client.post("/speakup", headers=riya, json={"category": "self_harm", "details": "I need help"}).json()["sos"])


def undated(uid): db_do(lambda db: setattr(db.get(M.User, uid), "profile", {k: v for k, v in (db.get(M.User, uid).profile or {}).items() if k not in ("birthDate", "teen")}))
def sweep():
    from app.routes_orbit import sweep as go
    return db_do(go)
def test_without_a_birth_date_nobody_shares_and_is_told_why(client, admin, riya):
    on(client, admin); undated("usr_riya"); r = share(client, riya); assert r.status_code == 403 and "date of birth" in r.text and open_shares() == 0
    db_do(lambda db: setattr(db.get(M.User, "usr_riya"), "profile", {"birthDate": "1995-01-01"})); assert share(client, riya).status_code == 200
def test_nobody_without_one_is_shown_a_place_and_one_answer_for_all(client, admin, riya):
    on(client, admin); undated("u1"); r, stranger = share(client, riya), share(client, riya, ("u5",)); assert (r.status_code, r.json()) == (stranger.status_code, stranger.json()) and r.status_code == 400 and open_shares() == 0
def test_a_running_share_ends_when_the_date_goes(client, admin, riya):
    on(client, admin); share(client, riya); undated("u1"); assert client.get("/orbit/status", headers=u(client, "u1")).json()["withMe"] == [] and open_shares() == places() == 0
@pytest.mark.parametrize("bad", ["", "x", None, "2099-01-01", 5])
def test_a_date_nobody_can_read_is_none(client, admin, riya, bad):
    on(client, admin); db_do(lambda db: setattr(db.get(M.User, "usr_riya"), "profile", {"birthDate": bad})); assert share(client, riya).status_code == 403 and open_shares() == 0

@pytest.mark.parametrize("who", ["usr_riya", "u1"])
def test_the_hourly_round_ends_it_when_nobody_calls(client, admin, riya, who):
    on(client, admin); share(client, riya); assert sweep() == 0 and open_shares() == places() == 1      # two adults go on
    teen(who); assert sweep() == 1 and open_shares() == places() == 0 and sweep() == 0
def test_the_hourly_round_drops_a_position_without_a_share(client, admin, riya):
    on(client, admin); share(client, riya); db_do(lambda db: setattr(db.query(OrbitShare).one(), "ended_at", 5)); assert sweep() == 0 and places() == 0
def test_the_hourly_round_is_called():
    import inspect
    from app import routes_trust; assert "routes_orbit" in inspect.getsource(routes_trust.purge_loop) and "sweep" in inspect.getsource(routes_trust.purge_loop)

GONE = {"suspended": lambda x: setattr(x, "suspended", True), "leaving": lambda x: setattr(x, "settings", {"deleteAt": 2**45}), "erased": lambda x: setattr(x, "settings", {"deletedAt": 5})}
@pytest.mark.parametrize("who", ["usr_riya", "u1"])
@pytest.mark.parametrize("how", sorted(GONE))
def test_suspended_or_leaving_ends_it_and_the_position_goes(client, admin, riya, who, how):
    on(client, admin); share(client, riya); db_do(lambda db: GONE[how](db.get(M.User, who)))
    assert sweep() == 1 and open_shares() == places() == 0
@pytest.mark.parametrize("how", sorted(GONE))
def test_nothing_is_started_towards_them(client, admin, riya, how):
    on(client, admin); db_do(lambda db: GONE[how](db.get(M.User, "u1"))); r = share(client, riya); assert r.status_code == 400 and open_shares() == 0
def test_who_is_leaving_starts_none(client, admin, riya):
    on(client, admin); db_do(lambda db: GONE["leaving"](db.get(M.User, "usr_riya"))); assert share(client, riya).status_code == 403 and open_shares() == 0
def test_the_last_one_to_end_takes_the_position(client, admin, riya):
    on(client, admin); share(client, riya); share(client, riya, ("u4",)); assert open_shares() == 2
    ids = [s["id"] for s in client.get("/orbit/status", headers=riya).json()["mine"]["shares"]]
    client.delete(f"/orbit/shares/{ids[0]}", headers=riya); assert places() == 1
    client.delete(f"/orbit/shares/{ids[1]}", headers=riya); assert places() == 0

def test_at_once_when_staff_suspend_and_when_somebody_asks_to_leave(client, admin, riya):
    """Not only in the next hour: in the same transaction, for shares in both directions."""
    on(client, admin); share(client, riya); assert client.patch("/admin/users/u1", headers=admin, json={"suspended": True, "reason": "a test of it"}).status_code == 200 and open_shares() == places() == 0
    share(client, riya, ("u4",)); assert open_shares() == 1
    with_handle = db_do(lambda db: db.get(M.User, "usr_riya").handle); r = client.post("/me/delete", headers=riya, json={"confirm": with_handle}); assert r.status_code == 200, r.text
    assert open_shares() == places() == 0
def test_whoever_suspends_ends_the_shares():
    """Every place that writes suspended = True calls end_for (the erasure takes the rows anyway)."""
    import ast, pathlib
    bad = []
    for p in pathlib.Path(M.__file__).parent.rglob("*.py"):
        for f in ast.walk(ast.parse(p.read_text())):
            if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) or (p.name, f.name) in {("routes_trust.py", "purge_user"), ("routes_channels.py", "admin_suspend"), ("routes_identity.py", "admin_town")}: continue      # an erasure; a channel; a Hood
            w = [n for n in ast.walk(f) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Attribute) and t.attr == "suspended" for t in n.targets) and not (isinstance(n.value, ast.Constant) and n.value.value is False)]
            if w and not any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "end_for" for n in ast.walk(f)): bad.append((p.name, f.name))
    assert bad == [], bad

def leavers(code):
    """Functions that write a deletion date into somebody's settings: {..., "deleteAt": ...} or update(deleteAt=...), beside an assignment to .settings."""
    import ast
    out = []
    for f in ast.walk(ast.parse(code)):
        if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
        n = list(ast.walk(f)); date = any(isinstance(x, ast.Dict) and any(isinstance(k, ast.Constant) and k.value == "deleteAt" for k in x.keys) or isinstance(x, ast.keyword) and x.arg == "deleteAt"
                                         or isinstance(x, ast.Subscript) and isinstance(x.ctx, ast.Store) and isinstance(x.slice, ast.Constant) and x.slice.value == "deleteAt" for x in n)
        if date and any(isinstance(x, ast.Attribute) and x.attr == "settings" and isinstance(x.ctx, ast.Store) for x in n): out.append((f.name, any(isinstance(x, ast.Call) and getattr(x.func, "id", "") == "end_for" for x in n)))
    return out
def test_whoever_sets_a_deletion_date_ends_the_shares():
    import pathlib
    got = {(p.name, f): ok for p in pathlib.Path(M.__file__).parent.rglob("*.py") for f, ok in leavers(p.read_text())}
    assert got == {("routes_trust.py", "request_delete"): True, ("privacy_act.py", "_start"): True, ("privacy_act.py", "after_suspension"): False, ("after_restore.py", "_settle"): True, ("account_life.py", "apply"): True}, got      # _settle: a restore that sets the date again ends the shares too      # after_suspension only moves a date that stands; the suspension ended the shares
    for code in ("def f(u):\n u.settings = {**s, 'deleteAt': 1}", "def f(u):\n s.update(deleteAt=1); u.settings = s", "def f(u):\n s['deleteAt'] = 1; u.settings = s"): assert leavers(code) == [("f", False)], code
def test_staff_who_start_a_deletion_end_them_too(client, admin, riya, monkeypatch):
    from types import SimpleNamespace as N
    from app import privacy_act as PA
    on(client, admin); share(client, riya)
    def go(db):
        db.add(M.PrivacyRequest(id="om_pr", user_id="usr_riya", kind="deletion", status="pending")); db.flush()
        monkeypatch.setattr(PA, "_second", lambda *a, **k: db.get(M.User, "usr_admin")); db.add(M.KV(ns=PA.NS_START, key="om_pr", value={})); db.flush()
        return PA._start(db, db.get(M.PrivacyRequest, "om_pr"), db.get(M.User, "usr_riya"), db.get(M.User, "usr_admin"))
    assert db_do(go)["ok"] is True and open_shares() == places() == 0
