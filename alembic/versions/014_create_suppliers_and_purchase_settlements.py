"""create suppliers and purchase_settlements tables

Revision ID: 014
Revises: 013
Create Date: 2025-09-08 00:20:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '014'
down_revision = '013'
branch_labels = None
depends_on = None


def upgrade():
    # suppliers
    op.create_table(
        'suppliers',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('identification', sa.String(length=13), nullable=False),
        sa.Column('client_type', sa.Enum('persona_natural','persona_juridica', name='clienttype'), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('business_name', sa.String(length=255), nullable=True),
        sa.Column('address', sa.Text(), nullable=False),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('tax_address', sa.Text(), nullable=True),
        sa.Column('tax_phone', sa.String(length=20), nullable=True),
        sa.Column('tax_email', sa.String(length=255), nullable=True),
        sa.Column('is_taxpayer', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('retention_percentage', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_suppliers_id', 'suppliers', ['id'])
    op.create_index('ix_suppliers_identification', 'suppliers', ['identification'])
    op.create_foreign_key(None, 'suppliers', 'companies', ['company_id'], ['id'])

    # purchase_settlements
    op.create_table(
        'purchase_settlements',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('invoice_number', sa.String(length=20), nullable=False),
        sa.Column('supplier_id', sa.Integer(), nullable=False),
        sa.Column('created_by_user_id', sa.Integer(), nullable=False),
        sa.Column('establishment_id', sa.Integer(), nullable=False),
        sa.Column('access_code', sa.String(length=64), nullable=True),
        sa.Column('no_authorization', sa.String(length=60), nullable=True),
        sa.Column('issue_date', sa.Date(), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=False),
        sa.Column('payment_date', sa.Date(), nullable=True),
        sa.Column('subtotal_15', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('subtotal_5', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('subtotal_0', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('subtotal_objeto', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('subtotal_exento', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('iva_amount_15', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('iva_amount_5', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('ice_amount', sa.String(length=50), nullable=False, server_default='0'),
        sa.Column('irbpnr_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('discount_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('total_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('status', sa.Enum('draft','sent','paid','overdue','cancelled', name='invoicestatus'), nullable=False, server_default='draft'),
        sa.Column('payment_method', sa.Enum('cash','transfer','card','check', name='paymentmethod'), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('terms_conditions', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_purchase_settlements_id', 'purchase_settlements', ['id'])
    op.create_index('ix_purchase_settlements_invoice_number', 'purchase_settlements', ['invoice_number'])
    op.create_index('ix_purchase_settlements_access_code', 'purchase_settlements', ['access_code'])
    op.create_foreign_key(None, 'purchase_settlements', 'companies', ['company_id'], ['id'])
    op.create_foreign_key(None, 'purchase_settlements', 'suppliers', ['supplier_id'], ['id'])
    op.create_foreign_key(None, 'purchase_settlements', 'users', ['created_by_user_id'], ['id'])
    op.create_foreign_key(None, 'purchase_settlements', 'establishments', ['establishment_id'], ['id'])

    # items
    op.create_table(
        'purchase_settlements_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('purchase_settlement_id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=True),
        sa.Column('service_id', sa.Integer(), nullable=True),
        sa.Column('description', sa.String(length=500), nullable=False),
        sa.Column('quantity', sa.Numeric(10, 2), nullable=False),
        sa.Column('unit_price', sa.Numeric(10, 2), nullable=False),
        sa.Column('discount_percentage', sa.Numeric(5, 2), nullable=False, server_default='0'),
        sa.Column('subtotal', sa.Numeric(12, 2), nullable=False),
        sa.Column('iva_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('ice_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('irbpnr_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('total_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_purchase_settlements_items_id', 'purchase_settlements_items', ['id'])
    op.create_foreign_key(None, 'purchase_settlements_items', 'purchase_settlements', ['purchase_settlement_id'], ['id'])
    op.create_foreign_key(None, 'purchase_settlements_items', 'products', ['product_id'], ['id'])
    op.create_foreign_key(None, 'purchase_settlements_items', 'services', ['service_id'], ['id'])


def downgrade():
    op.drop_table('purchase_settlements_items')
    op.drop_index('ix_purchase_settlements_access_code', table_name='purchase_settlements')
    op.drop_index('ix_purchase_settlements_invoice_number', table_name='purchase_settlements')
    op.drop_index('ix_purchase_settlements_id', table_name='purchase_settlements')
    op.drop_table('purchase_settlements')
    op.drop_index('ix_suppliers_identification', table_name='suppliers')
    op.drop_index('ix_suppliers_id', table_name='suppliers')
    op.drop_table('suppliers')


