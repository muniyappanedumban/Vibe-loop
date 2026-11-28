"""geo_pincodes: optional post-office lat/lng (India Post open directory) for place names without a maps key

Revision ID: b7e1c9a4f2d6
Revises: c8e0a2b4d6f9
"""
from alembic import op
import sqlalchemy as sa

revision = "b7e1c9a4f2d6"
down_revision = "c8e0a2b4d6f9"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("geo_pincodes", sa.Column("lat", sa.Float(), nullable=True))
    op.add_column("geo_pincodes", sa.Column("lng", sa.Float(), nullable=True))
    op.create_index("ix_geo_pincodes_lat", "geo_pincodes", ["lat"])


def downgrade():
    op.drop_index("ix_geo_pincodes_lat", table_name="geo_pincodes")
    op.drop_column("geo_pincodes", "lng")
    op.drop_column("geo_pincodes", "lat")
