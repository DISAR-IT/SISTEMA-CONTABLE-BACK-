"""create received_vouchers and received_voucher_items tables

Revision ID: 056_create_received_vouchers_tables
Revises: 055_increase_credit_note_string_lengths
Create Date: 2025-01-28
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '056_create_received_vouchers_tables'
down_revision = '055_increase_credit_note_string_lengths'
branch_labels = None
depends_on = None


def upgrade():
    # Crear enum para ReceivedVoucherStatus
    received_voucher_status_enum = sa.Enum('pending', 'processed', 'registered', name='receivedvoucherstatus')
    received_voucher_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Tabla received_vouchers
    op.create_table(
        'received_vouchers',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('establishment_id', sa.Integer(), nullable=False),
        sa.Column('voucher_type', sa.String(length=50), nullable=False),
        sa.Column('voucher_series', sa.String(length=50), nullable=False),
        sa.Column('issue_date', sa.Date(), nullable=False),
        sa.Column('authorization_number', sa.String(length=64), nullable=False),
        sa.Column('authorization_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('emission_type', sa.String(length=50), nullable=True),
        sa.Column('status', received_voucher_status_enum, nullable=False, server_default='pending'),
        sa.Column('modified_doc', sa.String(length=50), nullable=True),
        sa.Column('internal_number', sa.String(length=50), nullable=True),
        sa.Column('purchase_type', sa.String(length=100), nullable=True),
        sa.Column('omission_code_product_service', sa.String(length=50), nullable=True),
        sa.Column('modified_document_number', sa.String(length=50), nullable=True),
        sa.Column('issuer_ruc', sa.String(length=13), nullable=False),
        sa.Column('issuer_business_name', sa.String(length=255), nullable=False),
        sa.Column('supplier_id', sa.Integer(), nullable=True),
        sa.Column('receiver_identification', sa.String(length=13), nullable=False),
        sa.Column('value_without_taxes', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('tax', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('total_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_received_vouchers_id', 'received_vouchers', ['id'])
    op.create_index('ix_received_vouchers_authorization_number', 'received_vouchers', ['authorization_number'], unique=True)
    op.create_index('ix_received_vouchers_issuer_ruc', 'received_vouchers', ['issuer_ruc'])
    op.create_foreign_key(None, 'received_vouchers', 'companies', ['company_id'], ['id'])
    op.create_foreign_key(None, 'received_vouchers', 'establishments', ['establishment_id'], ['id'])
    op.create_foreign_key(None, 'received_vouchers', 'suppliers', ['supplier_id'], ['id'])

    # Tabla received_voucher_items
    op.create_table(
        'received_voucher_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('received_voucher_id', sa.Integer(), nullable=False),
        sa.Column('main_code', sa.String(length=50), nullable=True),
        sa.Column('description', sa.String(length=500), nullable=False),
        sa.Column('quantity', sa.Numeric(10, 2), nullable=False),
        sa.Column('unit_price', sa.Numeric(10, 2), nullable=False),
        sa.Column('discount', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('price_without_tax', sa.Numeric(12, 2), nullable=False),
        sa.Column('tax_rate_percentage', sa.Numeric(5, 2), nullable=False, server_default='0'),
        sa.Column('tax', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_received_voucher_items_id', 'received_voucher_items', ['id'])
    op.create_foreign_key(None, 'received_voucher_items', 'received_vouchers', ['received_voucher_id'], ['id'])


def downgrade():
    op.drop_table('received_voucher_items')
    op.drop_index('ix_received_vouchers_issuer_ruc', table_name='received_vouchers')
    op.drop_index('ix_received_vouchers_authorization_number', table_name='received_vouchers')
    op.drop_index('ix_received_vouchers_id', table_name='received_vouchers')
    op.drop_table('received_vouchers')
    
    # Eliminar enum
    received_voucher_status_enum = sa.Enum(name='receivedvoucherstatus')
    received_voucher_status_enum.drop(op.get_bind(), checkfirst=True)

