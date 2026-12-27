"""Two servers on one database, each with its own Redis or none (server_bridge). Real API processes: what is done at one is there at the other."""
import json, os, pathlib, shutil, socket, subprocess, sys, time
import httpx, pytest
from sqlalchemy import text
from app import server_bridge as SB
from app.db import engine

HERE = pathlib.Path(__file__).parents[1]


def _port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]

def _until(f, sec=15, why=""):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        if v := f(): return v
        time.sleep(0.05)
    raise AssertionError(why or "it did not happen in time")


class Server:
    """One API process, as gunicorn starts it: with its start and its threads."""
    def __init__(self, tmp, redis=""):
        self.port = _port(); self.log = open(tmp / f"{self.port}.log", "w+")
        env = {**os.environ, "SERVER_BRIDGE": "1", "REDIS_URL": redis, "WORKER_MODE": "off", "CONFIG_CACHE_TTL_SEC": "300", "PYTHONPATH": str(HERE)}
        self.p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(self.port), "--log-level", "warning"], cwd=HERE, env=env, stdout=self.log, stderr=self.log)
        self.http = httpx.Client(base_url=f"http://127.0.0.1:{self.port}", timeout=60)
    def up(self):
        def ok():
            assert self.p.poll() is None, self.words()
            try: return self.http.get("/health").status_code == 200
            except httpx.TransportError: return False
        _until(ok, 180, "the server did not start"); return self
    def words(self): self.log.flush(); self.log.seek(0); return self.log.read()[-3000:]
    def bridge(self, admin): return self.http.get("/admin/realtime", headers=admin).json()["servers"]
    def ws(self, h, more=""):
        from websockets.sync.client import connect
        return Socket(connect(f"ws://127.0.0.1:{self.port}/ws?token={h['Authorization'][7:]}{more}"))
    def end(self): self.p.kill(); self.p.wait(); self.log.close()

class Socket:
    def __init__(self, ws): self.w = ws; self.hello = self.until("hello")
    def until(self, typ, sec=10, **want):
        end = time.monotonic() + sec
        while True:
            e = json.loads(self.w.recv(timeout=max(0.01, end - time.monotonic())))
            if e["type"] == typ and all(e.get(k) == v for k, v in want.items()): return e
    def quiet(self, typ, sec=1.5, **want):
        try: e = self.until(typ, sec, **want)
        except TimeoutError: return True
        raise AssertionError(e)
    def close(self): self.w.close()


@pytest.fixture(params=["own redis", "no redis"])
def place(request, tmp_path, client):
    """client: the database is new and seeded. start(n): a server at Redis number n."""
    stops, urls = [], {}
    if request.param == "own redis" and not (exe := shutil.which("redis-server")): pytest.skip("needs redis-server")
    def redis(n):
        if request.param == "no redis": return ""
        if n not in urls:
            port = _port(); p = subprocess.Popen([exe, "--port", str(port), "--save", "", "--bind", "127.0.0.1", "--dir", str(tmp_path)], stdout=subprocess.DEVNULL); stops.append(lambda: (p.kill(), p.wait()))
            urls[n] = f"redis://127.0.0.1:{port}/0"; time.sleep(0.5)
        return urls[n]
    def start(n): s = Server(tmp_path, redis(n)); stops.insert(0, s.end); return s
    start.redis = request.param == "own redis"
    yield start
    for f in stops: f()
    with engine.begin() as c: c.execute(text("DELETE FROM kv WHERE ns = :n"), {"n": SB.NS})


def _rows():
    with engine.connect() as c: return c.execute(text("SELECT count(*) FROM kv WHERE ns = :n"), {"n": SB.NS}).scalar()


