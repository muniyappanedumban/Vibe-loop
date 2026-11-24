"""granular admin roles: staff_roles (role -> permission list)

Revision ID: b5d2e8f1a9c3
Revises: a7c3e91f4b20
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b5d2e8f1a9c3'
down_revision: Union[str, Sequence[str], None] = 'a7c3e91f4b20'
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table('staff_roles',
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('perms', sa.JSON(), nullable=False),
        sa.Column('updated_by', sa.String(length=120), nullable=False),
        sa.Column('updated_at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('role'))

def downgrade() -> None:
    op.drop_table('staff_roles')
