"""vlq #349: one vote per (ask, person) and one progress row per (trail, person) - the composite primary key refuses a second row."""
import pytest
from sqlalchemy.exc import IntegrityError
from app import models as M
from app.db import SessionLocal
from app.glow_asks import GlowAskVote
from app.glow_trails import GlowTrailProgress

def test_primary_keys_are_the_pair():
    assert [c.name for c in GlowAskVote.__table__.primary_key.columns] == ["ask_id", "user_id"]
    assert [c.name for c in GlowTrailProgress.__table__.primary_key.columns] == ["trail_id", "user_id"]

@pytest.mark.parametrize("make", [lambda: GlowAskVote(ask_id="ask_x", user_id="usr_riya", at=1),
                                  lambda: GlowTrailProgress(trail_id="trl_x", user_id="usr_riya", done=[], position=0, at=1)])
def test_a_second_row_for_the_same_pair_is_refused(client, make):
    db = SessionLocal()
    try:
        db.add(make()); db.commit()
        db.add(make())
        with pytest.raises(IntegrityError): db.commit()
        db.rollback()
        db.add(make().__class__(**{**{c.name: getattr(make(), c.name) for c in make().__table__.columns}, "user_id": "usr_other"})); db.commit()   # another person is fine
    finally:
        db.rollback(); db.close()
