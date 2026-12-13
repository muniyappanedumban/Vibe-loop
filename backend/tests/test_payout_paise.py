"""Payout.amount is stored as integer paise (migration b4d6f8a0c2e4). The rupee view and the API shape stay the same."""
from sqlalchemy import text
from app import models as M
from app.db import SessionLocal


def test_rupees_in_paise_out_half_up():
    p = M.Payout(creator_id="usr_riya", amount=10.255, token_id="t")
    assert p.amount_paise == 1026 and p.amount == 10.26
    assert M.Payout(creator_id="x", amount=0.005, token_id="t").amount_paise == 1          # half-up, not banker's
    assert M.Payout(creator_id="x", amount=100, token_id="t").amount_paise == 10000


def test_the_migration_sql_converts_exactly():
    with SessionLocal() as db:
        for rupees, paise in ((10.255, 1026), (0.1, 10), (0.29, 29), (1234.565, 123457), (500.0, 50000), (0.005, 1)):
            got = db.execute(text("SELECT ROUND(CAST(CAST(CAST(:r AS DOUBLE PRECISION) AS TEXT) AS NUMERIC) * 100)"), {"r": rupees}).scalar()
            assert int(got) == paise, (rupees, got)


def test_one_alembic_head():
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    heads = ScriptDirectory.from_config(Config(str(root / "alembic.ini"))).get_heads()
    assert heads == ["b4d6f8a0c2e4"], heads


def test_payout_request_stores_paise_and_answers_rupees(client, admin, riya):
    from tests.test_payouts_kyc import setup, request_payout
    setup(client, admin); client.put("/admin/kyc/settings", json={"required": False}, headers=admin)
    r = request_payout(client, riya)
    assert r.status_code == 200, r.text
    body = r.json(); assert body["amount"] == 100
    with SessionLocal() as db: assert db.get(M.Payout, body["id"]).amount_paise == 10000
