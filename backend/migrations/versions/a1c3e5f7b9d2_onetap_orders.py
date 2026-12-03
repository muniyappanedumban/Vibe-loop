"""OneTap: orders asked for inside VibeLoop (tables only)

Revision ID: a1c3e5f7b9d2
Revises: a9b1c3d5e7f8 (re-pointed onto the Krishna35250 head by vibeloop8, R114; vibeloop1 to approve)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a1c3e5f7b9d2'
down_revision: Union[str, Sequence[str], None] = 'a9b1c3d5e7f8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('onetap_orders',
        sa.Column('id', sa.String(40), primary_key=True), sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('app', sa.String(12), nullable=False), sa.Column('client_key', sa.String(40), nullable=False), sa.Column('asked_hash', sa.String(64), nullable=False),
        sa.Column('remote_ref', sa.String(80), nullable=True), sa.Column('state', sa.String(12), nullable=False), sa.Column('total_minor', sa.Integer(), nullable=True), sa.Column('currency', sa.String(3), nullable=True),
        sa.Column('text_enc', sa.Text(), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('updated_at', sa.BigInteger(), nullable=False), sa.Column('purge_at', sa.BigInteger(), nullable=True),
        sa.UniqueConstraint('user_id', 'app', 'client_key', name='uq_onetap_once'))
    op.create_index('ix_onetap_user_at', 'onetap_orders', ['user_id', 'at']); op.create_index('ix_onetap_app_state', 'onetap_orders', ['app', 'state']); op.create_index('ix_onetap_remote', 'onetap_orders', ['app', 'remote_ref'])
    op.create_table('onetap_events', sa.Column('app', sa.String(12), primary_key=True), sa.Column('event_id', sa.String(80), primary_key=True), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_onetap_events_at', 'onetap_events', ['at'])


def downgrade() -> None:
    op.drop_table('onetap_events'); op.drop_table('onetap_orders')