def test_two_servers_are_one_for_people(place, client, riya, admin):
    from tests.conftest import login
    u1 = login(client, "u1@demo.vibeloop.app")
    raised = {"limits": {"rate": {"message": {"perUser": 600, "perIp": 6000}}}}      # one person sends ~50 messages a minute here; with two servers each takes half of the 60 (ratelimit.share). PUT base replaces the layer: every PUT below carries it
    r = client.put("/admin/config/base", headers=admin, json=raised); assert r.status_code == 200, r.text
    a = place(1).up()
    say = lambda s, h, words: s.http.post("/conv/cv_u1/messages", headers=h, json={"text": words}).raise_for_status()

    # one server alone: its own word every 20 seconds, nothing for an event
    _until(lambda: a.bridge(admin)["listening"]); n = _rows()
    for i in range(20): say(a, riya, f"alone {i}")
    time.sleep(0.5); assert _rows() <= n + 1 and a.bridge(admin)["others"] == 0

    b = place(2).up(); _until(lambda: a.bridge(admin)["others"] == 1 and b.bridge(admin)["others"] == 1 and b.bridge(admin)["listening"])

    # a message at one server is there at the other: once, with that server's own number, and gets read by nobody else on the way
    here, there = a.ws(riya), b.ws(u1); assert here.hello["epoch"] != there.hello["epoch"]
    t = time.monotonic(); say(a, riya, "across नमस्ते"); e = there.until("message.new"); took = time.monotonic() - t
    assert e["message"]["text"] == "across नमस्ते" and isinstance(e["seq"], int) and took < 2 and there.quiet("message.new")
    say(b, u1, "and back"); assert here.until("message.new")["message"]["text"] == "across नमस्ते" and here.until("message.new")["message"]["text"] == "and back"      # her own first, as on her other phones
    assert there.until("message.new")["message"]["text"] == "and back"      # his own, as on his other phones
    with engine.connect() as c: assert not [v for v in c.execute(text("SELECT value::text FROM kv WHERE ns = :n"), {"n": SB.NS}).scalars() if "across" in v or "riya" in v]
    for i in range(30): say(a, riya, f"row {i}")
    got = [there.until("message.new") for _ in range(30)]; assert [x["message"]["text"] for x in got] == [f"row {i}" for i in range(30)]
    assert [x["seq"] for x in got] == sorted({x["seq"] for x in got})

    # who is online: also at two servers at once
    more = a.ws(u1); there.close(); assert here.quiet("presence", online=False)      # still online, at the other server
    more.close(); assert here.until("presence", userId="u1", online=False, sec=15)
    there = b.ws(u1); assert here.until("presence", userId="u1", online=True, sec=15)

    # missed while away, connecting to the other server: told to reload, never silence
    there.close(); again = a.ws(u1, f"&since={there.hello['epoch']}:{got[-1]['seq']}"); assert again.until("resync"); again.close()
    # ... unless the phone brings the moment of its last frame: then the other server replays by time (27 Dec), the missed message and nothing older
    say(a, riya, "while he was away"); time.sleep(0.05)
    again = a.ws(u1, f"&since={there.hello['epoch']}:{got[-1]['seq']}:{got[-1]['seqAt']}"); assert again.hello["replay"] is True
    while (e := again.until("message.new"))["message"]["text"] != "while he was away":      # the skew window (SKEW_MS) may bring the last rows again: never anything older
        assert e["message"]["text"].startswith("row ") and e["seqAt"] >= got[-1]["seqAt"] - 300, e
    assert again.quiet("message.new") and again.quiet("resync"); again.close()

    # a setting that staff change at one server holds at the other, though both keep it for five minutes
    see = lambda s: s.http.get("/app-config", headers=riya).json()["features"].get("chatGames")
    was = see(b); assert see(a) == was; r = a.http.put("/admin/config/base", headers=admin, json={**raised, "features": {"chatGames": not was}}); assert r.status_code == 200, r.text
    _until(lambda: see(b) is (not was), 3)

    # the connection that listens is cut: it comes back by itself, and what was sent meanwhile arrives
    there = b.ws(u1)
    with engine.begin() as c: assert c.execute(text("SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid() AND (query LIKE 'LISTEN%' OR query LIKE '%pg_try_advisory_lock%' OR query LIKE '%srvbus%' OR query LIKE '%FROM kv WHERE ns = $1%')")).scalar() >= 2
    say(a, riya, "while it was cut"); assert there.until("message.new", 15)["message"]["text"] == "while it was cut" and there.quiet("message.new")


