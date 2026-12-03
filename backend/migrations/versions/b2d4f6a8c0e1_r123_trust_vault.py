"""R123 Trust & Seals: trust_docs, trust_consents, trust_checks, trust_seals, trust_seal_orders (tables only; nothing existing changes)

Revision ID: b2d4f6a8c0e1
Revises: c8d0f2a4b6e1 (vibeloop8; re-pointed onto tip 0ed9b0b26 head; vibeloop1 to approve)
Design: .coord/R123_DESIGN_vibeloop8.md §2, §10, §11
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b2d4f6a8c0e1'
down_revision: Union[str, Sequence[str], None] = 'c8d0f2a4b6e1'
branch_labels = None
depends_on = None

U = lambda nullable=False, ondelete='CASCADE': sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id', ondelete=ondelete), nullable=nullable)  # noqa: E731


def upgrade() -> None:
    op.create_table('trust_docs',
        sa.Column('id', sa.String(40), primary_key=True), U(), sa.Column('kind', sa.String(24), nullable=False),
        sa.Column('number_enc', sa.Text(), nullable=True), sa.Column('number_bidx', sa.String(64), nullable=True), sa.Column('last4', sa.String(4), nullable=True),
        sa.Column('fields_enc', sa.Text(), nullable=True), sa.Column('files_enc', sa.JSON(), nullable=False), sa.Column('files_purge_at', sa.BigInteger(), nullable=True),
        sa.Column('status', sa.String(12), nullable=False), sa.Column('reason', sa.String(300), nullable=False), sa.Column('reupload_due', sa.BigInteger(), nullable=True),
        sa.Column('valid_until', sa.BigInteger(), nullable=True), sa.Column('decided_at', sa.BigInteger(), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_trust_docs_user_id', 'trust_docs', ['user_id']); op.create_index('ix_trust_docs_number_bidx', 'trust_docs', ['number_bidx'])
    op.create_index('ix_trust_docs_files_purge_at', 'trust_docs', ['files_purge_at'])
    op.create_index('uq_trust_docs_live_kind', 'trust_docs', ['user_id', 'kind'], unique=True,
                    postgresql_where=sa.text("status NOT IN ('withdrawn', 'refused')"), sqlite_where=sa.text("status NOT IN ('withdrawn', 'refused')"))
    op.create_table('trust_consents',
        sa.Column('id', sa.String(40), primary_key=True), U(nullable=True, ondelete='SET NULL'), sa.Column('subject_ref', sa.String(32), nullable=False),
        sa.Column('doc_id', sa.String(40), nullable=True), sa.Column('check_id', sa.String(40), nullable=False), sa.Column('purpose', sa.String(40), nullable=False),
        sa.Column('notice_version', sa.String(20), nullable=False), sa.Column('granted_at', sa.BigInteger(), nullable=False),
        sa.Column('withdrawn_at', sa.BigInteger(), nullable=True), sa.Column('keep_until', sa.BigInteger(), nullable=True))
    op.create_index('ix_trust_consents_user_id', 'trust_consents', ['user_id']); op.create_index('ix_trust_consents_keep_until', 'trust_consents', ['keep_until'])
    op.create_table('trust_checks',
        sa.Column('id', sa.String(40), primary_key=True), U(), sa.Column('kind', sa.String(20), nullable=False), sa.Column('slab', sa.String(12), nullable=True),
        sa.Column('scope', sa.String(5), nullable=False), sa.Column('docs', sa.JSON(), nullable=False), sa.Column('status', sa.String(12), nullable=False),
        sa.Column('reason', sa.String(300), nullable=False), sa.Column('order_id', sa.String(40), nullable=True), sa.Column('provider', sa.String(20), nullable=False),
        sa.Column('provider_ref', sa.String(80), nullable=True), sa.Column('decided_by', sa.String(120), nullable=True), sa.Column('decided_at', sa.BigInteger(), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_trust_checks_queue', 'trust_checks', ['status', 'at']); op.create_index('ix_trust_checks_user_kind', 'trust_checks', ['user_id', 'kind'])
    op.create_table('trust_seals',
        sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True), sa.Column('type', sa.String(20), primary_key=True),
        sa.Column('check_id', sa.String(40), nullable=True), sa.Column('plan', sa.String(12), nullable=False), sa.Column('months', sa.Integer(), nullable=False),
        sa.Column('scope', sa.String(5), nullable=False), sa.Column('from_at', sa.BigInteger(), nullable=False), sa.Column('until', sa.BigInteger(), nullable=True),
        sa.Column('show_glow', sa.Boolean(), nullable=False), sa.Column('show_hush', sa.Boolean(), nullable=False), sa.Column('status', sa.String(8), nullable=False),
        sa.Column('revoked_reason', sa.String(300), nullable=False))
    op.create_index('ix_trust_seals_until', 'trust_seals', ['until'])
    op.create_table('trust_seal_orders',
        sa.Column('order_id', sa.String(40), primary_key=True), U(), sa.Column('type', sa.String(20), nullable=False), sa.Column('months', sa.Integer(), nullable=False),
        sa.Column('refunded', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_trust_seal_orders_user_id', 'trust_seal_orders', ['user_id'])


def downgrade() -> None:
    for t in ('trust_seal_orders', 'trust_seals', 'trust_checks', 'trust_consents', 'trust_docs'): op.drop_table(t)
