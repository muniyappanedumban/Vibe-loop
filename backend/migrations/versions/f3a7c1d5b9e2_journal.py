"""double-entry journal: journal_entries + journal_lines

Revision ID: f3a7c1d5b9e2
Revises: e2f6b0c4a8d3
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f3a7c1d5b9e2'
down_revision: Union[str, Sequence[str], None] = 'e2f6b0c4a8d3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('journal_entries',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('kind', sa.String(length=24), nullable=False),
        sa.Column('ref', sa.String(length=80), nullable=False), sa.Column('memo', sa.String(length=200), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False), sa.Column('reverses_id', sa.String(length=40), nullable=True),
        sa.Column('test_mode', sa.Boolean(), nullable=False), sa.Column('idem', sa.String(length=120), nullable=False),
        sa.Column('by', sa.String(length=120), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('idem'), sa.UniqueConstraint('reverses_id'))
    op.create_index('ix_journal_entries_kind', 'journal_entries', ['kind']); op.create_index('ix_journal_entries_at', 'journal_entries', ['at'])
    op.create_table('journal_lines',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('entry_id', sa.String(length=40), sa.ForeignKey('journal_entries.id'), nullable=False),
        sa.Column('account', sa.String(length=24), nullable=False), sa.Column('party_id', sa.String(length=40), nullable=True),
        sa.Column('amount', sa.Integer(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_journal_lines_entry_id', 'journal_lines', ['entry_id'])
    op.create_index('ix_journal_lines_account_party', 'journal_lines', ['account', 'party_id'])
    # Immutability at the database level: no UPDATE or DELETE on posted lines/entries (corrections are reversal entries).
    op.execute("""CREATE OR REPLACE FUNCTION journal_immutable() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'journal rows are immutable — post a reversal instead'; END; $$ LANGUAGE plpgsql""")
    op.execute("CREATE TRIGGER journal_lines_immutable BEFORE UPDATE OR DELETE ON journal_lines FOR EACH ROW EXECUTE FUNCTION journal_immutable()")
    op.execute("CREATE TRIGGER journal_entries_immutable BEFORE UPDATE OR DELETE ON journal_entries FOR EACH ROW EXECUTE FUNCTION journal_immutable()")


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS journal_entries_immutable ON journal_entries")
    op.execute("DROP TRIGGER IF EXISTS journal_lines_immutable ON journal_lines")
    op.execute("DROP FUNCTION IF EXISTS journal_immutable()")
    op.drop_index('ix_journal_lines_account_party', 'journal_lines'); op.drop_index('ix_journal_lines_entry_id', 'journal_lines'); op.drop_table('journal_lines')
    op.drop_index('ix_journal_entries_at', 'journal_entries'); op.drop_index('ix_journal_entries_kind', 'journal_entries'); op.drop_table('journal_entries')
