"""R71 eval contract §5 (vibeloop6): no Hush / private message content may ever reach an AI training set.
1. The guard itself refuses every private source, including a row that only says it came from a Hush module.
2. A real private chat message with a unique canary is planted; then EVERY registered model builder runs and the canary must not
   appear anywhere in its training or held-out rows. A new model that reads chats fails here before it can be trained."""
import json
import pytest
from app import ai, models as M
from app.db import SessionLocal

CANARY = "vl6-canary-7Qz9-do-not-train"


@pytest.mark.parametrize("row", [
    {"x": "hi", "source": "chat"}, {"x": "hi", "source": "hush"}, {"x": "hi", "source": "message"}, {"x": "hi", "source": "dm"},
    {"x": "hi", "module": "hush", "source": "post"}, {"x": "hi", "module": "hush"},
])
def test_the_guard_refuses_every_private_source(row):
    with pytest.raises(ai.HushLeak):
        ai.no_hush([{"x": "fine", "source": "post"}, row])


@pytest.mark.parametrize("row", [
    {"x": "a", "source": "post"}, {"x": "a", "source": "report", "module": "hush"},
    {"x": "a", "source": "decision", "module": "hush"}, {"x": "a", "source": "count", "module": "hush"},
])
def test_the_guard_lets_public_posts_and_hush_reports_through(row):
    assert ai.no_hush([row]) == [row]


def test_a_planted_private_message_never_reaches_any_builder(client, riya):
    db = SessionLocal(); db.add(M.Conv(id="cv_vl6canary", group=False, members=["usr_riya", "u1"], state={"usr_riya": {}, "u1": {}})); db.commit(); db.close()
    r = client.post("/conv/cv_vl6canary/messages", json={"text": CANARY}, headers=riya)
    assert r.status_code in (200, 201), r.text
    real = {n: s for n, s in ai.SPECS.items() if not n.startswith(("toy", "test"))}
    with SessionLocal() as db:
        for name, spec in real.items():
            rows, held = spec.build(db)
            blob = json.dumps([rows, held], default=str)
            assert CANARY not in blob, f"model {name!r}: a private chat message reached its training data"
            ai.no_hush(rows); ai.no_hush(held)
