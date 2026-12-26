"""Checks with what to do next: films and files for the person, counts, people and festivals for staff."""
import re, sys, types
from pathlib import Path
import pytest
from app import look_checks as L, models as M, near_copies as NC, rights as R, studio_jobs as SJ
from app.db import SessionLocal
from tests.shipped import line, put
ROOT = Path(__file__).resolve().parents[2]
ROWS = [{"key": k, "ok": False, "says": f"{k} is off"} for k in ("length", "size", "black", "sound", "words")]


def test_an_old_film_gets_the_next_step_and_never_why_staff_look(client, riya, admin):
    with SessionLocal() as db:
        db.add(M.MediaFile(id="lookfile1", owner_id="usr_riya", mime="video/mp4", size=1, kind="video", scan_status="pending", name="f.mp4")); db.add(M.KV(ns=NC.HELD, key="lookfile1", value={"label": "SECRETLABEL", "sha256": "f" * 64}))
        db.add(M.KV(ns=SJ.NS, key="sj_look1", value={"id": "sj_look1", "owner": "usr_riya", "type": "project", "status": "done", "at": M.now_ms(), "out": "/media/lookfile1.mp4", "ai": True, "checks": ROWS + [{"key": "fine", "ok": True, "says": "Fine"}]})); db.commit()
    r = client.get("/studio/jobs/sj_look1", headers=riya); c = {x["key"]: x for x in r.json()["checks"]}; assert r.status_code == 200 and all(c[k]["todo"] == L.FILM[k] for k in L.FILM) and "todo" not in c["fine"]
    assert c["copy"]["ok"] is False and c["copy"]["todo"] and c["label"]["ok"] is True and "SECRET" not in r.text and "ffff" not in r.text and client.get("/studio/jobs/sj_look1", headers=admin).status_code == 404
    with SessionLocal() as db: db.get(M.MediaFile, "lookfile1").scan_status = "clean"; db.commit()
    assert "copy" not in {x["key"] for x in client.get("/studio/jobs/sj_look1", headers=riya).json()["checks"]}


def test_counts_hold_only_numbers_and_go_after_90_days(client, riya, admin):
    with SessionLocal() as db:
        db.add(M.KV(ns=L.NS, key="2020-01-01", value={"film": {"size": [1, 0]}})); db.commit(); L.count(db, "film", ROWS + [L.row("fine", True, "Riya's film")]); L.count(db, "film", ROWS); L.count(db, "film", []); db.commit()
        assert db.get(M.KV, (L.NS, L.day())).value == {"film": {**{k: [0, 2] for k in L.FILM}, "fine": [1, 0]}}; db.expire_all(); assert db.get(M.KV, (L.NS, "2020-01-01")) is None
    d = client.get("/admin/look-checks", headers=admin).json(); assert d["days"][0]["kinds"]["film"]["size"] == [0, 2] and d["own"] is None and client.get("/admin/look-checks", headers=riya).status_code == 403 and client.get("/admin/look-checks?days=0", headers=admin).status_code == 422


def test_people_show_rights_and_the_checks_of_their_drawing(client, admin, monkeypatch, tmp_path):
    monkeypatch.setattr(R, "SHIPPED", tmp_path / "none.json"); d = client.get("/admin/look-checks", headers=admin).json(); assert d["people"] == [] and d["written"] is False
    put(monkeypatch, tmp_path, line()); get = lambda: client.get("/admin/look-checks", headers=admin).json()["people"][0]      # noqa: E731
    x = get(); c = {r["key"]: r for r in x["rows"]}; assert x["person"] == "meera" and x["status"] is None and c["rights"]["ok"] is False and c["rights"]["todo"] and c["eyesShut"]["todo"] == "Lower eyeWide" and c["spoken"]["ok"]
    client.post("/admin/rights/backfill", headers=admin); x = get(); assert x["status"] == "PENDING_REVIEW" and x["version"] == 1; client.post(f"/admin/rights/assets/{x['record']}/approve", headers=admin); assert {r["key"]: r["ok"] for r in get()["rows"]}["rights"] is True
    job = {"id": "sj_w1", "owner": "u1", "type": "people3d", "status": "done", "at": M.now_ms(), "doneAt": M.now_ms(), "look": "checking", "tries": 0, "recipe": "a" * 64, "params": {"do": "make", "person": "meera"}, "checks": [{"key": "eyesShut", "ok": True, "says": "The eyes can shut"}]}
    with SessionLocal() as db: db.add(M.KV(ns=SJ.NS, key="sj_w1", value=job)); db.commit()
    assert get()["fromWorkshop"] is False      # nobody has looked at it yet
    with SessionLocal() as db: db.get(M.KV, (SJ.NS, "sj_w1")).value = {**job, "look": "ok", "checks": [{"key": "source", "ok": True, "says": "x"}]}; db.commit()
    x = get(); c = {r["key"]: r["ok"] for r in x["rows"]}; assert x["fromWorkshop"] and c["source"] and c["eyesShut"] is False and c["even"]      # what it says nothing about keeps its finding
    job["look"] = "ok"
    with SessionLocal() as db: db.get(M.KV, (SJ.NS, "sj_w1")).value = job; db.commit()
    x = get(); assert x["fromWorkshop"] is True and {r["key"]: r["ok"] for r in x["rows"]}["eyesShut"] is True
    with SessionLocal() as db: db.get(M.KV, (SJ.NS, "sj_w1")).value = {**job, "recipe": "b" * 64}; db.commit()      # another recipe than the shipped one says nothing about it
    assert get()["fromWorkshop"] is False


