"""R192 decision 10 (L1723 AI assistance): summary, reply, polish, tone, reminders, action items on the free model layer.
OFF by default; no model = says so and guesses nothing; reminder times are still found by rule; private numbers are masked."""
import pytest
from app.config_resolver import BASE


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", "rjiAssist"): monkeypatch.setitem(BASE["features"], k, True)

@pytest.fixture()
def model(monkeypatch):
    from app import rji_models
    seen = []
    def gen(db, u, tier, messages, prefer="auto"): seen.append(messages); return {"text": "- Call the supplier\n- Send the invoice", "model": "stub", "source": "server"}
    monkeypatch.setattr(rji_models, "generate", gen); return seen

@pytest.fixture()
def no_model(monkeypatch):
    from app import rji_models
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: None)

def _go(client, h, **b): return client.post("/rji/assist", headers=h, json=b)


def test_off_by_default(client, riya):
    assert _go(client, riya, kind="summary", text="hello there").status_code == 404
    assert client.get("/rji/assist/capabilities", headers=riya).status_code == 404


def test_no_model_says_so_and_still_finds_times_by_rule(client, riya, on, no_model):
    j = _go(client, riya, kind="polish", text="pls send teh file").json(); assert j["available"] is False and j["text"] is None and "Nothing is guessed" in j["note"]
    j = _go(client, riya, kind="reminders", text="Call the supplier tomorrow at 3 pm. Thanks for lunch").json()
    assert j["available"] is False and len(j["found"]) == 1 and j["found"][0]["dueAt"] > 0 and "supplier" in j["found"][0]["text"]


def test_with_a_model_items_come_back_and_secrets_are_masked(client, riya, on, model):
    j = _go(client, riya, kind="actions", text="We must call the supplier and send the invoice. My card is 4111 1111 1111 1111").json()
    assert j["available"] and j["items"] == ["Call the supplier", "Send the invoice"] and j["model"] == "stub"
    assert "4111 1111 1111 1111" not in model[-1][1]["text"]
    assert _go(client, riya, kind="tone", text="send it now").status_code == 422           # a tone must be picked
    assert _go(client, riya, kind="tone", text="send it now", tone="polite").status_code == 200 and "polite tone" in model[-1][0]["text"]
    assert _go(client, riya, kind="summary", text="hello there", lang="xx").status_code == 422


def test_the_persons_own_switch_wins(client, riya, on, model):
    client.put("/rji/settings", headers=riya, json={"switches": {"chat": False}})
    assert _go(client, riya, kind="summary", text="hello there").status_code == 403


def test_a_whole_draft_uses_only_the_persons_points(client, riya, monkeypatch):
    from app import config, rji_models
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", "rjiChat", "rjiAssist"): monkeypatch.setitem(BASE["features"], k, True)
    ask = lambda **b: client.post("/rji/assist", headers=riya, json={"kind": "draft", "text": "I sell 20 sarees a day\nDelivery in Madurai", **b})
    assert ask().status_code == 422
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: None)
    for doc in ("email", "letter", "coverLetter", "proposal", "script", "caption", "week"):
        r = ask(doc=doc).json(); assert "20 sarees" in r["text"] and "Madurai" in r["text"] and r["model"] is None, doc
    w = client.post("/rji/assist", headers=riya, json={"kind": "draft", "doc": "week", "text": "Post the new sarees\nFriday: pay the tailor"}).json()["text"]
    assert w.index("Post the new sarees") < w.index("Tuesday") and w.index("Friday\n- Friday: pay") < w.index("Saturday") and w.count("[free]") == 5
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: {"text": "Only 499 rupees! 20 sarees.", "model": "m", "source": "server"})
    assert "499" not in ask(doc="email").json()["text"]      # a price nobody gave: the plain layout is used
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: {"text": "We sell 20 sarees a day in Madurai. Write to [your name].", "model": "m", "source": "server"})
    assert ask(doc="email").json()["text"].startswith("We sell 20 sarees")
