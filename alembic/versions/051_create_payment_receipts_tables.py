"""create payment receipts tables

Revision ID: 051_create_payment_receipts_tables
Revises: 050_add_apply_sell_apply_get_to_payment_forms
Create Date: 2025-01-27
"""

from alembic import op
import sqlalchemy as sa


revision = '051_create_payment_receipts_tables'
down_revision = '050_add_apply_sell_apply_get_to_payment_forms'
branch_labels = None
depends_on = None


def upgrade():
    # payment_receipts
    op.create_table(
        'payment_receipts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.Integer(), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('description', sa.String(), nullable=True),
        sa.Column('total_amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.ForeignKeyConstraint(['client_id'], ['clients.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_payment_receipts_id'), 'payment_receipts', ['id'], unique=False)
    op.create_index(op.f('ix_payment_receipts_company_id'), 'payment_receipts', ['company_id'], unique=False)
    op.create_index(op.f('ix_payment_receipts_client_id'), 'payment_receipts', ['client_id'], unique=False)

    # payment_receipt_items
    op.create_table(
        'payment_receipt_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('receipt_id', sa.Integer(), nullable=False),
        sa.Column('accounts_receivable_id', sa.Integer(), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['receipt_id'], ['payment_receipts.id'], ),
        sa.ForeignKeyConstraint(['accounts_receivable_id'], ['accounts_receivable.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_payment_receipt_items_id'), 'payment_receipt_items', ['id'], unique=False)
    op.create_index(op.f('ix_payment_receipt_items_receipt_id'), 'payment_receipt_items', ['receipt_id'], unique=False)
    op.create_index(op.f('ix_payment_receipt_items_accounts_receivable_id'), 'payment_receipt_items', ['accounts_receivable_id'], unique=False)

    # payment_receipt_methods
    op.create_table(
        'payment_receipt_methods',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('receipt_id', sa.Integer(), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('payment_form_id', sa.Integer(), nullable=True),
        sa.Column('client_bank_account_id', sa.String(length=36), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['receipt_id'], ['payment_receipts.id'], ),
        sa.ForeignKeyConstraint(['payment_form_id'], ['payment_forms.id'], ),
        sa.ForeignKeyConstraint(['client_bank_account_id'], ['client_bank_accounts.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_payment_receipt_methods_id'), 'payment_receipt_methods', ['id'], unique=False)
    op.create_index(op.f('ix_payment_receipt_methods_receipt_id'), 'payment_receipt_methods', ['receipt_id'], unique=False)


def downgrade():
    op.drop_table('payment_receipt_methods')
    op.drop_table('payment_receipt_items')
    op.drop_table('payment_receipts')

