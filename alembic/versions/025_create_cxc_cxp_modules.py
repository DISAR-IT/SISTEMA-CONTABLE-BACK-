"""create cxc cxp modules

Revision ID: 025_create_cxc_cxp_modules
Revises: 024_create_sales_notes_tables
Create Date: 2025-10-27 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = '025_create_cxc_cxp_modules'
down_revision = '024_create_sales_notes_tables'
branch_labels = None
depends_on = None


def upgrade():
    # Enums
    op.execute("CREATE TYPE accountsreceivablestatus AS ENUM ('pending','paid','partial')")
    op.execute("CREATE TYPE accountspayablestatus AS ENUM ('pending','paid','partial')")

    # accounts_receivable
    op.create_table(
        'accounts_receivable',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.Integer(), nullable=False),
        sa.Column('invoice_id', sa.Integer(), nullable=True),
        sa.Column('sales_note_id', sa.Integer(), nullable=True),
        sa.Column('date_issue', sa.Date(), nullable=False),
        sa.Column('date_due', sa.Date(), nullable=False),
        sa.Column('total_amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('balance', sa.Numeric(14, 2), nullable=False),
        sa.Column('status', sa.Enum('pending','paid','partial', name='accountsreceivablestatus'), nullable=False, server_default='pending'),
        sa.Column('currency', sa.String(length=3), nullable=False, server_default='USD'),
        sa.Column('journal_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.ForeignKeyConstraint(['client_id'], ['clients.id'], ),
        sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id'], ),
        sa.ForeignKeyConstraint(['sales_note_id'], ['sales_notes.id'], ),
        sa.ForeignKeyConstraint(['journal_id'], ['journal_entries.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_accounts_receivable_id'), 'accounts_receivable', ['id'], unique=False)

    # accounts_receivable_payments
    op.create_table(
        'accounts_receivable_payments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('accounts_receivable_id', sa.Integer(), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('payment_method', sa.Enum(name='paymentmethod'), nullable=True),
        sa.Column('bank_account_id', sa.Integer(), nullable=True),
        sa.Column('cash_movement_id', sa.Integer(), nullable=True),
        sa.Column('journal_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.ForeignKeyConstraint(['accounts_receivable_id'], ['accounts_receivable.id'], ),
        sa.ForeignKeyConstraint(['bank_account_id'], ['bank_accounts.id'], ),
        sa.ForeignKeyConstraint(['cash_movement_id'], ['cash_movements.id'], ),
        sa.ForeignKeyConstraint(['journal_id'], ['journal_entries.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_accounts_receivable_payments_id'), 'accounts_receivable_payments', ['id'], unique=False)

    # accounts_payable
    op.create_table(
        'accounts_payable',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('supplier_id', sa.Integer(), nullable=False),
        sa.Column('purchase_settlement_id', sa.Integer(), nullable=True),
        sa.Column('date_issue', sa.Date(), nullable=False),
        sa.Column('date_due', sa.Date(), nullable=False),
        sa.Column('total_amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('balance', sa.Numeric(14, 2), nullable=False),
        sa.Column('status', sa.Enum('pending','paid','partial', name='accountspayablestatus'), nullable=False, server_default='pending'),
        sa.Column('currency', sa.String(length=3), nullable=False, server_default='USD'),
        sa.Column('journal_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.ForeignKeyConstraint(['supplier_id'], ['suppliers.id'], ),
        sa.ForeignKeyConstraint(['purchase_settlement_id'], ['purchase_settlements.id'], ),
        sa.ForeignKeyConstraint(['journal_id'], ['journal_entries.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_accounts_payable_id'), 'accounts_payable', ['id'], unique=False)

    # accounts_payable_payments
    op.create_table(
        'accounts_payable_payments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('accounts_payable_id', sa.Integer(), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('payment_method', sa.Enum(name='paymentmethod'), nullable=True),
        sa.Column('bank_account_id', sa.Integer(), nullable=True),
        sa.Column('cash_movement_id', sa.Integer(), nullable=True),
        sa.Column('journal_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.ForeignKeyConstraint(['accounts_payable_id'], ['accounts_payable.id'], ),
        sa.ForeignKeyConstraint(['bank_account_id'], ['bank_accounts.id'], ),
        sa.ForeignKeyConstraint(['cash_movement_id'], ['cash_movements.id'], ),
        sa.ForeignKeyConstraint(['journal_id'], ['journal_entries.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_accounts_payable_payments_id'), 'accounts_payable_payments', ['id'], unique=False)


def downgrade():
    op.drop_table('accounts_payable_payments')
    op.drop_table('accounts_payable')
    op.execute('DROP TYPE IF EXISTS accountspayablestatus')

    op.drop_table('accounts_receivable_payments')
    op.drop_table('accounts_receivable')
    op.execute('DROP TYPE IF EXISTS accountsreceivablestatus')


