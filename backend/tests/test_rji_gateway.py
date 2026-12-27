"""RAJI command 05/07: the door in front of our own model server: queue, sharing, private cache, rest after failures, limits, licences, counts, install."""
import json, threading, time
import httpx, pytest
from app import models as M, rji_gateway as G, rji_models as R
from app.db import SessionLocal
from tests.turns import until

CFG = {**R.DEFAULTS, "serverModel": "qwen2.5:7b", "timeoutSec": 5}
def me(uid="a", feat="chat", tier="free", **k): return {**CFG, "_who": uid, "_feature": feat, "_tier": tier, **k}
MSG = [{"from": "user", "text": "hello"}]


@pytest.fixture(autouse=True)
def counted(monkeypatch):
    got = []; monkeypatch.setattr(G, "_count", lambda cfg, model, feat, tier, **k: got.append({a: b for a, b in k.items() if a not in ("wait", "took") and b})); return got


def test_the_same_question_of_one_person_is_asked_once_and_never_shared_between_people(counted):
    calls = []; go = threading.Event()
    def slow(): calls.append(1); go.wait(30); return "hi"
    out = []; ask = lambda uid: out.append(G.run(me(uid, maxAtOnce=5), "m", "s", MSG, slow))
    ts = [threading.Thread(target=ask, args=(u,)) for u in ("a", "a", "a", "b")]; [t.start() for t in ts]
    until(lambda: len(calls) == 2 and sum(len(f["done"]._cond._waiters) for f in list(G._flight.values())) == 2)      # a and b are asked, the two others wait
    go.set(); [t.join(30) for t in ts]
    assert out == ["hi"] * 4 and len(calls) == 2      # one for a, one for b
    G.run(me("a"), "m", "s", MSG, slow); assert len(calls) == 3      # chat is never kept: the same words later are a new question


def test_rewording_is_kept_for_the_same_person_only():
    calls = []; ask = lambda uid, feat="translate": G.run(me(uid, feat), "m", "s", MSG, lambda: calls.append(uid) or "ok")
    assert [ask("a"), ask("a"), ask("b")] == ["ok"] * 3 and calls == ["a", "b"]
    G._cache.update({k: (0, v[1]) for k, v in G._cache.items()}); ask("a"); assert calls == ["a", "b", "a"]      # past 5 minutes


def test_the_queue_is_short_bounded_and_paid_plans_go_first(counted):
    go = threading.Event(); order = []
    def work(n): order.append(n); go.wait(30); return n
    first = threading.Thread(target=lambda: G.run(me("x", maxAtOnce=1, queueSec=30), "m", "s", MSG, lambda: work("x"))); first.start(); until(lambda: order == ["x"])
    ts = []
    for n, tier in (("free", "free"), ("pro", "pro"), ("business", "business")):
        t = threading.Thread(target=lambda n=n, tier=tier: G.run(me(n, tier=tier, maxAtOnce=1, queueSec=30), "m", "s", MSG, lambda: work(n))); t.start(); ts.append(t); until(lambda: len(G._q.waiting) == len(ts))
    assert G.run(me("late", maxAtOnce=1, queueMax=3, queueSec=30), "m", "s", MSG, lambda: work("late")) is None      # the queue is full
    assert G.run(me("quick", maxAtOnce=1, queueSec=0), "m", "s", MSG, lambda: work("quick")) is None                # would have to wait longer than allowed
    go.set(); first.join(30); [t.join(30) for t in ts]
    assert order == ["x", "business", "pro", "free"] and G._q.running == 0 and not G._q.waiting and counted.count({"refused": 1}) == 2


def test_after_failures_the_server_rests_and_then_is_tried_again(monkeypatch):
    calls = []
    def broken(): calls.append(1); raise httpx.ConnectError("x")
    for i in range(G.BREAK_AFTER):
        with pytest.raises(httpx.ConnectError): G.run(me(str(i)), "m", "s", MSG, broken)
    assert G.resting(CFG["serverUrl"]) and G.run(me("z"), "m", "s", MSG, broken) is None and len(calls) == G.BREAK_AFTER
    G._bad[CFG["serverUrl"]] = (5, 0.0); assert G.run(me("z"), "m", "s", MSG, lambda: "back") == "back" and not G._bad and G._q.running == 0


