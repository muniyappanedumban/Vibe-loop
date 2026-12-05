"""R167-15 VibeFlow: admin OFF = 404; own off; a step per Glow interest; progress erased and exported."""
from tests.r167_common import kv, on, own_off, u
from app import erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal


def test_off_by_default(client, riya):
    assert BASE["features"]["vibeFlow"] is False and client.get("/vibe-flow", headers=riya).status_code == 404


def test_steps_progress_erase_export_own_off(client, admin, dated):
    on(client, admin, "vibeFlow"); one = u(client, "u1")
    first = client.get("/interests/catalog?module=glow", headers=one).json()["items"][0]
    name = ((first.get("children") or [first])[0]).get("name") or first["name"]
    assert client.put("/me/interests", headers=one, json={"module": "glow", "interests": [name]}).status_code == 200
    steps = client.get("/vibe-flow", headers=one).json()["steps"]; assert len(steps) == 1 and steps[0]["done"] is False
    assert client.post(f"/vibe-flow/{steps[0]['id']}/done", headers=one).status_code == 200
    assert client.post("/vibe-flow/nope/done", headers=one).status_code == 404
    assert client.get("/vibe-flow", headers=one).json()["steps"][0]["done"] is True
    with SessionLocal() as db:
        got, _ = X.export(db, "u1"); assert got["vibeflow"][0]["done"] == [steps[0]["id"]]
        E.run(db, "u1"); db.commit()
    assert kv("vibeflow") == []
    own_off(client, u(client, "u2"), "vibeFlow"); assert client.get("/vibe-flow", headers=u(client, "u2")).status_code == 404


def test_step_uses_the_feed_ranking_and_a_bounded_query(client, admin, dated, monkeypatch):
    from app import models as M, ranking as RK
    on(client, admin, "vibeFlow"); one = u(client, "u1")
    first = client.get("/interests/catalog?module=glow", headers=one).json()["items"][0]
    name = ((first.get("children") or [first])[0]).get("name") or first["name"]
    client.put("/me/interests", headers=one, json={"module": "glow", "interests": [name]})
    with SessionLocal() as db:
        for k in range(3): db.add(M.Post(id=f"vf_{k}", author_id="u2", kind="thought", text="x", hue=1, mood="Funny", interest=name, audience="public", at=M.now_ms() - k))
        db.commit()
    scored = []; real = RK.score
    monkeypatch.setattr(RK, "score", lambda f, cfg, ctx: scored.append(1) or real(f, cfg, ctx))
    items = client.get("/vibe-flow?per=2", headers=one).json()["steps"][0]["items"]
    assert len(items) == 2 and scored and all(i.get("interest") in (None, name) for i in items)     # ranked by ranking.score, cut to per
    n = len(scored); client.get("/vibe-flow?per=2", headers=one); assert len(scored) == n          # cached for 60 s
