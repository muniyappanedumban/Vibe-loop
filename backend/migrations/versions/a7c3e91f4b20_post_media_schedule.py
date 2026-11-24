"""multi-photo posts (posts.media) + scheduled posts (posts.publish_at)

Revision ID: a7c3e91f4b20
Revises: e2b0c0d0a017
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a7c3e91f4b20'
down_revision: Union[str, Sequence[str], None] = 'e2b0c0d0a017'
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column('posts', sa.Column('media', sa.JSON(), nullable=True))
    op.add_column('posts', sa.Column('publish_at', sa.BigInteger(), nullable=True))
    op.create_index(op.f('ix_posts_publish_at'), 'posts', ['publish_at'], unique=False)

def downgrade() -> None:
    op.drop_index(op.f('ix_posts_publish_at'), table_name='posts')
    op.drop_column('posts', 'publish_at')
    op.drop_column('posts', 'media')
