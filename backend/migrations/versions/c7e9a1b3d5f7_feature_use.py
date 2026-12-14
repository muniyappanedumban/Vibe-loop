"""#54 adoption dashboard: feature_use (day, flag, user_id).

Revision ID: c7e9a1b3d5f7
Revises: b4d6f8a0c2e4
Create Date: 2026-12-13
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c7e9a1b3d5f7'
down_revision: Union[str, Sequence[str], None] = 'b4d6f8a0c2e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('feature_use', sa.Column('day', sa.String(10), primary_key=True), sa.Column('flag', sa.String(60), primary_key=True),
                    sa.Column('user_id', sa.String(), primary_key=True))
    op.create_index('ix_feature_use_flag_day', 'feature_use', ['flag', 'day'])


def downgrade() -> None:
    op.drop_index('ix_feature_use_flag_day', table_name='feature_use')
    op.drop_table('feature_use')