def test_tries_are_counted_together_and_a_new_server_knows_them(place, client, admin):
    from app.ratelimit import LIMITS
    a, b = place(1), place(2); a.up(); b.up(); _until(lambda: a.bridge(admin)["others"] == 1 and b.bridge(admin)["others"] == 1 and a.bridge(admin)["listening"] and b.bridge(admin)["listening"])
    wrong = lambda s: s.http.post("/auth/login", json={"email": "u2@demo.vibeloop.app", "password": "not the password 1"}).status_code
    said = []
    for i in range(LIMITS["login"]): said.append(wrong((a, b)[i % 2])); time.sleep(0.15)
    assert 429 not in said and wrong(a) == 429 and wrong(b) == 429
    c = place(3).up(); _until(lambda: c.bridge(admin)["listening"] and c.bridge(admin)["taken"]); time.sleep(0.5); assert wrong(c) == 429


def test_another_process_of_the_server_takes_over(place, client, riya, admin):
    if not place.redis: pytest.skip("without Redis every process is a server of its own")
    from tests.conftest import login
    u1 = login(client, "u1@demo.vibeloop.app"); a, b = place(1).up(), place(2).up(); a2 = place(1).up()
    _until(lambda: a.bridge(admin)["others"] == 1 and a2.bridge(admin)["others"] == 1 and b.bridge(admin)["others"] == 1 and all(x.bridge(admin)["listening"] for x in (a, a2, b)))
    assert a.bridge(admin)["server"] == a2.bridge(admin)["server"] != b.bridge(admin)["server"] and [a.bridge(admin)["reads"], a2.bridge(admin)["reads"]] == [True, False]
    s = a2.ws(u1); say = lambda w: b.http.post("/conv/cv_u1/messages", headers=riya, json={"text": w}).raise_for_status()
    say("by the first"); assert s.until("message.new")["message"]["text"] == "by the first"
    a.p.kill(); a.p.wait(); say("nobody reads yet"); assert s.until("message.new", 15)["message"]["text"] == "nobody reads yet"
    say("by the second"); assert s.until("message.new")["message"]["text"] == "by the second" and s.quiet("message.new")


def test_off_is_off(monkeypatch):
    monkeypatch.setattr(SB, "ON", False); b = SB.Bridge(); assert not b.start() and not b.active(); b.send("e", ["u1"], {"type": "message.new"}); assert not b.ops


def test_what_does_not_fit_is_told_as_reload(monkeypatch):
    b = SB.Bridge(); b.started = True; monkeypatch.setattr(SB, "WAIT_CHARS", 200)
    for i in range(20): b.send("e", [f"u{i}"], {"type": "message.new", "t": "x" * 50})
    ops = [json.loads(x) for x in b._batch()]; told = {u for o in ops for u in o[1]}
    assert ops[-1][2] == {"type": "resync"} and told == {f"u{i}" for i in range(20)}


def test_a_running_match_is_in_the_database_while_there_are_two(client, monkeypatch):
    """What this server's Redis knew better goes on from there; after that the newer copy counts, wherever it is."""
    from app import cache as C, chat_games as G, game_play as P, models as M
    from app.db import SessionLocal
    game = next(g for g, r in G.REFEREES.items() if hasattr(r, "play")); R = G.REFEREES[game]; keep = {}
    class Redis:
        def get(self, k): return keep.get(k)
        def eval(self, _, n, k, was, new): keep[k] = new; return 1
    monkeypatch.setattr(C.cache, "url", "redis://x"); monkeypatch.setattr(C.cache, "r", Redis()); many = [False]; monkeypatch.setattr(SB.bridge, "active", lambda: many[0])
    with SessionLocal() as db:
        db.add(M.GameSession(id="gm_two", conv_id="match:two", game=game, created_by="u1", expires_at=M.now_ms() + 3_600_000, players=["u1", "u2"], state=R.start(["u1", "u2"], M.now_ms()), version=1, status="open")); db.commit()
        g = db.get(M.GameSession, "gm_two")
        for k in range(1, 4): P._play(db, g, "u1", [k, 0, 0, 0, 0, 0])
        ran = json.loads(keep["vl:gm:gm_two"])["ref"]["n"]; assert ran == 3
        many[0] = True; P._play(db, g, "u2", [1, 0, 0, 0, 0, 0]); db.refresh(g); assert g.state["ref"]["n"] == ran + 1 and json.loads(keep["vl:gm:gm_two"])["ref"]["n"] == ran
        many[0] = False; P._play(db, g, "u1", [4, 0, 0, 0, 0, 0]); assert json.loads(keep["vl:gm:gm_two"])["ref"]["n"] == ran + 2


