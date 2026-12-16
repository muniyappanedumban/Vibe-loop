"""ENT-10: backups in a second place. Real dump, real restore, a folder as the second place: nothing outside this machine."""
import os, pathlib, shutil, subprocess
import pytest
from app import models as M
from app.db import SessionLocal, engine
from tests.test_admin_roles import as_role

OPS = pathlib.Path(__file__).resolve().parents[2] / "scripts/ops"; URL = "/admin/vitals/second-copy"; K = "k" * 40; R = "a second place"
BIN = next((p for p in ("/opt/homebrew/opt/postgresql@16/bin", "/usr/lib/postgresql/16/bin") if os.path.exists(p + "/pg_dump")), os.path.dirname(shutil.which("pg_dump") or ""))
pytestmark = pytest.mark.skipif(not BIN, reason="no pg_dump here")

def address(): return engine.url.set(drivername="postgresql").render_as_string(hide_password=False)

def kv(key):
    with SessionLocal() as db: r = db.get(M.KV, ("ops", key)); return dict(r.value) if r else None

def run(what, second, *more, **env):
    e = {"PATH": f"{BIN}:/usr/bin:/bin", "NOTE_DB": address(), "BACKUP_SECOND_URI": str(second), "BACKUP_SECOND_KEY": K, "ADMIN_URL": address().rsplit("/", 1)[0] + "/postgres", **env}
    return subprocess.run(["sh", str(OPS / "second-copy.sh"), what, *map(str, more)], capture_output=True, text=True, env=e)

def test_from_the_switch_to_a_restored_copy(client, admin, riya, tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"; first.mkdir(); second.mkdir(); put = lambda h=admin, **v: client.put(URL, json={"on": True, "days": 7, "reason": R, **v}, headers=h)      # noqa: E731
    f = first / "vibeloop-20261216-010203.dump"; subprocess.run([f"{BIN}/pg_dump", "-Fc", "-f", str(f), address()], check=True)
    assert client.get(URL, headers=riya).status_code == 403 and client.get(URL, headers=admin).json()["on"] is False
    r = run("copy", second, f); assert r.returncode == 0 and not list(second.iterdir()) and kv("secondState") is None      # off: nothing at all
    assert put(as_role(client, "ops_admin")).status_code == 403 and put(days=60).status_code == 422 and put().status_code == 200
    for n in ("20200101-000000", "20200102-000000", "20200103-000000"): (second / f"vibeloop-{n}.dump.enc").write_text("old")
    (second / "letter.txt").write_text("not ours")
    r = run("copy", second, f); assert r.returncode == 0, r.stderr
    assert sorted(x.name for x in second.iterdir()) == ["letter.txt", "vibeloop-20200102-000000.dump.enc", "vibeloop-20200103-000000.dump.enc", f.name + ".enc", f.name + ".enc.sha256"]      # the newest three stay, whatever their age
    assert (second / (f.name + ".enc")).read_bytes()[:8] == b"Salted__" and kv("secondState")["ok"] is True
    r = run("bring-back", second); assert r.returncode == 0, r.stderr + r.stdout
    d = client.get(URL, headers=admin).json(); assert d["drill"]["ok"] and d["drill"]["users"] > 0 and d["problem"] is None and K not in str(d)
    assert "can't be opened" in run("bring-back", second, BACKUP_SECOND_KEY="x" * 40).stderr and kv("secondDrill")["ok"] is False
    assert "bringing back" in client.get("/admin/vitals/backups", headers=admin).json()["second"]["problem"]
    with open(second / (f.name + ".enc"), "ab") as x: x.write(b"!")
    assert "damaged" in run("bring-back", second).stderr

def test_what_stops_it(client, admin, tmp_path):
    f = tmp_path / "vibeloop-20261216-010203.dump"; f.write_text("x"); (tmp_path / "b").mkdir(); client.put(URL, json={"on": True, "reason": R}, headers=admin)
    for second, env, word in ((tmp_path, {}, "folder of the first"), (tmp_path / "gone", {}, "can't be reached"), ("", {}, "no second place"), ("/", {}, "no second place"), (tmp_path / "b", {"BACKUP_SECOND_KEY": "short"}, "no key"), ("s3://one/x", {"BACKUP_BUCKET": "one"}, "same bucket")):
        r = run("copy", second, f, **env); assert r.returncode == 1 and word in r.stderr, (word, r.stderr); assert kv("secondState")["ok"] is False and word in kv("secondState")["error"]
    assert word in client.get(URL, headers=admin).json()["problem"] and client.put(URL, json={"on": False, "reason": R}, headers=admin).json()["problem"] is None

def test_the_line_before_we_go_live(monkeypatch):
    from app import second_copy as C
    for v, want in (({"on": False, "last": None, "problem": None}, (False, "The second copy is off")), ({"on": True, "last": None, "problem": None}, (False, "Waiting for the first copy")),
                    ({"on": True, "last": {"age": 30}, "problem": "old"}, (False, "old")), ({"on": True, "last": {"age": 5.2}, "problem": None}, (True, "Last good copy 5 hours ago"))):
        monkeypatch.setattr(C, "state", lambda db, v=v: v); assert C.ready(None) == want

def test_the_owner_sets_place_limit_and_price_in_the_admin(client, admin, tmp_path, monkeypatch):
    second = tmp_path / "second"; second.mkdir(); f = tmp_path / "vibeloop-20261216-010203.dump"; f.write_bytes(b"x" * 1000)
    put = lambda **v: client.put(URL, json={"on": True, "days": 10, "reason": R, **v}, headers=admin)      # noqa: E731
    monkeypatch.delenv("BACKUP_SECOND_SET", raising=False); monkeypatch.setenv("BACKUP_BUCKET", "first-bucket")
    for bad in ("s3://first-bucket/db", "s3://a/$(id)", "/tmp/x;ls", "http://x.in", "/"): assert put(place=bad).status_code == 422, bad
    place = "/" + "/".join(("srv", "second")); d = put(place=place, region="ap-south-2", mostGb=5, price=2.5).json(); assert (d["place"], d["region"], d["monthlyMost"], d["on"]) == (place, "ap-south-2", 12.5, True)
    assert put().json()["place"] == place      # what is left out stays
    with SessionLocal() as db: r = db.get(M.KV, ("ops", "secondCopy")); r.value = {**r.value, "place": str(second)}; db.commit()
    r = run("copy", "", f); assert r.returncode == 0, r.stderr      # no place on the server: the admin's one is used
    assert (second / (f.name + ".enc")).exists() and client.get(URL, headers=admin).json()["monthly"] is not None
    with open(second / "big", "wb") as b: b.truncate(5_000_000_000)
    r = run("copy", second, f); assert r.returncode == 1 and "limit of 5 GB" in r.stderr and "limit" in client.get(URL, headers=admin).json()["problem"]
    monkeypatch.setenv("BACKUP_SECOND_SET", "1"); assert put(place="s3://other-bucket/x").status_code == 409 and client.get(URL, headers=admin).json()["place"] == ""
    assert client.put(URL, json={"on": False, "place": "", "mostGb": 0, "reason": R}, headers=admin).status_code == 200
