"""Near me: places people send to the staff desk (one new table; nothing existing changes).

Revision ID: a7c1e3f5b9d2
Revises: e4a6c8b0d2f5
Create Date: 2026-12-14
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "a7c1e3f5b9d2"
down_revision: Union[str, Sequence[str], None] = "e4a6c8b0d2f5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('travel_suggestions',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('what', sa.String(length=4), nullable=False),
    sa.Column('place_id', sa.String(length=24), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lng', sa.Float(), nullable=False),
    sa.Column('note', sa.String(length=300), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('by', sa.String(length=60), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('decided_at', sa.BigInteger(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_travel_suggestions_state_at', 'travel_suggestions', ['state', 'at'], unique=False)
    op.create_index('ix_travel_suggestions_user', 'travel_suggestions', ['user_id', 'state'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_travel_suggestions_user', table_name='travel_suggestions')
    op.drop_index('ix_travel_suggestions_state_at', table_name='travel_suggestions')
    op.drop_table('travel_suggestions')
