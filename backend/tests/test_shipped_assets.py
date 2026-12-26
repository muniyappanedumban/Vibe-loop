"""What we ship is written down, and each line gets a rights record by itself: pending, never approved, never against a person's decision."""
import json, subprocess, sys
from pathlib import Path
import pytest
from app import models as M, rights as R
from app.db import SessionLocal
from tests.shipped import line, put
from tests.test_rights import staff
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / "backend/scripts"))
import shipped_assets as S  # noqa: E402

A = "/admin/rights/assets"
def file_():
    with SessionLocal() as db: n = R.file_shipped(db); db.commit(); return n
def rec(client, h, q="longHair"): x = client.get(f"{A}?q={q}", headers=h).json()["assets"]; return client.get(f"{A}/{x[0]['id']}", headers=h).json() if x else None


# ---------- the script ----------
@pytest.mark.skipif(not (ROOT / S.OUT).exists(), reason="the list is written when the lanes avatar and fest are joined: python3 backend/scripts/shipped_assets.py")
def test_the_list_is_what_the_script_writes():
    r = subprocess.run([sys.executable, str(ROOT / "backend/scripts/shipped_assets.py"), "--check"], capture_output=True, text=True); assert r.returncode == 0, r.stdout

def tree(tmp_path, recipe=None, check=True, **files):
    for d in (S.LIVE, S.PEOPLE, S.MADE + "people", S.MADE + "checks", "docs/registers"): (tmp_path / d).mkdir(parents=True, exist_ok=True)
    (tmp_path / S.REGISTER).write_text("| x | backend/app/assets/stickers/*.png |"); (tmp_path / S.LIVE / "p_meera-blink.webp").write_bytes(b"b"); (tmp_path / S.PEOPLE / "longHair.webp").write_bytes(b"a")
    raw = json.dumps({"id": "meera", "age": 24, "says": "Long black hair and a teal top", "face": {"eyes/*-eye-scale": .7}, **(recipe or {})}).encode(); (tmp_path / S.MADE / "people/meera.json").write_bytes(raw)
    (tmp_path / S.MADE / "pack.py").write_text('import numpy\nBUSTS = dict(longHair="meera", **{k: k for k in ("bun",)})\n')
    if check: (tmp_path / S.MADE / "checks/meera.json").write_text(json.dumps({"recipe": S.sha(raw), "date": "2026-12-26", "rows": [{"id": "even", "ok": True, "hint": "x"}, {"id": "eyesShut", "ok": False, "hint": "Lower eyeWide"}]}))
    return tmp_path

def test_a_person_takes_their_recipe_checks_and_all_their_pictures(tmp_path):
    d = S.build(tree(tmp_path)); p, = d["assets"]; assert (p["id"], p["type"], p["age"]) == ("longHair", "avatar", 24) and [f["file"].split("/")[-1] for f in p["files"]] == ["p_meera-blink.webp", "longHair.webp"]
    assert p["checks"] == [{"key": "even", "ok": True, "says": "Left and right are alike"}, {"key": "eyesShut", "ok": False, "says": "Not yet: the eyes can shut", "todo": "Lower eyeWide"}] and S.text(d) == S.text(S.build(tmp_path))

@pytest.mark.parametrize("bad,word", [({"age": 17}, "age"), ({"age": None}, "age"), ({"age": 41}, "age"), ({"says": "short"}, "says"), ({"says": "A Punjabi man with a turban"}, "says names"), ({"photo": "https://x.in/a"}, "address"), ({"skin": {"map": "../me"}}, "address"), ({"skin": {"map": "face.JPG"}}, "address"), ({"face": {"../../x": 1}}, "face shape")])
def test_a_recipe_that_breaks_a_rule_stops_the_script(tmp_path, bad, word):
    with pytest.raises(S.Stop, match=word): S.build(tree(tmp_path, bad))

def test_no_check_an_old_check_or_a_file_of_nobody_stops_it(tmp_path):
    with pytest.raises(S.Stop, match="never checked"): S.build(tree(tmp_path / "a", check=False))
    t = tree(tmp_path / "b"); (t / S.MADE / "people/meera.json").write_text(json.dumps({"id": "meera", "age": 25, "says": "Long black hair and a teal top"}))
    with pytest.raises(S.Stop, match="recipe changed"): S.build(t)
    t = tree(tmp_path / "c"); (t / S.LIVE / "zz_new.webp").write_bytes(b"x")
    with pytest.raises(S.Stop, match="zz_new.webp"): S.build(t)
    t = tree(tmp_path / "d"); (t / S.PEOPLE / "ghost.webp").write_bytes(b"x")
    with pytest.raises(S.Stop, match="no recipe"): S.build(t)

