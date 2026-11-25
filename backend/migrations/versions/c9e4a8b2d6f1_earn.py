"""VibeLoop Earn: creator monetization, gift catalog, gifts, membership tiers, memberships

Revision ID: c9e4a8b2d6f1
Revises: b8d3f7a1c5e9
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c9e4a8b2d6f1'
down_revision: Union[str, Sequence[str], None] = 'b8d3f7a1c5e9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('creator_monetization',
        sa.Column('creator_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False), sa.Column('features', sa.JSON(), nullable=False),
        sa.Column('note', sa.String(length=300), nullable=False), sa.Column('reviewed_by', sa.String(length=120), nullable=True),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('creator_id'))
    op.create_table('gift_catalog',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('name', sa.String(length=40), nullable=False),
        sa.Column('icon', sa.String(length=16), nullable=False), sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('animation', sa.String(length=20), nullable=False), sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('sort', sa.Integer(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_table('gifts',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('order_id', sa.String(length=40), nullable=False),
        sa.Column('gift_id', sa.String(length=40), nullable=False), sa.Column('from_id', sa.String(length=40), nullable=False),
        sa.Column('to_id', sa.String(length=40), nullable=False), sa.Column('post_id', sa.String(length=40), nullable=True),
        sa.Column('message', sa.String(length=140), nullable=False), sa.Column('amount', sa.Integer(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('order_id'))
    for c in ('from_id', 'to_id', 'at'): op.create_index(f'ix_gifts_{c}', 'gifts', [c])
    op.create_table('membership_tiers',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('creator_id', sa.String(length=40), nullable=False),
        sa.Column('name', sa.String(length=40), nullable=False), sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('perks', sa.JSON(), nullable=False), sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_membership_tiers_creator_id', 'membership_tiers', ['creator_id'])
    op.create_table('memberships',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('tier_id', sa.String(length=40), nullable=False),
        sa.Column('creator_id', sa.String(length=40), nullable=False), sa.Column('member_id', sa.String(length=40), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False), sa.Column('renews_at', sa.BigInteger(), nullable=False),
        sa.Column('order_id', sa.String(length=40), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_memberships_creator_id', 'memberships', ['creator_id']); op.create_index('ix_memberships_member_id', 'memberships', ['member_id'])


def downgrade() -> None:
    op.drop_index('ix_memberships_member_id', 'memberships'); op.drop_index('ix_memberships_creator_id', 'memberships'); op.drop_table('memberships')
    op.drop_index('ix_membership_tiers_creator_id', 'membership_tiers'); op.drop_table('membership_tiers')
    for c in ('at', 'to_id', 'from_id'): op.drop_index(f'ix_gifts_{c}', 'gifts')
    op.drop_table('gifts'); op.drop_table('gift_catalog'); op.drop_table('creator_monetization')
