"""The owner's lock over every paid AI service (13 Dec): OFF by default; while it is off no paid AI host is called whatever switch, plan or key is
set; only the owner turns it on, with a reason; the staging preset cannot touch it."""
import httpx, pytest
from app import claude_ai, models as M, paid_ai, routes_integrations, rji_models
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

PLUG = {"enabled": True, "provider": "anthropic", "apiKey": "k", "model": ""}


@pytest.fixture
def all_on(monkeypatch):
    """Everything that could lead to a paid call is switched on and keyed; any call to a paid host, or a built client, is recorded."""
    calls = []
    monkeypatch.setattr(routes_integrations, "get_config", lambda db, name: dict(PLUG) if name == "ai" else None)
    monkeypatch.setattr(claude_ai, "_client", lambda key: calls.append("anthropic client") or None)
    for verb in ("get", "post"):
        real = getattr(httpx, verb)
        def spy(url, *a, _real=real, **kw):
            if any(h in str(url) for h in paid_ai.HOSTS): calls.append(str(url)); raise AssertionError("paid AI host called")
            return _real(url, *a, **kw)
        monkeypatch.setattr(httpx, verb, spy)
    for k in ("rji", "rjiChat", "rjiExternalModels", "saathiClaude", "aiAssistant", "rjiSupport", "rjiSuperAgent"):
        if k in BASE["features"]: monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: None)      # the free model is silent, so the outside one would be next
    return calls


def test_off_by_default_and_not_a_feature_switch(client, admin):
    assert client.get("/admin/paid-ai", headers=admin).json()["on"] is False and "paidAi" not in BASE["features"]
    with SessionLocal() as db: assert paid_ai.on(db) is False and claude_ai.config(db) is None


def test_no_paid_call_on_any_ai_path_while_locked(client, admin, riya, all_on):
    r = client.put("/admin/rji/models", headers=admin, json={"externalOn": True}); assert r.status_code == 409 and "locked" in r.json()["detail"]
    with SessionLocal() as db:      # a value saved before the lock existed counts for nothing
        db.merge(M.KV(ns=rji_models.NS, key="models", value={"externalOn": True})); db.commit(); assert rji_models.config(db)["externalOn"] is False
    assert client.get("/admin/rji/models", headers=admin).json()["externalOn"] is False
    client.put("/admin/rji/entitlements", headers=admin, json={"externalModels": {"free": "advanced"}})
    with SessionLocal() as db:
        assert claude_ai.config(db) is None and claude_ai.help_reply(db, "how do I hide likes", [], "en") is None
        u = db.get(M.User, "usr_riya"); assert rji_models.external_reply(db, u, {**rji_models.DEFAULTS, "externalOn": True}, [{"from": "user", "text": "hi"}]) is None
    assert client.post("/rji/chat", headers=riya, json={"text": "write a caption for my shop"}).status_code == 200
    assert client.post("/rji/support/ask", headers=riya, json={"question": "how do I hide likes"}).status_code in (200, 404)
    assert client.post("/admin/integrations/ai/test", headers=admin).status_code == 403
    assert all_on == []


def test_cloud_model_is_in_no_plan_while_locked(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rji", True)
    client.put("/admin/rji/entitlements", headers=admin, json={"externalModels": {"plus": "advanced", "business": "advanced"}})
    for t in client.get("/rji/plans", headers=riya).json()["tiers"]: assert t["features"]["externalModels"] == "off", t["tier"]
    assert client.get("/rji/status", headers=riya).json()["features"]["externalModels"]["value"] == "off"


def test_only_the_owner_turns_it_on_with_a_reason(client, admin, all_on, monkeypatch):
    """Kept for the code behind the closed door (OPEN_ALLOWED); in the shipped code nobody gets this far."""
    monkeypatch.setattr(paid_ai, "OPEN_ALLOWED", True)
    with SessionLocal() as db: owner = db.query(M.User).filter_by(handle=db.query(M.User).filter_by(email="admin@vibeloop.app").one().handle).one(); role = owner.role
    assert client.put("/admin/paid-ai", headers=admin, json={"on": True, "reason": "x"}).status_code == 422
    r = client.put("/admin/paid-ai", headers=admin, json={"on": True, "reason": "owner allowed a paid model for a trial"})
    if role != "owner":
        assert r.status_code == 403
        with SessionLocal() as db: db.query(M.User).filter_by(email="admin@vibeloop.app").update({"role": "owner"}); db.commit()
        admin = login(client, "admin@vibeloop.app"); r = client.put("/admin/paid-ai", headers=admin, json={"on": True, "reason": "owner allowed a paid model for a trial"})
    assert r.status_code == 200 and r.json()["on"] is True
    with SessionLocal() as db:
        assert claude_ai.config(db) and db.query(M.Audit).filter_by(action="paid_ai.lock").count() == 1
    assert client.put("/admin/paid-ai", headers=admin, json={"on": False, "reason": "trial over, back to free models"}).json()["on"] is False
    with SessionLocal() as db: assert claude_ai.config(db) is None


def test_a_signed_in_person_cannot_read_or_change_it(client, riya):
    assert client.get("/admin/paid-ai", headers=riya).status_code == 403 and client.put("/admin/paid-ai", headers=riya, json={"on": True, "reason": "let me use it please"}).status_code == 403


def test_the_staging_preset_cannot_turn_it_on():
    import importlib.util, os
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "staging_preset.py")
    spec = importlib.util.spec_from_file_location("staging_preset", p); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    with SessionLocal() as db:
        on, _kept = m.plan(db); assert "paidAi" not in on and paid_ai.on(db) is False