def test_a_family_with_no_files_is_left_out_and_unknown_origin_says_so(tmp_path):
    t = tree(tmp_path); (t / S.LIVE / "p_old.webp").write_bytes(b"x"); (t / S.LIVE / "o_can.webp").write_bytes(b"x"); d = {x["id"]: x for x in S.build(t)["assets"]}
    assert set(d) == {"longHair", "live-people-old", "live-things"} and d["live-things"]["licence"] == "LoopVib's own" and "THIRD-PARTY.md" in d["live-things"]["evidence"] and any(f[4]["licence"] == "unknown" for f in S.FAMILIES) and d["live-people-old"]["type"] == "image"

def test_every_file_of_this_version_has_an_owner_here_and_kinds_fit_the_registry():
    try: d = S.build(ROOT)
    except S.Stop as e: assert "recipe" in str(e) or "checked" in str(e), e; return      # a person being drawn again: said by the script itself
    files = [f["file"] for x in d["assets"] for f in x["files"]]; assert len(files) == len(set(files)) > 300
    assert all(x["type"] in R.TYPES and x["source"] in R.SOURCES and x["holder"] and x["licence"] for x in d["assets"]) and sum(x["type"] == "font" for x in d["assets"]) >= 24


# ---------- records by themselves ----------
def test_filed_once_as_pending_and_any_reviewer_may_approve(client, admin, monkeypatch, tmp_path):
    put(monkeypatch, tmp_path, line(), line("own-guides", "image"), line("sharp", "image", checks=[{"key": "size", "ok": False, "says": "Too small", "todo": "Draw it bigger"}]), line("live-things", "image", licence="unknown", holder="Not written down yet", source="licensed")); r = client.post("/admin/rights/backfill", headers=admin).json()["filed"]; assert r["new"] == 4
    assert "new" not in client.post("/admin/rights/backfill", headers=admin).json()["filed"]
    x = rec(client, admin); assert x["status"] == "PENDING_REVIEW" and x["createdBy"] == "system" and x["version"]["n"] == 1 and x["problems"] == [] and x["pictures"] == 1 and x["checks"][1]["todo"]
    ids = [rec(client, admin, q)["id"] for q in ("own-guides", "longHair", "sharp", "live-things")] + ["nothing"]; r = client.post("/admin/rights/approve-many", headers=admin, json={"ids": ids}).json()      # the one who pressed the button did not file them
    assert r["approved"] == 1 and {y["id"] for y in r["left"]} == set(ids[1:]) and all(y["why"] for y in r["left"])
    why = {y["id"]: y["why"] for y in r["left"]}; assert "look first" in why[ids[1]] and "look first" in why[ids[2]]      # a person, and a finding: never in bulk
    li = {a["refId"]: (a["findings"], a["oneByOne"]) for a in client.get(A, headers=admin).json()["assets"]}; assert li == {"own-guides": (0, False), "longHair": (1, True), "sharp": (1, True), "live-things": (0, False)}
    assert client.post(f"{A}/{x['id']}/approve", headers=admin).status_code == 200
    with SessionLocal() as db: assert R.usable_ids(db, "avatar") == {"longHair"}

def test_a_second_record_filed_by_hand_hides_nothing(client, admin, monkeypatch, tmp_path):
    put(monkeypatch, tmp_path, line()); file_(); i = rec(client, admin)["id"]; client.post(f"{A}/{i}/approve", headers=admin); at = lambda: client.get(f"{A}/{i}", headers=admin).json()["status"]      # noqa: E731
    assert client.post(A, headers=admin, json={"type": "avatar", "refId": "longHair", "title": "x", "rightsHolder": "x", "source": "own", "licenseName": "own"}).status_code == 200
    put(monkeypatch, tmp_path, line(sha256="9" * 64)); assert file_()["changed"] == 1 and at() == "PENDING_REVIEW"; client.post(f"{A}/{i}/approve", headers=admin)
    put(monkeypatch, tmp_path, line("other")); assert file_()["retired"] == 1 and at() == "RETIRED"
    with SessionLocal() as db: assert R.usable_ids(db, "avatar") == set()

