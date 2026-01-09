"""create client_bank_accounts table

Revision ID: 037_create_client_bank_accounts_table
Revises: 036_create_banks_table
Create Date: 2025-11-12
"""

from alembic import op
import sqlalchemy as sa


revision = '037_create_client_bank_accounts_table'
down_revision = '036_create_banks_table'
branch_labels = None
depends_on = None


def upgrade():
    accounttype = sa.Enum('savings', 'checking', name='clientaccounttype')
    accounttype.create(op.get_bind(), checkfirst=True)
    clientacctstatus = sa.Enum('active', 'inactive', 'authorized', 'rejected', name='clientbankaccountstatus')
    clientacctstatus.create(op.get_bind(), checkfirst=True)

    op.create_table(
        'client_bank_accounts',
        sa.Column('id', sa.String(length=36), primary_key=True, index=True, nullable=False),
        sa.Column('client_id', sa.Integer(), sa.ForeignKey('clients.id'), nullable=False),
        sa.Column('bank_id', sa.String(length=36), sa.ForeignKey('banks.id'), nullable=False),
        sa.Column('account_type', accounttype, nullable=False),
        sa.Column('account_number', sa.String(length=30), nullable=False),
        sa.Column('is_interbank', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('registration_date', sa.Date(), nullable=False),
        sa.Column('status', clientacctstatus, nullable=False, server_default=sa.text("'active'")),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_client_bank_accounts_id', 'client_bank_accounts', ['id'], unique=False)
    op.create_index('ix_client_bank_accounts_client_id', 'client_bank_accounts', ['client_id'], unique=False)
    op.create_index('ix_client_bank_accounts_bank_id', 'client_bank_accounts', ['bank_id'], unique=False)
    op.create_index('ix_client_bank_accounts_account_number', 'client_bank_accounts', ['account_number'], unique=False)


def downgrade():
    op.drop_index('ix_client_bank_accounts_account_number', table_name='client_bank_accounts')
    op.drop_index('ix_client_bank_accounts_bank_id', table_name='client_bank_accounts')
    op.drop_index('ix_client_bank_accounts_client_id', table_name='client_bank_accounts')
    op.drop_index('ix_client_bank_accounts_id', table_name='client_bank_accounts')
    op.drop_table('client_bank_accounts')

    clientacctstatus = sa.Enum(name='clientbankaccountstatus')
    clientacctstatus.drop(op.get_bind(), checkfirst=True)
    accounttype = sa.Enum(name='clientaccounttype')
    accounttype.drop(op.get_bind(), checkfirst=True)


