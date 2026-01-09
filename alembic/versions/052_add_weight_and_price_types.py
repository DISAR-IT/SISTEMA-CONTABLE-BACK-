"""add weight and price types

Revision ID: 052_add_weight_and_price_types
Revises: 051_create_payment_receipts_tables
Create Date: 2025-01-28
"""

from alembic import op
import sqlalchemy as sa


revision = '052_add_weight_and_price_types'
down_revision = '051_create_payment_receipts_tables'
branch_labels = None
depends_on = None


def upgrade():
    # Agregar campo peso a products
    op.add_column('products', sa.Column('peso', sa.Numeric(10, 2), nullable=True))
    
    # Agregar campo peso a services
    op.add_column('services', sa.Column('peso', sa.Numeric(10, 2), nullable=True))
    
    # Crear tabla price_types (tipos de precios por empresa)
    op.create_table(
        'price_types',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_price_types_id'), 'price_types', ['id'], unique=False)
    op.create_index(op.f('ix_price_types_company_id'), 'price_types', ['company_id'], unique=False)
    op.create_unique_constraint('uq_price_types_company_name', 'price_types', ['company_id', 'name'])
    
    # Crear tabla product_prices (precios de productos por tipo)
    op.create_table(
        'product_prices',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('price_type_id', sa.Integer(), nullable=False),
        sa.Column('price', sa.Numeric(10, 2), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False, server_default='USD'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['price_type_id'], ['price_types.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_product_prices_id'), 'product_prices', ['id'], unique=False)
    op.create_index(op.f('ix_product_prices_product_id'), 'product_prices', ['product_id'], unique=False)
    op.create_index(op.f('ix_product_prices_price_type_id'), 'product_prices', ['price_type_id'], unique=False)
    op.create_unique_constraint('uq_product_prices_product_type', 'product_prices', ['product_id', 'price_type_id'])
    
    # Crear tabla service_prices (precios de servicios por tipo)
    op.create_table(
        'service_prices',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('service_id', sa.Integer(), nullable=False),
        sa.Column('price_type_id', sa.Integer(), nullable=False),
        sa.Column('price', sa.Numeric(10, 2), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False, server_default='USD'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['service_id'], ['services.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['price_type_id'], ['price_types.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_service_prices_id'), 'service_prices', ['id'], unique=False)
    op.create_index(op.f('ix_service_prices_service_id'), 'service_prices', ['service_id'], unique=False)
    op.create_index(op.f('ix_service_prices_price_type_id'), 'service_prices', ['price_type_id'], unique=False)
    op.create_unique_constraint('uq_service_prices_service_type', 'service_prices', ['service_id', 'price_type_id'])


def downgrade():
    op.drop_table('service_prices')
    op.drop_table('product_prices')
    op.drop_table('price_types')
    op.drop_column('services', 'peso')
    op.drop_column('products', 'peso')

