"""add ice_item_id to services

Revision ID: 016
Revises: 015
Create Date: 2025-09-11 00:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '016'
down_revision = '015'
branch_labels = None
depends_on = None


def upgrade():
    # Agregar columna opcional ice_item_id a services
    op.add_column('services', sa.Column('ice_item_id', sa.Integer(), nullable=True))
    # Índice para consultas por ice_item_id
    op.create_index('ix_services_ice_item_id', 'services', ['ice_item_id'])
    # FK hacia ice_items.id
    op.create_foreign_key(
        constraint_name='fk_services_ice_item_id',
        source_table='services',
        referent_table='ice_items',
        local_cols=['ice_item_id'],
        remote_cols=['id'],
        ondelete='SET NULL'
    )


def downgrade():
    op.drop_constraint('fk_services_ice_item_id', 'services', type_='foreignkey')
    op.drop_index('ix_services_ice_item_id', table_name='services')
    op.drop_column('services', 'ice_item_id')


