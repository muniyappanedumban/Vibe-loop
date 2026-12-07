"""Two throwback prompts that open at the same moment: everyone gets the same one, whatever order the rows sit in."""
from app.addons import routes_addons_b11 as B
from app.db import SessionLocal
from app.models import now_ms


def test_same_opening_time_always_gives_the_same_prompt(client):
    t = now_ms() - 1000
    with SessionLocal() as db:
        for i in ("tie_a", "tie_b"): db.add(B.B11ThrowbackPrompt(id=i, week=f"w_{i}", text=i, opens_at=t))
        db.commit()
        seen = set()
        for i in ("tie_a", "tie_b", "tie_a"):
            for d in (1, -1):   # a new place in the index, the same time again
                db.get(B.B11ThrowbackPrompt, i).opens_at += d; db.commit()
            seen.add(B.current_prompt(db).id)
        assert seen == {"tie_b"}
