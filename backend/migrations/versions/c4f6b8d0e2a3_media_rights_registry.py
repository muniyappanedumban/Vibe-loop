"""Media rights registry (media_assets + asset_rights_events)

Revision ID: c4f6b8d0e2a3
Revises: b3e5a7c9d1f2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c4f6b8d0e2a3'
down_revision: Union[str, Sequence[str], None] = 'b3e5a7c9d1f2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('media_assets',
        sa.Column('id', sa.String(40), nullable=False), sa.Column('type', sa.String(10), nullable=False), sa.Column('ref_id', sa.String(60), nullable=True),
        sa.Column('title', sa.String(160), nullable=False), sa.Column('rights_holder', sa.String(160), nullable=False), sa.Column('source', sa.String(16), nullable=False),
        sa.Column('license_name', sa.String(80), nullable=False), sa.Column('license_version', sa.String(20), nullable=False),
        sa.Column('license_url', sa.String(300), nullable=False), sa.Column('evidence_ref', sa.String(300), nullable=False),
        sa.Column('ownership_declaration', sa.Text(), nullable=False),
        sa.Column('perm_commercial', sa.Boolean(), nullable=False), sa.Column('perm_edit', sa.Boolean(), nullable=False),
        sa.Column('perm_in_app', sa.Boolean(), nullable=False), sa.Column('perm_redistribute', sa.Boolean(), nullable=False),
        sa.Column('attribution', sa.String(300), nullable=False), sa.Column('territory', sa.String(60), nullable=False),
        sa.Column('starts_at', sa.BigInteger(), nullable=True), sa.Column('expires_at', sa.BigInteger(), nullable=True),
        sa.Column('restrictions', sa.Text(), nullable=False), sa.Column('composition', sa.JSON(), nullable=True), sa.Column('recording', sa.JSON(), nullable=True),
        sa.Column('status', sa.String(16), nullable=False), sa.Column('reviewer', sa.String(120), nullable=True), sa.Column('reviewed_at', sa.BigInteger(), nullable=True),
        sa.Column('reason', sa.String(300), nullable=False), sa.Column('created_by', sa.String(40), nullable=False), sa.Column('created_handle', sa.String(120), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('updated_at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    for c in ('type', 'ref_id', 'status', 'at'): op.create_index(f'ix_media_assets_{c}', 'media_assets', [c])
    op.create_table('asset_rights_events',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('asset_id', sa.String(40), nullable=False),
        sa.Column('action', sa.String(20), nullable=False), sa.Column('by', sa.String(120), nullable=False), sa.Column('detail', sa.JSON(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_asset_rights_events_asset_id', 'asset_rights_events', ['asset_id'])


def downgrade() -> None:
    op.drop_index('ix_asset_rights_events_asset_id', table_name='asset_rights_events'); op.drop_table('asset_rights_events')
    for c in ('type', 'ref_id', 'status', 'at'): op.drop_index(f'ix_media_assets_{c}', table_name='media_assets')
    op.drop_table('media_assets')
