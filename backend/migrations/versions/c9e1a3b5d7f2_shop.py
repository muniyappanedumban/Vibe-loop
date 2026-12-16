"""The shop's tables (37 new ones; nothing existing changes). Made from app/models_shop.py and app/models_shop_drivers.py.

Revision ID: c9e1a3b5d7f2
Revises: b7d2f4a6c8e1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql  # noqa: F401

revision: str = "c9e1a3b5d7f2"
down_revision: Union[str, Sequence[str], None] = "b7d2f4a6c8e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('shop_fee_rules',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('rule', sa.JSON(), nullable=False),
    sa.Column('from_at', sa.BigInteger(), nullable=False),
    sa.Column('until_at', sa.BigInteger(), nullable=True),
    sa.Column('by_id', sa.String(length=40), nullable=False),
    sa.Column('ended_by', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shop_fee_rules_kind'), 'shop_fee_rules', ['kind'], unique=False)
    op.create_table('shop_kinds',
    sa.Column('id', sa.String(length=60), nullable=False),
    sa.Column('parent_id', sa.String(length=60), nullable=True),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('icon', sa.String(length=30), nullable=False),
    sa.Column('pos', sa.Integer(), nullable=False),
    sa.Column('gst_bps', sa.Integer(), nullable=True),
    sa.Column('asks', sa.JSON(), nullable=False),
    sa.Column('needs', sa.JSON(), nullable=False),
    sa.Column('checked_by', sa.String(length=8), nullable=True),
    sa.Column('closed', sa.Boolean(), nullable=False),
    sa.Column('brand_first', sa.Boolean(), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shop_kinds_parent_id'), 'shop_kinds', ['parent_id'], unique=False)
    op.create_table('shop_plans',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('side', sa.String(length=8), nullable=False),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('days', sa.Integer(), nullable=False),
    sa.Column('price', sa.BigInteger(), nullable=True),
    sa.Column('trial_days', sa.Integer(), nullable=False),
    sa.Column('what', sa.JSON(), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('pos', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('shop_addresses',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('label', sa.String(length=30), nullable=False),
    sa.Column('body', sa.Text(), nullable=False),
    sa.Column('pin', sa.String(length=6), nullable=False),
    sa.Column('town', sa.String(length=80), nullable=False),
    sa.Column('district', sa.String(length=90), nullable=False),
    sa.Column('state_code', sa.String(length=4), nullable=False),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lng', sa.Float(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shop_addresses_user_id'), 'shop_addresses', ['user_id'], unique=False)
    op.create_table('shop_carts',
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('address_id', sa.String(length=40), nullable=True),
    sa.Column('ways', sa.JSON(), nullable=False),
    sa.Column('offer', sa.String(length=40), nullable=True),
    sa.Column('use_points', sa.Boolean(), nullable=False),
    sa.Column('call_on_arrival', sa.Boolean(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('user_id')
    )
    op.create_table('shop_cases',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('about', sa.String(length=8), nullable=False),
    sa.Column('about_id', sa.String(length=40), nullable=False),
    sa.Column('person_id', sa.String(length=40), nullable=False),
    sa.Column('reason', sa.String(length=600), nullable=False),
    sa.Column('proof', sa.JSON(), nullable=False),
    sa.Column('penalty', sa.BigInteger(), nullable=True),
    sa.Column('answer', sa.String(length=2000), nullable=False),
    sa.Column('answer_by', sa.BigInteger(), nullable=True),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('decided_by', sa.String(length=40), nullable=True),
    sa.Column('decided_at', sa.BigInteger(), nullable=True),
    sa.Column('steps', sa.JSON(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['person_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shop_cases_about_id'), 'shop_cases', ['about_id'], unique=False)
    op.create_index(op.f('ix_shop_cases_person_id'), 'shop_cases', ['person_id'], unique=False)
    op.create_index(op.f('ix_shop_cases_state'), 'shop_cases', ['state'], unique=False)
    op.create_table('shop_drivers',
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('vehicle', sa.String(length=8), nullable=False),
    sa.Column('works', sa.JSON(), nullable=False),
    sa.Column('allowed', sa.JSON(), nullable=False),
    sa.Column('pin', sa.String(length=6), nullable=False),
    sa.Column('town', sa.String(length=80), nullable=False),
    sa.Column('state_code', sa.String(length=4), nullable=True),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lng', sa.Float(), nullable=True),
    sa.Column('km', sa.Integer(), nullable=False),
    sa.Column('helper_enc', sa.Text(), nullable=True),
    sa.Column('store_id', sa.String(length=40), nullable=True),
    sa.Column('on_since', sa.BigInteger(), nullable=True),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('sent_at', sa.BigInteger(), nullable=True),
    sa.Column('decided_at', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id')
    )
    op.create_index('ix_shop_drivers_on', 'shop_drivers', ['pin'], unique=False, postgresql_where=sa.text('on_since IS NOT NULL'))
    op.create_index('ix_shop_drivers_state_sent', 'shop_drivers', ['state', 'sent_at'], unique=False)
    op.create_index(op.f('ix_shop_drivers_store_id'), 'shop_drivers', ['store_id'], unique=False)
    op.create_table('shop_jobs',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('order_ref', sa.String(length=60), nullable=False),
    sa.Column('work', sa.String(length=10), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=True),
    sa.Column('sender_id', sa.String(length=40), nullable=True),
    sa.Column('buyer_id', sa.String(length=40), nullable=True),
    sa.Column('driver_id', sa.String(length=40), nullable=True),
    sa.Column('state', sa.String(length=12), nullable=False),
    sa.Column('own_only', sa.Boolean(), nullable=False),
    sa.Column('vehicle', sa.String(length=8), nullable=True),
    sa.Column('from_name', sa.String(length=120), nullable=False),
    sa.Column('from_addr', sa.String(length=300), nullable=False),
    sa.Column('from_pin', sa.String(length=6), nullable=False),
    sa.Column('from_lat', sa.Float(), nullable=True),
    sa.Column('from_lng', sa.Float(), nullable=True),
    sa.Column('to_area', sa.String(length=120), nullable=False),
    sa.Column('to_enc', sa.Text(), nullable=True),
    sa.Column('to_lat', sa.Float(), nullable=True),
    sa.Column('to_lng', sa.Float(), nullable=True),
    sa.Column('packets', sa.Integer(), nullable=False),
    sa.Column('cash_paise', sa.BigInteger(), nullable=False),
    sa.Column('cash_taken', sa.BigInteger(), nullable=True),
    sa.Column('pay_paise', sa.BigInteger(), nullable=True),
    sa.Column('code_enc', sa.Text(), nullable=True),
    sa.Column('tries', sa.Integer(), nullable=False),
    sa.Column('due_at', sa.BigInteger(), nullable=True),
    sa.Column('live', sa.JSON(), nullable=True),
    sa.Column('home', sa.JSON(), nullable=True),
    sa.Column('steps', sa.JSON(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('over_at', sa.BigInteger(), nullable=True),
    sa.ForeignKeyConstraint(['buyer_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['driver_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['sender_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('order_ref')
    )
    op.create_index(op.f('ix_shop_jobs_buyer_id'), 'shop_jobs', ['buyer_id'], unique=False)
    op.create_index(op.f('ix_shop_jobs_driver_id'), 'shop_jobs', ['driver_id'], unique=False)
    op.create_index('ix_shop_jobs_driver_over', 'shop_jobs', ['driver_id', 'over_at'], unique=False)
    op.create_index('ix_shop_jobs_open', 'shop_jobs', ['work', 'at'], unique=False, postgresql_where=sa.text("state = 'open'"))
    op.create_index(op.f('ix_shop_jobs_sender_id'), 'shop_jobs', ['sender_id'], unique=False)
    op.create_index(op.f('ix_shop_jobs_store_id'), 'shop_jobs', ['store_id'], unique=False)
    op.create_table('shop_orders',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('number', sa.String(length=20), nullable=False),
    sa.Column('buyer_id', sa.String(length=40), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('way', sa.String(length=8), nullable=False),
    sa.Column('total', sa.BigInteger(), nullable=True),
    sa.Column('costs', sa.JSON(), nullable=False),
    sa.Column('pay_way', sa.String(length=12), nullable=False),
    sa.Column('pay_state', sa.String(length=10), nullable=False),
    sa.Column('pay_order_id', sa.String(length=40), nullable=True),
    sa.Column('address', sa.Text(), nullable=True),
    sa.Column('place', sa.JSON(), nullable=False),
    sa.Column('call_on_arrival', sa.Boolean(), nullable=False),
    sa.Column('later_at', sa.BigInteger(), nullable=True),
    sa.Column('repeat_id', sa.String(length=40), nullable=True),
    sa.Column('url', sa.String(length=600), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['buyer_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('buyer_id', 'key', name='uq_shop_orders_once'),
    sa.UniqueConstraint('number')
    )
    op.create_index('ix_shop_orders_buyer', 'shop_orders', ['buyer_id', 'at'], unique=False)
    op.create_index(op.f('ix_shop_orders_pay_order_id'), 'shop_orders', ['pay_order_id'], unique=False)
    op.create_table('shop_plan_uses',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('owner_id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=True),
    sa.Column('plan_id', sa.String(length=40), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('from_at', sa.BigInteger(), nullable=False),
    sa.Column('until_at', sa.BigInteger(), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('pay_order_id', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['plan_id'], ['shop_plans.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('owner_id', 'key', name='uq_shop_plan_use_once')
    )
    op.create_index(op.f('ix_shop_plan_uses_store_id'), 'shop_plan_uses', ['store_id'], unique=False)
    op.create_index(op.f('ix_shop_plan_uses_until_at'), 'shop_plan_uses', ['until_at'], unique=False)
    op.create_table('shop_point_lines',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('points', sa.Integer(), nullable=False),
    sa.Column('key', sa.String(length=120), nullable=False),
    sa.Column('ends_at', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'key', name='uq_shop_points_once')
    )
    op.create_table('shop_repeats',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('lines', sa.JSON(), nullable=False),
    sa.Column('every', sa.String(length=5), nullable=False),
    sa.Column('days', sa.JSON(), nullable=False),
    sa.Column('minute', sa.Integer(), nullable=False),
    sa.Column('address_id', sa.String(length=40), nullable=True),
    sa.Column('service', sa.String(length=10), nullable=False),
    sa.Column('next_at', sa.BigInteger(), nullable=True),
    sa.Column('state', sa.String(length=6), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_shop_repeats_next', 'shop_repeats', ['next_at'], unique=False, postgresql_where=sa.text("state = 'on'"))
    op.create_index(op.f('ix_shop_repeats_user_id'), 'shop_repeats', ['user_id'], unique=False)
    op.create_table('shop_stores',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('owner_id', sa.String(length=40), nullable=False),
    sa.Column('advertiser_id', sa.String(length=40), nullable=True),
    sa.Column('parent_id', sa.String(length=40), nullable=True),
    sa.Column('brand_id', sa.String(length=40), nullable=True),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('kind', sa.String(length=40), nullable=False),
    sa.Column('about', sa.String(length=600), nullable=False),
    sa.Column('logo', sa.String(length=200), nullable=True),
    sa.Column('banner', sa.String(length=200), nullable=True),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.Column('address', sa.String(length=300), nullable=False),
    sa.Column('pin', sa.String(length=6), nullable=False),
    sa.Column('town', sa.String(length=80), nullable=False),
    sa.Column('district', sa.String(length=90), nullable=False),
    sa.Column('state_code', sa.String(length=4), nullable=False),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lng', sa.Float(), nullable=True),
    sa.Column('hours', sa.JSON(), nullable=False),
    sa.Column('paused_until', sa.BigInteger(), nullable=True),
    sa.Column('services', sa.JSON(), nullable=False),
    sa.Column('order_ways', sa.JSON(), nullable=False),
    sa.Column('site_url', sa.String(length=300), nullable=True),
    sa.Column('app_url', sa.String(length=300), nullable=True),
    sa.Column('quick_km', sa.Integer(), nullable=True),
    sa.Column('self_delivery', sa.Boolean(), nullable=False),
    sa.Column('settings', sa.JSON(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('sent_at', sa.BigInteger(), nullable=True),
    sa.Column('decided_at', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shop_stores_advertiser_id'), 'shop_stores', ['advertiser_id'], unique=False)
    op.create_index('ix_shop_stores_open_place', 'shop_stores', ['lat', 'lng'], unique=False, postgresql_where=sa.text("state = 'open'"))
    op.create_index(op.f('ix_shop_stores_owner_id'), 'shop_stores', ['owner_id'], unique=False)
    op.create_index(op.f('ix_shop_stores_parent_id'), 'shop_stores', ['parent_id'], unique=False)
    op.create_index(op.f('ix_shop_stores_state'), 'shop_stores', ['state'], unique=False)
    op.create_index('ix_shop_stores_where', 'shop_stores', ['state_code', 'district'], unique=False)
    op.create_table('shop_wallet_lines',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('owner_id', sa.String(length=40), nullable=False),
    sa.Column('side', sa.String(length=8), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('amount', sa.BigInteger(), nullable=False),
    sa.Column('key', sa.String(length=120), nullable=False),
    sa.Column('why', sa.String(length=300), nullable=False),
    sa.Column('by', sa.String(length=40), nullable=False),
    sa.Column('ref', sa.String(length=60), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('owner_id', 'key', name='uq_shop_wallet_once')
    )
    op.create_index('ix_shop_wallet_owner', 'shop_wallet_lines', ['owner_id', 'at'], unique=False)
    op.create_table('shop_banners',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('slot_id', sa.String(length=40), nullable=False),
    sa.Column('kind_id', sa.String(length=40), nullable=True),
    sa.Column('words', sa.JSON(), nullable=False),
    sa.Column('area', sa.String(length=90), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=True),
    sa.Column('person_id', sa.String(length=40), nullable=False),
    sa.Column('from_at', sa.BigInteger(), nullable=False),
    sa.Column('until_at', sa.BigInteger(), nullable=False),
    sa.Column('unit', sa.String(length=6), nullable=False),
    sa.Column('creative', sa.JSON(), nullable=False),
    sa.Column('change', sa.JSON(), nullable=True),
    sa.Column('quote', sa.JSON(), nullable=False),
    sa.Column('price', sa.BigInteger(), nullable=True),
    sa.Column('in_plan', sa.Boolean(), nullable=False),
    sa.Column('pay_state', sa.String(length=10), nullable=False),
    sa.Column('pay_order_id', sa.String(length=40), nullable=True),
    sa.Column('paid_at', sa.BigInteger(), nullable=True),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('promotion_id', sa.String(length=40), nullable=True),
    sa.Column('decided_by', sa.String(length=40), nullable=True),
    sa.Column('decided_at', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['person_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('person_id', 'key', name='uq_shop_banner_once')
    )
    op.create_index(op.f('ix_shop_banners_person_id'), 'shop_banners', ['person_id'], unique=False)
    op.create_index('ix_shop_banners_slot', 'shop_banners', ['slot_id', 'until_at'], unique=False, postgresql_where=sa.text("state IN ('waiting', 'approved')"))
    op.create_index('ix_shop_banners_store', 'shop_banners', ['store_id', 'at'], unique=False)
    op.create_table('shop_bookings',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=True),
    sa.Column('product_id', sa.String(length=40), nullable=True),
    sa.Column('staff_id', sa.String(length=40), nullable=True),
    sa.Column('what', sa.String(length=120), nullable=False),
    sa.Column('from_at', sa.BigInteger(), nullable=False),
    sa.Column('until_at', sa.BigInteger(), nullable=True),
    sa.Column('people', sa.Integer(), nullable=False),
    sa.Column('code', sa.Text(), nullable=True),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('state_at', sa.BigInteger(), nullable=False),
    sa.Column('why', sa.String(length=300), nullable=True),
    sa.Column('note', sa.String(length=300), nullable=False),
    sa.Column('data', sa.JSON(), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'key', name='uq_shop_booking_once')
    )
    op.create_index('ix_shop_bookings_clock', 'shop_bookings', ['state', 'from_at'], unique=False)
    op.create_index('ix_shop_bookings_when', 'shop_bookings', ['store_id', 'from_at'], unique=False)
    op.create_table('shop_cart_lines',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('product_id', sa.String(length=40), nullable=False),
    sa.Column('variant_id', sa.String(length=40), nullable=False),
    sa.Column('qty', sa.Integer(), nullable=False),
    sa.Column('price_seen', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['store_products.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'product_id', 'variant_id', name='uq_shop_cart_line')
    )
    op.create_table('shop_cash_lines',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('amount', sa.BigInteger(), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('note', sa.String(length=200), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('store_id', 'key', name='uq_shop_cash_once')
    )
    op.create_index('ix_shop_cash_store', 'shop_cash_lines', ['store_id', 'at'], unique=False)
    op.create_table('shop_items',
    sa.Column('product_id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('kind_id', sa.String(length=60), nullable=True),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.Column('brand', sa.String(length=60), nullable=False),
    sa.Column('sku', sa.String(length=60), nullable=False),
    sa.Column('barcode', sa.String(length=20), nullable=False),
    sa.Column('was', sa.BigInteger(), nullable=True),
    sa.Column('gst_bps', sa.Integer(), nullable=True),
    sa.Column('gst_included', sa.Boolean(), nullable=False),
    sa.Column('hsn', sa.String(length=10), nullable=False),
    sa.Column('grams', sa.Integer(), nullable=True),
    sa.Column('unit', sa.String(length=30), nullable=False),
    sa.Column('pictures', sa.JSON(), nullable=False),
    sa.Column('videos', sa.JSON(), nullable=False),
    sa.Column('details', sa.JSON(), nullable=False),
    sa.Column('services', sa.JSON(), nullable=True),
    sa.Column('order_ways', sa.JSON(), nullable=True),
    sa.Column('url', sa.String(length=600), nullable=True),
    sa.Column('source_host', sa.String(length=120), nullable=False),
    sa.Column('url_seen_at', sa.BigInteger(), nullable=True),
    sa.Column('return_days', sa.Integer(), nullable=True),
    sa.Column('no_return', sa.Boolean(), nullable=False),
    sa.Column('age18', sa.Boolean(), nullable=False),
    sa.Column('combo', sa.JSON(), nullable=False),
    sa.Column('bulk', sa.JSON(), nullable=False),
    sa.Column('most_per_order', sa.Integer(), nullable=True),
    sa.Column('offered_later', sa.Boolean(), nullable=False),
    sa.Column('find', sa.Text(), nullable=False),
    sa.Column('sold', sa.Integer(), nullable=False),
    sa.Column('stars_sum', sa.Integer(), nullable=False),
    sa.Column('stars_n', sa.Integer(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('updated_at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['kind_id'], ['shop_kinds.id'], ),
    sa.ForeignKeyConstraint(['product_id'], ['store_products.id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('product_id')
    )
    op.create_index('ix_shop_items_barcode', 'shop_items', ['barcode'], unique=False, postgresql_where=sa.text("barcode <> ''"))
    op.create_index(op.f('ix_shop_items_kind_id'), 'shop_items', ['kind_id'], unique=False)
    op.create_index('ix_shop_items_live_kind', 'shop_items', ['kind_id', 'at'], unique=False, postgresql_where=sa.text("state = 'live'"))
    op.create_index(op.f('ix_shop_items_store_id'), 'shop_items', ['store_id'], unique=False)
    op.create_index('ix_shop_items_store_state', 'shop_items', ['store_id', 'state', 'at'], unique=False)
    op.create_table('shop_offers',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=True),
    sa.Column('code', sa.String(length=24), nullable=True),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('text', sa.String(length=300), nullable=False),
    sa.Column('rule', sa.JSON(), nullable=False),
    sa.Column('from_at', sa.BigInteger(), nullable=False),
    sa.Column('until_at', sa.BigInteger(), nullable=True),
    sa.Column('most_uses', sa.Integer(), nullable=True),
    sa.Column('used', sa.Integer(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.create_index(op.f('ix_shop_offers_store_id'), 'shop_offers', ['store_id'], unique=False)
    op.create_table('shop_order_parts',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('order_id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('seller_id', sa.String(length=40), nullable=False),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('state_at', sa.BigInteger(), nullable=False),
    sa.Column('service', sa.String(length=10), nullable=False),
    sa.Column('reach', sa.String(length=60), nullable=False),
    sa.Column('total', sa.BigInteger(), nullable=True),
    sa.Column('quote', sa.JSON(), nullable=False),
    sa.Column('steps', sa.JSON(), nullable=False),
    sa.Column('answer_by', sa.BigInteger(), nullable=True),
    sa.Column('report_days', sa.Integer(), nullable=True),
    sa.Column('collect_code', sa.Text(), nullable=True),
    sa.Column('door_code', sa.Text(), nullable=True),
    sa.Column('code_tries', sa.Integer(), nullable=False),
    sa.Column('bill_no', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['order_id'], ['shop_orders.id'], ),
    sa.ForeignKeyConstraint(['seller_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('order_id', 'store_id', name='uq_shop_part_once')
    )
    op.create_index(op.f('ix_shop_order_parts_order_id'), 'shop_order_parts', ['order_id'], unique=False)
    op.create_index(op.f('ix_shop_order_parts_seller_id'), 'shop_order_parts', ['seller_id'], unique=False)
    op.create_index('ix_shop_parts_answer', 'shop_order_parts', ['answer_by'], unique=False, postgresql_where=sa.text("state = 'placed'"))
    op.create_index('ix_shop_parts_store', 'shop_order_parts', ['store_id', 'state', 'at'], unique=False)
    op.create_table('shop_own_links',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('app', sa.String(length=40), nullable=False),
    sa.Column('wanted', sa.Boolean(), nullable=False),
    sa.Column('tell', sa.Boolean(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('ask_enc', sa.Text(), nullable=True),
    sa.Column('ask_until', sa.BigInteger(), nullable=True),
    sa.Column('token_enc', sa.Text(), nullable=True),
    sa.Column('person_hash', sa.String(length=64), nullable=True),
    sa.Column('roles', sa.JSON(), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=True),
    sa.Column('joined_at', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('app', 'person_hash', name='uq_shop_own_link_person'),
    sa.UniqueConstraint('user_id', 'app', name='uq_shop_own_link_once')
    )
    op.create_index('ix_shop_own_links_tell', 'shop_own_links', ['app', 'id'], unique=False, postgresql_where=sa.text('tell'))
    op.create_table('shop_prices',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('product_id', sa.String(length=40), nullable=False),
    sa.Column('variant_id', sa.String(length=40), nullable=False),
    sa.Column('price', sa.BigInteger(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['store_products.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_shop_prices_product', 'shop_prices', ['product_id', 'variant_id', 'at'], unique=False)
    op.create_table('shop_prints',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('part_id', sa.String(length=40), nullable=True),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=True),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('job', sa.String(length=8), nullable=False),
    sa.Column('files', sa.JSON(), nullable=False),
    sa.Column('lines', sa.JSON(), nullable=False),
    sa.Column('total', sa.BigInteger(), nullable=True),
    sa.Column('paper', sa.String(length=20), nullable=False),
    sa.Column('binding', sa.String(length=20), nullable=True),
    sa.Column('cover', sa.Boolean(), nullable=False),
    sa.Column('note', sa.String(length=300), nullable=False),
    sa.Column('code', sa.Text(), nullable=True),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('state_at', sa.BigInteger(), nullable=False),
    sa.Column('why', sa.String(length=300), nullable=True),
    sa.Column('ticket_hash', sa.String(length=80), nullable=True),
    sa.Column('ticket_until', sa.BigInteger(), nullable=True),
    sa.Column('opened', sa.Integer(), nullable=False),
    sa.Column('data', sa.JSON(), nullable=False),
    sa.Column('gone_at', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'key', name='uq_shop_print_once')
    )
    op.create_index(op.f('ix_shop_prints_part_id'), 'shop_prints', ['part_id'], unique=False)
    op.create_index(op.f('ix_shop_prints_store_id'), 'shop_prints', ['store_id'], unique=False)
    op.create_table('shop_review_more',
    sa.Column('review_id', sa.String(length=40), nullable=False),
    sa.Column('line_id', sa.String(length=40), nullable=True),
    sa.Column('kind', sa.String(length=5), nullable=False),
    sa.Column('media', sa.JSON(), nullable=False),
    sa.Column('gifted', sa.Boolean(), nullable=False),
    sa.Column('answer', sa.JSON(), nullable=True),
    sa.ForeignKeyConstraint(['review_id'], ['reviews.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('review_id'),
    sa.UniqueConstraint('line_id')
    )
    op.create_table('shop_staff',
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('role', sa.String(length=12), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('store_id', 'user_id')
    )
    op.create_index(op.f('ix_shop_staff_user_id'), 'shop_staff', ['user_id'], unique=False)
    op.create_table('shop_stock',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('product_id', sa.String(length=40), nullable=False),
    sa.Column('variant_id', sa.String(length=40), nullable=False),
    sa.Column('on_hand', sa.Integer(), nullable=False),
    sa.Column('held', sa.Integer(), nullable=False),
    sa.Column('damaged', sa.Integer(), nullable=False),
    sa.Column('low_at', sa.Integer(), nullable=True),
    sa.CheckConstraint('held >= 0 AND on_hand >= held AND damaged >= 0', name='ck_shop_stock_enough'),
    sa.ForeignKeyConstraint(['product_id'], ['store_products.id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('product_id', 'variant_id', 'store_id', name='uq_shop_stock_one')
    )
    op.create_index(op.f('ix_shop_stock_store_id'), 'shop_stock', ['store_id'], unique=False)
    op.create_table('shop_tells',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('product_id', sa.String(length=40), nullable=False),
    sa.Column('variant_id', sa.String(length=40), nullable=False),
    sa.Column('until', sa.BigInteger(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'store_id', 'product_id', 'variant_id', name='uq_shop_tell_once')
    )
    op.create_index(op.f('ix_shop_tells_store_id'), 'shop_tells', ['store_id'], unique=False)
    op.create_index(op.f('ix_shop_tells_until'), 'shop_tells', ['until'], unique=False)
    op.create_table('shop_variants',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('product_id', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('options', sa.JSON(), nullable=False),
    sa.Column('sku', sa.String(length=60), nullable=False),
    sa.Column('barcode', sa.String(length=20), nullable=False),
    sa.Column('price', sa.BigInteger(), nullable=True),
    sa.Column('was', sa.BigInteger(), nullable=True),
    sa.Column('picture', sa.String(length=200), nullable=True),
    sa.Column('pos', sa.Integer(), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['store_products.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shop_variants_product_id'), 'shop_variants', ['product_id'], unique=False)
    op.create_table('shop_wishes',
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('product_id', sa.String(length=40), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['store_products.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('user_id', 'product_id')
    )
    op.create_table('shop_holds',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('stock_id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('qty', sa.Integer(), nullable=False),
    sa.Column('until', sa.BigInteger(), nullable=False),
    sa.Column('state', sa.String(length=6), nullable=False),
    sa.ForeignKeyConstraint(['stock_id'], ['shop_stock.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('key', 'stock_id', name='uq_shop_holds_once')
    )
    op.create_index('ix_shop_holds_until', 'shop_holds', ['until'], unique=False, postgresql_where=sa.text("state = 'held'"))
    op.create_index(op.f('ix_shop_holds_user_id'), 'shop_holds', ['user_id'], unique=False)
    op.create_table('shop_order_lines',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('part_id', sa.String(length=40), nullable=False),
    sa.Column('product_id', sa.String(length=40), nullable=False),
    sa.Column('variant_id', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('variant', sa.String(length=60), nullable=False),
    sa.Column('picture', sa.String(length=200), nullable=True),
    sa.Column('qty', sa.Integer(), nullable=False),
    sa.Column('price', sa.BigInteger(), nullable=False),
    sa.Column('was', sa.BigInteger(), nullable=True),
    sa.Column('gst_bps', sa.Integer(), nullable=True),
    sa.Column('no_return', sa.Boolean(), nullable=False),
    sa.Column('combo', sa.JSON(), nullable=False),
    sa.Column('review_id', sa.String(length=40), nullable=True),
    sa.ForeignKeyConstraint(['part_id'], ['shop_order_parts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shop_order_lines_part_id'), 'shop_order_lines', ['part_id'], unique=False)
    op.create_index(op.f('ix_shop_order_lines_product_id'), 'shop_order_lines', ['product_id'], unique=False)
    op.create_table('shop_own_jobs',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('link_id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=True),
    sa.Column('app', sa.String(length=40), nullable=False),
    sa.Column('ref', sa.String(length=80), nullable=False),
    sa.Column('side', sa.String(length=8), nullable=False),
    sa.Column('kind', sa.String(length=8), nullable=False),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('asking', sa.String(length=10), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('total', sa.BigInteger(), nullable=True),
    sa.Column('body', sa.Text(), nullable=True),
    sa.Column('answer_by', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('updated_at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['link_id'], ['shop_own_links.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('link_id', 'side', 'ref', name='uq_shop_own_job_once')
    )
    op.create_index('ix_shop_own_jobs_person', 'shop_own_jobs', ['user_id', 'side', 'state', 'at'], unique=False)
    op.create_index('ix_shop_own_jobs_store', 'shop_own_jobs', ['store_id', 'state', 'at'], unique=False)
    op.create_table('shop_problems',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('part_id', sa.String(length=40), nullable=False),
    sa.Column('line_id', sa.String(length=40), nullable=True),
    sa.Column('buyer_id', sa.String(length=40), nullable=False),
    sa.Column('what', sa.String(length=10), nullable=False),
    sa.Column('text', sa.String(length=1000), nullable=False),
    sa.Column('media', sa.JSON(), nullable=False),
    sa.Column('want', sa.String(length=6), nullable=False),
    sa.Column('state', sa.String(length=14), nullable=False),
    sa.Column('ticket_id', sa.String(length=40), nullable=True),
    sa.Column('answer', sa.String(length=1000), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['buyer_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['part_id'], ['shop_order_parts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shop_problems_buyer_id'), 'shop_problems', ['buyer_id'], unique=False)
    op.create_index(op.f('ix_shop_problems_part_id'), 'shop_problems', ['part_id'], unique=False)
    op.create_table('shop_proofs',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('part_id', sa.String(length=40), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=True),
    sa.Column('step', sa.String(length=10), nullable=False),
    sa.Column('media_url', sa.String(length=200), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('gone_at', sa.BigInteger(), nullable=True),
    sa.ForeignKeyConstraint(['by_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['part_id'], ['shop_order_parts.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shop_proofs_by_id'), 'shop_proofs', ['by_id'], unique=False)
    op.create_index(op.f('ix_shop_proofs_part_id'), 'shop_proofs', ['part_id'], unique=False)
    op.create_table('shop_settlements',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('part_id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('sums', sa.JSON(), nullable=False),
    sa.Column('amount', sa.BigInteger(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('ref', sa.String(length=80), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['part_id'], ['shop_order_parts.id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('part_id')
    )
    op.create_index(op.f('ix_shop_settlements_state'), 'shop_settlements', ['state'], unique=False)
    op.create_index(op.f('ix_shop_settlements_store_id'), 'shop_settlements', ['store_id'], unique=False)
    op.create_table('shop_stock_moves',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('stock_id', sa.String(length=40), nullable=False),
    sa.Column('key', sa.String(length=120), nullable=False),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('qty', sa.Integer(), nullable=False),
    sa.Column('ref', sa.String(length=60), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=False),
    sa.Column('note', sa.String(length=200), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['stock_id'], ['shop_stock.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('key')
    )
    op.create_index('ix_shop_stock_moves_stock', 'shop_stock_moves', ['stock_id', 'at'], unique=False)
    op.execute("DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm') THEN CREATE INDEX IF NOT EXISTS ix_shop_items_find_trgm ON shop_items USING gin (find gin_trgm_ops); END IF; END $$;")


def downgrade() -> None:
    op.drop_table("shop_stock_moves")
    op.drop_table("shop_settlements")
    op.drop_table("shop_proofs")
    op.drop_table("shop_problems")
    op.drop_table("shop_own_jobs")
    op.drop_table("shop_order_lines")
    op.drop_table("shop_holds")
    op.drop_table("shop_wishes")
    op.drop_table("shop_variants")
    op.drop_table("shop_tells")
    op.drop_table("shop_stock")
    op.drop_table("shop_staff")
    op.drop_table("shop_review_more")
    op.drop_table("shop_prints")
    op.drop_table("shop_prices")
    op.drop_table("shop_own_links")
    op.drop_table("shop_order_parts")
    op.drop_table("shop_offers")
    op.drop_table("shop_items")
    op.drop_table("shop_cash_lines")
    op.drop_table("shop_cart_lines")
    op.drop_table("shop_bookings")
    op.drop_table("shop_banners")
    op.drop_table("shop_wallet_lines")
    op.drop_table("shop_stores")
    op.drop_table("shop_repeats")
    op.drop_table("shop_point_lines")
    op.drop_table("shop_plan_uses")
    op.drop_table("shop_orders")
    op.drop_table("shop_jobs")
    op.drop_table("shop_drivers")
    op.drop_table("shop_cases")
    op.drop_table("shop_carts")
    op.drop_table("shop_addresses")
    op.drop_table("shop_plans")
    op.drop_table("shop_kinds")
    op.drop_table("shop_fee_rules")