def test_the_free_model_address_must_be_private_while_locked(client, admin, monkeypatch):
    """vibeloop1: a public serverUrl could be a paid host under another name. Refused when saved and again at every call; redirects never followed."""
    import socket
    def dns(host, *a, **k):
        table = {"models.internal": "10.0.0.7", "llm.example.com": "93.184.216.34", "mixed.example.com": ["10.0.0.7", "93.184.216.34"], "ollama": "172.18.0.5"}
        if host not in table:
            try: socket.inet_aton(host); return [(2, 1, 6, "", (host, 0))]
            except OSError: raise socket.gaierror(host)
        v = table[host]; return [(2, 1, 6, "", (x, 0)) for x in (v if isinstance(v, list) else [v])]
    monkeypatch.setattr(socket, "getaddrinfo", dns)
    monkeypatch.setenv("RJI_MODEL_SERVERS", "http://ollama:11434, http://models.internal:11434/,https://llm.example.com,https://mixed.example.com,http://8.8.8.8:11434,http://no-such-name.invalid,http://169.254.169.254")
    assert client.get("/admin/rji/models", headers=admin).json()["servers"][:2] == ["http://127.0.0.1:11434", "http://localhost:11434"]
    for url in ("http://10.1.2.3:11434", "http://127.0.0.1:6379", "http://127.0.0.1:11434/admin", "http://x@127.0.0.1:11434", "http://127.0.0.1:11434?x=1", "http://models.internal:8000", "https://models.internal:11434", "http://169.254.169.254"):      # private, but not a listed server (or a listed one that is never allowed)
        assert paid_ai.url_allowed(url) is False and client.put("/admin/rji/models", headers=admin, json={"serverUrl": url}).status_code == 422, url
    for url, ok in (("http://127.0.0.1:11434", True), ("http://ollama:11434", True), ("http://models.internal:11434", True),
                    ("https://llm.example.com", False), ("https://mixed.example.com", False), ("http://8.8.8.8:11434", False), ("http://no-such-name.invalid", False)):
        assert paid_ai.private_only(url) is ok, url
        assert (client.put("/admin/rji/models", headers=admin, json={"serverUrl": url}).status_code == 200) is ok, url
    # saved while private, the name later resolves to a public address: the call is not made
    sent = []
    monkeypatch.setattr(httpx, "post", lambda url, **kw: sent.append((url, kw)) or type("R", (), {"status_code": 302, "json": lambda self: {}})())
    cfg = {**rji_models.DEFAULTS, "serverUrl": "https://llm.example.com/v1", "paidOpen": False}
    assert rji_models.server_reply(cfg, [{"from": "user", "text": "hello"}]) is None and sent == []
    cfg["serverUrl"] = "http://models.internal:11434"
    assert rji_models.server_reply(cfg, [{"from": "user", "text": "hello"}]) is None      # a redirect answer is no answer
    assert sent and all(kw.get("follow_redirects") in (None, False) for _, kw in sent)      # httpx follows none unless asked
    h = client.get("/admin/rji/models/health", headers=admin).json(); assert "paidOpen" not in h


