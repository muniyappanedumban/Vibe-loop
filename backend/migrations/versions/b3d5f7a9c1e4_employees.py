"""The people who work for our brands (employees, employee_records). Made from app/employees.py.

Revision ID: b3d5f7a9c1e4
Revises: a9c1e3f5b7d8
"""
from alembic import op
import sqlalchemy as sa

revision = "b3d5f7a9c1e4"
down_revision = "a9c1e3f5b7d8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('employees',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('brand', sa.String(length=40), nullable=False),
    sa.Column('job', sa.String(length=80), nullable=False),
    sa.Column('state', sa.String(length=12), nullable=False),
    sa.Column('number', sa.String(length=30), nullable=True),
    sa.Column('department', sa.String(length=80), nullable=False),
    sa.Column('branch', sa.String(length=80), nullable=False),
    sa.Column('place', sa.String(length=120), nullable=False),
    sa.Column('manager_id', sa.String(length=40), nullable=True),
    sa.Column('joined', sa.String(length=10), nullable=False),
    sa.Column('contact_enc', sa.String(length=2000), nullable=True),
    sa.Column('consent', sa.String(length=20), nullable=True),
    sa.Column('consent_at', sa.BigInteger(), nullable=True),
    sa.Column('taken_back_at', sa.BigInteger(), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('left_at', sa.BigInteger(), nullable=True),
    sa.CheckConstraint("state IN ('invited','working','paused','left','taken_back')", name='ck_employees_state'),
    sa.CheckConstraint("state NOT IN ('working','paused') OR consent_at IS NOT NULL", name='ck_employees_yes'),
    sa.ForeignKeyConstraint(['manager_id'], ['employees.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('brand', 'number', name='uq_employees_number'),
    sa.UniqueConstraint('user_id', 'brand', name='uq_employees_once')
    )
    op.create_index('ix_employees_brand_state', 'employees', ['brand', 'state'], unique=False)
    op.create_index(op.f('ix_employees_user_id'), 'employees', ['user_id'], unique=False)
    op.create_index(op.f('ix_employees_manager_id'), 'employees', ['manager_id'], unique=False)
    op.create_table('employee_records',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('employee_id', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('day', sa.String(length=10), nullable=False),
    sa.Column('once', sa.String(length=20), nullable=True),
    sa.Column('state', sa.String(length=12), nullable=False),
    sa.Column('data', sa.JSON(), nullable=False),
    sa.Column('data_enc', sa.String(length=2000), nullable=True),
    sa.Column('by_id', sa.String(length=40), nullable=True),
    sa.Column('decided_by', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('decided_at', sa.BigInteger(), nullable=True),
    sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('employee_id', 'kind', 'once', name='uq_employee_records_once')
    )
    op.create_index('ix_employee_records_who', 'employee_records', ['employee_id', 'kind', 'day'], unique=False)


def downgrade() -> None:
    op.drop_table('employee_records'); op.drop_table('employees')
