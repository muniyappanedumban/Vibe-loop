"""Restaurants, bookings, suppliers and agreements (LoopVib15, 27 Dec): new tables, and six columns that may stay empty. Nothing that exists changes. Made from app/models_food.py.

Revision ID: c6e8a0b2d4f7
Revises: b5d7f9a1c3e6
"""
from alembic import op
import sqlalchemy as sa

revision = "c6e8a0b2d4f7"
down_revision = "b5d7f9a1c3e6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('agreements',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=12), nullable=False),
    sa.Column('party', sa.String(length=10), nullable=False),
    sa.Column('party_id', sa.String(length=40), nullable=True),
    sa.Column('person_id', sa.String(length=40), nullable=True),
    sa.Column('area', sa.String(length=90), nullable=False),
    sa.Column('title', sa.String(length=120), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('before_id', sa.String(length=40), nullable=True),
    sa.Column('words', sa.Text(), nullable=False),
    sa.Column('file_id', sa.String(length=200), nullable=True),
    sa.Column('print_hash', sa.String(length=64), nullable=False),
    sa.Column('from_at', sa.BigInteger(), nullable=True),
    sa.Column('until_at', sa.BigInteger(), nullable=True),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('state_at', sa.BigInteger(), nullable=False),
    sa.Column('made_by', sa.String(length=40), nullable=True),
    sa.Column('approved_by', sa.String(length=40), nullable=True),
    sa.Column('approved_at', sa.BigInteger(), nullable=True),
    sa.Column('accepted_by', sa.String(length=40), nullable=True),
    sa.Column('accepted_at', sa.BigInteger(), nullable=True),
    sa.Column('told_at', sa.BigInteger(), nullable=True),
    sa.Column('steps', sa.JSON(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['accepted_by'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['approved_by'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['made_by'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['person_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_agreements_accepted_by'), 'agreements', ['accepted_by'], unique=False)
    op.create_index(op.f('ix_agreements_approved_by'), 'agreements', ['approved_by'], unique=False)
    op.create_index(op.f('ix_agreements_made_by'), 'agreements', ['made_by'], unique=False)
    op.create_index('ix_agreements_party', 'agreements', ['party', 'party_id', 'at'], unique=False)
    op.create_index(op.f('ix_agreements_person_id'), 'agreements', ['person_id'], unique=False)
    op.create_index('ix_agreements_until', 'agreements', ['until_at'], unique=False, postgresql_where=sa.text("state = 'accepted'"))
    op.create_table('brought',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=True),
    sa.Column('user_id', sa.String(length=40), nullable=True),
    sa.Column('code', sa.String(length=24), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('state_at', sa.BigInteger(), nullable=False),
    sa.Column('why', sa.String(length=200), nullable=False),
    sa.Column('data', sa.JSON(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['by_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id')
    )
    op.create_index(op.f('ix_brought_by_id'), 'brought', ['by_id'], unique=False)
    op.create_table('pantry_items',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('unit', sa.String(length=12), nullable=False),
    sa.Column('qty', sa.BigInteger(), nullable=False),
    sa.Column('low', sa.BigInteger(), nullable=True),
    sa.Column('price', sa.BigInteger(), nullable=True),
    sa.Column('supplier_id', sa.String(length=40), nullable=True),
    sa.Column('counted_at', sa.BigInteger(), nullable=True),
    sa.Column('told_at', sa.BigInteger(), nullable=True),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_pantry_items_store_id'), 'pantry_items', ['store_id'], unique=False)
    op.create_index('uq_pantry_items_name', 'pantry_items', ['store_id', sa.literal_column('lower(name)')], unique=True, postgresql_where=sa.text("state = 'on'"))
    op.create_table('special_days',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=True),
    sa.Column('area', sa.String(length=90), nullable=False),
    sa.Column('services', sa.JSON(), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('from_day', sa.Date(), nullable=False),
    sa.Column('to_day', sa.Date(), nullable=False),
    sa.Column('closed', sa.Boolean(), nullable=False),
    sa.Column('hours', sa.JSON(), nullable=False),
    sa.Column('data', sa.JSON(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('to_day >= from_day', name='ck_special_days_order'),
    sa.ForeignKeyConstraint(['by_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_special_days_by_id'), 'special_days', ['by_id'], unique=False)
    op.create_index(op.f('ix_special_days_store_id'), 'special_days', ['store_id'], unique=False)
    op.create_index('ix_special_days_when', 'special_days', ['to_day', 'from_day'], unique=False, postgresql_where=sa.text("state = 'on'"))
    op.create_table('store_suppliers',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('person', sa.String(length=80), nullable=False),
    sa.Column('phone_enc', sa.Text(), nullable=True),
    sa.Column('email_enc', sa.Text(), nullable=True),
    sa.Column('gstin', sa.String(length=15), nullable=False),
    sa.Column('sells', sa.JSON(), nullable=False),
    sa.Column('note', sa.String(length=300), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_store_suppliers_store_id'), 'store_suppliers', ['store_id'], unique=False)
    op.create_table('store_tables',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('floor', sa.String(length=40), nullable=False),
    sa.Column('area', sa.String(length=40), nullable=False),
    sa.Column('no', sa.String(length=12), nullable=False),
    sa.Column('seats', sa.Integer(), nullable=False),
    sa.Column('least', sa.Integer(), nullable=False),
    sa.Column('marks', sa.JSON(), nullable=False),
    sa.Column('joins', sa.JSON(), nullable=False),
    sa.Column('x', sa.Integer(), nullable=False),
    sa.Column('y', sa.Integer(), nullable=False),
    sa.Column('w', sa.Integer(), nullable=False),
    sa.Column('h', sa.Integer(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('until', sa.BigInteger(), nullable=True),
    sa.Column('why', sa.String(length=200), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('seats > 0 AND least > 0 AND least <= seats', name='ck_store_tables_seats'),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_store_tables_store_id'), 'store_tables', ['store_id'], unique=False)
    op.create_index('uq_store_tables_no', 'store_tables', ['store_id', 'no'], unique=True, postgresql_where=sa.text("state <> 'gone'"))
    op.create_table('store_waits',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=True),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('people', sa.Integer(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('state_at', sa.BigInteger(), nullable=False),
    sa.Column('offer_until', sa.BigInteger(), nullable=True),
    sa.Column('table_id', sa.String(length=40), nullable=True),
    sa.Column('note', sa.String(length=200), nullable=False),
    sa.Column('data', sa.JSON(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('people > 0', name='ck_store_waits_people'),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('store_id', 'key', name='uq_store_waits_once')
    )
    op.create_index('ix_store_waits_offer', 'store_waits', ['offer_until'], unique=False, postgresql_where=sa.text("state = 'offered'"))
    op.create_index('ix_store_waits_open', 'store_waits', ['store_id', 'at'], unique=False, postgresql_where=sa.text("state IN ('waiting', 'offered')"))
    op.create_index(op.f('ix_store_waits_user_id'), 'store_waits', ['user_id'], unique=False)
    op.create_table('pantry_moves',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('item_id', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=8), nullable=False),
    sa.Column('qty', sa.BigInteger(), nullable=False),
    sa.Column('left', sa.BigInteger(), nullable=False),
    sa.Column('cost', sa.BigInteger(), nullable=True),
    sa.Column('why', sa.String(length=120), nullable=False),
    sa.Column('ends_on', sa.Date(), nullable=True),
    sa.Column('ref', sa.String(length=60), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['by_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['item_id'], ['pantry_items.id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('store_id', 'key', name='uq_pantry_moves_once')
    )
    op.create_index(op.f('ix_pantry_moves_by_id'), 'pantry_moves', ['by_id'], unique=False)
    op.create_index('ix_pantry_moves_ends', 'pantry_moves', ['ends_on'], unique=False, postgresql_where=sa.text('ends_on IS NOT NULL'))
    op.create_index('ix_pantry_moves_item', 'pantry_moves', ['item_id', 'at'], unique=False)
    op.create_index(op.f('ix_pantry_moves_store_id'), 'pantry_moves', ['store_id'], unique=False)
    op.create_table('pantry_parts',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('product_id', sa.String(length=40), nullable=False),
    sa.Column('item_id', sa.String(length=40), nullable=False),
    sa.Column('qty', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('qty > 0', name='ck_pantry_parts_qty'),
    sa.ForeignKeyConstraint(['item_id'], ['pantry_items.id'], ),
    sa.ForeignKeyConstraint(['product_id'], ['store_products.id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('product_id', 'item_id', name='uq_pantry_parts_once')
    )
    op.create_index(op.f('ix_pantry_parts_item_id'), 'pantry_parts', ['item_id'], unique=False)
    op.create_index(op.f('ix_pantry_parts_store_id'), 'pantry_parts', ['store_id'], unique=False)
    op.create_table('supplier_papers',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('supplier_id', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=8), nullable=False),
    sa.Column('ref_id', sa.String(length=40), nullable=True),
    sa.Column('number', sa.String(length=40), nullable=False),
    sa.Column('lines', sa.JSON(), nullable=False),
    sa.Column('amount', sa.BigInteger(), nullable=True),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('state_at', sa.BigInteger(), nullable=False),
    sa.Column('due_at', sa.BigInteger(), nullable=True),
    sa.Column('file_id', sa.String(length=200), nullable=True),
    sa.Column('note', sa.String(length=600), nullable=False),
    sa.Column('steps', sa.JSON(), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('by_id', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['by_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.ForeignKeyConstraint(['supplier_id'], ['store_suppliers.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('store_id', 'key', name='uq_supplier_papers_once')
    )
    op.create_index(op.f('ix_supplier_papers_by_id'), 'supplier_papers', ['by_id'], unique=False)
    op.create_index('ix_supplier_papers_list', 'supplier_papers', ['store_id', 'kind', 'at'], unique=False)
    op.create_index(op.f('ix_supplier_papers_ref_id'), 'supplier_papers', ['ref_id'], unique=False)
    op.create_index(op.f('ix_supplier_papers_store_id'), 'supplier_papers', ['store_id'], unique=False)
    op.create_index(op.f('ix_supplier_papers_supplier_id'), 'supplier_papers', ['supplier_id'], unique=False)
    op.create_table('table_takes',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('store_id', sa.String(length=40), nullable=False),
    sa.Column('table_id', sa.String(length=40), nullable=False),
    sa.Column('booking_id', sa.String(length=40), nullable=True),
    sa.Column('from_at', sa.BigInteger(), nullable=False),
    sa.Column('until_at', sa.BigInteger(), nullable=False),
    sa.Column('people', sa.Integer(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('sat_at', sa.BigInteger(), nullable=True),
    sa.Column('left_at', sa.BigInteger(), nullable=True),
    sa.Column('steps', sa.JSON(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.CheckConstraint('until_at > from_at', name='ck_table_takes_time'),
    sa.ForeignKeyConstraint(['booking_id'], ['shop_bookings.id'], ),
    sa.ForeignKeyConstraint(['store_id'], ['shop_stores.id'], ),
    sa.ForeignKeyConstraint(['table_id'], ['store_tables.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_table_takes_booking_id'), 'table_takes', ['booking_id'], unique=False)
    op.create_index(op.f('ix_table_takes_store_id'), 'table_takes', ['store_id'], unique=False)
    op.create_index('ix_table_takes_when', 'table_takes', ['table_id', 'from_at'], unique=False, postgresql_where=sa.text("state <> 'over'"))
    op.add_column('audit_log', sa.Column('more', sa.JSON(), nullable=True))
    op.add_column('shop_cases', sa.Column('agent_id', sa.String(length=40), nullable=True))
    op.add_column('shop_cases', sa.Column('notes', sa.JSON(), nullable=True))
    op.add_column('shop_items', sa.Column('diet', sa.String(length=8), nullable=True))
    op.add_column('shop_orders', sa.Column('zone_id', sa.String(length=60), nullable=True))
    op.add_column('subscriptions', sa.Column('price', sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column('subscriptions', 'price')
    op.drop_column('shop_orders', 'zone_id')
    op.drop_column('shop_items', 'diet')
    op.drop_column('shop_cases', 'notes')
    op.drop_column('shop_cases', 'agent_id')
    op.drop_column('audit_log', 'more')
    op.drop_index('ix_table_takes_when', table_name='table_takes', postgresql_where=sa.text("state <> 'over'"))
    op.drop_index(op.f('ix_table_takes_store_id'), table_name='table_takes')
    op.drop_index(op.f('ix_table_takes_booking_id'), table_name='table_takes')
    op.drop_table('table_takes')
    op.drop_index(op.f('ix_supplier_papers_supplier_id'), table_name='supplier_papers')
    op.drop_index(op.f('ix_supplier_papers_store_id'), table_name='supplier_papers')
    op.drop_index(op.f('ix_supplier_papers_ref_id'), table_name='supplier_papers')
    op.drop_index('ix_supplier_papers_list', table_name='supplier_papers')
    op.drop_index(op.f('ix_supplier_papers_by_id'), table_name='supplier_papers')
    op.drop_table('supplier_papers')
    op.drop_index(op.f('ix_pantry_parts_store_id'), table_name='pantry_parts')
    op.drop_index(op.f('ix_pantry_parts_item_id'), table_name='pantry_parts')
    op.drop_table('pantry_parts')
    op.drop_index(op.f('ix_pantry_moves_store_id'), table_name='pantry_moves')
    op.drop_index('ix_pantry_moves_item', table_name='pantry_moves')
    op.drop_index('ix_pantry_moves_ends', table_name='pantry_moves', postgresql_where=sa.text('ends_on IS NOT NULL'))
    op.drop_index(op.f('ix_pantry_moves_by_id'), table_name='pantry_moves')
    op.drop_table('pantry_moves')
    op.drop_index(op.f('ix_store_waits_user_id'), table_name='store_waits')
    op.drop_index('ix_store_waits_open', table_name='store_waits', postgresql_where=sa.text("state IN ('waiting', 'offered')"))
    op.drop_index('ix_store_waits_offer', table_name='store_waits', postgresql_where=sa.text("state = 'offered'"))
    op.drop_table('store_waits')
    op.drop_index('uq_store_tables_no', table_name='store_tables', postgresql_where=sa.text("state <> 'gone'"))
    op.drop_index(op.f('ix_store_tables_store_id'), table_name='store_tables')
    op.drop_table('store_tables')
    op.drop_index(op.f('ix_store_suppliers_store_id'), table_name='store_suppliers')
    op.drop_table('store_suppliers')
    op.drop_index('ix_special_days_when', table_name='special_days', postgresql_where=sa.text("state = 'on'"))
    op.drop_index(op.f('ix_special_days_store_id'), table_name='special_days')
    op.drop_index(op.f('ix_special_days_by_id'), table_name='special_days')
    op.drop_table('special_days')
    op.drop_index('uq_pantry_items_name', table_name='pantry_items', postgresql_where=sa.text("state = 'on'"))
    op.drop_index(op.f('ix_pantry_items_store_id'), table_name='pantry_items')
    op.drop_table('pantry_items')
    op.drop_index(op.f('ix_brought_by_id'), table_name='brought')
    op.drop_table('brought')
    op.drop_index('ix_agreements_until', table_name='agreements', postgresql_where=sa.text("state = 'accepted'"))
    op.drop_index(op.f('ix_agreements_person_id'), table_name='agreements')
    op.drop_index('ix_agreements_party', table_name='agreements')
    op.drop_index(op.f('ix_agreements_made_by'), table_name='agreements')
    op.drop_index(op.f('ix_agreements_approved_by'), table_name='agreements')
    op.drop_index(op.f('ix_agreements_accepted_by'), table_name='agreements')
    op.drop_table('agreements')