def test_paid_ai_is_closed_for_the_owner_too(client, admin):
    """Owner, 16 Dec: never a paid AI model. Not the owner, not a row saved earlier."""
    with SessionLocal() as db: db.query(M.User).filter_by(email="admin@vibeloop.app").update({"role": "owner"}); db.merge(M.KV(ns="money", key="paidAi", value={"on": True})); db.commit()
    owner = login(client, "admin@vibeloop.app")
    assert client.put("/admin/paid-ai", headers=owner, json={"on": True, "reason": "please open it for a trial"}).status_code == 403
    j = client.get("/admin/paid-ai", headers=owner).json(); assert j["closed"] is True
    with SessionLocal() as db: assert paid_ai.on(db) is False and claude_ai.config(db) is None


def test_no_ai_path_can_call_outside(client, admin, riya, monkeypatch):
    """Everything on, keyed and unlocked in the database, and the network itself watched: no AI route reaches a machine that is not ours."""
    import ipaddress, socket
    out = []; real_dns, real_connect = socket.getaddrinfo, socket.socket.connect
    def own(h):
        try: ip = ipaddress.ip_address(str(h).split("%")[0]); return ip.is_private or ip.is_loopback
        except ValueError: return h in ("localhost", "", None)
    def dns(host, *a, **k):
        h = host.decode() if isinstance(host, bytes) else host
        if not own(h): return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", (a[0] if a and isinstance(a[0], int) else 443)))]      # looking a name up is no call; only a connection counts
        return real_dns(host, *a, **k)
    def connect(self, addr):
        if self.family in (socket.AF_INET, socket.AF_INET6) and not own(addr[0]): out.append(addr[0]); raise OSError("outside is watched")
        return real_connect(self, addr)
    monkeypatch.setattr(socket, "getaddrinfo", dns); monkeypatch.setattr(socket.socket, "connect", connect)
    with pytest.raises(Exception): httpx.get("https://api.anthropic.com/v1/models")
    assert out == ["93.184.216.34"]; out.clear()      # the watch works
    monkeypatch.setattr(routes_integrations, "get_config", lambda db, name: dict(PLUG) if name == "ai" else None)
    monkeypatch.setenv("WRITE_URL", "https://api.openai.com"); monkeypatch.setenv("LIBRETRANSLATE_URL", "https://translation.googleapis.com"); monkeypatch.setenv("RJI_MODEL_SERVERS", "https://api.openai.com")
    from app import config; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("aiLabels", "chatbot", "translation", "rji", "rjiChat", "rjiExternalModels", "rjiServerModel", "saathiClaude", "aiAssistant", "rjiSupport", "rjiSuperAgent", "rjiTranslate", "studioWrite", "aiTranslate"):
        if k in BASE["features"]: monkeypatch.setitem(BASE["features"], k, True)
    with SessionLocal() as db:
        db.merge(M.KV(ns="money", key="paidAi", value={"on": True})); db.merge(M.KV(ns=rji_models.NS, key="models", value={"externalOn": True, "serverUrl": "https://api.openai.com"})); db.commit()
        u = db.get(M.User, "usr_riya"); cfg = rji_models.config(db)
        assert rji_models.external_reply(db, u, {**cfg, "externalOn": True}, [{"from": "user", "text": "hi"}]) is None and rji_models.server_reply(cfg, [{"from": "user", "text": "hi"}]) is None
        assert claude_ai.help_reply(db, "how do I hide likes", [], "en") is None
    seen = {p: client.post(p, headers=riya, json=b).status_code for p, b in (("/rji/chat", {"text": "write a caption for my shop"}), ("/rji/support/ask", {"question": "how do I hide likes"}),
            ("/studio/write", {"kind": "caption", "idea": "my tea shop in the rain"}), ("/rji/translate", {"text": "good morning", "to": "hi"}), ("/translate", {"text": "good morning", "target": "hi"}))}
    c = client.post("/assistant/conversations", headers=riya, json={"lang": "en"}); seen["assistant"] = client.post(f"/assistant/conversations/{c.json()['id']}/messages", headers=riya, json={"text": "how do I hide likes"}).status_code if c.status_code == 200 else c.status_code
    assert seen["/rji/chat"] == 200 and seen["assistant"] == 200 and seen["/studio/write"] == 503, seen
    assert client.post("/admin/integrations/ai/test", headers=admin).status_code == 403 and client.get("/admin/rji/models/health", headers=admin).json()["reachable"] is False
    assert out == [], (out, seen)
