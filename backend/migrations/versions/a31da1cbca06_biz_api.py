"""Business Messaging API: keys LoopVib gives to businesses, their templates, sent messages, and each person's yes/stop (five new tables; nothing existing changes).

Revision ID: a31da1cbca06
Revises: d3f5b7c9e1a2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "a31da1cbca06"
down_revision: Union[str, Sequence[str], None] = "d3f5b7c9e1a2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('biz_api_keys',
        sa.Column('id', sa.String(40), primary_key=True), sa.Column('org_id', sa.String(40), sa.ForeignKey('advertisers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(60), nullable=False), sa.Column('prefix', sa.String(20), nullable=False, unique=True), sa.Column('hash', sa.String(64), nullable=False),
        sa.Column('scopes', sa.JSON(), nullable=False), sa.Column('ips', sa.JSON(), nullable=False), sa.Column('day_limit', sa.Integer(), nullable=False),
        sa.Column('test', sa.Boolean(), nullable=False), sa.Column('created_by', sa.String(40), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.BigInteger(), nullable=False), sa.Column('last_used_at', sa.BigInteger(), nullable=True), sa.Column('ends_at', sa.BigInteger(), nullable=True))
    op.create_index('ix_biz_api_keys_org', 'biz_api_keys', ['org_id'])
    op.create_table('biz_api_templates',
        sa.Column('id', sa.String(40), primary_key=True), sa.Column('org_id', sa.String(40), sa.ForeignKey('advertisers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(60), nullable=False), sa.Column('lang', sa.String(8), nullable=False), sa.Column('kind', sa.String(10), nullable=False),
        sa.Column('text', sa.Text(), nullable=False), sa.Column('status', sa.String(8), nullable=False), sa.Column('reason', sa.String(200), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('decided_at', sa.BigInteger(), nullable=True),
        sa.UniqueConstraint('org_id', 'name', 'lang', name='uq_biz_api_templates_name'))
    op.create_index('ix_biz_api_templates_status', 'biz_api_templates', ['status', 'at'])
    op.create_table('biz_api_messages',
        sa.Column('id', sa.String(40), primary_key=True), sa.Column('org_id', sa.String(40), sa.ForeignKey('advertisers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('key_id', sa.String(40), nullable=False), sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('msg_id', sa.String(40), nullable=True), sa.Column('template', sa.String(60), nullable=True), sa.Column('idem', sa.String(80), nullable=True),
        sa.Column('test', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.UniqueConstraint('org_id', 'idem', name='uq_biz_api_messages_idem'))
    op.create_index('ix_biz_api_messages_org_at', 'biz_api_messages', ['org_id', 'at'])
    op.create_index('ix_biz_api_messages_user', 'biz_api_messages', ['user_id'])
    op.create_table('biz_api_consents',
        sa.Column('org_id', sa.String(40), sa.ForeignKey('advertisers.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('state', sa.String(6), nullable=False), sa.Column('source', sa.String(12), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_table('biz_api_consent_log',
        sa.Column('id', sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column('org_id', sa.String(40), sa.ForeignKey('advertisers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('action', sa.String(6), nullable=False), sa.Column('source', sa.String(12), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_biz_api_consent_log_user', 'biz_api_consent_log', ['user_id', 'at'])


def downgrade() -> None:
    op.drop_index('ix_biz_api_consent_log_user', table_name='biz_api_consent_log'); op.drop_table('biz_api_consent_log')
    op.drop_table('biz_api_consents')
    op.drop_index('ix_biz_api_messages_user', table_name='biz_api_messages'); op.drop_index('ix_biz_api_messages_org_at', table_name='biz_api_messages'); op.drop_table('biz_api_messages')
    op.drop_index('ix_biz_api_templates_status', table_name='biz_api_templates'); op.drop_table('biz_api_templates')
    op.drop_index('ix_biz_api_keys_org', table_name='biz_api_keys'); op.drop_table('biz_api_keys')