def test_little_memory_means_no_model(monkeypatch):
    monkeypatch.setattr(G, "free_ram_mb", lambda: 300)
    assert G.run(me(minFreeRamMb=500), "m", "s", MSG, lambda: "x") is None and G.run(me(minFreeRamMb=200), "m", "s", MSG, lambda: "x") == "x"
    assert G.run(me(minFreeRamMb=500, serverUrl="http://models:11434"), "m", "s", MSG, lambda: "x") == "x"      # another machine's memory is not ours to judge


def test_the_newest_talk_is_kept_when_it_is_too_long():
    ms = [{"from": "user", "text": str(i) * 100} for i in range(9)]
    assert [m["text"][0] for m in G.fit(ms, 350)] == ["6", "7", "8"] and len(G.fit([{"text": "x" * 9999}], 512)) == 1


def test_limits_reach_the_model_and_the_plan_or_feature_picks_it(monkeypatch):
    sent = []
    class Resp:
        status_code = 200
        def json(self): return {"message": {"content": "Please look in the app."}}
    monkeypatch.setattr(httpx, "post", lambda url, json, **k: sent.append(json) or Resp()); monkeypatch.setattr(R, "installed", lambda cfg: None)      # not the server list here
    c = {"contextTokens": 2048, "temperature": 0.2, "keepAliveMin": 3, "modelByPlan": {"pro": "llama3.2:3b"}, "modelByFeature": {"translate": "gemma2:2b"}}
    R.server_reply(me(tier="pro", **c), [{"from": "user", "text": "Where is my order?"}]); R.server_reply(me(feat="translate", tier="pro", **c), [{"from": "system", "text": "x"}, *MSG]); R.server_reply(me(**c), [{"from": "user", "text": "Where is my order?"}])
    assert [x["model"] for x in sent] == ["llama3.2:3b", "gemma2:2b", "qwen2.5:7b"] and sent[0]["keep_alive"] == "3m" and sent[0]["options"] == {"num_predict": 400, "num_ctx": 2048, "temperature": 0.2}
    n = len(sent); assert R.server_reply(me(serverModel="qwen2.5:3b-instruct"), MSG) is None and len(sent) == n      # research-only licence: never asked, also when saved earlier


def test_only_checked_licences_can_be_chosen_or_installed(client, admin, riya, monkeypatch):
    pulled = []; monkeypatch.setattr(G, "_pull", lambda url, model: pulled.append((url, model)))
    put = lambda **j: client.put("/admin/rji/models", headers=admin, json=j)
    for bad in ("qwen2.5:3b-instruct", "some/unknown:latest"):
        assert put(serverModel=bad).status_code == 422 and put(fallbackModel=bad).status_code == 422 and put(modelByFeature={"chat": bad}).status_code == 422 and put(modelByLang={"hi": bad}).status_code == 422
        assert client.post("/admin/rji/models/install", headers=admin, json={"model": bad}).status_code == 422
    assert put(modelByPlan={"gold": "qwen2.5:7b"}).status_code == 422 and put(fallbackModel="llama3.2:1b", maxAtOnce=3).json()["maxAtOnce"] == 3 and put(fallbackModel="").status_code == 200
    r = client.get("/admin/rji/models", headers=admin).json()["catalogue"]; assert r["qwen2.5:7b"]["licence"] == "Apache-2.0" and all("business" in m for m in r.values())
    assert client.post("/admin/rji/models/install", headers=admin, json={"model": "qwen2.5:7b"}).json()["state"] == "starting"; until(lambda: pulled); assert pulled == [("http://127.0.0.1:11434", "qwen2.5:7b")]
    assert client.post("/admin/rji/models/install", headers=admin, json={"model": "qwen2.5:7b"}).status_code == 409
    cur = client.get("/admin/rji/models", headers=admin).json()["serverModel"]; assert client.request("DELETE", "/admin/rji/models/install", headers=admin, json={"model": cur}).status_code == 409
    for m, p in (("GET", "figures"), ("POST", "install"), ("DELETE", "install")): assert client.request(m, "/admin/rji/models/" + p, headers=riya, json={"model": "qwen2.5:7b"}).status_code == 403


