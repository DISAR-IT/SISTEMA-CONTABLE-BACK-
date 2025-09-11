"""add ice_item_id to products

Revision ID: 017
Revises: 016
Create Date: 2025-09-11 00:20:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '017'
down_revision = '016'
branch_labels = None
depends_on = None


def upgrade():
    # Agregar columna opcional ice_item_id a products
    op.add_column('products', sa.Column('ice_item_id', sa.Integer(), nullable=True))
    # Índice para consultas por ice_item_id
    op.create_index('ix_products_ice_item_id', 'products', ['ice_item_id'])
    # FK hacia ice_items.id
    op.create_foreign_key(
        constraint_name='fk_products_ice_item_id',
        source_table='products',
        referent_table='ice_items',
        local_cols=['ice_item_id'],
        remote_cols=['id'],
        ondelete='SET NULL'
    )


def downgrade():
    op.drop_constraint('fk_products_ice_item_id', 'products', type_='foreignkey')
    op.drop_index('ix_products_ice_item_id', table_name='products')
    op.drop_column('products', 'ice_item_id')


