"""add ice_item_id to debit_note_reason

Revision ID: 018
Revises: 017
Create Date: 2025-09-11 00:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '018'
down_revision = '017'
branch_labels = None
depends_on = None


def upgrade():
    # Agregar columna opcional ice_item_id a debit_note_reason
    op.add_column('debit_note_reason', sa.Column('ice_item_id', sa.Integer(), nullable=True))
    # Índice para consultas por ice_item_id
    op.create_index('ix_debit_note_reason_ice_item_id', 'debit_note_reason', ['ice_item_id'])
    # FK hacia ice_items.id
    op.create_foreign_key(
        constraint_name='fk_debit_note_reason_ice_item_id',
        source_table='debit_note_reason',
        referent_table='ice_items',
        local_cols=['ice_item_id'],
        remote_cols=['id'],
        ondelete='SET NULL'
    )


def downgrade():
    op.drop_constraint('fk_debit_note_reason_ice_item_id', 'debit_note_reason', type_='foreignkey')
    op.drop_index('ix_debit_note_reason_ice_item_id', table_name='debit_note_reason')
    op.drop_column('debit_note_reason', 'ice_item_id')