@pytest.fixture
def fest(monkeypatch):
    import app, datetime as dt
    try: from app import festival_looks as F  # noqa: F401
    except ImportError:
        x = {"id": "diwali", "name": "Diwali", "look": ["#111111"] * 5, "fall": "diyas", "icon": "diwali"}; F = types.ModuleType("app.festival_looks"); F.kept = {}
        F.pack = lambda db: {}; F._by_id = lambda v: v; F.book = lambda: {"festivals": [x], "by": {"diwali": x}}; F.row = lambda v, i: {**x, **F.kept}; F.today = lambda: dt.date(2026, 12, 26)
        F.problems = lambda v, x, d: [{"what": "No confirmed day ahead", "fix": "Confirm it", "stop": True, "key": "day"}, {"what": "Something new", "fix": "Mend it", "stop": False}]
        monkeypatch.setitem(sys.modules, "app.festival_looks", F); monkeypatch.setattr(app, "festival_looks", F, raising=False)
    return F

def test_a_named_person_looks_at_a_festival_and_a_change_asks_again(client, admin, riya, fest):
    look = lambda: next(m for m in client.get("/admin/look-checks", headers=admin).json()["festivals"]["toMend"] if m["id"] == "diwali")["look"]      # noqa: E731
    one = look(); p = lambda **b: client.post("/admin/look-checks/seen", headers=admin, json={"kind": "festival", "id": "diwali", "look": one, "ok": True, **b})      # noqa: E731
    get = lambda: {r["key"]: r for r in next(m for m in client.get("/admin/look-checks", headers=admin).json()["festivals"]["toMend"] if m["id"] == "diwali")["rows"]}      # noqa: E731
    assert "Nobody" in get()["person"]["says"] and client.post("/admin/look-checks/seen", headers=riya, json={"kind": "festival", "id": "diwali", "look": one, "ok": True}).status_code == 403 and p(id="nothing").status_code == 404 and p(ok=False).status_code == 400
    assert p(look={**one, "fall": "rain"}).status_code == 409 and "Nobody" in get()["person"]["says"]      # changed since it was on the screen
    r = p(); rows = {x["key"]: x for x in r.json()["rows"]}; assert r.status_code == 200 and rows["person"]["ok"] and rows["weight"]["ok"] and all(x["ok"] or x["todo"] for x in rows.values())
    assert p(ok=False, note="Too dark").status_code == 200 and "Too dark" in get()["person"]["says"]
    if hasattr(fest, "kept"): p(); fest.kept["fall"] = "petals"; assert "Nobody" in get()["person"]["says"] and {"day", "look2"} <= set(get())


def test_the_numbers_of_falling_shapes_are_those_of_the_app():
    t = (ROOT / "mobile/src/lib/layers.ts").read_text(); most = int(re.search(r"PIECES = (\d+)", t).group(1)); assert L.SHAPES == {k: 40 if k == "grain" else 6 if k == "diyas" else most for k in re.search(r"THEMES = \[([^\]]+)\]", t).group(1).replace("'", "").replace(" ", "").split(",")}


def test_the_parts_list_promises_nothing_that_is_missing():
    from app.avatar_parts import PARTS, listed
    from app.config_resolver import BASE
    now = {x["n"]: x for x in listed()}; assert [p[0] for p in PARTS] == list(range(1, 26)) == sorted(now)
    for n, _g, name, says, sw, f, st, _page in PARTS:
        assert 3 <= len(name) <= 40 and len(says) <= 140 and not re.search(r"\b(engine|ai|model|algorithm)s?\b", f"{name} {says}", re.I) and st in ("built", "program", "later")
        assert st == "later" or not f.startswith("backend/") or (ROOT / f).is_file(), f"{f} is named in the list and is not there"      # before the next line, which passes over a part whose file is missing
        if now[n]["now"] == "later": assert not now[n]["key"] or now[n]["key"] in BASE["features"]; continue
        assert now[n]["key"] == sw and ((ROOT / f).exists() or f.startswith("tools/people3d/")), f
