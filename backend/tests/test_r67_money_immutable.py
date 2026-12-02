"""R67 part 3 (owner): money records are never rewritten. A booked journal entry or line can't be edited or deleted, a ledger entry's
amounts can't change and it can't be deleted; corrections are new rows. Its status may still move forward (pending → available → paid).
App code holds no bulk UPDATE/DELETE on these tables."""
import pathlib, re
import pytest
from app.db import SessionLocal
from app.journal import Immutable, JournalEntry, JournalLine, post
from app.ledger import LedgerEntry

def test_journal_is_append_only(client):
    with SessionLocal() as db:
        post(db, "adjustment", [("gateway_clearing", None, 9900), ("revenue_subscription", None, -9900)], idem="t-imm-1", ref="x"); db.commit()
        e = db.query(JournalEntry).filter_by(idem="t-imm-1").one(); ln = db.query(JournalLine).filter_by(entry_id=e.id).first()
        ln.amount = 999
        with pytest.raises(Immutable): db.flush()
        db.rollback(); e = db.query(JournalEntry).filter_by(idem="t-imm-1").one(); db.delete(e)
        with pytest.raises(Immutable): db.flush()
        db.rollback()

def test_ledger_amounts_fixed_status_moves(client):
    with SessionLocal() as db:
        x = LedgerEntry(account="creator", creator_id="usr_riya", kind="tip", gross=1000, commission=80, net=920, idem="t-imm-le"); db.add(x); db.commit()
        x.status = "available"; db.commit()                              # moving forward is fine
        x.net = 999
        with pytest.raises(Immutable): db.flush()
        db.rollback(); db.delete(db.get(LedgerEntry, x.id))
        with pytest.raises(Immutable): db.flush()
        db.rollback()

def test_no_bulk_rewrite_in_app_code():
    root = pathlib.Path(__file__).resolve().parents[1] / "app"
    bad = [f"{p.name}:{i}" for p in root.rglob("*.py") for i, l in enumerate(p.read_text().splitlines(), 1)
           if re.search(r"\b(update|delete)\((L\.|ledger\.|J\.|journal\.)?(LedgerEntry|JournalEntry|JournalLine)\)", l)]
    assert bad == [], bad
