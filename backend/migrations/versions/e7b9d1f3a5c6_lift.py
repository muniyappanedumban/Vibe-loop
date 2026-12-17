"""Lift (7 new tables; nothing existing changes). Made from app/models_lift.py.

Revision ID: e7b9d1f3a5c6
Revises: d4f6a8c0b2e5
"""
from alembic import op
import sqlalchemy as sa

revision = "e7b9d1f3a5c6"
down_revision = "d4f6a8c0b2e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('lift_tips',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('about', sa.String(length=8), nullable=False),
    sa.Column('about_id', sa.String(length=60), nullable=False),
    sa.Column('person_id', sa.String(length=40), nullable=True),
    sa.Column('driver_id', sa.String(length=40), nullable=True),
    sa.Column('amount', sa.BigInteger(), nullable=False),
    sa.Column('way', sa.String(length=5), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('amount > 0', name='ck_lift_tips_amount'),
    sa.ForeignKeyConstraint(['driver_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['person_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('about', 'about_id', name='uq_lift_tips_once')
    )
    op.create_index(op.f('ix_lift_tips_driver_id'), 'lift_tips', ['driver_id'], unique=False)
    op.create_index(op.f('ix_lift_tips_person_id'), 'lift_tips', ['person_id'], unique=False)
    op.create_table('lift_vehicles',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=6), nullable=False),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('colour', sa.String(length=30), nullable=False),
    sa.Column('seats', sa.Integer(), nullable=False),
    sa.Column('plate_enc', sa.Text(), nullable=True),
    sa.Column('plate_hash', sa.String(length=64), nullable=True),
    sa.Column('photos', sa.JSON(), nullable=False),
    sa.Column('helmets', sa.Integer(), nullable=False),
    sa.Column('works', sa.JSON(), nullable=False),
    sa.Column('per_km', sa.BigInteger(), nullable=True),
    sa.Column('parcel_kg', sa.Integer(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.Column('opened_at', sa.BigInteger(), nullable=True),
    sa.Column('decided_by', sa.String(length=40), nullable=True),
    sa.Column('decided_at', sa.BigInteger(), nullable=True),
    sa.Column('sent_at', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_lift_vehicles_state', 'lift_vehicles', ['state', 'sent_at'], unique=False)
    op.create_index(op.f('ix_lift_vehicles_user_id'), 'lift_vehicles', ['user_id'], unique=False)
    op.create_index('uq_lift_vehicles_plate', 'lift_vehicles', ['plate_hash'], unique=True, postgresql_where=sa.text("state <> 'ended'"), sqlite_where=sa.text("state <> 'ended'"))
    op.create_table('lift_trips',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('driver_id', sa.String(length=40), nullable=False),
    sa.Column('vehicle_id', sa.String(length=40), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('from_name', sa.String(length=120), nullable=False),
    sa.Column('from_lat', sa.Float(), nullable=False),
    sa.Column('from_lng', sa.Float(), nullable=False),
    sa.Column('to_name', sa.String(length=120), nullable=False),
    sa.Column('to_lat', sa.Float(), nullable=False),
    sa.Column('to_lng', sa.Float(), nullable=False),
    sa.Column('line', sa.JSON(), nullable=False),
    sa.Column('km', sa.Integer(), nullable=False),
    sa.Column('leave_at', sa.BigInteger(), nullable=False),
    sa.Column('seats', sa.Integer(), nullable=False),
    sa.Column('free', sa.Integer(), nullable=False),
    sa.Column('per_km', sa.BigInteger(), nullable=False),
    sa.Column('parcels', sa.Boolean(), nullable=False),
    sa.Column('women', sa.Boolean(), nullable=False),
    sa.Column('state_code', sa.String(length=4), nullable=True),
    sa.Column('district', sa.String(length=90), nullable=True),
    sa.Column('lat0', sa.Float(), nullable=False),
    sa.Column('lat1', sa.Float(), nullable=False),
    sa.Column('lng0', sa.Float(), nullable=False),
    sa.Column('lng1', sa.Float(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('free >= 0 AND free <= seats', name='ck_lift_trips_free'),
    sa.ForeignKeyConstraint(['driver_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['vehicle_id'], ['lift_vehicles.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('driver_id', 'key', name='uq_lift_trips_once')
    )
    op.create_index(op.f('ix_lift_trips_driver_id'), 'lift_trips', ['driver_id'], unique=False)
    op.create_index('ix_lift_trips_open', 'lift_trips', ['leave_at'], unique=False, postgresql_where=sa.text("state = 'open'"))
    op.create_table('lift_orders',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('number', sa.String(length=20), nullable=False),
    sa.Column('person_id', sa.String(length=40), nullable=True),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('service', sa.String(length=8), nullable=False),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('state_at', sa.BigInteger(), nullable=False),
    sa.Column('driver_id', sa.String(length=40), nullable=True),
    sa.Column('vehicle_id', sa.String(length=40), nullable=True),
    sa.Column('trip_id', sa.String(length=40), nullable=True),
    sa.Column('seats', sa.Integer(), nullable=False),
    sa.Column('from_name', sa.String(length=120), nullable=False),
    sa.Column('from_lat', sa.Float(), nullable=True),
    sa.Column('from_lng', sa.Float(), nullable=True),
    sa.Column('to_name', sa.String(length=120), nullable=False),
    sa.Column('to_lat', sa.Float(), nullable=True),
    sa.Column('to_lng', sa.Float(), nullable=True),
    sa.Column('exact_enc', sa.Text(), nullable=True),
    sa.Column('km', sa.Integer(), nullable=False),
    sa.Column('far', sa.Boolean(), nullable=False),
    sa.Column('later_at', sa.BigInteger(), nullable=True),
    sa.Column('begin_at', sa.BigInteger(), nullable=False),
    sa.Column('end_at', sa.BigInteger(), nullable=False),
    sa.Column('offer', sa.BigInteger(), nullable=True),
    sa.Column('price', sa.BigInteger(), nullable=True),
    sa.Column('fee', sa.BigInteger(), nullable=True),
    sa.Column('fee_gst', sa.BigInteger(), nullable=True),
    sa.Column('driver_fee', sa.BigInteger(), nullable=True),
    sa.Column('pay_id', sa.String(length=40), nullable=True),
    sa.Column('women', sa.Boolean(), nullable=False),
    sa.Column('parcel', sa.JSON(), nullable=False),
    sa.Column('code_enc', sa.Text(), nullable=True),
    sa.Column('end_code_enc', sa.Text(), nullable=True),
    sa.Column('tries', sa.Integer(), nullable=False),
    sa.Column('until_at', sa.BigInteger(), nullable=True),
    sa.Column('live', sa.JSON(), nullable=True),
    sa.Column('steps', sa.JSON(), nullable=False),
    sa.Column('why', sa.String(length=300), nullable=False),
    sa.Column('state_code', sa.String(length=4), nullable=True),
    sa.Column('district', sa.String(length=90), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['driver_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['person_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['trip_id'], ['lift_trips.id'], ),
    sa.ForeignKeyConstraint(['vehicle_id'], ['lift_vehicles.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('number'),
    sa.UniqueConstraint('person_id', 'key', name='uq_lift_orders_once')
    )
    op.create_index('ix_lift_orders_driver', 'lift_orders', ['driver_id', 'state', 'begin_at'], unique=False)
    op.create_index('ix_lift_orders_person', 'lift_orders', ['person_id', 'at'], unique=False)
    op.create_index(op.f('ix_lift_orders_trip_id'), 'lift_orders', ['trip_id'], unique=False)
    op.create_index('ix_lift_orders_until', 'lift_orders', ['until_at'], unique=False, postgresql_where=sa.text('until_at IS NOT NULL'))
    op.create_table('lift_answers',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('order_id', sa.String(length=40), nullable=False),
    sa.Column('driver_id', sa.String(length=40), nullable=False),
    sa.Column('vehicle_id', sa.String(length=40), nullable=False),
    sa.Column('state', sa.String(length=6), nullable=False),
    sa.Column('price', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('answered_at', sa.BigInteger(), nullable=True),
    sa.ForeignKeyConstraint(['driver_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['order_id'], ['lift_orders.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['vehicle_id'], ['lift_vehicles.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('order_id', 'driver_id', name='uq_lift_answers_once')
    )
    op.create_index('ix_lift_answers_driver', 'lift_answers', ['driver_id', 'state', 'at'], unique=False)
    op.create_table('lift_fees',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('once', sa.String(length=80), nullable=False),
    sa.Column('kind', sa.String(length=8), nullable=False),
    sa.Column('who_id', sa.String(length=40), nullable=True),
    sa.Column('order_id', sa.String(length=40), nullable=True),
    sa.Column('vehicle_id', sa.String(length=40), nullable=True),
    sa.Column('amount', sa.BigInteger(), nullable=False),
    sa.Column('gst', sa.BigInteger(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('ref', sa.String(length=80), nullable=False),
    sa.Column('why', sa.String(length=300), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('state_at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('amount >= 0 AND gst >= 0', name='ck_lift_fees_amount'),
    sa.ForeignKeyConstraint(['order_id'], ['lift_orders.id'], ),
    sa.ForeignKeyConstraint(['vehicle_id'], ['lift_vehicles.id'], ),
    sa.ForeignKeyConstraint(['who_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('once')
    )
    op.create_index(op.f('ix_lift_fees_order_id'), 'lift_fees', ['order_id'], unique=False)
    op.create_index(op.f('ix_lift_fees_who_id'), 'lift_fees', ['who_id'], unique=False)
    op.create_table('lift_stars',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('order_id', sa.String(length=40), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=True),
    sa.Column('about_id', sa.String(length=40), nullable=False),
    sa.Column('stars', sa.Integer(), nullable=False),
    sa.Column('words', sa.String(length=500), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('stars BETWEEN 1 AND 5', name='ck_lift_stars'),
    sa.ForeignKeyConstraint(['about_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['by_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['order_id'], ['lift_orders.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('order_id', 'by_id', name='uq_lift_stars_once')
    )
    op.create_index(op.f('ix_lift_stars_about_id'), 'lift_stars', ['about_id'], unique=False)


def downgrade() -> None:
    op.drop_table("lift_stars")
    op.drop_table("lift_fees")
    op.drop_table("lift_answers")
    op.drop_table("lift_orders")
    op.drop_table("lift_trips")
    op.drop_table("lift_vehicles")
    op.drop_table("lift_tips")
