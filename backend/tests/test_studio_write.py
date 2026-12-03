"""R132 screens 26, 71: writing help. The model is replaced here; what is tested is our own rules around it."""
import httpx, pytest
from app import config, studio_write as W
from app.config_resolver import BASE
from app.cache import cache
IDEA = "My grandmother's lemon rice, made in ten minutes"


@pytest.fixture()
def on(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "aiLabels", True); monkeypatch.setitem(BASE["features"], "studioWrite", True); cache.clear(); monkeypatch.setenv("WRITE_URL", "http://127.0.0.1:1")
    said = {"text": "Lemon rice like my grandmother made it."}; monkeypatch.setattr(W, "ask", lambda base, kind, idea: said["text"]); return said
def ask(c, h, idea=IDEA, kind="caption"): return c.post("/studio/write", headers=h, json={"kind": kind, "idea": idea})


def test_off_by_default(client, riya):
    assert BASE["features"]["studioWrite"] is False
    assert client.get("/studio/write", headers=riya).status_code == 404 and ask(client, riya).status_code == 404

def test_it_writes_and_says_it_is_ai(client, riya, on):
    assert client.get("/studio/write", headers=riya).json()["ready"] is True
    assert ask(client, riya).json() == {"kind": "caption", "text": "Lemon rice like my grandmother made it.", "aiMade": True}

@pytest.mark.parametrize("idea", ["a sexy strip dance at night", "Win big with our online rummy app", "call me on 9876543210 for money", "see www.example.com today", "सुबह जल्दी उठने के तरीके"])
def test_ideas_it_never_writes_about(client, riya, on, monkeypatch, idea):
    monkeypatch.setattr(W, "ask", lambda *a: pytest.fail("the model was asked")); assert ask(client, riya, idea).status_code == 422

def test_what_the_model_adds_is_left_out(client, riya, on):
    on["text"] = "Here is a caption: Lemon rice in 10 minutes. Only 99 rupees! Call 9876543210. Get a discount today. Win at the casino."
    assert ask(client, riya, kind="description").json()["text"] == "Lemon rice in 10 minutes."
    on["text"] = "My ganja plant is green. A big sale starts today."; assert ask(client, riya, IDEA + " sale").status_code == 422      # fine one by one, not together
    on["text"] = "Only 99 rupees!"; assert ask(client, riya).status_code == 422

def test_shapes():
    ok = lambda s: True
    assert W.tidy("title", IDEA, '**Title:** "LEMON RICE"', ok) == "Lemon rice"
    assert W.tidy("script", IDEA, "1. Hello! Look at this.\n2. Bye.", ok) == "Hello!\nLook at this.\nBye."
    assert W.tidy("caption", IDEA, "A. " * 5 + "x" * 300, ok) == "A. A."

@pytest.mark.parametrize("u,ok", [("http://127.0.0.1:8090", 1), ("http://10.0.0.4:80", 1), ("http://writer:8090/", 1), ("https://api.example.com", 0), ("http://8.8.8.8", 0), ("http://0.0.0.0:1", 0), ("http://169.254.169.254", 0), ("ftp://writer", 0), ("http://a:b@writer", 0), ("", 0)])
def test_only_our_own_machines_are_asked(monkeypatch, u, ok):
    monkeypatch.setenv("WRITE_URL", u); assert bool(W.url()) is bool(ok)

def test_no_model_no_answer_and_the_stops(client, riya, on, monkeypatch):
    def down(*a): raise httpx.ConnectError("x")
    monkeypatch.setattr(W, "ask", down); assert ask(client, riya).status_code == 503
    monkeypatch.delenv("WRITE_URL"); assert client.get("/studio/write", headers=riya).json()["ready"] is False and ask(client, riya).status_code == 503
    monkeypatch.setenv("WRITE_URL", "http://writer"); monkeypatch.setattr(W.ai_stop, "stopped", lambda db: True)
    assert client.get("/studio/write", headers=riya).json()["ready"] is False and ask(client, riya).json()["detail"] == W.ai_stop.WORDS
