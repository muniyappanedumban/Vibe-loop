"""Creator campaigns (two new tables; new columns on the briefs and applications that exist). Made from app/marketplace.py and app/brand_campaigns.py.

Revision ID: a9c1e3f5b7d8
Revises: f2a8c4e6b1d9
"""
from alembic import op
import sqlalchemy as sa

revision = "a9c1e3f5b7d8"
down_revision = "f2a8c4e6b1d9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('marketplace_briefs', sa.Column('langs', sa.JSON(), nullable=False, server_default='[]'))
    op.add_column('marketplace_briefs', sa.Column('places', sa.JSON(), nullable=False, server_default='[]'))
    op.add_column('marketplace_briefs', sa.Column('budget', sa.String(length=12), nullable=False, server_default=''))
    op.add_column('marketplace_applications', sa.Column('invited', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('marketplace_applications', sa.Column('agreement', sa.JSON(), nullable=True))
    op.create_index(op.f('ix_marketplace_applications_post_id'), 'marketplace_applications', ['post_id'], unique=False)
    op.create_unique_constraint('uq_marketplace_applications_once', 'marketplace_applications', ['brief_id', 'creator_id'])
    op.create_table('marketplace_offers',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('application_id', sa.String(length=40), nullable=False),
    sa.Column('n', sa.Integer(), nullable=False),
    sa.Column('side', sa.String(length=8), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=False),
    sa.Column('amount', sa.BigInteger(), nullable=False),
    sa.Column('what', sa.String(length=1000), nullable=False),
    sa.Column('until', sa.BigInteger(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('amount >= 0', name='ck_marketplace_offers_amount'),
    sa.ForeignKeyConstraint(['application_id'], ['marketplace_applications.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('application_id', 'n', name='uq_marketplace_offers_n')
    )
    op.create_index(op.f('ix_marketplace_offers_by_id'), 'marketplace_offers', ['by_id'], unique=False)
    op.create_table('marketplace_ratings',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('application_id', sa.String(length=40), nullable=False),
    sa.Column('side', sa.String(length=8), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=False),
    sa.Column('stars', sa.Integer(), nullable=False),
    sa.Column('words', sa.String(length=500), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('stars BETWEEN 1 AND 5', name='ck_marketplace_ratings_stars'),
    sa.ForeignKeyConstraint(['application_id'], ['marketplace_applications.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('application_id', 'side', name='uq_marketplace_ratings_once')
    )
    op.create_index(op.f('ix_marketplace_ratings_by_id'), 'marketplace_ratings', ['by_id'], unique=False)


def downgrade() -> None:
    op.drop_table('marketplace_ratings'); op.drop_table('marketplace_offers')
    op.drop_constraint('uq_marketplace_applications_once', 'marketplace_applications', type_='unique')
    op.drop_index(op.f('ix_marketplace_applications_post_id'), table_name='marketplace_applications')
    op.drop_column('marketplace_applications', 'agreement'); op.drop_column('marketplace_applications', 'invited')
    for c in ('budget', 'places', 'langs'): op.drop_column('marketplace_briefs', c)