def test_a_fault_of_one_server_is_on_the_list_of_the_other(monkeypatch):
    from app import observability as O
    sent = []; monkeypatch.setattr(SB.bridge, "send", lambda *a: sent.append(a)); item = O.capture("api", "it broke at 10.2.3.4")
    assert sent == [("err", item)]; O._ring.clear(); SB.take(SB.bridge, json.loads(json.dumps(["err", item])), 0); assert O.recent(5) == [item]


def test_the_same_hit_told_by_two_servers_counts_once():
    from app.ratelimit import MemoryBackend
    m = MemoryBackend(); now = time.time(); hits = [["", now - 30], ["", now - 20], ["", now - 10]]
    m.note("otp_verify:x", hits, 900); m.note("otp_verify:x", [["", t + 0.0000004] for _, t in hits], 900); m.note("otp_verify:x", [["", now - 5]], 900)
    assert len(m._hits["otp_verify:x"]) == 4 and m.hit("otp_verify:x", 5, 900) is None and m.hit("otp_verify:x", 5, 900)


def test_a_short_limit_is_divided_among_the_servers(monkeypatch):
    """Row 2 (27 Dec): a limit under SHARED_WINDOW is per server; three servers each take a third (rounded up), so together they allow about the configured number."""
    from app.ratelimit import MemoryBackend, share
    assert share(6, 60) == 6      # bridge off: as before
    monkeypatch.setattr(SB.bridge, "active", lambda: True); monkeypatch.setattr(SB.bridge, "many", True)
    now = time.monotonic(); monkeypatch.setattr(SB.bridge, "others", {"a": now, "b": now, "gone": now - 2 * SB.ALIVE_SEC})
    assert SB.bridge.servers() == 3 and share(6, 60) == 2 and share(7, 60) == 3 and share(1, 60) == 1 and share(6, 900) == 6      # the gone one doesn't count; long windows are shared whole
    m = MemoryBackend(); assert m.hit("k", 6, 60) is None and m.hit("k", 6, 60) is None and m.hit("k", 6, 60)
    assert all(m.hit("long", 6, 900) is None for _ in range(6)) and m.hit("long", 6, 900)
    monkeypatch.setattr(SB.bridge, "many", False); assert share(6, 60) == 6      # alone again


def test_running_matches_are_written_down_when_a_server_appears(client, monkeypatch):
    from app import cache as C, chat_games as G, game_play as P, models as M
    from app.db import SessionLocal
    game = next(g for g, r in G.REFEREES.items() if hasattr(r, "play")); R = G.REFEREES[game]; keep = {}
    class Redis:
        def get(self, k): return keep.get(k.decode() if isinstance(k, bytes) else k)
        def eval(self, _, n, k, was, new): keep[k] = new; return 1
        def scan_iter(self, *a, **k): return [x.encode() for x in keep]
    monkeypatch.setattr(C.cache, "url", "redis://x"); monkeypatch.setattr(C.cache, "r", Redis()); monkeypatch.setattr(SB.bridge, "active", lambda: False)
    with SessionLocal() as db:
        db.add(M.GameSession(id="gm_down", conv_id="match:down", game=game, created_by="u1", expires_at=M.now_ms() + 3_600_000, players=["u1", "u2"], state=R.start(["u1", "u2"], M.now_ms()), version=1, status="open")); db.commit()
        g = db.get(M.GameSession, "gm_down")
        for k in range(1, 4): P._play(db, g, "u1", [k, 0, 0, 0, 0, 0])
        db.refresh(g); assert g.state["ref"]["n"] < 3; keep["vl:gm:gone"] = keep["vl:gm:gm_down"]
    assert P.to_database() == 1
    with SessionLocal() as db: assert db.get(M.GameSession, "gm_down").state["ref"]["n"] == 3
