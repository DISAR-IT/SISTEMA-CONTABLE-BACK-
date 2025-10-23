"""create sales_notes and sales_note_items

Revision ID: 024_create_sales_notes_tables
Revises: 023_create_user_companies
Create Date: 2025-10-23 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = '024_create_sales_notes_tables'
down_revision = '023_create_user_companies'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sales_notes',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=False, index=True),
        sa.Column('client_id', sa.Integer(), sa.ForeignKey('clients.id'), nullable=False, index=True),
        sa.Column('establishment_id', sa.Integer(), sa.ForeignKey('establishments.id'), nullable=False, index=True),
        sa.Column('emission_date', sa.Date(), nullable=False),
        sa.Column('subtotal', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('tax', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('total', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('status', sa.Enum('DRAFT', 'ISSUED', 'CANCELED', name='salesnotestatus'), nullable=False, server_default='DRAFT'),
        sa.Column('observation', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        'sales_note_items',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('sales_note_id', sa.Integer(), sa.ForeignKey('sales_notes.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('product_id', sa.Integer(), sa.ForeignKey('products.id'), nullable=False, index=True),
        sa.Column('quantity', sa.Numeric(12, 2), nullable=False),
        sa.Column('unit_price', sa.Numeric(12, 2), nullable=False),
        sa.Column('discount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('tax_value', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('total', sa.Numeric(12, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    )

    op.create_index('ix_sales_notes_company_id', 'sales_notes', ['company_id'])
    op.create_index('ix_sales_notes_client_id', 'sales_notes', ['client_id'])
    op.create_index('ix_sales_notes_establishment_id', 'sales_notes', ['establishment_id'])
    op.create_index('ix_sales_note_items_sales_note_id', 'sales_note_items', ['sales_note_id'])
    op.create_index('ix_sales_note_items_product_id', 'sales_note_items', ['product_id'])


def downgrade():
    op.drop_index('ix_sales_note_items_product_id', table_name='sales_note_items')
    op.drop_index('ix_sales_note_items_sales_note_id', table_name='sales_note_items')
    op.drop_index('ix_sales_notes_establishment_id', table_name='sales_notes')
    op.drop_index('ix_sales_notes_client_id', table_name='sales_notes')
    op.drop_index('ix_sales_notes_company_id', table_name='sales_notes')
    op.drop_table('sales_note_items')
    op.drop_table('sales_notes')


