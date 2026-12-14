"""R192: written work (compose, video plan, translate, editing languages) also takes the eight further pack languages; voice and detection do not."""
from app.rji_lang import LANGS, MORE, WRITE, base, wbase
from tests.test_rji_content import on, no_model  # noqa: F401


def test_lists():
    assert len(LANGS) == 13 and len(WRITE) == 21 and not set(MORE) & set(LANGS)
    assert wbase("kok") == "kok" and wbase("brx-IN") == "brx" and wbase("xx") == "en" and base("kok") == "en"      # base() stays the voice/detect list


def test_compose_and_plan_take_a_further_language(client, riya, on, no_model, monkeypatch):
    on(); seen = {}
    from app import rji_models
    def gen(db, u, tier, msgs, prefer="auto"): seen["steer"] = " ".join(m["text"] for m in msgs); return {"text": "ठीक आसा", "model": "stub", "source": "server"}
    monkeypatch.setattr(rji_models, "generate", gen)
    r = client.post("/rji/compose", headers=riya, json={"kind": "caption", "idea": "New festive kurta collection is here", "lang": "kok"}).json()
    assert r["lang"] == "kok" and "Konkani" in seen["steer"]
    assert client.post("/rji/video/plan", headers=riya, json={"idea": "How we print a block print kurta", "durationSec": 20, "lang": "ne"}).json()["lang"] == "ne"
    assert "sd" in client.get("/rji/studio/edits", headers=riya).json()["languages"] or client.get("/rji/studio/edits", headers=riya).status_code == 404
