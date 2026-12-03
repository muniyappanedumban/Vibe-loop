"""R96 (owner: no hard-coded user-facing limit): jobs, Hoods and the Assessment Centre read their numbers from admin keys, clamped to a range."""
import pytest
from tests.conftest import login
from app import user_app as UA



def test_limit_clamps_and_falls_back(monkeypatch):
    vals = {"a": 5000, "b": "junk", "c": None, "d": 0}
    monkeypatch.setattr(UA, "setting", lambda db, k, u=None: vals.get(k))
    assert UA.limit(None, "a", 20, 1, 500) == 500 and UA.limit(None, "b", 20, 1, 500) == 20
    assert UA.limit(None, "c", 20, 1, 500) == 20 and UA.limit(None, "d", 20, 1, 500) == 1


def test_every_new_key_is_declared_with_its_range():
    keys = {s["path"]: s for s in UA.SETTINGS}
    for k in ("limits.jobsOpenPerPerson", "limits.jobsInterviewDaysAhead", "limits.jobsInterviewCallBeforeMin", "limits.jobsInterviewCallAfterMin",
              "limits.hoodEventsUpcoming", "limits.hoodEventsKeepDays", "limits.hoodRegularMessages", "limits.hoodOldTimerDays",
              "limits.hoodEventGoerEvents", "limits.assessmentMinutes"):
        assert k in keys and "min" in keys[k] and "max" in keys[k], k


@pytest.mark.usefixtures("dated")
def test_admin_value_wins_for_open_jobs(client, admin):
    r = client.put("/admin/config/base", headers=admin, json={"features": {"jobs": True}, "limits": {"jobsOpenPerPerson": 1}}); assert r.status_code == 200, r.text
    r = client.post("/jobs", headers=admin, json={"title": "Shop helper", "open": True}); assert r.status_code == 403 and "date of birth" in r.text      # no date: not known to be an adult
    h = login(client, "u1@demo.vibeloop.app")
    assert client.post("/jobs", headers=h, json={"title": "Shop helper", "open": True}).status_code == 200
    r = client.post("/jobs", headers=h, json={"title": "Second helper", "open": True})
    assert r.status_code == 429 and "1 open" in r.text, r.text


def test_call_sites_agree_with_the_declared_ranges():
    """vibeloop2: a limit() / _limit() call whose default, min or max differ from SETTINGS would silently win; keep them in step."""
    import ast, pathlib
    decl = {s["path"]: (s["default"], s.get("min"), s.get("max")) for s in UA.SETTINGS}
    bad, n = [], 0
    for p in pathlib.Path(UA.__file__).parent.rglob("*.py"):
        for c in ast.walk(ast.parse(p.read_text())):
            if not isinstance(c, ast.Call): continue
            name = getattr(c.func, "id", getattr(c.func, "attr", ""))
            args = c.args[1:] if name == "limit" else c.args[2:] if name == "_limit" else None
            if not args or len(args) < 4 or not all(isinstance(a, ast.Constant) for a in (args[0], args[2], args[3])): continue
            path = args[0].value
            if not isinstance(path, str) or path not in decl: continue
            n += 1
            d = args[1].value if isinstance(args[1], ast.Constant) else decl[path][0]
            if (d, args[2].value, args[3].value) != decl[path]: bad.append((p.name, c.lineno, path, (d, args[2].value, args[3].value), decl[path]))
    assert n >= 10 and not bad, bad
