"""Owner 16 Dec: Launch control. Only what has a recorded proof goes on with the button; money, ads, safety, unlicensed and unbuilt parts never do."""
import pytest
from app import launch_control as L, models as M
from app.db import SessionLocal

R = {"reason": "Launch day test"}
PROOF = {"state": "ready", "words": "Server and app test passed, 16 Dec", **R}

@pytest.fixture(autouse=True)
def clean(client):      # `client` makes the tables; without it this file failed on an empty database
    with SessionLocal() as db: r = db.get(M.KV, ("config", "base")); was = r.value if r else None
    yield
    with SessionLocal() as db:
        for k in (L.PROOF, L.LAST):
            if x := db.get(M.KV, ("appcfg", k)): db.delete(x)
        r = db.get(M.KV, ("config", "base"))
        if r and was is None: db.delete(r)
        elif r: r.value = was
        db.commit()
    from app.cache import cache; cache.clear()

def items(c, h): r = c.get("/admin/launch", headers=h); assert r.status_code == 200, r.text; return {i["id"]: i for i in r.json()["items"]}
def put(c, h, k, **kw): return c.put(f"/admin/launch/{k}", headers=h, json={**PROOF, **kw})


def test_nothing_is_ready_by_itself(client, admin, riya):
    assert client.get("/admin/launch", headers=riya).status_code == 403 and client.post("/admin/launch/on", headers=riya, json=R).status_code == 403
    got = items(client, admin); assert not [i for i in got.values() if i["state"] == "ready"]
    assert got["voiceOnce"]["state"] == "needs" and got["voiceOnce"]["why"] == "No test recorded yet" and got["callSimpleBar"]["state"] in ("no", "needs")
    assert client.post("/admin/launch/on", headers=admin, json=R).status_code == 409


def test_a_proof_then_on_then_undo(client, admin, riya):
    assert put(client, admin, "voiceOnce", words="ok").status_code == 422 and put(client, admin, "nosuch").status_code == 404
    for k in ("voiceOnce", "storyAddYours"): assert put(client, admin, k).status_code == 200
    got = items(client, admin); assert got["voiceOnce"]["state"] == "ready" and got["voiceOnce"]["by"]
    if got["blinkChains"]["state"] != "on":
        assert got["storyAddYours"]["state"] == "needs"; assert put(client, admin, "blinkChains").status_code == 200; assert items(client, admin)["storyAddYours"]["state"] == "ready"
    d = client.post("/admin/launch/on", headers=admin, json={**R, "dryRun": True}).json(); n = {x["id"] for x in d["on"]}
    assert {"voiceOnce", "storyAddYours"} <= n and len(n) <= 3 and items(client, admin)["voiceOnce"]["state"] == "ready"
    assert client.post("/admin/launch/on", headers=admin, json={**R, "keys": ["voiceOnce", "groupHistory"]}).status_code == 409 and items(client, admin)["voiceOnce"]["state"] == "ready"
    r = client.post("/admin/launch/on", headers=admin, json=R); assert r.status_code == 200, r.text
    assert {x["id"] for x in r.json()["on"]} == n and all(items(client, admin)[k]["state"] == "on" for k in n) and items(client, admin)["groupHistory"]["state"] == "needs"
    assert client.get("/admin/launch", headers=admin).json()["last"]["n"] == len(n)
    assert client.put("/admin/features/center/voiceOnce/switch", headers=admin, json={"on": False, **R}).status_code == 200      # somebody switches one off in between
    u = client.post("/admin/launch/undo", headers=admin, json=R).json(); assert set(u["off"]) == n - {"voiceOnce"} and u["left"] == ["voiceOnce"]
    assert items(client, admin)["storyAddYours"]["state"] == "ready" and client.post("/admin/launch/undo", headers=admin, json=R).status_code == 409


@pytest.mark.parametrize("key", ["ads", "adCards", "wallet", "moodSong", "chatLock", "duressPin"])
def test_some_are_never_part_of_the_button(client, admin, key):
    assert L.alone(key); put(client, admin, key); i = items(client, admin)[key]; assert i["state"] in ("on", "needs", "no") and i["alone"]
    r = client.post("/admin/launch/on", headers=admin, json={**R, "dryRun": True}); assert key not in {x["id"] for x in r.json()["on"]}


def test_this_server_says_which_one_it_is(client, admin, riya):
    x = client.get("/admin/launch/server", headers=admin).json(); assert x["environment"] == "test" and client.get("/health").json()["environment"] == "test"
    assert {"lock", "payments", "sandbox", "otp", "raji", "database"} == {i["key"] for i in x["lines"]} and all(i["says"] for i in x["lines"])
    assert client.get("/admin/launch/server", headers=riya).status_code == 403


def test_the_completion_report_marks_only_what_has_a_proof(client, admin, riya):
    d = client.get("/admin/launch", headers=admin).json(); assert d["marks"]["pending"] == len(d["items"])      # also what is on
    assert put(client, admin, "voiceOnce", state="needs", mark="new").status_code == 422 and put(client, admin, "voiceOnce", mark="done").status_code == 422
    assert put(client, admin, "voiceOnce", mark="modified").json()["mark"] == "modified" and put(client, admin, "storyAddYours").json()["mark"] == "pending"
    assert client.get("/admin/launch/report.csv", headers=riya).status_code == 403
    r = client.get("/admin/launch/report.csv", headers=admin); line = [x for x in r.text.splitlines() if ",voiceOnce," in x][0]; assert "Modified and tested" in line and PROOF["words"] in line
    assert put(client, admin, "voiceOnce", state="needs").json()["mark"] == "pending"


def test_what_the_builders_show_is_true_and_marks_nothing(client, admin):
    """Every named test file is there and names the switch; every switch is known; one switch stands in one file only."""
    import json, re
    from pathlib import Path
    root = Path(__file__).parents[2]; have = {"server": {f.name: f for f in (root / "backend/tests").glob("test_*.py")}, "app": {f.name: f for d in ("web/test", "mobile/test", "admin/test") for f in (root / d).rglob("*.test.ts*")}}
    got = items(client, admin); bad, seen, words = [], {}, {}
    for f in sorted(L.BUILT.glob("*.json")):
        for k, v in json.loads(f.read_text()).items():
            if k in seen: bad.append(f"{k}: in {seen[k]} and {f.name}")
            seen[k] = f.name
            if k not in got: bad.append(f"{f.name}: {k} is not a switch")
            if set(v) - {"server", "app", "also", "seen"}: bad.append(f"{f.name}: {k} has a field nobody reads")
            bad += [f"{f.name}: {k}: there is no {t}" for t in v.get("also", []) if t not in have["server"] and t not in have["app"]]
            for kind in ("server", "app"):
                for t in v.get(kind, []):
                    if t not in have[kind]: bad.append(f"{f.name}: {k}: there is no {t}"); continue
                    w = words.setdefault((kind, t), {x for y in re.findall(r"[A-Za-z][A-Za-z0-9_.]*", have[kind][t].read_text()) for x in (y, *y.split("."))})
                    if not {k, k.removeprefix("addons.").split(".")[-1] if k.startswith("addons.") else k} & w: bad.append(f"{f.name}: {t} does not name {k}")
    assert not bad, "\n".join(bad[:40])
    k = next(iter(seen)); assert got[k]["built"] and got[k]["mark"] == "pending" and got[k]["state"] != "ready"
    assert not [w for w in (x.get("built") or "" for x in got.values()) if "test_" in w or ".test." in w]      # said in words, no file names
    assert "What the builders can show" in client.get("/admin/launch/report.csv", headers=admin).text