def test_install_progress_and_failure(client, admin, monkeypatch):
    lines = [json.dumps({"status": "pulling", "total": 100, "completed": 40}), json.dumps({"status": "success"})]
    class S:
        status_code = 200
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def iter_lines(self): return iter(lines)
    monkeypatch.setattr(httpx, "stream", lambda *a, **k: S()); see = lambda: client.get("/admin/rji/models/figures", headers=admin).json()["installs"]["llama3.2:1b"]
    G._pull("http://127.0.0.1:11434", "llama3.2:1b"); assert see()["state"] == "done" and see()["pct"] == 100
    lines[:] = [json.dumps({"error": "no space left"})]; G._pull("http://127.0.0.1:11434", "llama3.2:1b"); assert see()["state"] == "failed" and see()["error"] == "no space left"
    lines[:] = []; G._pull("http://127.0.0.1:11434", "llama3.2:1b"); assert "before the end" in see()["error"]


def test_counts_name_no_person_and_no_words(client, admin, monkeypatch):
    monkeypatch.undo()      # the real counter
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == G.FIGS).delete(); db.merge(M.KV(ns=G.FIGS, key="2020-01-01", value={"x|y|z": {"asked": 1}})); db.commit()
    G.run(me("usr_secret", tier="pro"), "qwen2.5:7b", "s", [{"from": "user", "text": "my private words"}], lambda: "ok"); G.run(me("usr_b"), "qwen2.5:7b", "s", MSG, lambda: None)
    j = client.get("/admin/rji/models/figures", headers=admin).json()
    assert j["paidSpendInr"] == 0 and j["total"]["asked"] == 2 and j["total"]["failed"] == 1 and {x["name"] for x in j["plan"]} == {"pro", "free"} and j["model"][0]["name"] == "qwen2.5:7b" and j["feature"][0]["name"] == "chat"
    with SessionLocal() as db: rows = [(r.key, str(r.value)) for r in db.query(M.KV).filter(M.KV.ns == G.FIGS)]
    assert len(rows) == 1 and "usr_" not in rows[0][1] and "private" not in rows[0][1]      # and the old day is gone

def test_a_server_that_is_away_is_said_plainly_to_the_person_and_the_admin(client, admin, riya, monkeypatch):
    monkeypatch.undo(); monkeypatch.setattr(R, "generate", lambda *a, **k: None)      # the real counter
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == G.FIGS).delete(); db.commit()
    for i in range(6): G.reset(); G.run(me(f"usr_w{i}"), "qwen2.5:7b", "s", [{"from": "user", "text": f"q{i}"}], lambda: None)
    monkeypatch.setattr(G, "resting", lambda url: True)
    w = client.get("/admin/rji/models/figures", headers=admin).json()["warnings"]
    assert any("rests" in x for x in w) and any("half" in x for x in w)
    r = client.post("/rji/chat", headers=riya, json={"text": "zqxv plimb"})
    if r.status_code == 200 and r.json()["reply"].get("intent") == "nomodel":
        rep = r.json()["reply"]; assert "paused" in rep["text"] and {"label": "Get help from a person", "route": "ContactSupport"} in rep["actions"]

class _Tags:
    status_code = 200
    def __init__(self, names): self.names = names
    def json(self): return {"models": [{"name": n} for n in self.names]}

