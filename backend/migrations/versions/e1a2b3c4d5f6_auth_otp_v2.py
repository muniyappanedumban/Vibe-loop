"""AUTH-OTP v2 (#137): users.phone (unique when set) + phone_verified / email_verified; otp_requests.channel / purpose / target.

Existing accounts: email_verified = verified (every verified account today was verified by an email code).

Revision ID: e1a2b3c4d5f6
Revises: d5a7c9e1f3b4
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e1a2b3c4d5f6'
down_revision: Union[str, Sequence[str], None] = 'd5a7c9e1f3b4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('phone', sa.String(16), nullable=True))
    op.add_column('users', sa.Column('phone_verified', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('users', sa.Column('email_verified', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.execute("UPDATE users SET email_verified = verified")
    op.create_index('uq_users_phone', 'users', ['phone'], unique=True, postgresql_where=sa.text('phone IS NOT NULL'))
    op.add_column('otp_requests', sa.Column('channel', sa.String(8), nullable=False, server_default='email'))
    op.add_column('otp_requests', sa.Column('purpose', sa.String(16), nullable=False, server_default='login'))
    op.add_column('otp_requests', sa.Column('target', sa.String(200), nullable=True))


def downgrade() -> None:
    op.drop_column('otp_requests', 'target')
    op.drop_column('otp_requests', 'purpose')
    op.drop_column('otp_requests', 'channel')
    op.drop_index('uq_users_phone', table_name='users')
    op.drop_column('users', 'email_verified')
    op.drop_column('users', 'phone_verified')
    op.drop_column('users', 'phone')
