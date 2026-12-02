"""FSI-6: search log (aggregate quality numbers, trending) + search feedback

Revision ID: e3b5c7d9f1a2
Revises: d8e0a2c4f6b7 (re-pointed at the Krishna35250 merge, 2 Dec)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e3b5c7d9f1a2'
down_revision: Union[str, Sequence[str], None] = 'd8e0a2c4f6b7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('search_log',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('module', sa.String(5), nullable=False), sa.Column('q', sa.String(60), nullable=False),
        sa.Column('who', sa.String(16), nullable=False), sa.Column('results', sa.Integer(), nullable=False), sa.Column('exact', sa.Integer(), nullable=False),
        sa.Column('ms', sa.Integer(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    for c in ('module', 'q', 'at'): op.create_index(f'ix_search_log_{c}', 'search_log', [c])
    op.create_table('search_feedback',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('user_id', sa.String(40), nullable=False), sa.Column('module', sa.String(5), nullable=False),
        sa.Column('q', sa.String(60), nullable=False), sa.Column('kind', sa.String(10), nullable=False), sa.Column('note', sa.Text(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_search_feedback_user_id', 'search_feedback', ['user_id']); op.create_index('ix_search_feedback_at', 'search_feedback', ['at'])


def downgrade() -> None:
    op.drop_index('ix_search_feedback_at', table_name='search_feedback'); op.drop_index('ix_search_feedback_user_id', table_name='search_feedback'); op.drop_table('search_feedback')
    for c in ('module', 'q', 'at'): op.drop_index(f'ix_search_log_{c}', table_name='search_log')
    op.drop_table('search_log')