def test_a_model_the_server_lacks_is_never_asked_and_health_says_so(client, admin, monkeypatch):
    """Live 26 Dec: the setting named qwen2.5:1.5b-instruct, the server had qwen2.5:3b, so every question got a 404."""
    import httpx
    have = ["moondream:latest", "nomic-embed-text:latest", "qwen2.5:3b", "qwen2.5:7b"]
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _Tags(have)); monkeypatch.setattr("app.paid_ai.url_allowed", lambda u: True); R._TAGS.clear(); R._WARNED.clear()
    cfg = {**CFG, "disabledModels": []}
    assert R.usable(cfg, "qwen2.5:1.5b-instruct") == "qwen2.5:7b"      # 3b is research-only under its short name too
    R._TAGS.clear(); assert R.usable({**cfg, "disabledModels": ["qwen2.5:7b"]}, "qwen2.5:1.5b-instruct") == "qwen2.5:1.5b-instruct"      # never a disabled, picture, embedding or research-only model
    have[:] = ["nomic-embed-text:latest", "moondream:latest", "qwen2.5:3b"]; R._TAGS.clear()      # the live list, 26 Dec: nothing may stand in
    assert R.usable(cfg, "qwen2.5:1.5b-instruct") == "qwen2.5:1.5b-instruct" and not R.may_use("qwen2.5:3b") and R.canon("qwen2.5:3b") == "qwen2.5:3b-instruct"
    with pytest.raises(Exception): R.must_allow("qwen2.5:3b")
    R._TAGS.clear(); assert not R.same("qwen2.5:3b", "qwen2.5:1.5b-instruct") and R.same("llama3", "llama3:latest")
    j = client.get("/admin/rji/models/health", headers=admin).json()
    if j["reachable"]: assert j["hasModel"] is any(R.same(h, j["serverModel"]) for h in have) and (j["hasModel"] or "not installed" in j["warning"])

def test_a_slow_model_is_not_asked_again_and_again(monkeypatch):
    """The app waits 60 seconds at most: after a slow first answer there is no second try and no second model, the rules answer instead."""
    asked, clock = [], [100.0]
    class T:      # only rji_models' own clock moves
        monotonic = staticmethod(lambda: clock[0])
    monkeypatch.setattr(R, "time", T)
    def ask(cfg, model, system, messages): asked.append(model); clock[0] += 18; return "Open the Settings tab."      # breaks a rule (names a section), so a quick one would be asked again
    monkeypatch.setattr(R, "_ask", ask); q = [{"from": "user", "text": "Where is my order?"}]
    assert R.server_reply(me(timeoutSec=20), q) is None and len(asked) == 1
    asked.clear(); monkeypatch.setattr(R, "_ask", lambda cfg, model, system, messages: asked.append(model) or "Open the Settings tab.")
    assert R.server_reply(me(timeoutSec=20), q) is None and len(asked) == 2      # quick: one more try, as before

def test_every_part_asks_the_model_in_the_right_shape():
    """26 Dec: two parts never got an answer, one by naming "prefer" twice, one by sending "role" where the model layer reads "from". Every call in the code is read here."""
    import ast, glob
    n, bad = 0, []
    for p in sorted(glob.glob("app/**/*.py", recursive=True)):
        tree = ast.parse(open(p, encoding="utf-8").read())
        for c in ast.walk(tree):
            if not isinstance(c, ast.Call) or getattr(c.func, "attr", getattr(c.func, "id", "")) not in ("generate", "server_reply"): continue
            base = getattr(getattr(c.func, "value", None), "id", "rji_models")
            if base not in ("rji_models", "R"): continue
            n += 1; named = {k.arg for k in c.keywords}; takes = ["db", "u", "tier", "messages", "prefer", "feature"][:len(c.args)] if getattr(c.func, "attr", getattr(c.func, "id", "")) == "generate" else ["cfg", "messages"][:len(c.args)]
            if set(takes) & named: bad.append((p, c.lineno, "given twice"))
            for d in ast.walk(c):
                if isinstance(d, ast.Dict) and d.keys and not {k.value for k in d.keys if isinstance(k, ast.Constant)} >= {"from", "text"}: bad.append((p, c.lineno, "not from and text"))
    assert n >= 20 and not bad, bad
