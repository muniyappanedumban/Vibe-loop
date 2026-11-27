"""RIGHTS-2 creator upload declarations + rights strikes

Revision ID: d5a7c9e1f3b4
Revises: c4f6b8d0e2a3
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd5a7c9e1f3b4'
down_revision: Union[str, Sequence[str], None] = 'c4f6b8d0e2a3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('upload_declarations',
        sa.Column('id', sa.String(40), nullable=False), sa.Column('sound_id', sa.String(40), nullable=False), sa.Column('user_id', sa.String(40), nullable=False),
        sa.Column('kind', sa.String(16), nullable=False), sa.Column('license_name', sa.String(80), nullable=False), sa.Column('evidence_ref', sa.String(300), nullable=False),
        sa.Column('statement', sa.Text(), nullable=False), sa.Column('status', sa.String(16), nullable=False), sa.Column('reviewer', sa.String(120), nullable=True),
        sa.Column('reason', sa.String(300), nullable=False), sa.Column('appeal', sa.Text(), nullable=False), sa.Column('appealed', sa.Integer(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('decided_at', sa.BigInteger(), nullable=True), sa.PrimaryKeyConstraint('id'))
    for c in ('sound_id', 'user_id', 'status', 'at'): op.create_index(f'ix_upload_declarations_{c}', 'upload_declarations', [c])
    op.create_table('rights_strikes',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('user_id', sa.String(40), nullable=False),
        sa.Column('declaration_id', sa.String(40), nullable=False), sa.Column('reason', sa.String(300), nullable=False), sa.Column('by', sa.String(120), nullable=False),
        sa.Column('withdrawn', sa.Integer(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_rights_strikes_user_id', 'rights_strikes', ['user_id']); op.create_index('ix_rights_strikes_declaration_id', 'rights_strikes', ['declaration_id'])


def downgrade() -> None:
    op.drop_index('ix_rights_strikes_declaration_id', table_name='rights_strikes'); op.drop_index('ix_rights_strikes_user_id', table_name='rights_strikes'); op.drop_table('rights_strikes')
    for c in ('sound_id', 'user_id', 'status', 'at'): op.drop_index(f'ix_upload_declarations_{c}', table_name='upload_declarations')
    op.drop_table('upload_declarations')