def test_a_changed_picture_is_a_new_version_and_a_new_review(client, admin, monkeypatch, tmp_path):
    put(monkeypatch, tmp_path, line()); file_(); i = rec(client, admin)["id"]; assert client.post(f"{A}/{i}/approve", headers=admin).status_code == 200
    put(monkeypatch, tmp_path, line(sha256="2" * 64)); assert file_()["changed"] == 1 and file_()["changed"] == 0
    x = rec(client, admin); assert x["status"] == "PENDING_REVIEW" and x["version"]["n"] == 2 and x["reviewer"] is None
    put(monkeypatch, tmp_path, line("live-things", "image", licence="unknown")); assert file_() == {"new": 1, "changed": 0, "retired": 1, "back": 0} and rec(client, admin)["reason"] == "No longer shipped"
    put(monkeypatch, tmp_path, line(sha256="2" * 64), line("live-things", "image", licence="Drawn by us")); n = file_(); assert n["back"] == 1 and n["changed"] == 1      # the origin was written down: the waiting record gets it
    assert rec(client, admin)["status"] == "PENDING_REVIEW" and rec(client, admin, "live-things")["problems"] == []

@pytest.mark.parametrize("do,status", [("retire", "RETIRED"), ("reject", "REJECTED"), ("suspend", "SUSPENDED")])
def test_what_a_person_decided_stays(client, admin, monkeypatch, tmp_path, do, status):
    put(monkeypatch, tmp_path, line()); file_(); i = rec(client, admin)["id"]
    if do == "suspend": client.post(f"{A}/{i}/approve", headers=admin)
    assert client.post(f"{A}/{i}/{do}", headers=admin, json={"reason": "no"}).status_code == 400 and client.post(f"{A}/{i}/{do}", headers=admin, json={"reason": "not good enough"}).json()["status"] == status
    put(monkeypatch, tmp_path, line(sha256="3" * 64)); file_(); x = rec(client, admin); assert x["status"] == status and x["version"]["n"] == 2 and x["reason"] == "not good enough"
    put(monkeypatch, tmp_path, line("other", "image")); file_(); put(monkeypatch, tmp_path, line(sha256="3" * 64)); file_(); assert rec(client, admin)["status"] == status

def test_a_record_a_person_edited_or_filed_keeps_their_words(client, admin, monkeypatch, tmp_path):
    put(monkeypatch, tmp_path, line()); file_(); x = rec(client, admin); body = {"type": "avatar", "refId": "longHair", "title": "My words", "rightsHolder": "LoopVib", "source": "own", "licenseName": "Own", "permissions": {"commercial": True, "edit": True, "inApp": True, "redistribute": True}}
    assert client.put(f"{A}/{x['id']}", headers=admin, json=body).status_code == 200; put(monkeypatch, tmp_path, line(title="Another title")); file_(); assert rec(client, admin)["title"] == "My words"
    client.post(A, headers=admin, json={**body, "type": "image", "refId": "mine"}); put(monkeypatch, tmp_path, line(), line("mine", "image")); assert file_()["new"] == 0

def test_the_picture_is_for_reviewers_and_only_from_the_list(client, admin, riya, monkeypatch, tmp_path):
    put(monkeypatch, tmp_path, line(files=[{"file": "backend/app/assets/live/a/p_meera.webp", "sha256": "1", "bytes": 1}, {"file": "backend/app/../../CLAUDE.webp", "sha256": "1", "bytes": 1}, {"file": "mobile/assets/icon.png", "sha256": "1", "bytes": 1}, {"file": "backend/app/config.py", "sha256": "1", "bytes": 1}])); file_()
    u = f"{A}/{rec(client, admin)['id']}/picture"; r = client.get(u, headers=admin); assert r.status_code == 200 and r.headers["content-type"] == "image/webp" and "no-store" in r.headers["cache-control"]
    assert client.get(u + "?n=1", headers=admin).status_code == 404 and client.get(u, headers=riya).status_code == 403 and client.get(f"{A}/none/picture", headers=admin).status_code == 404
    c = staff(client, "u6", "config_manager"); assert client.get(u, headers=c).status_code == 403 and client.get("/admin/look-checks/people/longHair/picture", headers=c).status_code == 200      # the Avatars card needs no rights role
    assert client.get("/admin/look-checks/people/longHair/picture", headers=riya).status_code == 403 and client.get("/admin/look-checks/people/other/picture", headers=c).status_code == 404

def test_no_list_yet_files_nothing(client, monkeypatch, tmp_path):
    monkeypatch.setattr(R, "SHIPPED", tmp_path / "none.json"); assert file_() == {"new": 0, "changed": 0, "retired": 0, "back": 0}
